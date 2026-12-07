import {scenarioStart, scenarios} from '../lib/scenarios.js';
import {strict as assert} from 'node:assert';
import {gearsById} from '../lib/gears.js';
import {julianDay} from '../lib/astro.js';
import test from 'node:test';


const displayParts = ['sun', 'moon', 'node', 'mercury', 'venus', 'mars', 'jupiter', 'saturn', 'metonic', 'saros', 'games'];


test('scenarios', () => {
    assert.equal(new Set(scenarios.map((scenario) => scenario.id)).size, scenarios.length);
    for (const scenario of scenarios) {
        assert.ok(['front', 'back', 'inside', 'lunar'].includes(scenario.view), scenario.id);
        assert.ok(scenario.explode >= 0 && scenario.explode <= 1, scenario.id);
        assert.ok(scenario.text.length > 200, scenario.id);
        for (const part of scenario.highlight) {
            assert.ok(part in gearsById || displayParts.includes(part), `${scenario.id}: ${part}`);
        }
    }
});


test('scenarioStart', () => {
    const [today, calendar] = scenarios;
    assert.equal(scenarioStart(today, 2460000), 2460000);
    assert.equal(scenarioStart(calendar, 2460000), julianDay(-204, 8, 23.35));
});
