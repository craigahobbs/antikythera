# CLAUDE.md

Notes for coding agents working in this repository.

## javascript-build

This is a [javascript-build](https://github.com/craigahobbs/javascript-build#readme) package. Read the javascript-build skill before running tests, lint, coverage, or changing the Makefile: [`../javascript-build/SKILL.md`](../javascript-build/SKILL.md) if that file exists, otherwise [https://raw.githubusercontent.com/craigahobbs/javascript-build/main/SKILL.md](https://raw.githubusercontent.com/craigahobbs/javascript-build/main/SKILL.md).

Local Makefile overrides:

- `GHPAGES_SRC` — `build/site/`
- `USE_JSDOM` — the application's tests run in a jsdom page
- `commit` also depends on `research` and `site`; `clean` and `superclean` also clean `research/`

Package-specific targets:

- `make research` — `make commit` in `research/` (see python-build below)
- `make parts` — build the printable parts into `build/parts/` with the design checks; `PARTS_ARGS` adds arguments
- `make site` — assemble the deployable static site into `build/site/` (used by gh-pages)
- `make run` — `make site` then `python3 -m http.server --directory build/site`

## python-build

`research/` is a [python-build](https://github.com/craigahobbs/python-build#readme) package with its own Makefile. Read the python-build skill before running its tests, lint or coverage, or changing its Makefile or `pyproject.toml`: [`../python-build/SKILL.md`](../python-build/SKILL.md) if that file exists, otherwise [https://raw.githubusercontent.com/craigahobbs/python-build/main/SKILL.md](https://raw.githubusercontent.com/craigahobbs/python-build/main/SKILL.md). Run its make targets from `research/`.

Local Makefile overrides (`research/Makefile`):

- `PYLINT_ARGS` — disables `invalid-name` and the missing-docstring checks (the programs use the notation of the gear tables), and lets pylint load `manifold3d`

Keep its dependencies to the minimum: no plotting, imaging or font libraries (pictures are written as SVG and PNG with the standard library; lettering comes from a committed glyph table).

## Layout

- `lib/` — all the JavaScript. The mechanism as a library (`index.js` and what it exports): gear table, exact-ratio kinematics, pin-and-slot geometry, mean astronomy for setting the dials, dial readings, scenarios; no DOM, no three.js. And the application: `scene.js` (the three.js scene) and `app.js` (controls, readouts, scenarios, read-aloud). The application takes its window, its renderer and its voice loader as arguments and touches no globals, which is what lets it be tested. 100% test coverage is required for everything here.
- `test/` — `node --test` unit tests for `lib/`. `page.js` opens `static/app/index.html` in jsdom with a stand-in renderer for `testScene.js` and `testApp.js`, starts the application by running the page's own script (`startPage`), and has the hand (`drag`, `wheel`, `swipe`), which sends the events a browser sends. Test what a user does with those, not with made-up events. `testSite.js` checks the page's imports and the site's links against what `make site` publishes. There is no browser in the tests and none is to be added. Those tests cannot see the picture: after changing how something is drawn, look at it in a browser (`make run`).
- `static/` — the files published as they are:
  - `static/app/` — the application's page and style sheet only. There is no bundler: `index.html` has an import map for three.js and a few lines of script that make the WebGL renderer and start `lib/app.js`.
  - `static/paper/` — the site's landing page and documents, rendered by [MarkdownUp](https://github.com/craigahobbs/markdown-up#readme): `antikythera.md` (the layman's paper, the landing page), `reconstruction.md` (every inference and conjecture, for historians), `inscriptions.md` (the restored text). `reconstruction.md` contains `markdown-script` blocks; use the bare-script skill when editing them.
  - `static/downloads/` — the printable-parts zip linked from the paper.
- `research/` — the Python programs and their data files. The package is `research/src/antikythera/`: `sim.py` (gear-train simulator), `layout.py` (layout solver), `parts.py` (STL generator) with `solid.py` (its geometry and assembly-check library) and `lettering.py` (letter outlines from the glyph table `dejavu_sans_bold.json`), `eclipse_marks.py`, `export_js.py`. Tests are in `research/src/tests/`; 100% line and branch coverage is required. `test_parts.py` is the design's gate: it builds the committed design, requires no problems, and plants faults that the checks must catch. Run the programs from `research/` as modules (`build/venv/system/bin/python3 -m antikythera.parts`).
  - `antikythera.export_js` writes `lib/gearData.js`, `lib/layoutData.js` and `research/errors_sampled.csv`; `antikythera.parts` writes the STL files to `build/parts/`, `research/print_manifest.csv` and `research/hardware.csv`, and with `--zip` the release zip, whose README is `research/parts_readme.md`. Do not edit those outputs by hand.
  - `gear_table.csv` gives every pitch diameter at a uniform 0.92 mm module. The sizes as printed are in `layout.csv` and `print_manifest.csv`; do not mix them up.
  - Do not run `antikythera.layout` into `research/`: its search is not reproducible across machines, and writing its output there replaces the design (`layout.csv`, `layout_meta.json`).
  - A change to `parts.py`, `solid.py` or `lettering.py` that is not meant to change the parts must leave every STL file byte-identical: hash `build/parts/` before and after.

## Rules

- Every claim keeps its evidence grade: S, R, P, I, C, E in `static/paper/reconstruction.md`; plain, `\[brackets\]` (scholars' restoration) and `*italics*` (this project's conjecture) in `static/paper/inscriptions.md`; `surviving`, `lost`, `model` for every gear, in the gear table and the app's colors. Keep them in agreement. Never upgrade a grade or change a marking without a source, and never present conjecture as surviving text.
- Section 9 of the reconstruction record logs mistakes found and fixed. Add to it when something is corrected; do not delete entries.
- The planetary gearing is the published Freeth et al. 2021 design. This project claims the restored text, the inferences in section 6, the printable design and the browser model. It does not claim new readings of the fragments.
- All code is fully tested, at 100% coverage: the JavaScript under javascript-build, the Python in `research/` under python-build.
- Generated files are regenerated, never edited by hand (see `research/` under Layout).
- User-facing text is written for a general reader, in American English.
- `TODO.md` holds the next work only. The project's limits (nothing has been printed, the open frame, conjectured text, what the checks and tests cannot see) are not tasks: state them where a reader meets them, in the README, the papers and `research/parts_readme.md`, and be honest about them wherever they come up.

## Conventions

- Angles in `lib/` are clockwise degrees seen from the front of the mechanism, with Aries at the top of the zodiac dial. In the three.js scene, `rotation.z` is the negative of that.
- Rates are exact fractions in turns per year; the main wheel b1 is +1.
