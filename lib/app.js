/** @module lib/app */

// The application: controls, readouts, scenarios and read-aloud around the 3D scene

import {
    TROPICAL_YEAR, calendarReading, createSetting, dateText, eclipseCheck, exeligmosReading, gamesReading, julianDay,
    mechanismState, moonPhase, sarosReading, scenarioStart, scenarios, toothClocking, zodiacPlace
} from './index.js';
import {createScene} from './scene.js';


const CRANK_TURNS_PER_YEAR = 223 / 48;
const UNIX_EPOCH = 2440587.5;

// The screens that app.css lays out for a phone, upright and on its side
const PHONE_UPRIGHT = '(max-width: 760px) and (min-height: 501px)';
const PHONE_SIDEWAYS = '(max-height: 500px)';
const frontBodies = [
    ['sun', 'Sun'], ['moon', 'Moon'], ['mercury', 'Mercury'], ['venus', 'Venus'], ['mars', 'Mars'],
    ['jupiter', 'Jupiter'], ['saturn', 'Saturn']
];


function todayJulianDay() {
    return Date.now() / 86400000 + UNIX_EPOCH;
}


// How far the reader's clock is ahead of Universal Time, in days
function localDayShift() {
    return -new Date().getTimezoneOffset() / 1440;
}


/**
 * Start the application in a page that has the elements of static/app/index.html
 *
 * @param {Window} window - The page's window
 * @param {Object} services - What only a browser can supply
 * @param {Object} services.renderer - The three.js renderer for the "view" canvas (a WebGLRenderer)
 * @param {function} services.loadVoice - Loads the read-aloud voice: returns a promise of PicoVox's module
 */
export function antikytheraApp(window, {renderer, loadVoice}) {
    const {document} = window;
    const byId = (id) => document.getElementById(id);

    const scene = createScene(byId('view'), renderer);
    const machine = {
        'setting': null,
        'clocking': null,
        'turns': 0,
        'dayShift': 0,
        'playing': false,
        'stopAt': null,
        'scenario': null
    };


    // Set the machine for a moment in Universal Time. A machine set for today shows the date on the reader's own
    // calendar ("dayShift"), which west of Greenwich is a day behind for part of each evening.
    function setMachine(jd, dayShift = 0) {
        machine.setting = createSetting(jd);
        machine.turns = 0;
        machine.dayShift = dayShift;
        machine.clocking = toothClocking(mechanismState(machine.setting, 0));
        machine.stopAt = null;
    }
    function setToday() {
        setMachine(todayJulianDay(), localDayShift());
    }


    function setPlaying(playing) {
        machine.playing = playing;
        byId('play').textContent = playing ? 'Pause' : 'Play';
    }


    function stepDays(days) {
        setPlaying(false);
        machine.turns += days / TROPICAL_YEAR;
    }


    // Readouts
    function rows(listId, entries) {
        const list = byId(listId);
        if (list.children.length !== entries.length * 2) {
            list.replaceChildren(...entries.flatMap(() => [document.createElement('dt'), document.createElement('dd')]));
        }
        entries.forEach(([name, value], index) => {
            list.children[index * 2].textContent = name;
            list.children[index * 2 + 1].textContent = value;
        });
    }


    function showReadout(state) {
        const {outputs} = state;
        const date = dateText(state.jd + machine.dayShift);
        byId('dateLine').textContent = date;
        rows('frontRows', [
            ...frontBodies.map(([key, name]) => [name, zodiacPlace(outputs[key]).text]),
            ['Moon phase', moonPhase(outputs.elongation).text]
        ]);
        const eclipse = eclipseCheck(outputs);
        byId('eclipseLine').textContent = eclipse.text;
        byId('eclipseLine').classList.toggle('alert', eclipse.kind !== null);
        rows('backRows', [
            ['Calendar', calendarReading(outputs.metonic).text],
            ['Games', gamesReading(outputs.games).text],
            ['Eclipse dial', sarosReading(outputs.saros).text],
            ['Hours dial', exeligmosReading(outputs.exeligmos).text]
        ]);
        byId('crankHandle').style.transform = `rotate(${-outputs.crank * 360}deg)`;
        byId('crank').setAttribute('aria-valuetext', date);
    }


    // Read aloud with PicoVox, loaded on first use. One text is read at a time: "reading" holds its button, and its
    // playback once the voice has loaded.
    let reading = null;
    function stopReading(button) {
        if (reading !== null && reading.button === button) {
            const {playback} = reading;
            reading = null;
            button.textContent = 'Read aloud';
            if (playback !== null) {
                playback.stop();
            }
        }
    }
    function readAloud(button, text) {
        const wasReading = reading !== null && reading.button === button;
        if (reading !== null) {
            stopReading(reading.button);
        }
        if (!wasReading) {
            // Safari on iOS treats Web Audio as background sound, which the silent switch mutes; a reading is played
            // sound, like a video's, and is heard
            const {audioSession} = window.navigator;
            if (audioSession !== undefined) {
                audioSession.type = 'playback';
            }
            const mine = {button, 'playback': null};
            reading = mine;
            button.textContent = 'Loading voice\u2026';
            // A voice that cannot be loaded comes back as null. Nothing follows if the reading was stopped meanwhile.
            loadVoice().then(({speak}) => speak, () => null).then((speak) => {
                if (reading === mine && speak === null) {
                    reading = null;
                    button.textContent = 'Voice unavailable';
                } else if (reading === mine) {
                    mine.playback = speak(text, {'voice': 'female'});
                    button.textContent = 'Stop reading';
                    const done = () => {
                        if (reading === mine) {
                            reading = null;
                            button.textContent = 'Read aloud';
                        }
                    };
                    mine.playback.finished.then(done, done);
                }
            });
        }
    }


    // Scenarios
    function runScenario(scenario) {
        machine.scenario = scenario;
        stopReading(byId('storyRead'));
        setMachine(scenarioStart(scenario, todayJulianDay()), scenario.start === null ? localDayShift() : 0);
        byId('explode').value = scenario.explode;
        scene.setExplode(scenario.explode);
        scene.setHighlight(scenario.highlight);
        scene.setView(scenario.view);
        byId('storyTitle').textContent = scenario.title;
        byId('storyMeta').textContent = `${scenario.place} · ${scenario.when} · ${scenario.purpose}`;
        byId('storyText').textContent = scenario.text;
        byId('storyReplay').hidden = scenario.playDays === 0;
        byId('story').hidden = false;
        byId('tourPick').hidden = true;
        for (const item of byId('tourList').children) {
            item.firstChild.classList.toggle('current', item.firstChild.dataset.id === scenario.id);
        }
        if (scenario.playDays > 0) {
            machine.stopAt = scenario.playDays / TROPICAL_YEAR;
            byId('speed').value = '0';
            setPlaying(true);
        } else {
            setPlaying(false);
        }
    }


    for (const scenario of scenarios) {
        const item = document.createElement('li');
        const button = document.createElement('button');
        button.type = 'button';
        button.dataset.id = scenario.id;
        const title = document.createElement('b');
        title.textContent = scenario.title;
        const detail = document.createElement('span');
        detail.textContent = `${scenario.place} · ${scenario.when}`;
        const purpose = document.createElement('em');
        purpose.textContent = scenario.purpose;
        button.append(title, detail, purpose);
        button.addEventListener('click', () => runScenario(scenario));
        item.append(button);
        byId('tourList').append(item);
    }
    byId('storyClose').addEventListener('click', () => {
        byId('story').hidden = true;
        byId('tourPick').hidden = false;
        scene.setHighlight([]);
        machine.scenario = null;
        stopReading(byId('storyRead'));
    });
    byId('storyReplay').addEventListener('click', () => runScenario(machine.scenario));
    byId('storyRead').addEventListener('click', (event) => readAloud(event.currentTarget, byId('storyText').textContent));


    // Running, stepping and setting
    function daysPerSecond() {
        const chosen = Number(byId('speed').value);
        if (chosen > 0) {
            return chosen;
        }
        return machine.scenario === null ? 7 : machine.scenario.daysPerSecond;
    }
    byId('play').addEventListener('click', () => {
        machine.stopAt = null;
        setPlaying(!machine.playing);
    });
    byId('speed').addEventListener('change', () => {
        machine.stopAt = null;
    });
    byId('stepBack').addEventListener('click', () => stepDays(-1));
    byId('stepOn').addEventListener('click', () => stepDays(1));
    byId('setNow').addEventListener('click', () => {
        setPlaying(false);
        setToday();
    });
    byId('setDate').addEventListener('change', (event) => {
        const [year, month, day] = event.currentTarget.value.split('-').map(Number);
        if (year > 0 && month > 0 && day > 0) {
            setPlaying(false);
            setMachine(julianDay(year, month, day + 0.5));
        }
    });


    // The crank: dragging round it turns the machine
    const crank = byId('crank');
    let crankAngle = null;
    function pointerAngle(event) {
        const bounds = crank.getBoundingClientRect();
        return Math.atan2(event.clientY - bounds.top - bounds.height / 2, event.clientX - bounds.left - bounds.width / 2);
    }
    crank.addEventListener('pointerdown', (event) => {
        crank.setPointerCapture(event.pointerId);
        crankAngle = pointerAngle(event);
        setPlaying(false);
    });
    crank.addEventListener('pointermove', (event) => {
        if (crankAngle !== null) {
            const angle = pointerAngle(event);
            let swept = angle - crankAngle;
            swept -= Math.round(swept / (2 * Math.PI)) * 2 * Math.PI;
            machine.turns += swept / (2 * Math.PI) / CRANK_TURNS_PER_YEAR;
            crankAngle = angle;
        }
    });
    function releaseCrank() {
        crankAngle = null;
    }
    crank.addEventListener('pointerup', releaseCrank);
    crank.addEventListener('pointercancel', releaseCrank);
    crank.addEventListener('keydown', (event) => {
        const step = {'ArrowRight': 1, 'ArrowUp': 1, 'ArrowLeft': -1, 'ArrowDown': -1}[event.key];
        if (step) {
            event.preventDefault();
            stepDays(step);
        }
    });


    // Views, pulling apart, plates, panels
    byId('explode').addEventListener('input', (event) => scene.setExplode(Number(event.currentTarget.value)));
    for (const button of document.querySelectorAll('[data-view]')) {
        button.addEventListener('click', () => scene.setView(button.dataset.view));
    }
    byId('frame').addEventListener('change', (event) => scene.setFrameVisible(event.currentTarget.checked));
    const fold = (name, open) => {
        byId(name).classList.toggle('closed', !open);
        byId(`${name}Fold`).setAttribute('aria-expanded', String(open));
    };
    for (const [name, other] of [['tours', 'readout'], ['readout', 'tours']]) {
        byId(`${name}Fold`).addEventListener('click', () => {
            const open = byId(name).classList.contains('closed');
            fold(name, open);

            // On a phone held upright the two panels share one sheet (app.css), so opening one folds the other
            if (open && window.matchMedia(PHONE_UPRIGHT).matches) {
                fold(other, false);
            }
        });
    }
    // On a phone the machine shows first: upright, both panels start folded; on its side, the scenarios stay open
    if (window.matchMedia(PHONE_UPRIGHT).matches) {
        fold('tours', false);
    }
    if (window.matchMedia(`${PHONE_UPRIGHT}, ${PHONE_SIDEWAYS}`).matches) {
        fold('readout', false);
    }


    // Hover labels
    const tip = byId('tip');
    const view = byId('view');
    view.addEventListener('pointermove', (event) => {
        const info = event.buttons === 0 ? scene.pick(event.clientX, event.clientY) : null;
        tip.hidden = info === null;
        if (info !== null) {
            const title = document.createElement('b');
            title.textContent = info.title;
            tip.replaceChildren(title, ...info.lines.map((line) => {
                const part = document.createElement('span');
                part.textContent = line;
                return part;
            }));
            tip.style.left = `${Math.min(event.clientX + 14, window.innerWidth - 270)}px`;
            tip.style.top = `${event.clientY + 16}px`;
        }
    });
    view.addEventListener('pointerleave', () => {
        tip.hidden = true;
    });
    view.addEventListener('pointerdown', () => {
        tip.hidden = true;
        scene.cancelView();
    });


    // Help
    const help = byId('help');
    byId('helpOpen').addEventListener('click', () => help.showModal());
    byId('helpClose').addEventListener('click', () => help.close());
    help.addEventListener('close', () => stopReading(byId('helpRead')));
    byId('helpRead').addEventListener('click', (event) => readAloud(event.currentTarget, byId('helpText').textContent));
    let seenHelp = false;
    try {
        seenHelp = window.localStorage.getItem('antikythera-help') === 'seen';
        window.localStorage.setItem('antikythera-help', 'seen');
    } catch {
        // Storage is unavailable: show the help each visit
    }
    if (!seenHelp) {
        help.showModal();
    }


    // The loop. The machine is worked only when its setting or its turns have changed, and the readout
    // follows at most eight times a second.
    setToday();
    scene.setView('front');
    let lastTime = null;
    let lastReadout = 0;
    let shownSetting = null;
    let shownTurns = null;
    let unread = null;
    function frame(time) {
        const elapsed = lastTime === null ? 0 : Math.min((time - lastTime) / 1000, 0.1);
        lastTime = time;
        if (machine.playing) {
            machine.turns += elapsed * daysPerSecond() / TROPICAL_YEAR;
            if (machine.stopAt !== null && machine.turns >= machine.stopAt) {
                machine.turns = machine.stopAt;
                machine.stopAt = null;
                setPlaying(false);
                byId('speed').value = '7';
            }
        }
        if (machine.setting !== shownSetting || machine.turns !== shownTurns) {
            shownSetting = machine.setting;
            shownTurns = machine.turns;
            unread = mechanismState(machine.setting, machine.turns);
            scene.update(unread, machine.clocking);
        }
        if (unread !== null && time - lastReadout > 120) {
            lastReadout = time;
            showReadout(unread);
            unread = null;
        }
        scene.render();
        window.requestAnimationFrame(frame);
    }
    window.requestAnimationFrame(frame);
}
