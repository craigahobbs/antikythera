import * as antikythera from '../lib/index.js';
import {strict as assert} from 'node:assert';
import test from 'node:test';


test('index exports', () => {
    for (const name of ['createSetting', 'mechanismState', 'toothClocking', 'gears', 'scenarios', 'gearPlace', 'julianDay',
        'calendarReading', 'layoutInfo', 'arborRates']) {
        assert.ok(name in antikythera, name);
    }
});
