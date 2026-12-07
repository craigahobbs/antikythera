/** @module lib/gears */

import {arborCarriers, gearRows} from './gearData.js';


/**
 * A gear of the reconstruction
 *
 * @typedef {Object} Gear
 * @property {string} id - The gear's name (e.g. "b1")
 * @property {number} teeth - The tooth count
 * @property {string} arbor - The arbor the gear is fixed to
 * @property {?string} drivenBy - The gear that drives this one, or null if it rides on a driven arbor
 * @property {?string} mesh - "gear" (ordinary mesh), "pin" (pin-and-slot) or null
 * @property {string} evidence - "surviving", "lost" (lost but accepted) or "model" (the 2021 Cosmos model)
 * @property {string} purpose - What the gear does
 */


/**
 * The gears, in dependency order
 *
 * @type {Gear[]}
 */
export const gears = gearRows.map(([id, teeth, arbor, drivenBy, mesh, evidence, purpose]) => (
    {id, teeth, arbor, drivenBy, mesh, evidence, purpose}
));


/**
 * The gears by name
 *
 * @type {Object<string, Gear>}
 */
export const gearsById = Object.fromEntries(gears.map((gear) => [gear.id, gear]));


/**
 * An exact fraction
 *
 * @typedef {Object} Fraction
 * @property {number} num - The numerator
 * @property {number} den - The denominator (positive)
 */


/**
 * Create a fraction in lowest terms
 *
 * @param {number} num - The numerator
 * @param {number} [den = 1] - The denominator
 * @returns {Fraction}
 */
export function fraction(num, den = 1) {
    let first = Math.abs(num);
    let second = Math.abs(den);
    while (second !== 0) {
        [first, second] = [second, first % second];
    }
    const sign = den < 0 ? -1 : 1;
    return {'num': sign * num / first, 'den': sign * den / first};
}


/**
 * Subtract two fractions
 *
 * @param {Fraction} left - The fraction to subtract from
 * @param {Fraction} right - The fraction to subtract
 * @returns {Fraction}
 */
export function fractionSubtract(left, right) {
    return fraction(left.num * right.den - right.num * left.den, left.den * right.den);
}


/**
 * Multiply two fractions
 *
 * @param {Fraction} left - The first fraction
 * @param {Fraction} right - The second fraction
 * @returns {Fraction}
 */
export function fractionMultiply(left, right) {
    return fraction(left.num * right.num, left.den * right.den);
}


/**
 * A fraction as a number
 *
 * @param {Fraction} value - The fraction
 * @returns {number}
 */
export function fractionValue(value) {
    return value.num / value.den;
}


/**
 * A fraction as text (e.g. "254/19")
 *
 * @param {Fraction} value - The fraction
 * @returns {string}
 */
export function fractionText(value) {
    return value.den === 1 ? `${value.num}` : `${value.num}/${value.den}`;
}


/**
 * Compute every arbor's exact mean rate of rotation, in turns per year, from the tooth counts alone.
 * The main wheel b1 (arbor "B") turns once a year; the frame ("FIX") does not turn. A positive rate
 * is rotation in the same sense as the Sun through the zodiac. For an ordinary mesh the driven arbor
 * turns at -(driver teeth / driven teeth) times the driver's rate, both measured relative to the
 * carrier if either gear's axis rides on one. A pin-and-slot pair shares its mean rate.
 *
 * @returns {Object<string, Fraction>}
 */
export function computeArborRates() {
    const rates = {'FIX': fraction(0), 'B': fraction(1)};
    for (const gear of gears) {
        if (gear.drivenBy !== null) {
            const driver = gearsById[gear.drivenBy];
            const driverRate = rates[driver.arbor];
            if (gear.mesh === 'pin') {
                rates[gear.arbor] = driverRate;
            } else {
                const carrier = arborCarriers[gear.arbor] ?? arborCarriers[driver.arbor];
                const carrierRate = carrier === null ? fraction(0) : rates[carrier];
                const relative = fractionMultiply(fraction(-driver.teeth, gear.teeth), fractionSubtract(driverRate, carrierRate));
                rates[gear.arbor] = fractionSubtract(relative, fraction(-carrierRate.num, carrierRate.den));
            }
        }
    }
    return rates;
}


/**
 * Every arbor's exact mean rate, in turns per year
 *
 * @type {Object<string, Fraction>}
 */
export const arborRates = computeArborRates();


/**
 * An arbor's mean rate as a number, in turns per year
 *
 * @param {string} arbor - The arbor name
 * @returns {number}
 */
export function arborRate(arbor) {
    return fractionValue(arborRates[arbor]);
}
