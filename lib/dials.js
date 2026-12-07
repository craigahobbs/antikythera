/** @module lib/dials */

import {calendarDate, norm180, norm360} from './astro.js';


/** The signs of the zodiac, from the spring equinox */
export const zodiacSigns = [
    'Aries', 'Taurus', 'Gemini', 'Cancer', 'Leo', 'Virgo', 'Libra', 'Scorpio', 'Sagittarius', 'Capricorn', 'Aquarius', 'Pisces'
];

/** The months of the calendar dial, in order (a Corinthian-family calendar) */
export const calendarMonths = [
    'Phoinikaios', 'Kraneios', 'Lanotropios', 'Machaneus', 'Dodekateus', 'Eukleios',
    'Artemisios', 'Psydreus', 'Gameilios', 'Agrianios', 'Panamos', 'Apellaios'
];

/** The years of the 19-year cycle given a thirteenth month - this project's reconstruction */
export const leapYears = [1, 3, 6, 9, 11, 14, 17];

/** The games shown in each year of the four-year games dial */
export const gamesByYear = [
    ['Isthmia', 'Olympia'],
    ['Nemea', 'Naa'],
    ['Isthmia', 'Pythia'],
    ['Nemea', 'Halieia']
];

const monthNames = [
    'January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'
];

/** The Moon's orbit is tilted this many degrees to the Sun's path */
export const MOON_TILT = 5.145;


/**
 * Describe a longitude as a place in the zodiac
 *
 * @param {number} longitude - The longitude, in degrees
 * @returns {{sign: string, degrees: number, text: string}}
 */
export function zodiacPlace(longitude) {
    const wrapped = norm360(longitude);
    const sign = zodiacSigns[Math.floor(wrapped / 30)];
    const degrees = Math.floor(wrapped % 30);
    return {sign, degrees, 'text': `${sign} ${degrees}°`};
}


/**
 * Read the calendar dial: a spiral of 235 lunar months in 19 years
 *
 * @param {number} turns - The pointer's turns from the start of the spiral (0 to 5)
 * @returns {{cell: number, year: number, month: string, text: string}} The month cell (1 to 235),
 *     the year of the cycle (1 to 19) and the month's name
 */
export function calendarReading(turns) {
    const cell = Math.floor(turns * 47) % 235;
    let year = 1;
    let first = 0;
    for (;;) {
        const length = leapYears.includes(year) ? 13 : 12;
        if (cell < first + length) {
            break;
        }
        first += length;
        year += 1;
    }
    const index = cell - first;
    const month = index === 12 ? 'second Apellaios' : calendarMonths[index];
    return {'cell': cell + 1, year, month, 'text': `${month}, year ${year} of 19`};
}


/**
 * Read the games dial
 *
 * @param {number} turns - The pointer's turns (0 to 1)
 * @returns {{year: number, games: string[], text: string}} The year of the four-year cycle (1 to 4) and its games
 */
export function gamesReading(turns) {
    const index = Math.floor(turns * 4) % 4;
    const games = gamesByYear[index];
    return {'year': index + 1, games, 'text': `Year ${index + 1}: ${games.join(' and ')}`};
}


/**
 * Read the eclipse dial: a spiral of 223 lunar months
 *
 * @param {number} turns - The pointer's turns from the start of the spiral (0 to 4)
 * @returns {{cell: number, text: string}} The month cell (1 to 223)
 */
export function sarosReading(turns) {
    const cell = Math.floor(turns * 223 / 4) % 223 + 1;
    return {cell, 'text': `Month ${cell} of 223`};
}


/**
 * Read the eclipse-hour dial: the hours to add to the eclipse times written on the eclipse dial
 *
 * @param {number} turns - The pointer's turns (0 to 1)
 * @returns {{hours: number, text: string}}
 */
export function exeligmosReading(turns) {
    const hours = (Math.floor(turns * 3) % 3) * 8;
    return {hours, 'text': hours === 0 ? 'Read eclipse hours as written' : `Add ${hours} hours to eclipse times`};
}


/**
 * Name the Moon's phase
 *
 * @param {number} elongation - The Moon's angle from the Sun, in degrees
 * @returns {{name: string, lit: number, text: string}} The phase name and the lit fraction (0 to 1)
 */
export function moonPhase(elongation) {
    const wrapped = norm360(elongation);
    const names = ['New Moon', 'Waxing crescent', 'First quarter', 'Waxing gibbous',
        'Full Moon', 'Waning gibbous', 'Last quarter', 'Waning crescent'];
    const name = names[Math.floor(norm360(wrapped + 22.5) / 45)];
    const lit = (1 - Math.cos(wrapped * Math.PI / 180)) / 2;
    return {name, lit, 'text': `${name} (${Math.round(lit * 100)}% lit)`};
}


/**
 * Judge whether an eclipse is possible, as the dragon hand lets a user do: at new or full Moon,
 * an eclipse can happen only if the Moon is near one of the two points (nodes) where its tilted
 * path crosses the Sun's.
 *
 * @param {Object} outputs - The mechanism's outputs (see lib/mechanism)
 * @returns {{kind: ?string, latitude: number, text: string}} "solar", "lunar" or null, and the
 *     Moon's distance from the Sun's path in degrees
 */
export function eclipseCheck(outputs) {
    const latitude = MOON_TILT * Math.sin((outputs.moon - outputs.node) * Math.PI / 180);
    const fromNew = Math.abs(norm180(outputs.moon - outputs.sun));
    const fromFull = 180 - fromNew;
    let kind = null;
    let text = 'No eclipse now';
    if (fromNew < 7 && Math.abs(latitude) < 1.55) {
        kind = 'solar';
        text = 'New Moon at a node: an eclipse of the Sun is possible';
    } else if (fromFull < 7 && Math.abs(latitude) < 1) {
        kind = 'lunar';
        text = 'Full Moon at a node: an eclipse of the Moon is possible';
    }
    return {kind, latitude, text};
}


/**
 * Write a Julian day as a date. Dates before 15 October 1582 are in the Julian calendar.
 *
 * @param {number} jd - The Julian day
 * @returns {string} For example "23 August 205 BC" or "8 April 2024"
 */
export function dateText(jd) {
    const {year, month, day} = calendarDate(jd);
    const era = year <= 0 ? `${1 - year} BC` : `${year}`;
    return `${Math.floor(day)} ${monthNames[month - 1]} ${era}`;
}
