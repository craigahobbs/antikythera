/* eslint id-length: ["error", {"exceptions": ["x", "y", "z"]}] -- three.js names vector components x, y and z */
/* simple-lint-disable id-length -- three.js names vector components x, y and z */

import * as THREE from 'three';
import {
    RADIANS, createSetting, gearPlace, gears, julianDay, layerDepth, layoutInfo, mechanismState, toothClocking, zodiacSigns
} from '../lib/index.js';
import {strict as assert} from 'node:assert';
import {createScene} from '../lib/scene.js';
import test from 'node:test';
import {testPage} from './page.js';


const GLOW = 0x5a3d08;


function near(actual, expected, message) {
    assert.ok(Math.abs(actual - expected) < 1e-6, `${message}: ${actual} is not ${expected}`);
}


// Draw until the camera is at rest. Returns the number of pictures drawn.
function settle(scene, page) {
    const start = page.renderer.drawn;
    let before = null;
    while (before !== page.renderer.drawn) {
        before = page.renderer.drawn;
        scene.render();
    }
    return page.renderer.drawn - start;
}


// A scene at rest in the front view, with its parts by the title shown when they are pointed at
function openScene() {
    const page = testPage();
    const scene = createScene(page.view, page.renderer);
    scene.setView('front');
    settle(scene, page);
    const parts = {};
    const meshes = [];
    page.renderer.scene.traverse((object) => {
        if (object.userData.info) {
            parts[object.userData.info.title] = object;
        }
        if (object.isMesh) {
            meshes.push(object);
        }
    });
    const gear = (id) => parts[`Gear ${id} · ${gears.find((item) => item.id === id).teeth} teeth`];
    // The plates are told apart by how clear they are
    const plates = (opacity) => meshes.filter((mesh) => mesh.material.opacity === opacity);
    return {page, scene, parts, gear, 'backPlate': plates(0.86)[0], 'clearPlates': plates(0.16), 'camera': page.renderer.camera};
}


function place(object) {
    return object.getWorldPosition(new THREE.Vector3());
}


// Where an object is on the screen
function onScreen(object, page) {
    const point = place(object).project(page.renderer.camera);
    return [(point.x + 1) / 2 * page.size[0], (1 - point.y) / 2 * page.size[1]];
}


test('createScene, every gear and display part can be pointed at', () => {
    const {page, parts, gear} = openScene();
    for (const {id} of gears) {
        assert.ok(gear(id).isMesh, id);
    }
    assert.deepEqual(Object.keys(parts).filter((title) => !title.startsWith('Gear ')).sort(), [
        '76-year pointer', 'Calendar pointer', 'Date pointer', 'Dragon hand (Moon’s nodes)', 'Eclipse pointer',
        'Eclipse-hour pointer', 'Games pointer', 'Jupiter', 'Jupiter pin', 'Mars', 'Mars pin', 'Mercury', 'Mercury follower',
        'Mercury pin', 'Moon', 'Moon pin', 'Moon-phase ball', 'Saturn', 'Saturn pin', 'Sun', 'Sun follower', 'Sun pin', 'Venus',
        'Venus follower', 'Venus pin', 'Zodiac and calendar rings'
    ]);
    assert.equal(Object.keys(parts).length, gears.length + 26);

    // What a gear says about itself: its purpose, its evidence, how fast it turns
    assert.deepEqual(gear('b1').userData.info.lines, [
        'Main wheel, 1 turn per year; carries Strap and Circular Plate', 'Survives in the wreck', 'Turns once a year'
    ]);
    assert.deepEqual(gear('f51').userData.info.lines.slice(1), ['Proposed (Freeth and colleagues, 2021)', 'Does not turn']);
    assert.deepEqual(gear('a1').userData.info.lines.slice(1), [
        'Survives in the wreck', 'Turns 223/48 times a year, the opposite way from the main wheel'
    ]);
    assert.equal(gear('m3').userData.info.lines[1], 'Lost, but needed by the surviving gears');

    // The lettering: twelve signs round the zodiac, and a label for each face
    assert.deepEqual(page.text, [...zodiacSigns, 'Front: zodiac', 'Calendar: 235 months', 'Eclipses: 223 months']);
});


test('createScene, the picture is no sharper than two pixels to the point', () => {
    for (const [screen, expected] of [[1, 1], [1.5, 1.5], [3, 2]]) {
        const page = testPage();
        page.window.devicePixelRatio = screen;
        createScene(page.view, page.renderer);
        assert.equal(page.renderer.ratio, expected);
    }
});


test('createScene, gears stand where the layout puts them', () => {
    const {gear} = openScene();
    for (const id of ['b1', 'c1', 'n1', 'g1']) {
        const {x, y, layer} = gearPlace(id);
        const where = place(gear(id));
        near(where.x, x, `${id} x`);
        near(where.y, y, `${id} y`);
        near(where.z, layerDepth(layer), `${id} z`);
    }

    // The two crown gears stand at a right angle to the rest
    for (const {id} of gears) {
        const normal = new THREE.Vector3(0, 0, 1).transformDirection(gear(id).matrixWorld);
        near(Math.abs(normal.z), gearPlace(id).crown ? 0 : 1, id);
    }
});


test('update, the gears and pointers turn clockwise seen from the front', () => {
    const {page, scene, parts, gear} = openScene();
    const state = mechanismState(createSetting(julianDay(2024, 4, 8.5)), 0.3);
    const clocking = toothClocking(state);
    scene.update(state, clocking);
    const {angles, outputs} = state;

    // A gear turns with its arbor. A gear riding on a wheel turns by the difference.
    near(gear('b1').parent.rotation.z, -angles.B * RADIANS, 'b1');
    near(gear('b1').rotation.z, -clocking.b1 * RADIANS, 'b1 teeth');
    near(gear('c1').parent.rotation.z, -angles.C * RADIANS, 'c1');
    near(gear('k1').parent.rotation.z, -(angles.K1 - angles.E3) * RADIANS, 'k1');
    near(gear('ma5').parent.rotation.z, -(angles.MA5 - angles.B) * RADIANS, 'ma5');

    // A front pointer's bead stands at its longitude, measured clockwise from the top
    settle(scene, page);
    for (const [title, key, radius] of [['Sun', 'sun', 75], ['Moon', 'moon', 34], ['Saturn', 'saturn', 108]]) {
        const where = place(parts[title]);
        near(where.x, radius * Math.sin(outputs[key] * RADIANS), `${title} x`);
        near(where.y, radius * Math.cos(outputs[key] * RADIANS), `${title} y`);
    }
    near(parts['Moon-phase ball'].parent.rotation.x, (180 - outputs.elongation) * RADIANS, 'phase');

    // A spiral pointer reaches farther out with each turn. The calendar's starts at the bottom of its dial and the
    // eclipse pointer at the top of its own, as on the fragments; the games pointer starts at the top and turns the
    // other way.
    const [inner, outer] = layoutInfo.metonicDial;
    const calendar = parts['Calendar pointer'];
    assert.deepEqual(layoutInfo.dialStart, {'metonic': 270, 'saros': 90});
    near(calendar.scale.x, inner + (outer - inner) * outputs.metonic / 5, 'calendar reach');
    near(calendar.parent.rotation.z, 1.5 * Math.PI + outputs.metonic * 2 * Math.PI, 'calendar turn');
    near(parts['Eclipse pointer'].parent.rotation.z, 0.5 * Math.PI + outputs.saros * 2 * Math.PI, 'eclipse turn');
    near(parts['Games pointer'].scale.x, layoutInfo.subDialRadius - 1, 'games reach');
    near(parts['Games pointer'].parent.rotation.z, 0.5 * Math.PI - outputs.games * 2 * Math.PI, 'games turn');

    // At the start of its cycle each spiral pointer lies along the first dividing line of its scale
    const start = mechanismState(createSetting(julianDay(2024, 4, 8.5)), 0);
    scene.update({...start, 'outputs': {...start.outputs, 'metonic': 0, 'saros': 0}}, toothClocking(start));
    settle(scene, page);
    near(place(calendar).x, gearPlace('n1').x, 'calendar start x');
    assert.ok(place(calendar).y < gearPlace('n1').y);
    near(place(parts['Eclipse pointer']).x, gearPlace('g1').x, 'eclipse start x');
    assert.ok(place(parts['Eclipse pointer']).y > gearPlace('g1').y);
});


test('setExplode, the layers move apart', () => {
    const {page, scene, gear, parts} = openScene();
    assert.equal(settle(scene, page), 0);
    scene.setExplode(1);
    assert.ok(settle(scene, page) > 0);
    near(place(gear('b1')).z, layerDepth('b1', 1), 'b1');
    near(place(gear('n1')).z, layerDepth(gearPlace('n1').layer, 1), 'n1');
    near(place(parts['Zodiac and calendar rings']).z, layerDepth('dial', 1) + 6, 'front dial');
    assert.ok(layerDepth('dial', 1) - layerDepth('b1', 1) > 4 * (layerDepth('dial') - layerDepth('b1')));
});


test('setView, the camera glides to each view', () => {
    const {page, scene, camera, parts, backPlate} = openScene();
    const back = parts['Calendar pointer'].parent.parent;

    // Front: the back dials do not show through the closed machine
    near(camera.position.x, 0, 'front x');
    assert.ok(Math.abs(camera.position.z - 1420) < 20);
    assert.equal(back.visible, false);

    // Pulled apart, they do
    scene.setExplode(0.5);
    settle(scene, page);
    assert.equal(back.visible, true);
    scene.setExplode(0);

    scene.setView('back');
    assert.ok(settle(scene, page) > 10);
    assert.ok(Math.abs(camera.position.z + 1420) < 20);
    assert.equal(back.visible, true);
    assert.equal(backPlate.visible, true);

    scene.setView('inside');
    settle(scene, page);
    assert.ok(Math.abs(camera.position.x - 820) < 20);
    assert.ok(Math.abs(camera.position.y - 260) < 20);

    // The close view of the Moon's gears looks in from behind, so the back plate and its dials step aside
    scene.setView('lunar');
    settle(scene, page);
    const {'x': e3X, 'y': e3Y} = gearPlace('e3');
    assert.ok(Math.abs(camera.position.x - (e3X - 120)) < 20);
    assert.ok(Math.abs(camera.position.y - (e3Y - 110)) < 20);
    assert.ok(camera.position.z < 0);
    assert.equal(back.visible, false);
    assert.equal(backPlate.visible, false);

    scene.setView('front');
    settle(scene, page);
    assert.equal(backPlate.visible, true);
});


test('cancelView, the camera stops where it is', () => {
    const {page, scene, camera} = openScene();
    scene.setView('back');
    scene.render();
    scene.render();
    scene.cancelView();
    settle(scene, page);
    assert.ok(camera.position.z > 0);
});


test('setFrameVisible, the plates can be hidden', () => {
    const {scene, backPlate, clearPlates} = openScene();
    assert.equal(clearPlates.length, 3);
    scene.setFrameVisible(false);
    assert.deepEqual([backPlate, ...clearPlates].map((plate) => plate.visible), [false, false, false, false]);
    scene.setFrameVisible(true);
    assert.deepEqual([backPlate, ...clearPlates].map((plate) => plate.visible), [true, true, true, true]);

    // In the Moon view the back plate stays away
    scene.setView('lunar');
    scene.setFrameVisible(false);
    scene.setFrameVisible(true);
    assert.deepEqual([backPlate, ...clearPlates].map((plate) => plate.visible), [false, true, true, true]);
});


test('render, a picture is drawn only when something has changed', () => {
    const {page, scene, camera} = openScene();
    assert.deepEqual([page.view.width, page.view.height, camera.aspect, camera.fov], [1200, 800, 1.5, 36]);
    scene.render();
    scene.render();
    assert.equal(settle(scene, page), 0);

    // A tall, narrow view gets a wider angle
    page.size = [400, 800];
    assert.equal(settle(scene, page), 1);
    assert.deepEqual([page.view.width, page.view.height, camera.aspect, camera.fov], [400, 800, 0.5, 52]);
    page.size = [1200, 800];
    assert.equal(settle(scene, page), 1);
    assert.equal(camera.fov, 36);

    // A change to the machine or to what is lit
    const state = mechanismState(createSetting(julianDay(2024, 4, 8.5)), 0);
    scene.update(state, toothClocking(state));
    assert.equal(settle(scene, page), 1);
    scene.setHighlight(['sun']);
    assert.equal(settle(scene, page), 1);
    scene.setFrameVisible(false);
    assert.equal(settle(scene, page), 1);
});


test('setHighlight, named parts glow and the other gears fade', () => {
    const {scene, gear, parts} = openScene();
    const look = (object) => [object.material.emissive.getHex(), object.material.transparent, object.material.opacity];

    // Mars: its gears glow, the main wheel that carries them stays solid, the rest fade
    scene.setHighlight(['mars', 'ma5', 'ma6', 'ma7']);
    assert.deepEqual(look(gear('ma5')), [GLOW, false, 1]);
    assert.deepEqual(look(gear('ma7')), [GLOW, false, 1]);
    assert.equal(parts.Mars.material.emissive.getHex(), GLOW);
    assert.deepEqual(look(gear('b1')), [0, false, 1]);
    assert.deepEqual(look(gear('c1')), [0, true, 0.28]);
    assert.deepEqual(look(gear('ju5')), [0, true, 0.28]);

    // Pointers alone: nothing fades. A gear whose fading changes has its shader rebuilt; the others are left alone.
    const versions = () => ['c1', 'ju5', 'b1', 'ma5'].map((id) => gear(id).material.version);
    const before = versions();
    scene.setHighlight(['sun', 'moon', 'node']);
    assert.deepEqual(versions(), [before[0] + 1, before[1] + 1, before[2], before[3]]);
    assert.deepEqual(look(gear('ma5')), [0, false, 1]);
    assert.deepEqual(look(gear('c1')), [0, false, 1]);
    assert.equal(parts.Sun.material.emissive.getHex(), GLOW);
    assert.equal(parts.Mars.material.emissive.getHex(), 0);

    // A back pointer has a glow of its own, which it gets back each time
    const calendar = parts['Calendar pointer'];
    for (let time = 0; time < 2; time++) {
        scene.setHighlight(['metonic', 'n1']);
        assert.equal(calendar.material.emissive.getHex(), GLOW);
        assert.deepEqual(look(gear('n1')), [GLOW, false, 1]);
        scene.setHighlight([]);
        assert.equal(calendar.material.emissive.getHex(), 0x332b1c);
        assert.deepEqual(look(gear('n1')), [0, false, 1]);
        assert.equal(parts.Sun.material.emissive.getHex(), 0);
    }
});


test('pick, the part under the pointer', () => {
    const {page, scene, parts} = openScene();
    const state = mechanismState(createSetting(julianDay(2024, 4, 8.5)), 0);
    scene.update(state, toothClocking(state));
    settle(scene, page);
    for (const title of ['Sun', 'Moon', 'Saturn', 'Date pointer']) {
        assert.equal(scene.pick(...onScreen(parts[title], page)).title, title);
    }
    assert.deepEqual(scene.pick(...onScreen(parts.Sun, page)).lines, ['Shows where Sun stands in the zodiac']);
    assert.deepEqual(
        scene.pick(...onScreen(parts['Dragon hand (Moon’s nodes)'], page)).lines,
        ['Shows where the Moon crosses the Sun’s path in the zodiac']
    );
    assert.equal(scene.pick(2, 2), null);

    // A part that is hidden cannot be pointed at: the back dials, in the close view of the Moon's gears
    const calendar = parts['Calendar pointer'];
    scene.setView('back');
    settle(scene, page);
    assert.equal(scene.pick(...onScreen(calendar, page)).title, 'Calendar pointer');
    scene.setView('lunar');
    settle(scene, page);
    const behind = scene.pick(...onScreen(calendar, page));
    assert.notEqual(behind && behind.title, 'Calendar pointer');
    scene.setView('front');
    settle(scene, page);

    // The view need not start at the corner of the window
    page.view.getBoundingClientRect = () => ({'left': 50, 'top': 20, 'width': 1200, 'height': 800});
    const [left, top] = onScreen(parts.Sun, page);
    assert.equal(scene.pick(left + 50, top + 20).title, 'Sun');
});
