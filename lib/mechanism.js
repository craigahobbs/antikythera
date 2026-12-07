/** @module lib/mechanism */

import {MOON_OFFSET, clockwisePolar, gearAxis, gearPlace} from './layout.js';
import {TROPICAL_YEAR, julianDay, meanElements, norm360} from './astro.js';
import {arborRate, arborRates, gears, gearsById} from './gears.js';
import {layoutInfo} from './layoutData.js';


/** The Moon's pin-and-slot: axis offset divided by pin distance. 0.11 gives the Moon's true swing of about 6.3 degrees. */
export const MOON_ECCENTRICITY = 0.11;

/** The Sun's pin distance divided by its epicycle's distance from the center - Hipparchus's value */
export const SUN_ECCENTRICITY = 1 / 24;

/** The Julian day of the new moon of 23 August 205 BC, when the calendar dial reads month 1 of year 1 */
export const CALENDAR_EPOCH = julianDay(-204, 8, 23.35);

/** The eclipse dial starts this many months before the calendar dial */
export const SAROS_LEAD = 4;

const epochLunation = meanElements(CALENDAR_EPOCH).lunations;
const RADIANS = Math.PI / 180;


function epicycle(gearId) {
    const place = gearPlace(gearId);
    return clockwisePolar(place.x, place.y);
}


function slotOffset(pinGearId, slotGearId) {
    const pinPlace = gearPlace(pinGearId);
    const slotPlace = gearPlace(slotGearId);
    return clockwisePolar(slotPlace.x - pinPlace.x, slotPlace.y - pinPlace.y);
}


const moonOffset = MOON_OFFSET * layoutInfo.scale;


/**
 * The dimensions of the devices that turn uniform rotation into the varying motion seen in the sky,
 * in printed millimeters and clockwise degrees.
 *
 * - moon: a pin on gear k1 drives a slot in gear k2, whose axis is offset
 * - sun, mercury, venus: a pin on an epicycle carried round by the main wheel drives a slotted
 *   follower on the central axis ("center" is the epicycle's position on the main wheel)
 * - mars, jupiter, saturn: a pin gear drives a slot gear on an offset axis, both carried round
 *
 * @type {Object}
 */
export const geometry = {
    'moon': {'pin': moonOffset / MOON_ECCENTRICITY, 'offset': moonOffset},
    'sun': {'center': epicycle('su3'), 'pin': epicycle('su3').radius * SUN_ECCENTRICITY},
    'mercury': {'center': epicycle('me5'), 'pin': layoutInfo.pinDistance.mercury},
    'venus': {'center': epicycle('r1'), 'pin': layoutInfo.pinDistance.venus},
    'mars': {'offset': slotOffset('ma5', 'ma6'), 'pin': layoutInfo.pinDistance.mars},
    'jupiter': {'offset': slotOffset('ju5', 'ju6'), 'pin': layoutInfo.pinDistance.jupiter},
    'saturn': {'offset': slotOffset('sa5', 'sa6'), 'pin': layoutInfo.pinDistance.saturn}
};

const outerPlanets = [['mars', 'MA5', 'MA6', 'MAO'], ['jupiter', 'JU5', 'JU6', 'JUO'], ['saturn', 'SA5', 'SA6', 'SAO']];
const innerPlanets = [['mercury', 'ME2', 'MEF'], ['venus', 'VE2', 'VEF'], ['sun', 'SUE', 'SUF']];


/**
 * A setting of the mechanism: every pointer and epicycle placed for a chosen moment, as its ancient
 * owner would have set it from an almanac. Turning the crank moves everything on from there.
 *
 * @typedef {Object} Setting
 * @property {number} jd - The Julian day the mechanism is set for
 * @property {Object<string, number>} phases - The starting angles of the arbors that matter, in clockwise degrees
 */


/**
 * Set the mechanism for a moment. The Sun, Moon and planets are placed at their mean positions
 * and the back dials are counted in lunar months from their epoch in 205 BC.
 *
 * @param {number} jd - The Julian day (Universal Time)
 * @returns {Setting}
 */
export function createSetting(jd) {
    const mean = meanElements(jd);
    const months = mean.lunations - epochLunation;
    const phases = {
        'B': mean.sun,
        'E': -mean.moon,
        'E3': -mean.moon + mean.moonAnomaly,
        'ME2': mean.mercury + geometry.mercury.center.angle,
        'VE2': mean.venus + geometry.venus.center.angle,
        'SUE': mean.sunApogee + geometry.sun.center.angle,
        'DRT': mean.node,
        'N': -360 * months / 47,
        'G': -360 * (months + SAROS_LEAD) * 4 / 223,
        'O': 360 * months * 19 / 940,
        'Q': -360 * months / 940,
        'I': -360 * (months + SAROS_LEAD) / 669
    };
    for (const [planet, pinArbor] of outerPlanets) {
        phases[pinArbor] = 2 * mean.sun - mean[planet] + geometry[planet].offset.angle - 180;
    }
    return {jd, phases};
}


/**
 * The state of the mechanism
 *
 * @typedef {Object} State
 * @property {number} jd - The Julian day the mechanism now shows
 * @property {Object<string, number>} angles - Every arbor's clockwise angle in degrees. Besides the
 *     gear arbors there are the three slotted followers on the central axis: "MEF" (Mercury),
 *     "VEF" (Venus) and "SUF" (true Sun).
 * @property {Outputs} outputs - What the dials show
 */

/**
 * What the dials show
 *
 * @typedef {Object} Outputs
 * @property {number} date - The date pointer: the Sun's mean longitude, in degrees
 * @property {number} sun - The true Sun's longitude
 * @property {number} moon - The Moon's longitude
 * @property {number} elongation - The Moon's angle from the mean Sun, which turns the phase ball
 * @property {number} node - The longitude of the Moon's ascending node (the "dragon hand")
 * @property {number} mercury - Mercury's longitude
 * @property {number} venus - Venus's longitude
 * @property {number} mars - Mars's longitude
 * @property {number} jupiter - Jupiter's longitude
 * @property {number} saturn - Saturn's longitude
 * @property {number} metonic - The calendar pointer, in turns from the start of its five-turn spiral (0 to 5)
 * @property {number} saros - The eclipse pointer, in turns from the start of its four-turn spiral (0 to 4)
 * @property {number} games - The games pointer, in turns (0 to 1)
 * @property {number} callippic - The 76-year pointer, in turns (0 to 1)
 * @property {number} exeligmos - The eclipse-hour pointer, in turns (0 to 1)
 * @property {number} crank - Turns of the crank since the setting
 */


function turnsOf(degrees, count) {
    return norm360(degrees / count) / 360 * count;
}


/**
 * Work the mechanism: compute where every arbor and pointer stands after the main wheel has turned
 * from its setting. Arbors that turn uniformly follow the exact tooth-count ratios; the pin-and-slot
 * devices are solved as plane geometry, as the bronze would solve them.
 *
 * @param {Setting} setting - The setting
 * @param {number} turns - Turns of the main wheel since the setting (one turn is one year)
 * @returns {State}
 */
export function mechanismState(setting, turns) {
    const angles = {};
    for (const arbor of Object.keys(arborRates)) {
        angles[arbor] = (setting.phases[arbor] ?? 0) + 360 * arborRate(arbor) * turns;
    }
    const main = angles.B;

    // The Moon: e5 turns k1 on the e3 platform; k1's pin turns k2 about an offset axis; k2 turns
    // e6, and e1 turns b3, which carries the Moon pointer
    angles.K1 = 2 * angles.E3 - angles.E;
    const moonPin = (angles.K1 - angles.E3) * RADIANS;
    const moonSlot = Math.atan2(
        geometry.moon.pin * Math.sin(moonPin),
        geometry.moon.pin * Math.cos(moonPin) - geometry.moon.offset
    ) / RADIANS;
    angles.K2 = angles.E3 + moonSlot;
    angles.E6 = angles.E3 - moonSlot;
    angles.B3 = -angles.E6;
    angles.PHB = 2 * angles.B3 - main;

    // The Sun, Mercury and Venus: a pin on an epicycle, tracked by a follower on the central axis
    const outputs = {};
    for (const [body, epicycleArbor, followerArbor] of innerPlanets) {
        const {center, pin} = geometry[body];
        const carried = (main + center.angle) * RADIANS;
        const pinAngle = angles[epicycleArbor] * RADIANS;
        angles[followerArbor] = Math.atan2(
            center.radius * Math.sin(carried) + pin * Math.sin(pinAngle),
            center.radius * Math.cos(carried) + pin * Math.cos(pinAngle)
        ) / RADIANS;
        outputs[body] = norm360(angles[followerArbor] - center.angle);
    }

    // Mars, Jupiter and Saturn: a pin gear turns a slot gear about an offset axis; an equal gear
    // on the central axis reverses the slot gear's motion
    for (const [planet, pinArbor, slotArbor, outputArbor] of outerPlanets) {
        const {offset, pin} = geometry[planet];
        const pinAngle = (angles[pinArbor] - main) * RADIANS;
        const slotAngle = Math.atan2(
            pin * Math.sin(pinAngle) - offset.radius * Math.sin(offset.angle * RADIANS),
            pin * Math.cos(pinAngle) - offset.radius * Math.cos(offset.angle * RADIANS)
        ) / RADIANS;
        angles[slotArbor] = main + slotAngle;
        angles[outputArbor] = main - slotAngle + offset.angle - 180;
        outputs[planet] = norm360(angles[outputArbor]);
    }

    outputs.date = norm360(main);
    outputs.moon = norm360(angles.B3);
    outputs.elongation = norm360(angles.B3 - main);
    outputs.node = norm360(angles.DRT);
    outputs.metonic = turnsOf(-angles.N, 5);
    outputs.saros = turnsOf(-angles.G, 4);
    outputs.games = turnsOf(angles.O, 1);
    outputs.callippic = turnsOf(-angles.Q, 1);
    outputs.exeligmos = turnsOf(-angles.I, 1);
    outputs.crank = angles.A / 360;
    return {'jd': setting.jd + turns * TROPICAL_YEAR, angles, outputs};
}


/**
 * Compute how each gear's teeth must be turned on its arbor so that every meshing pair interleaves.
 * The result holds for any later state, because meshing gears turn in exact ratio.
 *
 * @param {State} state - Any state of the mechanism
 * @returns {Object<string, number>} For each gear, the clockwise angle in degrees from its arbor's
 *     zero line to the center of a tooth
 */
export function toothClocking(state) {
    const clocking = {};
    for (const gear of gears) {
        clocking[gear.id] = 0;
        const place = gearPlace(gear.id);
        if (gear.mesh === 'gear' && !place.crown) {
            const driver = gearsById[gear.drivenBy];
            const here = gearAxis(gear.id, state.angles);
            const there = gearAxis(driver.id, state.angles);
            const toward = -Math.atan2(there.y - here.y, there.x - here.x) / RADIANS;
            const driverTooth = state.angles[driver.arbor] + clocking[driver.id] - (toward + 180);
            const tooth = toward + 180 / gear.teeth - driverTooth * driver.teeth / gear.teeth;
            clocking[gear.id] = norm360(tooth - state.angles[gear.arbor]) % (360 / gear.teeth);
        }
    }
    return clocking;
}
