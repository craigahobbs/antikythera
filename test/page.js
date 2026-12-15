// A page and a renderer for testing the application without a browser. jsdom supplies the page of
// static/app/index.html. What jsdom lacks is added here, each as plainly as the tests allow: canvas text
// is recorded and not drawn, the size of the view is set by the test, and animation frames run
// when the test asks for them.
//
// Two things keep these tests close to a browser. The application is started by the page's own script
// (startPage), with the page's import map deciding what each import names. And the hand is the browser's: the
// mouse, the wheel and the fingers send the events a browser sends, in the order it sends them (drag, wheel,
// swipe), and three.js's own controls receive them.

import * as THREE from 'three';
import * as application from '../lib/app.js';
import {JSDOM} from 'jsdom';
import {strict as assert} from 'node:assert';
import {readFileSync} from 'node:fs';


// The address of the page on the site, and of each module the page's script names: what the tests load in its place
export const PAGE_URL = 'https://craigahobbs.github.io/antikythera/app/index.html';
export const siteModules = {
    '/antikythera/lib/app.js': '../lib/app.js',
    '/antikythera/picovox/lib/index.js': 'picovox',
    '/antikythera/three/build/three.module.js': 'three'
};


/**
 * Find the address of an imported module the way a browser does
 *
 * @param {Object} imports - The "imports" of the page's import map
 * @param {string} from - The address of the importing module
 * @param {string} specifier - What it imports
 * @returns {string} The address of the module
 */
export function importAddress(imports, from, specifier) {
    const key = Object.keys(imports).find((name) => (name.endsWith('/') ? specifier.startsWith(name) : specifier === name));
    if (key !== undefined) {
        return new URL(imports[key] + specifier.slice(key.length), PAGE_URL).href;
    }
    if (!(/^\.{0,2}\//u).test(specifier)) {
        throw new Error(`"${specifier}" is not in the page's import map`);
    }
    return new URL(specifier, from).href;
}


/**
 * Start the application the way the page does, by running the page's own module script. Its imports are looked
 * up in the page's import map. The script gets three.js with a stand-in for the WebGL renderer, the real
 * application, and the test's voice.
 *
 * @param {Object} page - The page, from testPage
 * @param {function} loadVoice - Stands in for loading PicoVox: returns a promise of its module
 */
export function startPage(page, loadVoice) {
    const {window, document} = page;
    const {imports} = JSON.parse(document.querySelector('script[type="importmap"]').textContent);
    const modules = {
        '../lib/app.js': application,
        'picovox': loadVoice,
        'three': {
            ...THREE,
            'WebGLRenderer': function WebGLRenderer(options) {
                page.rendererOptions = options;
                return page.renderer;
            }
        }
    };
    const load = (specifier) => modules[siteModules[new URL(importAddress(imports, PAGE_URL, specifier)).pathname]];
    const script = document.querySelector('script[type="module"]').textContent.
        replace(/^\s*import (?<names>\{[^}]*\}) from (?<specifier>'[^']*');$/gmu, 'const $<names> = load($<specifier>);').
        replace(/\bimport\((?<specifier>'[^']*')\)/gu, 'load($<specifier>)()');
    // simple-lint-disable-next-line no-new-func -- the page's script, run as the page runs it
    new Function('window', 'document', 'load', script)(window, document, load);
}


/**
 * A stand-in for the three.js WebGLRenderer. It sizes the canvas and brings the scene up to date as
 * the real one does, and it keeps the last scene and camera it was asked to draw.
 *
 * @param {HTMLCanvasElement} canvas - The canvas
 * @returns {Object} The renderer, with "drawn" (the number of pictures), "scene" and "camera"
 */
export function testRenderer(canvas) {
    const renderer = {
        'drawn': 0,
        'scene': null,
        'camera': null,
        'ratio': 1,
        'setPixelRatio': (ratio) => {
            renderer.ratio = ratio;
        },
        'getPixelRatio': () => renderer.ratio,
        'setSize': (width, height) => {
            canvas.width = Math.floor(width * renderer.ratio);
            canvas.height = Math.floor(height * renderer.ratio);
        },
        'render': (scene, camera) => {
            scene.updateMatrixWorld();
            camera.updateMatrixWorld();
            renderer.scene = scene;
            renderer.camera = camera;
            renderer.drawn += 1;
        }
    };
    return renderer;
}


/**
 * Open the application's page
 *
 * @param {Object} [options] - The options
 * @param {string} [options.url] - The page's address. A page at "about:blank" has no storage.
 * @param {boolean} [options.narrow] - True for a phone-sized screen
 * @returns {Object} The page: "window", "document", "view" (the canvas), "renderer", "size" (the view's width and
 *     height, which the test may change), "text" (every string drawn on a canvas), "captured" (the pointers now
 *     captured), "queries" (every media query the page has asked about), "frame", a function that runs the next
 *     animation frame at a time in milliseconds, and the hand:
 *     "drag" (the mouse), "wheel" and "swipe" (one finger or more)
 */
export function testPage({url = 'https://craigahobbs.github.io/antikythera/app/', narrow = false} = {}) {
    const {window} = new JSDOM(readFileSync(new URL('../static/app/index.html', import.meta.url), 'utf-8'), {url});
    const {document} = window;
    const view = document.getElementById('view');
    const frames = [];
    const page = {
        window,
        document,
        view,
        'renderer': testRenderer(view),
        'size': [1200, 800],
        'text': [],
        'captured': [],
        'queries': [],
        'frame': (time) => {
            const [callback] = frames.splice(0, 1);
            callback(time);
        },

        // The mouse moves to the first point, presses, moves through the others and lets go. A browser sends a
        // pressed mouse's events to the element under it, so an element that is dragged must capture the mouse when
        // it is pressed, or lose it at its own edge. The browser ends the capture when the button is let go.
        'drag': (target, points) => {
            const mouse = {'pointerId': 1, 'pointerType': 'mouse', 'isPrimary': true};
            pointer(target, 'pointermove', points[0], {...mouse, 'button': -1, 'buttons': 0});
            pointer(target, 'pointerdown', points[0], {...mouse, 'button': 0, 'buttons': 1});
            assert.deepEqual(page.captured, [mouse.pointerId], 'an element that is dragged must capture the mouse');
            for (const point of points.slice(1)) {
                pointer(target, 'pointermove', point, {...mouse, 'button': -1, 'buttons': 1});
            }
            pointer(target, 'pointerup', points.at(-1), {...mouse, 'button': 0, 'buttons': 0});
            page.captured.length = 0;
        },

        // The mouse wheel, or two fingers on a trackpad: positive is toward the user
        'wheel': (target, [clientX, clientY], deltaY) => {
            target.dispatchEvent(new window.WheelEvent(
                'wheel', {'bubbles': true, 'cancelable': true, clientX, clientY, deltaY, 'deltaMode': 0}
            ));
        },

        // Fingers on a touch screen, each with a path of its own: they go down one after another, move a step at a
        // time, and lift. A finger is a pointer that exists only while it touches: it never hovers, the element it
        // went down on has it until it lifts, and then it leaves the element.
        'swipe': (target, ...paths) => {
            const fingers = paths.map((path, index) => [path, {'pointerId': 20 + index, 'pointerType': 'touch', 'isPrimary': index === 0}]);
            for (const [path, finger] of fingers) {
                pointer(target, 'pointerdown', path[0], {...finger, 'button': 0, 'buttons': 1});
            }
            for (let step = 1; step < paths[0].length; step++) {
                for (const [path, finger] of fingers) {
                    pointer(target, 'pointermove', path[step], {...finger, 'button': -1, 'buttons': 1});
                }
            }
            for (const [path, finger] of fingers) {
                pointer(target, 'pointerup', path.at(-1), {...finger, 'button': 0, 'buttons': 0});
                pointer(target, 'pointerout', path.at(-1), {...finger, 'button': -1, 'buttons': 0});
                pointer(target, 'pointerleave', path.at(-1), {...finger, 'button': -1, 'buttons': 0, 'bubbles': false});
            }
            page.captured.length = 0;
        }
    };
    function pointer(target, type, [clientX, clientY], init) {
        target.dispatchEvent(new window.PointerEvent(type, {'bubbles': true, 'cancelable': true, clientX, clientY, ...init}));
    }

    // Animation frames wait for the test
    window.requestAnimationFrame = (callback) => {
        frames.push(callback);
    };

    // The screen
    window.matchMedia = (query) => {
        page.queries.push(query);
        return {'matches': narrow};
    };
    const bounds = () => ({'left': 0, 'top': 0, 'width': page.size[0], 'height': page.size[1]});
    Object.defineProperty(view, 'clientWidth', {'get': () => page.size[0]});
    Object.defineProperty(view, 'clientHeight', {'get': () => page.size[1]});
    view.getBoundingClientRect = bounds;
    document.getElementById('crank').getBoundingClientRect = () => ({'left': 100, 'top': 700, 'width': 80, 'height': 80});

    // Canvas drawing: only the text is kept
    const nothing = () => null;
    window.HTMLCanvasElement.prototype.getContext = () => ({
        'arc': nothing,
        'beginPath': nothing,
        'fill': nothing,
        'fillText': (text) => page.text.push(text),
        'lineTo': nothing,
        'moveTo': nothing,
        'restore': nothing,
        'rotate': nothing,
        'save': nothing,
        'stroke': nothing,
        'strokeText': nothing,
        'translate': nothing
    });

    // Dialogs and pointer capture
    window.HTMLDialogElement.prototype.showModal = function showModal() {
        this.open = true;
    };
    window.HTMLDialogElement.prototype.close = function close() {
        this.open = false;
        this.dispatchEvent(new window.Event('close'));
    };
    window.Element.prototype.setPointerCapture = (pointerId) => {
        page.captured.push(pointerId);
    };
    window.Element.prototype.releasePointerCapture = (pointerId) => {
        page.captured.splice(page.captured.indexOf(pointerId), 1);
    };

    return page;
}
