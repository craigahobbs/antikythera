import {MOON_OFFSET, clockwisePolar, gearAxis, gearPlace, layerDepth, layers} from '../lib/layout.js';
import {strict as assert} from 'node:assert';
import {gears} from '../lib/gears.js';
import {layoutInfo} from '../lib/layoutData.js';
import test from 'node:test';


test('layers and layerDepth', () => {
    assert.equal(layerDepth('plate'), 0);
    assert.equal(layerDepth('B1'), -layoutInfo.layerPitch);
    assert.equal(layerDepth('F2', 1), 6 * layoutInfo.layerPitch);
    assert.ok(layerDepth('dial') > layerDepth('cp'));
    assert.equal(layers.length, new Set(layers).size);
});


test('gearPlace, every gear', () => {
    for (const gear of gears) {
        const place = gearPlace(gear.id);
        assert.ok(layers.includes(place.layer), gear.id);
        assert.ok(place.pitchRadius > 4, gear.id);
    }
    const main = gearPlace('b1');
    assert.equal(main.carrier, null);
    assert.equal(main.crown, false);
    assert.equal(Math.round(main.pitchRadius), 119);
    assert.equal(gearPlace('a1').crown, true);
    assert.equal(gearPlace('k1').carrier, 'E3');
    assert.ok(Math.abs(gearPlace('k2').x - gearPlace('k1').x - MOON_OFFSET * layoutInfo.scale) < 1e-9);
    assert.equal(gearPlace('me5').carrier, 'B');
});


test('clockwisePolar', () => {
    assert.deepEqual(clockwisePolar(0, 2), {'radius': 2, 'angle': -90});
    assert.deepEqual(clockwisePolar(3, 0), {'radius': 3, 'angle': -0});
});


test('gearAxis', () => {
    const angles = {'B': 90, 'E3': 180, 'B3': 0};
    assert.deepEqual(gearAxis('c1', angles), {'x': gearPlace('c1').x, 'y': gearPlace('c1').y});

    // A gear carried on the main wheel moves a quarter turn clockwise
    const carried = gearPlace('me5');
    const moved = gearAxis('me5', angles);
    assert.ok(Math.abs(moved.x - carried.y) < 1e-9);
    assert.ok(Math.abs(moved.y + carried.x) < 1e-9);

    // A gear on the lunar turntable moves about the turntable's own axis
    const turntable = gearPlace('e3');
    const pinGear = gearAxis('k1', angles);
    assert.ok(Math.abs(pinGear.x - (turntable.x - layoutInfo.kAxisRadius)) < 1e-9);
    assert.ok(Math.abs(pinGear.y - turntable.y) < 1e-9);
});
