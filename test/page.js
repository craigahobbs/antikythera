// A page and a renderer for testing the application without a browser. jsdom supplies the page of
// static/app/index.html. What jsdom lacks is added here, each as plainly as the tests allow: canvas text
// is recorded and not drawn, the size of the view is set by the test, and animation frames run
// when the test asks for them.

import {JSDOM} from 'jsdom';
import {readFileSync} from 'node:fs';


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
 *     height, which the test may change), "text" (every string drawn on a canvas), "captured" (the pointers now captured)
 *     and "frame", a function that runs the next animation frame at a time in milliseconds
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
        'frame': (time) => {
            const [callback] = frames.splice(0, 1);
            callback(time);
        }
    };

    // Animation frames wait for the test
    window.requestAnimationFrame = (callback) => {
        frames.push(callback);
    };

    // The screen
    window.matchMedia = () => ({'matches': narrow});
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
