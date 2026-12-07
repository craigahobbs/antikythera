/** @module lib/layout */

import {gearPlaces, layoutInfo} from './layoutData.js';
import {arborCarriers} from './gearData.js';
import {gearsById} from './gears.js';


/**
 * The layers of the mechanism from the back dial to the front dial. "plate" is the Main Plate;
 * B1-B7 lie behind it and F1-F2 in front; s1-s9 run from the main wheel b1 to the Strap; c1-c5
 * from the Strap to the Circular Plate ("cp"); p1 is in front of the Circular Plate.
 *
 * @type {string[]}
 */
export const layers = [
    'backdial', 'B7', 'B6', 'B5', 'B4', 'B3', 'B2', 'B1', 'plate', 'F2', 'F1', 'b1',
    's1', 's2', 's3', 's4', 's5', 's6', 's7', 's8', 's9', 'strap',
    'c1', 'c2', 'c3', 'c4', 'c5', 'cp', 'p1', 'subplate', 'dial'
];


/** The Moon's pin-and-slot: the offset between the two gears' axes, in original millimeters */
export const MOON_OFFSET = 1.1;


/**
 * The depth of a layer: its distance in front of the Main Plate, in printed millimeters
 *
 * @param {string} layer - The layer name
 * @param {number} [explode = 0] - How far the device is pulled apart: 0 (assembled) to 1
 * @returns {number}
 */
export function layerDepth(layer, explode = 0) {
    return (layers.indexOf(layer) - layers.indexOf('plate')) * layoutInfo.layerPitch * (1 + 5 * explode);
}


/**
 * Where a gear sits
 *
 * @typedef {Object} GearPlace
 * @property {number} x - Printed millimeters to the right of its frame's origin, seen from the front
 * @property {number} y - Printed millimeters above its frame's origin
 * @property {string} layer - The layer name
 * @property {number} module - The tooth module, in printed millimeters
 * @property {number} pitchRadius - The pitch radius, in printed millimeters
 * @property {?string} carrier - The arbor whose rotating frame the position is in, or null (the fixed frame)
 * @property {boolean} crown - True for a crown gear, which stands at a right angle to the others
 */


// The five gears that the layout search does not place
const [, , , kModule] = gearPlaces.e5;
const extraPlaces = {
    'a1': [gearPlaces.b1[3] * 223 / 2 + 2, 0, 'b1', gearPlaces.b1[3]],
    'k1': [layoutInfo.kAxisRadius, 0, 'B5', kModule],
    'k2': [layoutInfo.kAxisRadius + MOON_OFFSET * layoutInfo.scale, 0, 'B6', gearPlaces.e6[3]],
    'b0': [0, 0, 'subplate', 0.92],
    'mp1': [0.92 * 10, 0, 'dial', 0.92]
};
const crownGears = ['a1', 'mp1'];


/**
 * Get where a gear sits
 *
 * @param {string} id - The gear name
 * @returns {GearPlace}
 */
export function gearPlace(id) {
    const [xx, yy, layer, module] = gearPlaces[id] ?? extraPlaces[id];
    const gear = gearsById[id];
    return {
        'x': xx,
        'y': yy,
        layer,
        module,
        'pitchRadius': gear.teeth * module / 2,
        'carrier': arborCarriers[gear.arbor],
        'crown': crownGears.includes(id)
    };
}


/**
 * Convert a position to clockwise polar form: the mechanism's angles, like the zodiac on its
 * front dial, increase clockwise when seen from the front
 *
 * @param {number} xx - The distance to the right
 * @param {number} yy - The distance up
 * @returns {{radius: number, angle: number}} The distance from the origin and the clockwise angle in degrees
 */
export function clockwisePolar(xx, yy) {
    return {'radius': Math.hypot(xx, yy), 'angle': -Math.atan2(yy, xx) * 180 / Math.PI};
}


/**
 * Get the position of a gear's axis in the fixed frame, given the angles of the arbors
 *
 * @param {string} id - The gear name
 * @param {Object<string, number>} angles - The arbors' clockwise angles, in degrees
 * @returns {{x: number, y: number}}
 */
export function gearAxis(id, angles) {
    const place = gearPlace(id);
    if (place.carrier === null) {
        return {'x': place.x, 'y': place.y};
    }
    const turn = -angles[place.carrier] * Math.PI / 180;
    const [originX, originY] = place.carrier === 'E3' ? gearPlaces.e3 : [0, 0];
    return {
        'x': originX + place.x * Math.cos(turn) - place.y * Math.sin(turn),
        'y': originY + place.x * Math.sin(turn) + place.y * Math.cos(turn)
    };
}
