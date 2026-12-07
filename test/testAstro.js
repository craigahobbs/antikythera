import {J2000, RADIANS, TROPICAL_YEAR, calendarDate, deltaTDays, julianDay, meanElements, norm180, norm360} from '../lib/astro.js';
import {strict as assert} from 'node:assert';
import test from 'node:test';


function near(actual, expected, tolerance, message) {
    assert.ok(Math.abs(actual - expected) <= tolerance, `${message}: ${actual} is not within ${tolerance} of ${expected}`);
}


test('norm360 and norm180', () => {
    assert.equal(norm360(370), 10);
    assert.equal(norm360(-10), 350);
    assert.equal(norm180(190), -170);
    assert.equal(norm180(-190), 170);
    assert.equal(TROPICAL_YEAR, 365.24219);
    assert.equal(RADIANS * 180, Math.PI);
});


test('julianDay', () => {
    assert.equal(julianDay(2000, 1, 1.5), J2000);
    assert.equal(julianDay(-204, 8, 23.5), 1646782);
    assert.equal(julianDay(1582, 10, 15), 2299160.5);
    assert.equal(julianDay(1582, 10, 4), 2299159.5);
    assert.equal(julianDay(1582, 11, 1), 2299177.5);
    assert.equal(julianDay(1582, 9, 1), 2299126.5);
    assert.equal(julianDay(1957, 10, 4.81), 2436116.31);
});


test('calendarDate', () => {
    assert.deepEqual(calendarDate(J2000), {'year': 2000, 'month': 1, 'day': 1.5});
    assert.deepEqual(calendarDate(1646782), {'year': -204, 'month': 8, 'day': 23.5});
    assert.deepEqual(calendarDate(julianDay(2024, 4, 8)), {'year': 2024, 'month': 4, 'day': 8});
    assert.deepEqual(calendarDate(julianDay(-203, 2, 10)), {'year': -203, 'month': 2, 'day': 10});
});


test('deltaTDays', () => {
    assert.equal(deltaTDays(2024), 69 / 86400);
    near(deltaTDays(-204) * 24, 3.6, 0.1, 'hours in 205 BC');
});


test('meanElements', () => {
    const mean = meanElements(J2000);
    near(mean.sun, 280.47, 0.01, 'sun');
    near(mean.sunApogee, 102.94, 0.01, 'apogee');
    near(mean.moon, 218.33, 0.02, 'moon');
    near(mean.node, 125.04, 0.01, 'node');
    near(mean.saturn, 50.08, 0.01, 'saturn');

    // New moons: the eclipse of 8 April 2024 and the calendar epoch of 23 August 205 BC
    for (const jd of [julianDay(2024, 4, 8.764), julianDay(-204, 8, 23.35)]) {
        const {lunations, sun, moon} = meanElements(jd);
        near(norm180(lunations * 360), 0, 7, 'mean elongation');
        near(norm180(moon - sun), 0, 7, 'moon minus sun');
    }
});
