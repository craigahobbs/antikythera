// The published site, checked without a browser: what the page's script imports, where every link leads, and the
// two style rules that touch dragging depends on. These are the parts of "it works in a browser" that the
// application's own tests cannot reach, because they are decided by the page, the Makefile and the style sheet.

import {PAGE_URL, importAddress, siteModules} from './page.js';
import {existsSync, readFileSync} from 'node:fs';
import {strict as assert} from 'node:assert';
import test from 'node:test';


// The site's folders and where "make site" fills them from, the longest address first
const SITE = [
    ['/antikythera/app/', 'static/app/'],
    ['/antikythera/doc/', 'build/doc/'],
    ['/antikythera/downloads/', 'static/downloads/'],
    ['/antikythera/lib/', 'lib/'],
    ['/antikythera/picovox/', 'node_modules/picovox/'],
    ['/antikythera/research/', 'research/'],
    ['/antikythera/three/', 'node_modules/three/'],
    ['/antikythera/', 'static/paper/']
];
const ROOT = new URL('../', import.meta.url);
const read = (path) => readFileSync(new URL(path, ROOT), 'utf-8');


// The file in this repository that the site serves at an address
function sourceOf(address) {
    const {pathname} = new URL(address);
    const [folder, source] = SITE.find(([prefix]) => pathname.startsWith(prefix));
    return source + pathname.slice(folder.length);
}


// What a module imports: "import ... from", "export ... from", "import '...'" and "import('...')"
function importsOf(text) {
    return [
        ...text.matchAll(/^\s*(?:import|export)\b[^'"`;]*?\bfrom\s*['"](?<specifier>[^'"]+)['"]/gmu),
        ...text.matchAll(/^\s*import\s*['"](?<specifier>[^'"]+)['"]/gmu),
        ...text.matchAll(/\bimport\(\s*['"](?<specifier>[^'"]+)['"]\s*\)/gu)
    ].map((match) => match.groups.specifier);
}


test('importAddress', () => {
    const imports = {'three': '../three/build/three.module.js', 'three/addons/': '../three/examples/jsm/'};
    const from = 'https://craigahobbs.github.io/antikythera/lib/scene.js';
    assert.equal(importAddress(imports, from, 'three'), 'https://craigahobbs.github.io/antikythera/three/build/three.module.js');
    assert.equal(
        importAddress(imports, from, 'three/addons/controls/OrbitControls.js'),
        'https://craigahobbs.github.io/antikythera/three/examples/jsm/controls/OrbitControls.js'
    );
    assert.equal(importAddress(imports, from, './app.js'), 'https://craigahobbs.github.io/antikythera/lib/app.js');
    assert.equal(importAddress(imports, from, '../picovox/lib/index.js'), 'https://craigahobbs.github.io/antikythera/picovox/lib/index.js');
    assert.equal(importAddress(imports, from, '/antikythera/lib/app.js'), 'https://craigahobbs.github.io/antikythera/lib/app.js');

    // A browser refuses a bare name that the import map does not give, where Node would look in node_modules
    assert.throws(() => importAddress(imports, from, 'three/webgpu'), {'message': '"three/webgpu" is not in the page\'s import map'});
    assert.throws(() => importAddress(imports, from, 'jsdom'), {'message': '"jsdom" is not in the page\'s import map'});
});


test('the page loads only what the site publishes, and it is what the tests load', () => {
    const page = read('static/app/index.html');
    const {imports} = JSON.parse(page.match(/<script type="importmap">(?<json>.*?)<\/script>/su).groups.json);
    const makefile = read('Makefile');

    // Follow the imports from the page's script, as a browser does
    const sources = new Map();
    const named = new Map();
    const {script} = page.match(/<script type="module">(?<script>.*?)<\/script>/su).groups;
    const waiting = importsOf(script).map((specifier) => [PAGE_URL, specifier]);
    while (waiting.length > 0) {
        const [from, specifier] = waiting.pop();
        const address = importAddress(imports, from, specifier);
        named.set(specifier, address);
        if (!sources.has(address)) {
            const source = sourceOf(address);
            sources.set(address, source);
            assert.ok(existsSync(new URL(source, ROOT)), `${sourceOf(from)} imports ${specifier}: there is no ${source}`);

            // The site gets lib/ whole, and from node_modules only what the Makefile's site target copies: the file
            // itself, or a folder it is in
            const folders = source.split('/').map((_part, index, parts) => parts.slice(0, index + 1).join('/'));
            assert.ok(
                source.startsWith('lib/') || folders.some((path) => makefile.includes(` ${path} `)),
                `${sourceOf(from)} imports ${specifier}: "make site" does not copy ${source}`
            );
            waiting.push(...importsOf(read(source)).map((next) => [address, next]));
        }
    }
    const loaded = [...sources.values()].sort();
    assert.deepEqual(loaded.filter((source) => !source.startsWith('node_modules/picovox/')), [
        'lib/app.js', 'lib/astro.js', 'lib/dials.js', 'lib/gearData.js', 'lib/gears.js', 'lib/index.js', 'lib/layout.js',
        'lib/layoutData.js', 'lib/mechanism.js', 'lib/scenarios.js', 'lib/scene.js',
        'node_modules/three/build/three.core.js', 'node_modules/three/build/three.module.js',
        'node_modules/three/examples/jsm/controls/OrbitControls.js'
    ]);
    assert.ok(loaded.includes('node_modules/picovox/lib/index.js'));

    // Every name that Node finds in node_modules is, on the site, the same file: the tests ran what a browser runs
    const bare = [...named].filter(([specifier]) => !(/^\.{0,2}\//u).test(specifier));
    assert.deepEqual(bare.map(([specifier]) => specifier).sort(), ['three', 'three/addons/controls/OrbitControls.js']);
    for (const [specifier, address] of bare) {
        assert.equal(import.meta.resolve(specifier), new URL(sourceOf(address), ROOT).href);
    }

    // And so are the modules that the tests hand to the page's script in place of the site's
    for (const [pathname, specifier] of Object.entries(siteModules)) {
        const address = new URL(pathname, PAGE_URL).href;
        assert.ok(sources.has(address), address);
        assert.equal(import.meta.resolve(specifier), new URL(sourceOf(address), ROOT).href);
    }
});


test('every link on the site leads to something the site publishes', () => {
    const links = [];
    const page = read('static/app/index.html');
    for (const match of page.matchAll(/\b(?:href|src)="(?<link>[^"]+)"/gu)) {
        links.push([PAGE_URL, match.groups.link]);
    }
    for (const name of ['antikythera.md', 'reconstruction.md', 'inscriptions.md']) {
        const from = new URL(`../${name}`, PAGE_URL).href;
        const paper = read(`static/paper/${name}`);
        for (const match of paper.matchAll(/\]\((?<link>[^)\s]+)\)|systemFetch\('(?<fetched>[^']+)'\)/gu)) {
            links.push([from, match.groups.link ?? match.groups.fetched]);
        }
    }

    // A link to another paper is "#url=" and its name: the papers are shown by the one page at the root
    const checked = [];
    for (const [from, link] of links) {
        const address = new URL(link.replace('#url=', ''), from);
        if (address.origin === new URL(PAGE_URL).origin && address.pathname !== new URL(from).pathname) {
            // A link to a folder is served that folder's index.html, or nothing
            const source = sourceOf(address.href).replace(/\/$/u, '/index.html');
            checked.push(source);
            assert.ok(
                source.startsWith('build/doc/') || existsSync(new URL(source, ROOT)),
                `${sourceOf(from)} links to ${link}: there is no ${source}`
            );
        }
    }
    const count = (pattern) => checked.filter((source) => pattern.test(source)).length;
    assert.ok(count(/^static\/downloads\/antikythera-parts-v[0-9.]+\.zip$/u) >= 4);
    assert.ok(count(/^static\/app\/index\.html$/u) >= 3);
    assert.ok(count(/^static\/paper\/reconstruction\.md$/u) >= 4);
    assert.ok(count(/^research\//u) >= 6);
    assert.ok(checked.includes('research/README.md'));
    assert.ok(count(/\.png$/u) >= 4);
    assert.ok(checked.includes('static/app/app.css'));
});


test('the view and the crank keep a finger\'s drag for themselves', () => {
    // Without this rule a browser takes a drag on a touch screen as scrolling and cancels the pointer after the first
    // few pixels. No test with made-up events can see that, so the rule itself is required.
    const style = read('static/app/app.css');
    for (const selector of ['#view', '#crank']) {
        const [, rule] = style.match(new RegExp(`^${selector} \\{(?<rule>[^}]*)\\}`, 'mu'));
        assert.match(rule, /\btouch-action: none;/u, selector);
    }
});
