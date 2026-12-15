
import * as THREE from 'three';
import {gearPlace, layerDepth, scenarios} from '../lib/index.js';
import {startPage, testPage} from './page.js';
import {strict as assert} from 'node:assert';
import process from 'node:process';
import {setImmediate} from 'node:timers';
import test from 'node:test';


const GLOW = 0x5a3d08;


// A stand-in for PicoVox. Each call to speak is kept, and ends when the test says so.
function testVoice() {
    const voice = {
        'loads': 0,
        'broken': false,
        'spoken': [],
        'load': () => {
            voice.loads += 1;
            return voice.broken ? Promise.reject(new Error('offline')) : Promise.resolve({
                'speak': (text, options) => {
                    const speech = {text, options, 'stopped': false};
                    const finished = new Promise((resolve, reject) => {
                        speech.end = resolve;
                        speech.fail = reject;
                    });
                    voice.spoken.push(speech);
                    return {finished, 'stop': () => {
                        speech.stopped = true;
                    }};
                }
            });
        }
    };
    return voice;
}


// Let promises settle
function settled() {
    return new Promise((resolve) => {
        setImmediate(resolve);
    });
}


// Start the application, at noon on 1 March 2024 in Universal Time unless told otherwise, and let the camera come to rest
function openApp(context, {seen = true, zone = 'UTC', now = Date.UTC(2024, 2, 1, 12), ...options} = {}) {
    process.env.TZ = zone;
    context.mock.timers.enable({'apis': ['Date'], now});
    const page = testPage(options);
    const {window, document} = page;
    if (seen) {
        window.localStorage.setItem('antikythera-help', 'seen');
    }
    const voice = testVoice();
    startPage(page, voice.load);

    const app = {
        page,
        voice,
        'time': 0,
        'byId': (id) => document.getElementById(id),
        'text': (id) => document.getElementById(id).textContent,

        // Run the animation for some seconds, ten frames a second
        'run': (seconds) => {
            for (let frame = 0; frame < Math.round(seconds * 10); frame++) {
                app.time += 100;
                page.frame(app.time);
            }
        },

        // Stop the machine and give the readout time to catch up
        'pause': () => {
            document.getElementById('play').click();
            app.run(0.3);
        },

        'fire': (id, type, init = {}) => {
            const Event = type.startsWith('pointer') ? window.PointerEvent : (type.startsWith('key') ? window.KeyboardEvent : window.Event);
            const event = new Event(type, {'bubbles': true, 'cancelable': true, ...init});
            document.getElementById(id).dispatchEvent(event);
            return event;
        },

        // A list of names and values as the readout shows it
        'rows': (id) => {
            const cells = [...document.getElementById(id).children].map((cell) => cell.textContent);
            return Object.fromEntries(cells.flatMap((cell, index) => (index % 2 === 0 ? [[cell, cells[index + 1]]] : [])));
        },

        // A part of the 3D scene, by the title shown when it is pointed at
        'part': (title) => {
            let found = null;
            page.renderer.scene.traverse((object) => {
                if (object.userData.info && object.userData.info.title === title) {
                    found = object;
                }
            });
            return found;
        },

        // Where a part of the 3D scene is on the screen
        'onScreen': (title) => {
            const point = app.part(title).getWorldPosition(new THREE.Vector3()).project(page.renderer.camera);
            return {'clientX': (point.x + 1) / 2 * page.size[0], 'clientY': (1 - point.y) / 2 * page.size[1]};
        }
    };
    app.run(8);
    return app;
}


test('antikytheraApp, the page at the start', (context) => {
    const {page, text, rows, byId} = openApp(context);
    assert.equal(text('dateLine'), '1 March 2024');
    assert.deepEqual(rows('frontRows'), {
        'Sun': 'Pisces 11°',
        'Moon': 'Scorpio 17°',
        'Mercury': 'Pisces 18°',
        'Venus': 'Aquarius 16°',
        'Mars': 'Aquarius 16°',
        'Jupiter': 'Taurus 8°',
        'Saturn': 'Pisces 15°',
        'Moon phase': 'Last quarter (69% lit)'
    });
    assert.equal(text('eclipseLine'), 'No eclipse now');
    assert.equal(byId('eclipseLine').classList.contains('alert'), false);
    assert.deepEqual(rows('backRows'), {
        'Calendar': 'Eukleios, year 5 of 19',
        'Games': 'Year 4: Nemea and Halieia',
        'Eclipse dial': 'Month 126 of 223',
        'Hours dial': 'Read eclipse hours as written'
    });
    assert.equal(byId('crank').getAttribute('aria-valuetext'), '1 March 2024');
    assert.equal(byId('crankHandle').style.transform, 'rotate(0deg)');
    assert.equal(text('play'), 'Play');

    // The scenarios are listed, and none is open
    const buttons = [...byId('tourList').children].map((item) => item.firstChild);
    assert.deepEqual(buttons.map((button) => button.dataset.id), scenarios.map((scenario) => scenario.id));
    assert.deepEqual(
        [...buttons[0].children].map((part) => part.textContent),
        ['Tonight’s sky', 'Wherever you are · Today', 'Find the Sun, Moon and planets']
    );
    assert.equal(byId('story').hidden, true);

    // The camera has come to rest in front of the machine, and nothing more is drawn
    assert.ok(Math.abs(page.renderer.camera.position.z - 1420) < 20);
    const {drawn} = page.renderer;
    page.frame(9000);
    assert.equal(page.renderer.drawn, drawn);
});


test('antikytheraApp, the help opens by itself on the first visit only', (context) => {
    const first = openApp(context, {'seen': false});
    assert.equal(first.byId('help').open, true);
    assert.equal(first.page.window.localStorage.getItem('antikythera-help'), 'seen');
    first.byId('helpClose').click();
    assert.equal(first.byId('help').open, false);
    first.byId('helpOpen').click();
    assert.equal(first.byId('help').open, true);
    context.mock.timers.reset();

    const later = openApp(context);
    assert.equal(later.byId('help').open, false);
    context.mock.timers.reset();

    // Without storage the help opens each time
    const forgetful = openApp(context, {'seen': false, 'url': 'about:blank'});
    assert.equal(forgetful.byId('help').open, true);
});


test('antikytheraApp, the panels fold away', (context) => {
    const {page, byId, fire} = openApp(context);
    assert.equal(byId('readout').classList.contains('closed'), false);
    assert.equal(byId('readoutFold').getAttribute('aria-expanded'), 'true');
    for (const name of ['tours', 'readout']) {
        fire(`${name}Fold`, 'click');
        assert.equal(byId(name).classList.contains('closed'), true);
        assert.equal(byId(`${name}Fold`).getAttribute('aria-expanded'), 'false');
        fire(`${name}Fold`, 'click');
        assert.equal(byId(name).classList.contains('closed'), false);
        assert.equal(byId(`${name}Fold`).getAttribute('aria-expanded'), 'true');
    }
    context.mock.timers.reset();

    // Opening a panel asks whether the screen is an upright phone; on this one, both stay open
    assert.deepEqual(page.queries, [
        '(max-width: 760px) and (min-height: 501px)',
        '(max-width: 760px) and (min-height: 501px), (max-height: 500px)',
        '(max-width: 760px) and (min-height: 501px)',
        '(max-width: 760px) and (min-height: 501px)'
    ]);
    assert.deepEqual([byId('tours').classList.contains('closed'), byId('readout').classList.contains('closed')], [false, false]);
    context.mock.timers.reset();

    // On a phone the machine shows first, with both panels folded, and the two panels take turns: opening one
    // folds the other
    const phone = openApp(context, {'narrow': true});
    const isOpen = (name) => [
        !phone.byId(name).classList.contains('closed'), phone.byId(`${name}Fold`).getAttribute('aria-expanded')
    ];
    assert.deepEqual([isOpen('tours'), isOpen('readout')], [[false, 'false'], [false, 'false']]);
    phone.fire('toursFold', 'click');
    assert.deepEqual([isOpen('tours'), isOpen('readout')], [[true, 'true'], [false, 'false']]);
    phone.fire('readoutFold', 'click');
    assert.deepEqual([isOpen('tours'), isOpen('readout')], [[false, 'false'], [true, 'true']]);
    phone.fire('readoutFold', 'click');
    assert.deepEqual([isOpen('tours'), isOpen('readout')], [[false, 'false'], [false, 'false']]);
    assert.deepEqual(phone.page.queries, [
        '(max-width: 760px) and (min-height: 501px)',
        '(max-width: 760px) and (min-height: 501px), (max-height: 500px)',
        '(max-width: 760px) and (min-height: 501px)',
        '(max-width: 760px) and (min-height: 501px)'
    ]);
});


test('antikytheraApp, play, pause and speed', (context) => {
    const app = openApp(context);
    const {page, text, byId, fire, run, pause} = app;

    // A week a second
    byId('play').click();
    assert.equal(text('play'), 'Pause');
    run(1);
    pause();
    assert.equal(text('play'), 'Play');
    assert.equal(text('dateLine'), '8 March 2024');

    // A year a second
    byId('speed').value = '365';
    fire('speed', 'change');
    byId('play').click();
    run(1);
    pause();
    assert.equal(text('dateLine'), '8 March 2025');

    // A long gap between frames counts as a tenth of a second: 36.5 days
    byId('play').click();
    app.time += 60000;
    page.frame(app.time);
    pause();
    assert.equal(text('dateLine'), '14 April 2025');

    // Paused, it stays put
    run(1);
    assert.equal(text('dateLine'), '14 April 2025');
});


test('antikytheraApp, the readout follows at most eight times a second', (context) => {
    const {page, text, byId} = openApp(context);
    byId('stepOn').click();
    page.frame(8050);
    assert.equal(text('dateLine'), '2 March 2024');
    byId('stepOn').click();
    page.frame(8100);
    assert.equal(text('dateLine'), '2 March 2024');
    page.frame(8150);
    assert.equal(text('dateLine'), '2 March 2024');
    page.frame(8200);
    assert.equal(text('dateLine'), '3 March 2024');
});


test('antikytheraApp, stepping and setting the date', (context) => {
    const {text, byId, fire, run} = openApp(context);
    byId('play').click();
    byId('stepOn').click();
    assert.equal(text('play'), 'Play');
    byId('stepOn').click();
    run(1);
    assert.equal(text('dateLine'), '3 March 2024');
    byId('stepBack').click();
    run(1);
    assert.equal(text('dateLine'), '2 March 2024');

    // The day of the eclipse of 2024
    byId('play').click();
    byId('setDate').value = '2024-04-08';
    fire('setDate', 'change');
    assert.equal(text('play'), 'Play');
    run(1);
    assert.equal(text('dateLine'), '8 April 2024');
    assert.equal(text('eclipseLine'), 'New Moon at a node: an eclipse of the Sun is possible');
    assert.equal(byId('eclipseLine').classList.contains('alert'), true);

    // A cleared date changes nothing
    byId('play').click();
    byId('setDate').value = '';
    fire('setDate', 'change');
    assert.equal(text('play'), 'Pause');
    byId('play').click();
    run(1);
    assert.equal(text('dateLine'), '8 April 2024');

    byId('play').click();
    byId('setNow').click();
    assert.equal(text('play'), 'Play');
    run(1);
    assert.equal(text('dateLine'), '1 March 2024');
    assert.equal(byId('eclipseLine').classList.contains('alert'), false);
});


test('antikytheraApp, the crank turns the machine', (context) => {
    const {page, text, byId, fire, run} = openApp(context);

    // The handle's angle, as its style has it - a style's numbers are serialized to six significant digits
    const turned = () => Number(byId('crankHandle').style.transform.match(/^rotate\((?<degrees>.+)deg\)$/u).groups.degrees);

    // The crank is 80 wide with its center at (140, 740). Moving the pointer without pressing does nothing.
    fire('crank', 'pointermove', {'clientX': 140, 'clientY': 780});
    run(1);
    assert.equal(turned(), 0);

    // A quarter turn clockwise is a quarter of 48/223 of a year
    byId('play').click();
    fire('crank', 'pointerdown', {'pointerId': 7, 'clientX': 180, 'clientY': 740});
    assert.deepEqual(page.captured, [7]);
    assert.equal(text('play'), 'Play');
    fire('crank', 'pointermove', {'clientX': 140, 'clientY': 780});
    run(1);
    assert.ok(Math.abs(turned() - 90) < 1e-9);
    assert.equal(text('dateLine'), '21 March 2024');
    assert.equal(byId('crank').getAttribute('aria-valuetext'), '21 March 2024');

    // On round to the left, and up across the line where the angle wraps
    fire('crank', 'pointermove', {'clientX': 100, 'clientY': 741});
    fire('crank', 'pointermove', {'clientX': 100, 'clientY': 739});
    run(1);
    assert.ok(Math.abs(turned() - (180 + Math.atan2(1, 40) * 180 / Math.PI)) < 1e-3);

    // Let go: the pointer no longer turns it
    for (const release of ['pointerup', 'pointercancel']) {
        fire('crank', 'pointerdown', {'pointerId': 8, 'clientX': 180, 'clientY': 740});
        fire('crank', release);
        fire('crank', 'pointermove', {'clientX': 140, 'clientY': 780});
    }
    run(1);
    assert.ok(Math.abs(turned() - (180 + Math.atan2(1, 40) * 180 / Math.PI)) < 1e-3);
    assert.equal(text('dateLine'), '10 April 2024');
});


test('antikytheraApp, the arrow keys turn the crank a day at a time', (context) => {
    const {text, fire, run} = openApp(context);
    for (const [key, date] of [
        ['ArrowRight', '2 March 2024'], ['ArrowUp', '3 March 2024'], ['ArrowLeft', '2 March 2024'], ['ArrowDown', '1 March 2024']
    ]) {
        assert.equal(fire('crank', 'keydown', {key}).defaultPrevented, true);
        run(1);
        assert.equal(text('dateLine'), date);
    }
    assert.equal(fire('crank', 'keydown', {'key': 'Tab'}).defaultPrevented, false);
    run(1);
    assert.equal(text('dateLine'), '1 March 2024');
});


test('antikytheraApp, a scenario sets the machine, tells its story and plays to its end', (context) => {
    const {text, byId, fire, run, pause, part} = openApp(context);
    const buttons = Object.fromEntries([...byId('tourList').children].map((item) => [item.firstChild.dataset.id, item.firstChild]));
    const current = () => Object.keys(buttons).filter((id) => buttons[id].classList.contains('current'));

    // The eclipse of 8 April 2024: from 1 March, 38.76 days at 4 days a second
    buttons.eclipse.click();
    assert.equal(byId('story').hidden, false);
    assert.equal(byId('tourPick').hidden, true);
    assert.equal(text('storyTitle'), 'Will the Sun go dark?');
    assert.equal(text('storyMeta'), 'Mazatlán, Mexico, to Newfoundland · 1 March to 8 April 2024 · Predict an eclipse');
    assert.equal(text('storyText'), scenarios.find((scenario) => scenario.id === 'eclipse').text);
    assert.equal(byId('storyReplay').hidden, false);
    assert.deepEqual(current(), ['eclipse']);
    assert.deepEqual([byId('speed').value, text('play')], ['0', 'Pause']);
    run(1);
    assert.equal(part('Sun').material.emissive.getHex(), GLOW);
    run(9);
    assert.equal(text('dateLine'), '8 April 2024');
    assert.equal(text('eclipseLine'), 'New Moon at a node: an eclipse of the Sun is possible');
    assert.deepEqual([byId('speed').value, text('play')], ['7', 'Play']);

    // Again from the start. A speed chosen on the way lets it run on past the end.
    byId('storyReplay').click();
    assert.deepEqual([byId('speed').value, text('play')], ['0', 'Pause']);
    run(1);
    byId('speed').value = '30';
    fire('speed', 'change');
    run(2);
    assert.equal(text('play'), 'Pause');
    pause();
    assert.equal(text('dateLine'), '4 May 2024');
    byId('play').click();

    // Back to the list: the lights go out, and the machine runs on
    byId('storyClose').click();
    assert.equal(byId('story').hidden, true);
    assert.equal(byId('tourPick').hidden, false);
    run(0.1);
    assert.equal(part('Sun').material.emissive.getHex(), 0);

    // A scenario with nothing to play: tonight's sky
    buttons.today.click();
    assert.equal(text('storyTitle'), 'Tonight’s sky');
    assert.equal(byId('storyReplay').hidden, true);
    assert.deepEqual(current(), ['today']);
    assert.equal(text('play'), 'Play');
    run(1);
    assert.equal(text('dateLine'), '1 March 2024');
});


test('antikytheraApp, a scenario left early runs on at a week a second', (context) => {
    // The first day of the calendar, 23 August 205 BC: a second at its 12 days a second, then a second at 7
    const {text, byId, run, pause} = openApp(context);
    byId('tourList').children[1].firstChild.click();
    run(1);
    assert.equal(byId('speed').value, '0');
    byId('storyClose').click();
    run(1);
    pause();
    assert.equal(text('dateLine'), '11 September 205 BC');
});


test('antikytheraApp, a scenario chooses the view and how far the machine is pulled apart', (context) => {
    const {page, byId, run, part} = openApp(context);
    const buttons = Object.fromEntries([...byId('tourList').children].map((item) => [item.firstChild.dataset.id, item.firstChild]));
    const depth = (title) => part(title).getWorldPosition(new THREE.Vector3()).z;

    buttons.moon.click();
    run(8);
    assert.equal(byId('explode').value, '0.55');
    assert.ok(Math.abs(depth('Gear b1 · 223 teeth') - layerDepth('b1', 0.55)) < 1e-6);
    assert.ok(page.renderer.camera.position.z < 0);
    assert.ok(Math.abs(page.renderer.camera.position.x - (gearPlace('e3').x - 120)) < 20);
    assert.equal(part('Gear k1 · 50 teeth').material.emissive.getHex(), GLOW);

    buttons.inside.click();
    run(8);
    assert.equal(byId('explode').value, '1');
    assert.ok(Math.abs(depth('Gear b1 · 223 teeth') - layerDepth('b1', 1)) < 1e-6);
    assert.ok(Math.abs(page.renderer.camera.position.x - 1320) < 20);
});


test('antikytheraApp, views, pulling apart and plates', (context) => {
    const {page, byId, fire, run, part} = openApp(context);
    const depth = (title) => part(title).getWorldPosition(new THREE.Vector3()).z;
    const {camera} = page.renderer;

    byId('explode').value = '1';
    fire('explode', 'input');
    run(1);
    assert.ok(Math.abs(depth('Gear b1 · 223 teeth') - layerDepth('b1', 1)) < 1e-6);
    byId('explode').value = '0';
    fire('explode', 'input');

    const views = Object.fromEntries([...page.document.querySelectorAll('[data-view]')].map((button) => [button.dataset.view, button]));
    assert.deepEqual(Object.keys(views), ['front', 'back', 'inside']);
    views.back.click();
    run(8);
    assert.ok(Math.abs(camera.position.z + 1420) < 20);
    views.inside.click();
    run(8);
    assert.ok(Math.abs(camera.position.x - 820) < 20);
    views.front.click();
    run(8);
    assert.ok(Math.abs(camera.position.z - 1420) < 20);

    // Pressing on the view stops a glide, leaving the camera to the hand
    views.back.click();
    run(0.2);
    fire('view', 'pointerdown', {'pointerId': 3, 'clientX': 600, 'clientY': 400});
    fire('view', 'pointerup', {'pointerId': 3, 'clientX': 600, 'clientY': 400});
    run(8);
    assert.ok(camera.position.z > 0);

    // The plates
    const plates = [];
    page.renderer.scene.traverse((object) => {
        if (object.isMesh && object.material.opacity === 0.16) {
            plates.push(object);
        }
    });
    assert.deepEqual(plates.map((plate) => plate.visible), [true, true, true]);
    byId('frame').click();
    assert.deepEqual(plates.map((plate) => plate.visible), [false, false, false]);
    byId('frame').click();
    assert.deepEqual(plates.map((plate) => plate.visible), [true, true, true]);
});


// The camera's distance from the middle of the front dial, which the front view looks at, and its angle round the
// upright axis, in degrees: 0 from the front, positive from the reader's right
function cameraPlace(camera) {
    const offset = camera.position.clone().sub(new THREE.Vector3(0, -40, layerDepth('dial', 0)));
    return {'distance': offset.length(), 'round': Math.atan2(offset.x, offset.z) * 180 / Math.PI, 'height': offset.y};
}


test('antikytheraApp, the mouse turns the view', (context) => {
    const {page, byId, run} = openApp(context);
    const {camera} = page.renderer;
    const view = byId('view');
    const start = cameraPlace(camera);
    assert.ok(Math.abs(start.round) < 0.1 && Math.abs(start.height) < 1);

    // The page gave the renderer its own canvas
    assert.equal(page.rendererOptions.canvas, view);

    // Dragging a quarter of the view's height to the right brings the camera a quarter turn round to the left, at
    // the same distance
    page.drag(view, [[600, 400], [700, 400], [800, 400]]);
    run(8);
    let place = cameraPlace(camera);
    assert.ok(Math.abs(place.round + 90) < 0.5, String(place.round));
    assert.ok(Math.abs(place.distance - start.distance) < 0.5);
    assert.ok(Math.abs(place.height) < 1);

    // Dragging up brings the camera down, to look from below
    page.drag(view, [[600, 400], [600, 300]]);
    run(8);
    place = cameraPlace(camera);
    assert.ok(place.height < -800, String(place.height));
    assert.ok(Math.abs(place.distance - start.distance) < 0.5);
});


test('antikytheraApp, the wheel zooms, and every move is drawn', (context) => {
    const {page, byId, run} = openApp(context);
    const {camera} = page.renderer;
    const view = byId('view');
    const start = cameraPlace(camera);

    // Away from the user is closer. The controls move the camera as the wheel turns, and the picture must follow.
    let {drawn} = page.renderer;
    page.wheel(view, [600, 400], -300);
    run(1);
    const near = cameraPlace(camera);
    assert.ok(near.distance < 0.9 * start.distance, String(near.distance));
    assert.ok(Math.abs(near.round) < 0.1);
    assert.ok(page.renderer.drawn > drawn);

    // Toward the user is farther
    ({drawn} = page.renderer);
    page.wheel(view, [600, 400], 300);
    run(1);
    assert.ok(Math.abs(cameraPlace(camera).distance - start.distance) < 0.5);
    assert.ok(page.renderer.drawn > drawn);

    // Nothing is drawn while nothing moves
    ({drawn} = page.renderer);
    run(1);
    assert.equal(page.renderer.drawn, drawn);

    // The camera stops at the limits
    for (let turn = 0; turn < 40; turn++) {
        page.wheel(view, [600, 400], -300);
    }
    run(1);
    assert.ok(Math.abs(cameraPlace(camera).distance - 120) < 0.5);
    for (let turn = 0; turn < 80; turn++) {
        page.wheel(view, [600, 400], 300);
    }
    run(1);
    assert.ok(Math.abs(cameraPlace(camera).distance - 4200) < 0.5);
});


test('antikytheraApp, a finger turns the view and two fingers zoom', (context) => {
    const {page, byId, run} = openApp(context, {'narrow': true});
    const {camera} = page.renderer;
    const view = byId('view');
    const start = cameraPlace(camera);

    // One finger, a quarter of the view's height to the left: the camera comes a quarter turn round to the right
    page.swipe(view, [[600, 400], [500, 400], [400, 400]]);
    assert.equal(byId('tip').hidden, true);
    run(8);
    let place = cameraPlace(camera);
    assert.ok(Math.abs(place.round - 90) < 0.5, String(place.round));
    assert.ok(Math.abs(place.distance - start.distance) < 0.5);

    // Two fingers moving apart to twice their distance: half as far away
    let {drawn} = page.renderer;
    page.swipe(view, [[500, 400], [450, 400], [400, 400]], [[700, 400], [750, 400], [800, 400]]);
    run(1);
    place = cameraPlace(camera);
    assert.ok(Math.abs(place.distance - start.distance / 2) < 0.5, String(place.distance));
    assert.ok(page.renderer.drawn > drawn);

    // And together again
    ({drawn} = page.renderer);
    page.swipe(view, [[400, 400], [500, 400]], [[800, 400], [700, 400]]);
    run(1);
    assert.ok(Math.abs(cameraPlace(camera).distance - start.distance) < 0.5);
    assert.ok(page.renderer.drawn > drawn);
});


test('antikytheraApp, a finger turns the crank', (context) => {
    const {page, text, byId, run} = openApp(context);

    // The crank is 80 wide with its center at (140, 740): a quarter turn clockwise
    page.swipe(byId('crank'), [[180, 740], [168, 768], [140, 780]]);
    run(1);
    assert.equal(text('dateLine'), '21 March 2024');

    // The mouse, the same way, a quarter turn more
    page.drag(byId('crank'), [[140, 780], [112, 768], [100, 740]]);
    run(1);
    assert.equal(text('dateLine'), '9 April 2024');
});


test('antikytheraApp, pointing at a part names it', (context) => {
    const {page, byId, fire, onScreen} = openApp(context);
    const tip = byId('tip');
    assert.equal(tip.hidden, true);

    const sun = onScreen('Sun');
    fire('view', 'pointermove', {...sun, 'buttons': 0});
    assert.equal(tip.hidden, false);
    assert.deepEqual([...tip.children].map((part) => [part.tagName, part.textContent]), [
        ['B', 'Sun'], ['SPAN', 'Shows where Sun stands in the zodiac']
    ]);
    assert.ok(Math.abs(parseFloat(tip.style.left) - (sun.clientX + 14)) < 1e-3);
    assert.ok(Math.abs(parseFloat(tip.style.top) - (sun.clientY + 16)) < 1e-3);

    // A gear has more to say
    fire('view', 'pointermove', {...onScreen('Date pointer'), 'buttons': 0});
    assert.deepEqual([...tip.children].map((part) => part.textContent), [
        'Date pointer', 'Points to the day of the year on the outer calendar ring'
    ]);

    // Nothing there
    fire('view', 'pointermove', {'clientX': 2, 'clientY': 2, 'buttons': 0});
    assert.equal(tip.hidden, true);

    // Not while dragging, not after leaving, not once pressed
    fire('view', 'pointermove', {...sun, 'buttons': 0});
    assert.equal(tip.hidden, false);
    fire('view', 'pointermove', {...sun, 'buttons': 1});
    assert.equal(tip.hidden, true);
    fire('view', 'pointermove', {...sun, 'buttons': 0});
    fire('view', 'pointerleave');
    assert.equal(tip.hidden, true);
    fire('view', 'pointermove', {...sun, 'buttons': 0});
    fire('view', 'pointerdown', {'pointerId': 3, ...sun});
    assert.equal(tip.hidden, true);

    // Near the right edge the label stays on the page
    page.window.innerWidth = 700;
    fire('view', 'pointermove', {...sun, 'buttons': 0});
    assert.equal(tip.style.left, '430px');
});


test('antikytheraApp, today is the day on the reader\u2019s own calendar', (context) => {
    // Six in the evening of 8 December in Los Angeles is two in the morning of the 9th in Universal Time
    const {text, byId, fire, run} = openApp(context, {'zone': 'America/Los_Angeles', 'now': Date.UTC(2026, 11, 9, 2)});
    assert.equal(text('dateLine'), '8 December 2026');
    assert.equal(byId('crank').getAttribute('aria-valuetext'), '8 December 2026');
    byId('stepOn').click();
    run(1);
    assert.equal(text('dateLine'), '9 December 2026');

    // A chosen date and a scenario's date are shown as given
    byId('setDate').value = '2024-04-08';
    fire('setDate', 'change');
    run(1);
    assert.equal(text('dateLine'), '8 April 2024');
    byId('tourList').children[2].firstChild.click();
    byId('play').click();
    run(1);
    assert.equal(text('dateLine'), '1 July 204 BC');

    byId('setNow').click();
    run(1);
    assert.equal(text('dateLine'), '8 December 2026');
    byId('tourList').children[0].firstChild.click();
    run(1);
    assert.equal(text('dateLine'), '8 December 2026');
    context.mock.timers.reset();

    // East of Greenwich the day begins early: nine in the morning of the 9th in Tokyo
    const tokyo = openApp(context, {'zone': 'Asia/Tokyo', 'now': Date.UTC(2026, 11, 9, 0)});
    assert.equal(tokyo.text('dateLine'), '9 December 2026');
    context.mock.timers.reset();
    const late = openApp(context, {'zone': 'Asia/Tokyo', 'now': Date.UTC(2026, 11, 9, 16)});
    assert.equal(late.text('dateLine'), '10 December 2026');
});


test('antikytheraApp, read aloud', async (context) => {
    const {page, voice, text, byId} = openApp(context);
    byId('tourList').children[0].firstChild.click();
    const story = byId('storyRead');
    const help = byId('helpRead');
    const says = () => [story.textContent, help.textContent];

    // The voice loads on first use and reads the story
    story.click();
    assert.equal(story.textContent, 'Loading voice\u2026');
    await settled();
    assert.equal(story.textContent, 'Stop reading');
    assert.deepEqual([voice.spoken[0].text, voice.spoken[0].options], [text('storyText'), {'voice': 'female'}]);

    // It reads to the end
    voice.spoken[0].end();
    await settled();
    assert.equal(story.textContent, 'Read aloud');

    // The same button stops it
    story.click();
    await settled();
    assert.equal(story.textContent, 'Stop reading');
    story.click();
    assert.equal(voice.spoken[1].stopped, true);
    assert.equal(story.textContent, 'Read aloud');
    voice.spoken[1].end();
    await settled();
    assert.equal(story.textContent, 'Read aloud');
    assert.equal(voice.spoken.length, 2);

    // The other button takes over
    story.click();
    await settled();
    help.click();
    assert.equal(voice.spoken[2].stopped, true);
    assert.deepEqual(says(), ['Read aloud', 'Loading voice\u2026']);
    await settled();
    assert.equal(voice.spoken[3].text, text('helpText'));
    assert.deepEqual(says(), ['Read aloud', 'Stop reading']);

    // The first reading, slow to stop, ends without disturbing the second
    voice.spoken[2].end();
    await settled();
    assert.deepEqual(says(), ['Read aloud', 'Stop reading']);
    assert.equal(voice.spoken[3].stopped, false);

    // A reading that fails ends like any other
    voice.spoken[3].fail(new Error('no sound'));
    await settled();
    assert.deepEqual(says(), ['Read aloud', 'Read aloud']);
    assert.equal(voice.spoken.length, 4);

    // Where the browser has an audio session (Safari), a reading asks for played sound, which the silent switch on
    // an iPhone does not mute
    const audioSession = {'type': 'auto'};
    Object.defineProperty(page.window.navigator, 'audioSession', {'value': audioSession});
    story.click();
    assert.equal(audioSession.type, 'playback');
    await settled();
    assert.equal(voice.spoken[4].text, text('storyText'));
});


test('antikytheraApp, read aloud while the voice is loading', async (context) => {
    const {voice, byId} = openApp(context);
    byId('tourList').children[0].firstChild.click();
    const story = byId('storyRead');
    const help = byId('helpRead');
    const says = () => [story.textContent, help.textContent];

    // A second press before the voice has loaded calls the reading off
    story.click();
    story.click();
    assert.deepEqual(says(), ['Read aloud', 'Read aloud']);
    await settled();
    assert.deepEqual(says(), ['Read aloud', 'Read aloud']);
    assert.equal(voice.spoken.length, 0);

    // The other button, pressed before the voice has loaded, is the only one to speak
    story.click();
    help.click();
    assert.deepEqual(says(), ['Read aloud', 'Loading voice\u2026']);
    await settled();
    assert.deepEqual(says(), ['Read aloud', 'Stop reading']);
    assert.equal(voice.spoken.length, 1);
    help.click();
    assert.equal(voice.spoken[0].stopped, true);

    // The voice cannot be loaded
    voice.broken = true;
    help.click();
    await settled();
    assert.deepEqual(says(), ['Read aloud', 'Voice unavailable']);

    // Called off before the voice failed to load: nothing more is said about it
    help.click();
    help.click();
    await settled();
    assert.deepEqual(says(), ['Read aloud', 'Read aloud']);
    assert.equal(voice.spoken.length, 1);
    assert.equal(voice.loads, 5);
});


test('antikytheraApp, a reading stops when its panel closes', async (context) => {
    const {voice, byId} = openApp(context);
    const story = byId('storyRead');
    const help = byId('helpRead');
    const says = () => [story.textContent, help.textContent];

    // Back to the list of scenarios
    byId('tourList').children[0].firstChild.click();
    story.click();
    await settled();
    byId('storyClose').click();
    assert.equal(voice.spoken[0].stopped, true);
    assert.deepEqual(says(), ['Read aloud', 'Read aloud']);

    // On to another scenario, whose text is not the one being read
    byId('tourList').children[0].firstChild.click();
    story.click();
    await settled();
    byId('tourList').children[1].firstChild.click();
    assert.equal(voice.spoken[1].stopped, true);
    assert.deepEqual(says(), ['Read aloud', 'Read aloud']);

    // Closing the help leaves a story being read alone
    story.click();
    await settled();
    byId('helpOpen').click();
    byId('helpClose').click();
    assert.equal(voice.spoken[2].stopped, false);
    assert.deepEqual(says(), ['Stop reading', 'Read aloud']);

    // The help, read aloud, stops when it closes
    help.click();
    await settled();
    assert.equal(voice.spoken[2].stopped, true);
    byId('helpClose').click();
    assert.equal(voice.spoken[3].stopped, true);
    assert.deepEqual(says(), ['Read aloud', 'Read aloud']);
});
