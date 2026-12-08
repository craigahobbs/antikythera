# CLAUDE.md

Notes for coding agents working in this repository.

## javascript-build

This is a [javascript-build](https://github.com/craigahobbs/javascript-build#readme) package. Read the javascript-build skill before running tests, lint, coverage, or changing the Makefile: [`../javascript-build/SKILL.md`](../javascript-build/SKILL.md) if that file exists, otherwise [https://raw.githubusercontent.com/craigahobbs/javascript-build/main/SKILL.md](https://raw.githubusercontent.com/craigahobbs/javascript-build/main/SKILL.md).

Local Makefile overrides:

- `GHPAGES_SRC` — `build/site/`
- `USE_JSDOM` — the application's tests run in a jsdom page
- `commit` also depends on `site`

Package-specific targets:

- `make site` — assemble the deployable static site into `build/site/` (used by gh-pages)
- `make run` — `make site` then `python3 -m http.server --directory build/site`

## Layout

- `lib/` — all the JavaScript. The mechanism as a library (`index.js` and what it exports): gear table, exact-ratio kinematics, pin-and-slot geometry, mean astronomy for setting the dials, dial readings, scenarios; no DOM, no three.js. And the application: `scene.js` (the three.js scene) and `app.js` (controls, readouts, scenarios, read-aloud). The application takes its window, its renderer and its voice loader as arguments and touches no globals, which is what lets it be tested. 100% test coverage is required for everything here.
- `test/` — `node --test` unit tests for `lib/`. `page.js` opens `app/index.html` in jsdom with a stand-in renderer for `testScene.js` and `testApp.js`. Those tests cannot see the picture: after changing how something is drawn, look at it in a browser (`make run`).
- `app/` — the application's page and style sheet only. There is no bundler: `app/index.html` has an import map for three.js and a few lines of script that make the WebGL renderer and start `lib/app.js`.
- `paper/` — the site's landing page and documents, rendered by [MarkdownUp](https://github.com/craigahobbs/markdown-up#readme): `antikythera.md` (the layman's paper, the landing page), `reconstruction.md` (every inference and conjecture, for historians), `inscriptions.md` (the restored text). `reconstruction.md` contains `markdown-script` blocks; use the bare-script skill when editing them.
- `research/` — the Python simulator, layout solver and STL generator, and their outputs. `export_js.py` writes `lib/gearData.js`, `lib/layoutData.js` and `research/errors_sampled.csv`; do not edit those by hand. `antikythera_parts.py` (run from `research/`) writes the STL files to `build/parts/`, `research/print_manifest.csv` and `research/hardware.csv`, and with `--zip` the release zip, whose README is `research/parts_readme.md`; `antikythera_solid.py` is its geometry and assembly-check library. Do not rerun `antikythera_layout.py`: its search is not reproducible across machines and rerunning it replaces the design.
- `downloads/` — the printable-parts zip linked from the paper.

## Conventions

- Angles in `lib/` are clockwise degrees seen from the front of the mechanism, with Aries at the top of the zodiac dial. In the three.js scene, `rotation.z` is the negative of that.
- Rates are exact fractions in turns per year; the main wheel b1 is +1.
- Every gear carries an evidence grade (`surviving`, `lost`, `model`). Keep the grades in the gear table, the app's colors, and `paper/reconstruction.md` in agreement.
- Text in `paper/inscriptions.md` is marked three ways: plain (survives), `\[brackets\]` (scholars' restoration), `*italics*` (this project's conjecture). Do not change a marking without a source.
- User-facing text is written for a general reader, in American English.
