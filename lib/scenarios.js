/** @module lib/scenarios */

import {julianDay} from './astro.js';


/**
 * A guided scenario: a place, a time and a purpose that show what the mechanism does
 *
 * @typedef {Object} Scenario
 * @property {string} id - The scenario's identifier
 * @property {string} title - A short title
 * @property {string} place - Where the scenario is set
 * @property {string} when - When it is set, in words
 * @property {string} purpose - What the mechanism is being used for
 * @property {?number[]} start - The starting date as [astronomical year, month, day] (Universal
 *     Time; Julian calendar before 1582), or null to start today
 * @property {number} playDays - How many days the scenario runs forward
 * @property {number} daysPerSecond - How fast it runs
 * @property {string} view - The camera view: "front", "back", "inside" or "lunar"
 * @property {number} explode - How far the device is pulled apart, 0 to 1
 * @property {string[]} highlight - The parts to light up: gear names or display part names
 * @property {string} text - What to watch for, in plain sentences (also read aloud)
 */


/**
 * The guided scenarios
 *
 * @type {Scenario[]}
 */
export const scenarios = [
    {
        'id': 'today',
        'title': 'Tonight’s sky',
        'place': 'Wherever you are',
        'when': 'Today',
        'purpose': 'Find the Sun, Moon and planets',
        'start': null,
        'playDays': 0,
        'daysPerSecond': 1,
        'view': 'front',
        'explode': 0,
        'highlight': [],
        'text': 'The mechanism is set for today. On the front dial, the outer ring is the zodiac, the band of stars the Sun, ' +
            'Moon and planets travel along. Each colored bead is one of them: gold for the Sun, silver for the Moon, then ' +
            'Mercury, Venus, Mars, Jupiter and Saturn. The little ball near the center shows the Moon’s phase. ' +
            'Drag the crank to move time forward or back and watch them travel.'
    },
    {
        'id': 'calendar',
        'title': 'Day one of the calendar',
        'place': 'The Greek world, perhaps Rhodes',
        'when': '23 August 205 BC',
        'purpose': 'Read the month and year',
        'start': [-204, 8, 23.35],
        'playDays': 384,
        'daysPerSecond': 12,
        'view': 'back',
        'explode': 0,
        'highlight': ['metonic', 'games', 'n1', 'm2'],
        'text': 'This is the back of the machine on the day its calendar begins: the new moon of the twenty-third of ' +
            'August, 205 BC. The upper spiral holds 235 months, which is nineteen years. The pointer starts in the first ' +
            'cell, the month Phoinikaios. As the days run, it creeps one cell each month, and a pin riding in the ' +
            'spiral groove slides it outward. This first year has thirteen months. After nineteen years the Sun and ' +
            'Moon are back where they began, and the owner lifts the pointer back to the start.'
    },
    {
        'id': 'games',
        'title': 'When are the Games?',
        'place': 'Olympia, Greece',
        'when': 'Midsummer, 204 BC',
        'purpose': 'Know which games fall this year',
        'start': [-203, 7, 1],
        'playDays': 1461,
        'daysPerSecond': 60,
        'view': 'back',
        'explode': 0,
        'highlight': ['games', 'o1', 'n2'],
        'text': 'Inside the calendar spiral sits a small dial divided into four years. Around it are the names of the ' +
            'great athletic festivals. It is the summer of 204 BC, and the pointer is in year one, which reads Isthmia ' +
            'and Olympia: the Olympic Games are being held. Watch four years go by. The pointer steps through Nemea and ' +
            'Naa, then Isthmia and Pythia, then Nemea and Halieia, and returns to Olympia. Unlike every other pointer, ' +
            'this one turns counterclockwise.'
    },
    {
        'id': 'eclipse',
        'title': 'Will the Sun go dark?',
        'place': 'Mazatlán, Mexico, to Newfoundland',
        'when': '1 March to 8 April 2024',
        'purpose': 'Predict an eclipse',
        'start': [2024, 3, 1],
        'playDays': 38.76,
        'daysPerSecond': 4,
        'view': 'front',
        'explode': 0,
        'highlight': ['sun', 'moon', 'node'],
        'text': 'An eclipse of the Sun needs two things at once. The Moon must catch up with the Sun, which is new moon. ' +
            'And the Moon must be crossing the Sun’s path, at a point called a node. The double-ended dragon hand ' +
            'marks the two nodes. Watch the silver Moon lap the dial and close on the golden Sun. On the eighth of ' +
            'April 2024 all three line up, and the readout says an eclipse is possible. That day the Moon’s shadow ' +
            'crossed North America. On the back, the lower spiral marks the same month.'
    },
    {
        'id': 'mars',
        'title': 'Mars turns back',
        'place': 'Any dark sky',
        'when': 'November 2024 to April 2025',
        'purpose': 'Follow a planet’s loop',
        'start': [2024, 11, 1],
        'playDays': 160,
        'daysPerSecond': 5,
        'view': 'front',
        'explode': 0,
        'highlight': ['mars', 'ma5', 'ma6', 'ma7'],
        'text': 'Planets do not move steadily. About every two years Mars slows, stops, drifts backward for some weeks, ' +
            'stops again and moves on. The ancient Greeks explained this with a circle riding on a circle. In the ' +
            'machine, a pin on one gear drives a slot in another gear whose center is slightly offset, so the red bead ' +
            'speeds up and slows down. Watch it stall late in November, back up through December and January, and ' +
            'move forward again early in February. The real Mars stood still on the seventh of December and the ' +
            'twenty-fourth of February: the machine runs about two weeks early, because its simple circles ignore ' +
            'the stretched shape of the true orbit of Mars.'
    },
    {
        'id': 'conjunction',
        'title': 'Jupiter meets Saturn',
        'place': 'Evening sky, worldwide',
        'when': 'October to December 2020',
        'purpose': 'Foresee a meeting of planets',
        'start': [2020, 10, 1],
        'playDays': 81.75,
        'daysPerSecond': 6,
        'view': 'front',
        'explode': 0,
        'highlight': ['jupiter', 'saturn'],
        'text': 'Jupiter takes about twelve years to circle the zodiac and Saturn about thirty, so Jupiter overtakes ' +
            'Saturn only once in twenty years. Watch the two outer beads close up. On the twenty-first of December 2020 ' +
            'the real planets passed closer than they had in four centuries. The machine’s simple circles put them ' +
            'a degree or two apart, and a few degrees from where they truly stood: good enough to tell an owner ' +
            'which season to look, but no better.'
    },
    {
        'id': 'moon',
        'title': 'Why the Moon hurries',
        'place': 'Inside the machine',
        'when': 'One month',
        'purpose': 'See the cleverest part',
        'start': null,
        'playDays': 30,
        'daysPerSecond': 1.5,
        'view': 'lunar',
        'explode': 0.55,
        'highlight': ['e5', 'k1', 'k2', 'e6'],
        'text': 'The Moon moves fastest when it is nearest the Earth and slowest when it is farthest. Four of the ' +
            'surviving gears copy this. Two of them ride on a large turntable. One carries a pin; the other, sitting just ' +
            'over one millimeter off center, has a slot that the pin pushes. As they turn, the pin slides along the ' +
            'slot, and the second gear runs fast for half of each turn and slow for the other half. The turntable itself ' +
            'creeps round once in about nine years, as the Moon’s nearest point does.'
    },
    {
        'id': 'inside',
        'title': 'Take it apart',
        'place': 'On the workbench',
        'when': 'Any time',
        'purpose': 'See how 69 gears fit',
        'start': null,
        'playDays': 60,
        'daysPerSecond': 3,
        'view': 'inside',
        'explode': 1,
        'highlight': [],
        'text': 'Here the machine is pulled apart along its axis. At the back are the dials for the calendar and for ' +
            'eclipses, with the gears that drive them. In the middle is the main wheel, which turns once a year. In ' +
            'front of it ride the gears for the Sun and the five planets, carried round on the main wheel itself. ' +
            'Darker bronze gears survive in the wreck. Lighter ones are lost but needed to make the surviving ones ' +
            'work. Green ones are a modern proposal for the lost planetary display. Point at any gear to read its ' +
            'name, its tooth count and its job. Use the slider to close the machine again.'
    }
];


/**
 * Get the Julian day a scenario starts on
 *
 * @param {Scenario} scenario - The scenario
 * @param {number} today - The Julian day to use for scenarios that start today
 * @returns {number}
 */
export function scenarioStart(scenario, today) {
    return scenario.start === null ? today : julianDay(...scenario.start);
}
