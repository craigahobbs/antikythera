import {
    CALENDAR_EPOCH, MOON_ECCENTRICITY, SAROS_LEAD, SUN_ECCENTRICITY, createSetting, geometry, mechanismState, toothClocking
} from '../lib/mechanism.js';
import {TROPICAL_YEAR, julianDay, meanElements, norm180} from '../lib/astro.js';
import {calendarReading, eclipseCheck, gamesReading, sarosReading} from '../lib/dials.js';
import {strict as assert} from 'node:assert';
import {gears} from '../lib/gears.js';
import test from 'node:test';


function near(actual, expected, tolerance, message) {
    assert.ok(Math.abs(norm180(actual - expected)) <= tolerance, `${message}: ${actual} is not within ${tolerance} of ${expected}`);
}


// True longitudes from the PyEphem ephemeris: Sun, Moon, Mercury, Venus, Mars, Jupiter, Saturn
const sky = [
    [julianDay(2024, 4, 8.764), [19.41, 19.39, 24.81, 4.45, 343.06, 49.05, 344.46]],
    [julianDay(2025, 1, 16), [296.10, 141.13, 281.08, 343.15, 116.25, 71.91, 345.80]],
    [julianDay(2020, 12, 21.75), [270.35, 357.71, 271.26, 247.59, 23.21, 300.49, 300.49]],
    [julianDay(-204, 8, 23.35), [146.10, 146.10, 150.45, 124.10, 151.90, 106.60, 101.34]],
    [julianDay(-203, 7, 1), [94.27, 286.63, 77.11, 103.04, 16.60, 119.54, 106.85]]
];
const bodies = ['sun', 'moon', 'mercury', 'venus', 'mars', 'jupiter', 'saturn'];

// How far the Greek theory of uniform circles can stray from the sky, in degrees
const tolerances = [1, 2.5, 13, 7, 34, 8, 8];


test('constants and geometry', () => {
    assert.equal(CALENDAR_EPOCH, julianDay(-204, 8, 23.35));
    assert.equal(SAROS_LEAD, 4);
    near(geometry.moon.offset / geometry.moon.pin, MOON_ECCENTRICITY, 1e-12, 'moon');
    near(geometry.sun.pin / geometry.sun.center.radius, SUN_ECCENTRICITY, 1e-12, 'sun');
    near(geometry.mercury.pin / geometry.mercury.center.radius, 0.39, 0.001, 'mercury');
    near(geometry.venus.pin / geometry.venus.center.radius, 0.72, 0.001, 'venus');
    near(geometry.mars.pin / geometry.mars.offset.radius, 1.52, 0.001, 'mars');
    near(geometry.jupiter.pin / geometry.jupiter.offset.radius, 5.2, 0.01, 'jupiter');
    near(geometry.saturn.pin / geometry.saturn.offset.radius, 9.58, 0.01, 'saturn');
});


test('mechanismState, the sky at five moments', () => {
    for (const [jd, truth] of sky) {
        const {outputs} = mechanismState(createSetting(jd), 0);
        bodies.forEach((body, index) => {
            near(outputs[body], truth[index], tolerances[index], `${body} at ${jd}`);
        });
    }
});


test('mechanismState, the setting', () => {
    const jd = julianDay(2024, 1, 1);
    const mean = meanElements(jd);
    const state = mechanismState(createSetting(jd), 0);
    assert.equal(state.jd, jd);
    near(state.outputs.date, mean.sun, 1e-9, 'date pointer');
    near(state.outputs.node, mean.node, 1e-9, 'node');
    near(state.outputs.moon, mean.moon, 6.4, 'moon');
    near(state.outputs.elongation, state.outputs.moon - state.outputs.date, 1e-9, 'elongation');
    assert.equal(state.outputs.crank, 0);

    // A year later the main wheel has turned once and the crank 223/48 times, the other way
    const later = mechanismState(createSetting(jd), 1);
    assert.equal(later.jd, jd + TROPICAL_YEAR);
    near(later.outputs.date, state.outputs.date, 1e-9, 'date pointer after a year');
    near(later.outputs.crank, -223 / 48, 1e-12, 'crank');
});


test('mechanismState, the back dials at their epoch', () => {
    const {outputs} = mechanismState(createSetting(CALENDAR_EPOCH), 0);
    assert.equal(calendarReading(outputs.metonic).text, 'Phoinikaios, year 1 of 19');
    assert.equal(gamesReading(outputs.games).year, 1);
    assert.equal(sarosReading(outputs.saros).cell, 5);
    assert.equal(outputs.callippic, 0);
    near(outputs.exeligmos * 360, 360 * SAROS_LEAD / 669, 1e-9, 'exeligmos');

    // Nineteen years later the calendar pointer has gone round its spiral exactly once
    const cycle = mechanismState(createSetting(CALENDAR_EPOCH), 19);
    near(cycle.outputs.metonic * 72, 0, 1e-6, 'calendar pointer');
    near(cycle.outputs.callippic * 360, 90, 1e-6, '76-year pointer');
    assert.equal(gamesReading(cycle.outputs.games + 1e-9).year, 4);
});


test('mechanismState, the eclipse of 8 April 2024 cranked from 1 March', () => {
    const setting = createSetting(julianDay(2024, 3, 1));
    const {outputs, jd} = mechanismState(setting, 38.764 / TROPICAL_YEAR);
    near(jd, julianDay(2024, 4, 8.764), 1e-9, 'date');
    assert.equal(eclipseCheck(outputs).kind, 'solar');
    assert.equal(eclipseCheck(mechanismState(setting, 30 / TROPICAL_YEAR).outputs).kind, null);

    // The lunar eclipse of 14 March 2025
    assert.equal(eclipseCheck(mechanismState(createSetting(julianDay(2025, 3, 14.288)), 0).outputs).kind, 'lunar');
});


test('mechanismState, Mars turns back around its opposition', () => {
    const setting = createSetting(julianDay(2024, 11, 1));
    const stations = [];
    let previous = null;
    let direction = 1;
    for (let day = 0; day < 170; day += 0.5) {
        const {mars} = mechanismState(setting, day / TROPICAL_YEAR).outputs;
        if (previous !== null) {
            const now = Math.sign(norm180(mars - previous));
            if (now !== direction) {
                stations.push(day);
                direction = now;
            }
        }
        previous = mars;
    }
    assert.equal(stations.length, 2);
    near(stations[1] - stations[0], 73, 2, 'days of backward motion');
});


test('toothClocking, the teeth stay in mesh', () => {
    const setting = createSetting(julianDay(2024, 1, 1));
    const first = toothClocking(mechanismState(setting, 0));
    assert.equal(Object.keys(first).length, gears.length);
    for (const turns of [0.37, 1.9, 7.123]) {
        const later = toothClocking(mechanismState(setting, turns));
        for (const gear of gears) {
            const step = 360 / gear.teeth;
            const drift = Math.abs(later[gear.id] - first[gear.id]) % step;
            assert.ok(Math.min(drift, step - drift) < 1e-6, `${gear.id} after ${turns} turns`);
        }
    }
});
