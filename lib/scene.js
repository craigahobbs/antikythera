/** @module lib/scene */

// The 3D scene: every gear, pin, slot, pointer and dial, placed from the layout and turned by the
// mechanism's state. Angles in the package are clockwise degrees seen from the front; the scene's
// z axis points at the viewer in front of the machine, so a clockwise angle is a negative rotation.

/* eslint id-length: ["error", {"exceptions": ["x", "y", "z"]}] -- three.js names vector components x, y and z */
/* simple-lint-disable id-length -- three.js names vector components x, y and z */

import * as THREE from 'three';
import {
    RADIANS, arborRates, fractionText, gearPlace, gears, gearsById, geometry, layerDepth, layers, layoutInfo, zodiacSigns
} from './index.js';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';


const THICK = 3.6;
const colors = {'surviving': 0x9c6b2c, 'lost': 0xd9b06c, 'model': 0x4fa58c};
const evidenceText = {
    'surviving': 'Survives in the wreck',
    'lost': 'Lost, but needed by the surviving gears',
    'model': 'Proposed (Freeth and colleagues, 2021)'
};
// The front dial's bodies, from the center outward: name, color, radius of its ring
const bodies = {
    'moon': ['Moon', 0xdfe6ea, 34],
    'node': ['Dragon hand (Moon’s nodes)', 0x8b6fc4, 44],
    'mercury': ['Mercury', 0x35c7c0, 54],
    'venus': ['Venus', 0x3d68d8, 64],
    'sun': ['Sun', 0xf2c230, 75],
    'mars': ['Mars', 0xd0442c, 86],
    'jupiter': ['Jupiter', 0xf2efe6, 97],
    'saturn': ['Saturn', 0x30343a, 108]
};
const ZODIAC_INNER = 116;
const ZODIAC_OUTER = 138;


function toothedShape(teeth, module, holeRadius) {
    const pitch = teeth * module / 2;
    const tip = pitch + module;
    const root = pitch - 1.25 * module;
    const step = 2 * Math.PI / teeth;
    const points = [];
    for (let tooth = 0; tooth < teeth; tooth++) {
        for (const [radius, part] of [[root, -0.26], [tip, -0.11], [tip, 0.11], [root, 0.26]]) {
            const angle = (tooth + part) * step;
            points.push(new THREE.Vector2(radius * Math.cos(angle), radius * Math.sin(angle)));
        }
    }
    const shape = new THREE.Shape(points);
    const bore = new THREE.Path();
    bore.absarc(0, 0, holeRadius, 0, 2 * Math.PI, true);
    shape.holes.push(bore);
    return {shape, root};
}


function sector(inner, outer, from, to) {
    const path = new THREE.Path();
    path.absarc(0, 0, outer, from, to, false);
    path.absarc(0, 0, inner, to, from, true);
    path.closePath();
    return path;
}


// How fast a gear turns, in words. A positive rate is the main wheel's direction.
function rateText(rate) {
    if (rate.num === 0) {
        return 'Does not turn';
    }
    const size = {'num': Math.abs(rate.num), 'den': rate.den};
    const count = size.num === size.den ? 'once' : `${fractionText(size)} times`;
    return `Turns ${count} a year${rate.num < 0 ? ', the opposite way from the main wheel' : ''}`;
}


// True if an object and everything that holds it are shown
function isShown(object) {
    return object === null || (object.visible && isShown(object.parent));
}


function gearMesh(gear, place, material) {
    const {shape, root} = toothedShape(gear.teeth, place.module, 2.2);
    if (gear.id === 'b1') {
        // The main wheel's four spokes, on the directions of the surviving spokes
        for (const spoke of Object.values(layoutInfo.spokes)) {
            const from = (spoke + 12) * RADIANS;
            shape.holes.push(sector(24, root - 14, from, from + 66 * RADIANS));
        }
    } else if (root > 26 && gear.id !== 'e3') {
        for (let spoke = 0; spoke < 6; spoke++) {
            const from = (spoke * 60 + 6) * RADIANS;
            shape.holes.push(sector(9, root - 4.5, from, from + 48 * RADIANS));
        }
    }
    const solid = new THREE.ExtrudeGeometry(shape, {'depth': THICK, 'bevelEnabled': false, 'curveSegments': 10});
    solid.translate(0, 0, -THICK / 2);
    return new THREE.Mesh(solid, material);
}


function textTexture(document, height, draw) {
    const size = 1024;
    const canvas = document.createElement('canvas');
    canvas.width = size;
    canvas.height = height;
    draw(canvas.getContext('2d'), size);
    const texture = new THREE.CanvasTexture(canvas);
    texture.colorSpace = THREE.SRGBColorSpace;
    texture.anisotropy = 4;
    return texture;
}


function label(document, text, height) {
    const texture = textTexture(document, 256, (context, size) => {
        context.font = '600 96px system-ui, sans-serif';
        context.textAlign = 'center';
        context.textBaseline = 'middle';
        context.lineWidth = 14;
        context.strokeStyle = 'rgba(10, 18, 15, 0.9)';
        context.strokeText(text, size / 2, 128);
        context.fillStyle = '#f3ead8';
        context.fillText(text, size / 2, 128);
    });
    // The clear part of a label must not hide what lies behind it
    const sprite = new THREE.Sprite(new THREE.SpriteMaterial({'map': texture, 'transparent': true, 'depthWrite': false}));
    sprite.scale.set(height * 8, height * 2, 1);
    return sprite;
}


function zodiacTexture(document) {
    return textTexture(document, 1024, (context, size) => {
        const half = size / 2;
        const scale = half / (ZODIAC_OUTER + 14);
        context.translate(half, half);
        context.fillStyle = '#b08a4c';
        context.beginPath();
        context.arc(0, 0, (ZODIAC_OUTER + 14) * scale, 0, 2 * Math.PI);
        context.arc(0, 0, ZODIAC_INNER * scale, 0, 2 * Math.PI, true);
        context.fill();
        context.strokeStyle = '#3b2a12';
        context.fillStyle = '#2a1d0b';
        context.lineWidth = 2;
        for (const radius of [ZODIAC_INNER, ZODIAC_OUTER, ZODIAC_OUTER + 14]) {
            context.beginPath();
            context.arc(0, 0, radius * scale - 1, 0, 2 * Math.PI);
            context.stroke();
        }
        context.textAlign = 'center';
        context.textBaseline = 'middle';
        for (let degree = 0; degree < 360; degree += 5) {
            // Longitude zero is at the top and grows clockwise
            context.save();
            context.rotate(degree * RADIANS);
            const long = degree % 30 === 0;
            context.beginPath();
            context.moveTo(0, -ZODIAC_INNER * scale);
            context.lineTo(0, -(ZODIAC_INNER + (long ? 22 : 4)) * scale);
            context.stroke();
            context.beginPath();
            context.moveTo(0, -ZODIAC_OUTER * scale);
            context.lineTo(0, -(ZODIAC_OUTER + (long ? 14 : 5)) * scale);
            context.stroke();
            context.restore();
        }
        context.font = `600 ${Math.round(8.4 * scale)}px Georgia, serif`;
        zodiacSigns.forEach((sign, index) => {
            context.save();
            context.rotate((index * 30 + 15) * RADIANS);
            context.fillText(sign, 0, -(ZODIAC_INNER + 11) * scale);
            context.restore();
        });
    });
}


/**
 * Build the scene
 *
 * @param {HTMLCanvasElement} canvas - The canvas the renderer draws on
 * @param {Object} renderer - The three.js renderer (a WebGLRenderer in the browser)
 * @returns {Object} The scene's controls: update, setExplode, setView, setFrameVisible, setHighlight, pick, render
 *     and cancelView
 */
export function createScene(canvas, renderer) {
    const document = canvas.ownerDocument;
    renderer.setPixelRatio(Math.min(document.defaultView.devicePixelRatio, 2));
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0e1714);
    const camera = new THREE.PerspectiveCamera(36, 1, 10, 9000);
    const controls = new OrbitControls(camera, canvas);
    controls.enableDamping = true;
    controls.dampingFactor = 0.1;
    controls.minDistance = 120;
    controls.maxDistance = 4200;
    scene.add(new THREE.HemisphereLight(0xfff4dd, 0x1c2a25, 1.5));
    for (const [xx, yy, zz, power] of [[400, 500, 900, 2.1], [-500, -200, -900, 1.7], [-600, 400, 300, 0.7]]) {
        const light = new THREE.DirectionalLight(0xffffff, power);
        light.position.set(xx, yy, zz);
        scene.add(light);
    }

    const device = new THREE.Group();
    scene.add(device);
    const layered = [];
    const pickable = [];
    // The materials that can be lit up, by gear name or display part name
    const materials = {};
    // Each gear's turning body, its teeth and the arbor that carries it round
    const gearParts = {};
    const carriers = {'B': new THREE.Group(), 'E3': new THREE.Group(), 'B3': new THREE.Group()};
    const {'x': e3X, 'y': e3Y} = gearPlace('e3');
    carriers.E3.position.set(e3X, e3Y, 0);
    Object.values(carriers).forEach((group) => device.add(group));

    function atLayer(object, layer, offset = 0) {
        layered.push([object, layer, offset]);
        return object;
    }

    function describe(object, title, lines) {
        object.userData.info = {title, lines};
        pickable.push(object);
    }

    // The gears
    for (const gear of gears) {
        const place = gearPlace(gear.id);
        // Neighboring layers differ a little in shade, so stacked gears can be told apart
        const shade = new THREE.Color(colors[gear.evidence]).offsetHSL(0, 0, (layers.indexOf(place.layer) % 3 - 1) * 0.05);
        const material = new THREE.MeshStandardMaterial({'color': shade, 'metalness': 0.55, 'roughness': 0.42});
        materials[gear.id] = material;
        const teeth = gearMesh(gear, place, material);
        const body = new THREE.Group();
        body.add(teeth);
        body.position.set(place.x, place.y, 0);
        const holder = new THREE.Group();
        holder.add(body);
        if (place.crown) {
            // A crown gear stands at a right angle: the crank at the rim, the Moon-phase gear on the Moon pointer
            holder.rotation.y = Math.PI / 2;
            holder.position.set(place.x, place.y, 0);
            body.position.set(0, 0, 0);
        }
        (place.carrier === null ? device : carriers[place.carrier]).add(atLayer(holder, place.layer));
        gearParts[gear.id] = {body, teeth, 'carrier': place.carrier};
        describe(teeth, `Gear ${gear.id} · ${gear.teeth} teeth`, [
            gear.purpose, evidenceText[gear.evidence], rateText(arborRates[gear.arbor])
        ]);
    }

    // Pins and slots
    const steel = new THREE.MeshStandardMaterial({'color': 0xe8e8e8, 'metalness': 0.9, 'roughness': 0.25});
    const dark = new THREE.MeshStandardMaterial({'color': 0x15120c, 'roughness': 0.9});
    function addPin(gearId, radius, title) {
        const pin = new THREE.Mesh(new THREE.CylinderGeometry(1.6, 1.6, THICK * 2.6, 16), steel);
        pin.rotation.x = Math.PI / 2;
        pin.position.set(radius, 0, -THICK);
        gearParts[gearId].body.add(pin);
        describe(pin, title, ['A pin that slides in a slot, turning steady rotation into the uneven motion seen in the sky']);
    }
    function addSlot(gearId, from, to) {
        const slot = new THREE.Mesh(new THREE.BoxGeometry(to - from, 3.6, THICK + 0.6), dark);
        slot.position.set((from + to) / 2, 0, 0);
        gearParts[gearId].body.add(slot);
    }
    addPin('k1', geometry.moon.pin, 'Moon pin');
    addSlot('k2', geometry.moon.pin - geometry.moon.offset - 2, geometry.moon.pin + geometry.moon.offset + 2);
    for (const [planet, prefix] of [['mars', 'ma'], ['jupiter', 'ju'], ['saturn', 'sa']]) {
        const {pin, offset} = geometry[planet];
        addPin(`${prefix}5`, pin, `${bodies[planet][0]} pin`);
        addSlot(`${prefix}6`, pin - offset.radius - 2, pin + offset.radius + 2);
    }

    // The epicycles of the Sun, Mercury and Venus: pin disks, and slotted followers on the central axis
    const followers = {};
    for (const [body, gearId, arbor, layer] of [
        ['mercury', 'me5', 'MEF', 's5'], ['venus', 'r1', 'VEF', 's6'], ['sun', 'su3', 'SUF', 'c1']
    ]) {
        const [name, tint] = bodies[body];
        const {center, pin} = geometry[body];
        const reach = layerDepth(layer) - layerDepth(gearPlace(gearId).layer);
        const disk = new THREE.Mesh(
            new THREE.CylinderGeometry(pin + 3, pin + 3, 1.2, 48),
            new THREE.MeshStandardMaterial({'color': tint, 'metalness': 0.4, 'roughness': 0.5, 'transparent': true, 'opacity': 0.55})
        );
        disk.rotation.x = Math.PI / 2;
        disk.position.z = Math.sign(reach) * (THICK / 2 + 1);
        gearParts[gearId].body.add(disk);
        addPin(gearId, pin, `${name} pin`);
        const arm = new THREE.Mesh(new THREE.BoxGeometry(center.radius + pin + 6, 4, 1.6), new THREE.MeshStandardMaterial({'color': tint}));
        arm.position.x = (center.radius + pin + 6) / 2;
        const follower = new THREE.Group();
        follower.add(arm);
        device.add(atLayer(follower, layer));
        followers[arbor] = follower;
        describe(arm, `${name} follower`, [
            'A slotted arm on the central axis. It tracks the pin and carries its direction to the front dial.'
        ]);
    }

    // The frame: plates, the Strap and Circular Plate on the main wheel, pillars, the central arbor
    const plateMaterial = new THREE.MeshStandardMaterial({
        'color': 0xcdb07a, 'transparent': true, 'opacity': 0.16, 'side': THREE.DoubleSide, 'depthWrite': false
    });
    const frameParts = [];
    const [, metonicOuter] = layoutInfo.metonicDial;
    const [, sarosOuter] = layoutInfo.sarosDial;
    const centers = {'N': gearPlace('n1'), 'G': gearPlace('g1'), 'O': gearPlace('o1'), 'Q': gearPlace('q1'), 'I': gearPlace('i1')};
    const [plateHalfWidth, plateBottom, plateTop] = layoutInfo.backPlate;
    const plateWidth = 2 * plateHalfWidth;
    const backMaterial = new THREE.MeshStandardMaterial({'color': 0x6f5730, 'transparent': true, 'opacity': 0.86, 'roughness': 0.8});
    for (const [layer, material, offset] of [['backdial', backMaterial, -2], ['plate', plateMaterial, 0]]) {
        const plate = new THREE.Mesh(new THREE.BoxGeometry(plateWidth, plateTop - plateBottom, 2), material);
        plate.position.y = (plateTop + plateBottom) / 2;
        device.add(atLayer(plate, layer, offset));
        frameParts.push(plate);
    }
    const [backPlate] = frameParts;
    let frameVisible = true;
    let backShown = true;
    const mainRadius = gearPlace('b1').pitchRadius;
    const circularPlate = new THREE.Mesh(new THREE.CylinderGeometry(mainRadius, mainRadius, 1.6, 64), plateMaterial);
    circularPlate.rotation.x = Math.PI / 2;
    carriers.B.add(atLayer(circularPlate, 'cp'));
    const strap = new THREE.Mesh(new THREE.BoxGeometry(2 * mainRadius - 8, 46, 1.6), plateMaterial);
    strap.rotation.z = layoutInfo.strapDirection * RADIANS;
    carriers.B.add(atLayer(strap, 'strap'));
    frameParts.push(circularPlate, strap);
    const pillarMaterial = new THREE.MeshStandardMaterial({'color': 0x7d5a2a, 'metalness': 0.5, 'roughness': 0.5});
    const pillars = layoutInfo.pillars.map(([kind, xx, yy]) => {
        const pillar = new THREE.Mesh(new THREE.CylinderGeometry(2.4, 2.4, 1, 12), pillarMaterial);
        pillar.rotation.x = Math.PI / 2;
        pillar.position.set(xx, yy, 0);
        carriers.B.add(pillar);
        return [pillar, kind === 'short pillar' ? 'strap' : 'cp'];
    });
    const arbor = new THREE.Mesh(new THREE.CylinderGeometry(1.8, 1.8, 1, 16), steel);
    arbor.rotation.x = Math.PI / 2;
    device.add(arbor);

    // The front dial: zodiac ring, a ring and a bead for each body, the Moon-phase ball
    const front = new THREE.Group();
    device.add(atLayer(front, 'dial', 6));
    const zodiac = new THREE.Mesh(
        new THREE.RingGeometry(ZODIAC_INNER, ZODIAC_OUTER + 14, 96),
        new THREE.MeshBasicMaterial({'map': zodiacTexture(document), 'side': THREE.DoubleSide})
    );
    front.add(zodiac);
    describe(zodiac, 'Zodiac and calendar rings', [
        'Inner ring: the twelve signs, 30 degrees each, with the spring equinox at the top.',
        'Outer ring: the 365 days of the Egyptian year.'
    ]);
    const pointers = {};
    for (const [key, [name, tint, radius]] of Object.entries(bodies)) {
        const material = new THREE.MeshStandardMaterial({'color': tint, 'metalness': 0.3, 'roughness': 0.35});
        const turner = new THREE.Group();
        const ring = new THREE.Mesh(
            new THREE.RingGeometry(radius - 4.4, radius + 4.4, 72),
            new THREE.MeshStandardMaterial({
                'color': 0xb08a4c, 'metalness': 0.5, 'roughness': 0.5, 'transparent': true, 'opacity': 0.5, 'side': THREE.DoubleSide
            })
        );
        const bead = new THREE.Mesh(new THREE.SphereGeometry(key === 'sun' ? 5.4 : 4.2, 24, 16), material);
        bead.position.set(radius, 0, 3);
        turner.add(ring, bead);
        if (key === 'sun' || key === 'moon' || key === 'node') {
            const length = key === 'sun' ? ZODIAC_INNER + 8 : radius;
            const hand = new THREE.Mesh(new THREE.BoxGeometry(key === 'node' ? 2 * length : length, 1.8, 1), material);
            hand.position.set(key === 'node' ? 0 : length / 2, 0, 2);
            turner.add(hand);
            if (key === 'node') {
                const tail = bead.clone();
                tail.scale.setScalar(0.6);
                tail.position.set(-radius, 0, 3);
                turner.add(tail);
            }
        }
        front.add(turner);
        pointers[key] = turner;
        materials[key] = material;
        describe(bead, name, [`Shows where ${key === 'node' ? 'the Moon crosses the Sun’s path' : `${name} stands`} in the zodiac`]);
    }
    const dateHand = new THREE.Mesh(new THREE.BoxGeometry(20, 2.4, 1), new THREE.MeshStandardMaterial({'color': 0xf3ead8}));
    dateHand.position.set(ZODIAC_OUTER + 2, 0, 2);
    pointers.date = new THREE.Group();
    pointers.date.add(dateHand);
    front.add(pointers.date);
    describe(dateHand, 'Date pointer', ['Points to the day of the year on the outer calendar ring']);
    const phaseBall = new THREE.Group();
    for (const [tint, start] of [[0xf4f4f0, 0], [0x121212, Math.PI]]) {
        phaseBall.add(new THREE.Mesh(
            new THREE.SphereGeometry(6, 24, 16, start, Math.PI),
            new THREE.MeshStandardMaterial({'color': tint, 'roughness': 0.6})
        ));
    }
    const phaseHolder = new THREE.Group();
    phaseHolder.position.set(15, 0, 4);
    phaseHolder.add(phaseBall);
    pointers.moon.add(phaseHolder);
    describe(phaseBall.children[0], 'Moon-phase ball', ['Half silver, half black. It turns once a month to show the Moon’s phase.']);
    const frontLabel = label(document, 'Front: zodiac', 12);
    frontLabel.position.set(0, ZODIAC_OUTER + 34, 0);
    front.add(frontLabel);

    // The back dials: two spirals with sliding pointers, and three small dials
    const back = new THREE.Group();
    device.add(atLayer(back, 'backdial', -6));
    const lineMaterial = new THREE.LineBasicMaterial({'color': 0xe8d2a0});
    const hands = {};
    // A spiral groove that starts at the angle "start" (radians) and runs out anticlockwise, as its pointer turns
    // seen from the front. The scale lies along its outer side: each cell's dividing line runs outward from it.
    function spiral(center, inner, outer, loops, cells, start) {
        const pitch = (outer - inner) / loops;
        const at = (turn, extra) => {
            const radius = inner + pitch * turn + extra;
            const angle = start + turn * 2 * Math.PI;
            return new THREE.Vector3(center.x + radius * Math.cos(angle), center.y + radius * Math.sin(angle), 0);
        };
        const points = [];
        for (let part = 0; part <= loops * 120; part++) {
            points.push(at(part / 120, 0));
        }
        back.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(points), lineMaterial));
        const ticks = [];
        for (let cell = 0; cell <= cells; cell++) {
            ticks.push(at(cell * loops / cells, 0), at(cell * loops / cells, pitch * 0.8));
        }
        back.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(ticks), new THREE.LineBasicMaterial({'color': 0x8c7a55})));
    }
    // A hand that starts at the angle "start" and turns "sense" times its output; on a spiral of several loops its
    // tip slides from "inner" to "outer"
    function addHand(key, center, [inner, outer], loops, sense, start, name, lines) {
        const material = new THREE.MeshStandardMaterial({'color': 0xf3ead8, 'emissive': 0x332b1c});
        const bar = new THREE.Mesh(new THREE.BoxGeometry(1, 2.6, 1.4), material);
        const turner = new THREE.Group();
        turner.position.set(center.x, center.y, -1);
        turner.add(bar);
        back.add(turner);
        hands[key] = {turner, bar, inner, outer, loops, sense, start};
        materials[key] = material;
        describe(bar, name, lines);
    }
    // A small dial of "parts" equal parts, the first starting at the top, where its hand starts
    const smallRadius = layoutInfo.subDialRadius;
    const smallStart = Math.PI / 2;
    function smallDial(center, parts) {
        const points = [];
        for (let part = 0; part <= 64; part++) {
            points.push(new THREE.Vector3(
                center.x + smallRadius * Math.cos(part * Math.PI / 32), center.y + smallRadius * Math.sin(part * Math.PI / 32), 0
            ));
        }
        back.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(points), lineMaterial));
        const spokes = [];
        for (let part = 0; part < parts; part++) {
            const angle = smallStart + part * 2 * Math.PI / parts;
            spokes.push(
                new THREE.Vector3(center.x, center.y, 0),
                new THREE.Vector3(center.x + smallRadius * Math.cos(angle), center.y + smallRadius * Math.sin(angle), 0)
            );
        }
        back.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(spokes), lineMaterial));
    }
    const metonicStart = layoutInfo.dialStart.metonic * RADIANS;
    const sarosStart = layoutInfo.dialStart.saros * RADIANS;
    spiral(centers.N, layoutInfo.metonicDial[0], metonicOuter, 5, 235, metonicStart);
    spiral(centers.G, layoutInfo.sarosDial[0], sarosOuter, 4, 223, sarosStart);
    addHand('metonic', centers.N, layoutInfo.metonicDial, 5, 1, metonicStart, 'Calendar pointer', [
        'Moves one cell a month along a spiral of 235 months (19 years). A pin in the groove slides it outward.'
    ]);
    addHand('saros', centers.G, layoutInfo.sarosDial, 4, 1, sarosStart, 'Eclipse pointer', [
        'Moves along a spiral of 223 months. Marked cells are months when an eclipse is possible.'
    ]);
    smallDial(centers.O, 4);
    smallDial(centers.Q, 4);
    smallDial(centers.I, 3);
    const smallHand = [smallRadius - 1, smallRadius - 1];
    addHand('games', centers.O, smallHand, 1, -1, smallStart, 'Games pointer', [
        'One turn in four years: which athletic festivals fall this year'
    ]);
    addHand('callippic', centers.Q, smallHand, 1, 1, smallStart, '76-year pointer', [
        'One turn in 76 years: four runs of the 19-year calendar'
    ]);
    addHand('exeligmos', centers.I, smallHand, 1, 1, smallStart, 'Eclipse-hour pointer', [
        'One turn in three eclipse cycles: add 0, 8 or 16 hours to eclipse times'
    ]);
    for (const [text, center, lift] of [
        ['Calendar: 235 months', centers.N, metonicOuter + 16], ['Eclipses: 223 months', centers.G, -sarosOuter - 16]
    ]) {
        const sprite = label(document, text, 12);
        sprite.position.set(center.x, center.y + lift, -2);
        back.add(sprite);
    }

    // The control surface
    let explode = 0;
    let viewGoal = null;
    // True when the picture is out of date. Nothing is drawn while the machine and the camera are at rest. The
    // controls say when the camera has moved, which may be at once, in answer to the wheel or a pinch.
    let stale = true;
    controls.addEventListener('change', () => {
        stale = true;
    });
    function layOut() {
        stale = true;
        for (const [object, layer, offset] of layered) {
            object.position.z = layerDepth(layer, explode) + offset;
        }
        for (const [pillar, top] of pillars) {
            const from = layerDepth('b1', explode);
            const to = layerDepth(top, explode);
            pillar.scale.y = to - from;
            pillar.position.z = (from + to) / 2;
        }
        const rear = layerDepth('B1', explode);
        const fore = layerDepth('dial', explode) + 6;
        arbor.scale.y = fore - rear;
        arbor.position.z = (fore + rear) / 2;
    }
    layOut();

    const views = {
        'front': () => [[0, -40, 1420 + 900 * explode], [0, -40, layerDepth('dial', explode)]],
        'back': () => [[0, -40, -1420 - 900 * explode], [0, -40, layerDepth('backdial', explode)]],
        'inside': () => [[820 + 500 * explode, 260, 620 + 200 * explode], [0, -20, layerDepth('s5', explode)]],
        'lunar': () => [[e3X - 120, e3Y - 110, layerDepth('B6', explode) - 240], [e3X + 30, e3Y + 5, layerDepth('B5', explode)]]
    };

    const raycaster = new THREE.Raycaster();
    let lit = [];
    function showFrame() {
        for (const part of frameParts) {
            part.visible = frameVisible;
        }
        // The close view of the Moon's gears looks in from behind, so the back dial steps aside
        backPlate.visible = backShown && frameVisible;
        stale = true;
    }

    return {
        'update': (state, clocking) => {
            const {angles, outputs} = state;
            for (const gear of gears) {
                const {body, teeth, carrier} = gearParts[gear.id];
                const turn = angles[gear.arbor] - (carrier === null ? 0 : angles[carrier]);
                body.rotation.z = -turn * RADIANS;
                teeth.rotation.z = -clocking[gear.id] * RADIANS;
            }
            for (const [name, group] of Object.entries(carriers)) {
                group.rotation.z = -angles[name] * RADIANS;
            }
            for (const [name, follower] of Object.entries(followers)) {
                follower.rotation.z = -angles[name] * RADIANS;
            }
            for (const [key, pointer] of Object.entries(pointers)) {
                pointer.rotation.z = (90 - outputs[key]) * RADIANS;
            }
            phaseBall.rotation.x = (180 - outputs.elongation) * RADIANS;
            for (const [key, {turner, bar, inner, outer, loops, sense, start}] of Object.entries(hands)) {
                const reach = inner + (outer - inner) * outputs[key] / loops;
                bar.scale.x = reach;
                bar.position.x = reach / 2;
                turner.rotation.z = start + sense * outputs[key] * 2 * Math.PI;
            }
            stale = true;
        },

        'setExplode': (value) => {
            explode = value;
            layOut();
        },

        'setView': (name) => {
            backShown = name !== 'lunar';
            showFrame();
            const [position, target] = views[name]();
            viewGoal = {'position': new THREE.Vector3(...position), 'target': new THREE.Vector3(...target)};
        },

        'setFrameVisible': (visible) => {
            frameVisible = visible;
            showFrame();
        },

        'setHighlight': (names) => {
            for (const material of lit) {
                material.emissive.setHex(material.userData.rest);
            }
            lit = names.map((name) => materials[name]);
            for (const material of lit) {
                material.userData.rest ??= material.emissive.getHex();
                material.emissive.setHex(0x5a3d08);
            }
            // Other gears fade, except a wheel that carries a named gear
            const named = names.filter((name) => name in gearsById);
            const carrying = new Set(named.map((name) => gearPlace(name).carrier));
            for (const gear of gears) {
                const material = materials[gear.id];
                const faded = named.length > 0 && !named.includes(gear.id) && !carrying.has(gear.arbor);
                // three.js builds transparency into a material's shader, so it must be told of a change
                material.needsUpdate = material.transparent !== faded;
                material.transparent = faded;
                material.opacity = faded ? 0.28 : 1;
            }
            stale = true;
        },

        'pick': (clientX, clientY) => {
            const bounds = canvas.getBoundingClientRect();
            const point = new THREE.Vector2(
                (clientX - bounds.left) / bounds.width * 2 - 1,
                -((clientY - bounds.top) / bounds.height) * 2 + 1
            );
            raycaster.setFromCamera(point, camera);
            const [hit] = raycaster.intersectObjects(pickable.filter(isShown), false);
            return hit ? hit.object.userData.info : null;
        },

        'render': () => {
            const width = canvas.clientWidth;
            const height = canvas.clientHeight;
            const ratio = renderer.getPixelRatio();
            if (canvas.width !== Math.floor(width * ratio) || canvas.height !== Math.floor(height * ratio)) {
                renderer.setSize(width, height, false);
                camera.aspect = width / height;
                camera.fov = width < height ? 52 : 36;
                camera.updateProjectionMatrix();
                stale = true;
            }
            if (viewGoal !== null) {
                camera.position.lerp(viewGoal.position, 0.12);
                controls.target.lerp(viewGoal.target, 0.12);
                if (camera.position.distanceTo(viewGoal.position) < 2) {
                    viewGoal = null;
                }
            }
            controls.update();
            if (stale) {
                // The back plate is solid bronze: its engraving does not show through from the front of the closed machine
                back.visible = backShown && (explode > 0.02 || camera.position.z < 0);
                renderer.render(scene, camera);
                stale = false;
            }
        },

        'cancelView': () => {
            viewGoal = null;
        }
    };
}
