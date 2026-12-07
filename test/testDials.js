import {
    calendarMonths, calendarReading, dateText, eclipseCheck, exeligmosReading, gamesByYear, gamesReading, leapYears, moonPhase,
    sarosReading, zodiacPlace, zodiacSigns
} from '../lib/dials.js';
import {strict as assert} from 'node:assert';
import {julianDay} from '../lib/astro.js';
import test from 'node:test';


test('zodiacPlace', () => {
    assert.deepEqual(zodiacPlace(0), {'sign': 'Aries', 'degrees': 0, 'text': 'Aries 0°'});
    assert.equal(zodiacPlace(-1).text, 'Pisces 29°');
    assert.equal(zodiacPlace(125.7).text, 'Leo 5°');
    assert.equal(zodiacSigns.length, 12);
});


test('calendarReading', () => {
    assert.deepEqual(calendarReading(0), {'cell': 1, 'year': 1, 'month': 'Phoinikaios', 'text': 'Phoinikaios, year 1 of 19'});
    assert.equal(calendarReading(12.5 / 47).text, 'second Apellaios, year 1 of 19');
    assert.equal(calendarReading(13.5 / 47).text, 'Phoinikaios, year 2 of 19');
    assert.equal(calendarReading(234.5 / 47).text, 'Apellaios, year 19 of 19');
    assert.equal(calendarReading(234.5 / 47).cell, 235);
    assert.equal(calendarMonths.length, 12);
    assert.equal(19 * 12 + leapYears.length, 235);
});


test('gamesReading', () => {
    assert.deepEqual(gamesReading(0.1), {'year': 1, 'games': ['Isthmia', 'Olympia'], 'text': 'Year 1: Isthmia and Olympia'});
    assert.equal(gamesReading(0.99).text, 'Year 4: Nemea and Halieia');
    assert.equal(gamesByYear.length, 4);
});


test('sarosReading and exeligmosReading', () => {
    assert.deepEqual(sarosReading(0), {'cell': 1, 'text': 'Month 1 of 223'});
    assert.equal(sarosReading(3.999).cell, 223);
    assert.deepEqual(exeligmosReading(0.1), {'hours': 0, 'text': 'Read eclipse hours as written'});
    assert.deepEqual(exeligmosReading(0.5), {'hours': 8, 'text': 'Add 8 hours to eclipse times'});
    assert.equal(exeligmosReading(0.9).hours, 16);
});


test('moonPhase', () => {
    assert.equal(moonPhase(0).text, 'New Moon (0% lit)');
    assert.equal(moonPhase(90).text, 'First quarter (50% lit)');
    assert.equal(moonPhase(180).text, 'Full Moon (100% lit)');
    assert.equal(moonPhase(-45).name, 'Waning crescent');
    assert.equal(moonPhase(359).name, 'New Moon');
});


test('eclipseCheck', () => {
    assert.equal(eclipseCheck({'sun': 20, 'moon': 21, 'node': 15}).kind, 'solar');
    assert.equal(eclipseCheck({'sun': 20, 'moon': 21, 'node': 100}).kind, null);
    assert.equal(eclipseCheck({'sun': 20, 'moon': 199, 'node': 203}).kind, 'lunar');
    assert.equal(eclipseCheck({'sun': 20, 'moon': 199, 'node': 110}).kind, null);
    const quarter = eclipseCheck({'sun': 20, 'moon': 110, 'node': 110});
    assert.equal(quarter.kind, null);
    assert.equal(quarter.latitude, 0);
    assert.equal(quarter.text, 'No eclipse now');
});


test('dateText', () => {
    assert.equal(dateText(julianDay(-204, 8, 23.35)), '23 August 205 BC');
    assert.equal(dateText(julianDay(2024, 4, 8.76)), '8 April 2024');
    assert.equal(dateText(julianDay(0, 1, 1)), '1 January 1 BC');
});
