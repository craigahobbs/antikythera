/** @module lib/astro */


/** The Julian day of the epoch J2000.0 */
export const J2000 = 2451545;

/** Days in a tropical year */
export const TROPICAL_YEAR = 365.24219;

/** Radians in one degree */
export const RADIANS = Math.PI / 180;


/**
 * Reduce an angle to the range 0 to 360 degrees
 *
 * @param {number} degrees - The angle
 * @returns {number}
 */
export function norm360(degrees) {
    return ((degrees % 360) + 360) % 360;
}


/**
 * Reduce an angle to the range -180 to 180 degrees
 *
 * @param {number} degrees - The angle
 * @returns {number}
 */
export function norm180(degrees) {
    return norm360(degrees + 180) - 180;
}


/**
 * The Julian day of a calendar date (Universal Time). Dates before 15 October 1582 are in the
 * Julian calendar, as historians write them; later dates are Gregorian. Years are astronomical:
 * 1 BC is year 0 and 205 BC is year -204.
 *
 * @param {number} year - The astronomical year
 * @param {number} month - The month, 1 to 12
 * @param {number} day - The day of the month, with the time of day as a fraction
 * @returns {number}
 */
export function julianDay(year, month, day) {
    const yearAdj = month <= 2 ? year - 1 : year;
    const monthAdj = month <= 2 ? month + 12 : month;
    const gregorian = year > 1582 || (year === 1582 && (month > 10 || (month === 10 && day >= 15)));
    const century = Math.floor(yearAdj / 100);
    const correction = gregorian ? 2 - century + Math.floor(century / 4) : 0;
    return Math.floor(365.25 * (yearAdj + 4716)) + Math.floor(30.6001 * (monthAdj + 1)) + day + correction - 1524.5;
}


/**
 * The calendar date of a Julian day - the inverse of julianDay
 *
 * @param {number} jd - The Julian day
 * @returns {{year: number, month: number, day: number}} The astronomical year, the month, and the
 *     day with the time of day as a fraction
 */
export function calendarDate(jd) {
    const whole = Math.floor(jd + 0.5);
    const part = jd + 0.5 - whole;
    let shifted = whole;
    if (whole >= 2299161) {
        const alpha = Math.floor((whole - 1867216.25) / 36524.25);
        shifted = whole + 1 + alpha - Math.floor(alpha / 4);
    }
    const plus = shifted + 1524;
    const yearPart = Math.floor((plus - 122.1) / 365.25);
    const dayPart = Math.floor(365.25 * yearPart);
    const monthPart = Math.floor((plus - dayPart) / 30.6001);
    const month = monthPart < 14 ? monthPart - 1 : monthPart - 13;
    return {
        'year': month > 2 ? yearPart - 4716 : yearPart - 4715,
        month,
        'day': plus - dayPart - Math.floor(30.6001 * monthPart) + part
    };
}


/**
 * The slowing of the Earth's rotation: Terrestrial Time minus Universal Time, in days. A
 * long-term parabola before 1700; about 69 seconds in the modern era.
 *
 * @param {number} year - The astronomical year
 * @returns {number}
 */
export function deltaTDays(year) {
    const centuries = (year - 1820) / 100;
    const seconds = year < 1700 ? -20 + 32 * centuries * centuries : 69;
    return seconds / 86400;
}


/**
 * The mean positions of the Sun, Moon and planets at a moment: the uniform motions that the
 * mechanism's gear trains count out, before any pin-and-slot variation. Longitudes are measured
 * along the zodiac from the equinox of the date (polynomials from Meeus, "Astronomical Algorithms").
 *
 * @typedef {Object} MeanElements
 * @property {number} sun - The Sun's mean longitude
 * @property {number} sunApogee - The longitude where the Sun is farthest and slowest
 * @property {number} moon - The Moon's mean longitude
 * @property {number} moonAnomaly - The Moon's mean anomaly (angle from its perigee)
 * @property {number} node - The longitude of the Moon's ascending node
 * @property {number} lunations - Mean lunar months elapsed since the mean new moon of 6 January 2000
 * @property {number} mercury - Mercury's mean longitude about the Sun
 * @property {number} venus - Venus's mean longitude about the Sun
 * @property {number} mars - Mars's mean longitude about the Sun
 * @property {number} jupiter - Jupiter's mean longitude about the Sun
 * @property {number} saturn - Saturn's mean longitude about the Sun
 */


/**
 * Compute the mean elements for a Julian day (Universal Time)
 *
 * @param {number} jd - The Julian day
 * @returns {MeanElements}
 */
export function meanElements(jd) {
    const {year} = calendarDate(jd);
    const time = (jd + deltaTDays(year) - J2000) / 36525;
    const time2 = time * time;
    const time3 = time2 * time;
    const sun = 280.46646 + 36000.76983 * time + 0.0003032 * time2;
    const sunAnomaly = 357.52911 + 35999.05029 * time - 0.0001537 * time2;
    const elongation = 297.8501921 + 445267.1114034 * time - 0.0018819 * time2 + time3 / 545868;
    return {
        'sun': norm360(sun),
        'sunApogee': norm360(sun - sunAnomaly - 180),
        'moon': norm360(218.3164477 + 481267.88123421 * time - 0.0015786 * time2 + time3 / 538841),
        'moonAnomaly': norm360(134.9633964 + 477198.8675055 * time + 0.0087414 * time2 + time3 / 69699),
        'node': norm360(125.0445479 - 1934.1362891 * time + 0.0020754 * time2 + time3 / 467441),
        'lunations': elongation / 360,
        'mercury': norm360(252.250906 + 149474.0722491 * time + 0.00030397 * time2),
        'venus': norm360(181.979801 + 58519.2130302 * time + 0.0003106 * time2),
        'mars': norm360(355.433275 + 19141.6964746 * time + 0.00031097 * time2),
        'jupiter': norm360(34.351484 + 3036.3027889 * time + 0.00022374 * time2),
        'saturn': norm360(50.077471 + 1223.5110141 * time + 0.00051952 * time2)
    };
}
