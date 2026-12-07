import {
    arborRate, arborRates, computeArborRates, fraction, fractionMultiply, fractionSubtract, fractionText, fractionValue, gears, gearsById
} from '../lib/gears.js';
import {strict as assert} from 'node:assert';
import test from 'node:test';


test('gears, counts', () => {
    assert.equal(gears.length, 69);
    const counts = {'surviving': 0, 'lost': 0, 'model': 0};
    for (const gear of gears) {
        counts[gear.evidence] += 1;
    }
    assert.deepEqual(counts, {'surviving': 30, 'lost': 7, 'model': 32});
    assert.equal(gearsById.b1.teeth, 223);
    assert.equal(gearsById.r1.teeth, 63);
});


test('fraction', () => {
    assert.deepEqual(fraction(6, 4), {'num': 3, 'den': 2});
    assert.deepEqual(fraction(1, -2), {'num': -1, 'den': 2});
    assert.deepEqual(fraction(5), {'num': 5, 'den': 1});
    assert.deepEqual(fractionSubtract(fraction(1, 2), fraction(1, 3)), {'num': 1, 'den': 6});
    assert.deepEqual(fractionMultiply(fraction(2, 3), fraction(3, 4)), {'num': 1, 'den': 2});
    assert.equal(fractionValue(fraction(1, 4)), 0.25);
    assert.equal(fractionText(fraction(254, 19)), '254/19');
    assert.equal(fractionText(fraction(4, 2)), '2');
});


test('arborRates, every published period relation', () => {
    const expected = {
        'B': '1', 'FIX': '0',
        'B3': '254/19', 'E3': '-477/4237',
        'N': '-5/19', 'O': '1/4', 'Q': '-1/76', 'G': '-940/4237', 'I': '-235/12711',
        'DRT': '-5/93', 'ME2': '1993/480', 'VE2': '751/462', 'SUE': '0',
        'MAO': '151/284', 'JUO': '29/344', 'SAO': '15/442', 'A': '-223/48'
    };
    for (const [arbor, text] of Object.entries(expected)) {
        assert.equal(fractionText(arborRates[arbor]), text, arbor);
    }
    assert.deepEqual(computeArborRates(), arborRates);
    assert.equal(arborRate('O'), 0.25);
});
