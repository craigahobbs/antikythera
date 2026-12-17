# CLAUDE.md

Notes for coding agents working in this repository.

## javascript-build

This is a [javascript-build](https://github.com/craigahobbs/javascript-build#readme) package. Read the javascript-build skill before running tests, lint, or coverage, changing the Makefile, adding or upgrading a dependency, optimizing or simplifying code, or preparing a release: [`../javascript-build/SKILL.md`](../javascript-build/SKILL.md) if that file exists, otherwise [https://raw.githubusercontent.com/craigahobbs/javascript-build/main/SKILL.md](https://raw.githubusercontent.com/craigahobbs/javascript-build/main/SKILL.md).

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

`research/` is a [python-build](https://github.com/craigahobbs/python-build#readme) package with its own Makefile. Read the python-build skill before running its tests, lint or coverage, changing its Makefile or `pyproject.toml`, adding or upgrading a dependency, optimizing or simplifying its code, or preparing a release: [`../python-build/SKILL.md`](../python-build/SKILL.md) if that file exists, otherwise [https://raw.githubusercontent.com/craigahobbs/python-build/main/SKILL.md](https://raw.githubusercontent.com/craigahobbs/python-build/main/SKILL.md). Run its make targets from `research/`.

Local Makefile overrides (`research/Makefile`):

- `PYTHON_IMAGES_EXCLUDE` — `python:3.11` (numpy 2.5 requires Python 3.12 or later)
- `PYLINT_ARGS` — disables `invalid-name` and the missing-docstring checks (the programs use the notation of the gear tables), and lets pylint load `manifold3d`

Keep its dependencies to the minimum: no plotting, imaging or font libraries (pictures are written as SVG and PNG with the standard library; lettering comes from a committed glyph table).

## Responsible Maintenance

This project follows [Responsible Maintenance](https://craigahobbs.github.io/responsible-maintenance/): 100% unit test coverage, minimal total dependencies, pedantic static analysis, and no unused code. The javascript-build and python-build skills say how each is carried out here. After a meaningful code change, run their profile-guided optimization loop and then their simplification loop.

## Layout

- `lib/` — all the JavaScript. The mechanism as a library (`index.js` and what it exports): gear table, exact-ratio kinematics, pin-and-slot geometry, mean astronomy for setting the dials, dial readings, scenarios; no DOM, no three.js. And the application: `scene.js` (the three.js scene) and `app.js` (controls, readouts, scenarios, read-aloud). The application takes its window, its renderer and its voice loader as arguments and touches no globals, which is what lets it be tested. 100% test coverage is required for everything here.
- `test/` — `node --test` unit tests for `lib/`. `page.js` opens `static/app/index.html` in jsdom with a stand-in renderer for `testScene.js` and `testApp.js`, starts the application by running the page's own script (`startPage`), and has the hand (`drag`, `wheel`, `swipe`), which sends the events a browser sends. Test what a user does with those, not with made-up events. `testSite.js` checks the page's imports and the site's links against what `make site` publishes. There is no browser in the tests and none is to be added. Those tests cannot see the picture: after changing how something is drawn, look at it in a browser (`make run`).
- `static/` — the files published as they are:
  - `static/app/` — the application's page and style sheet only. There is no bundler: `index.html` has an import map for three.js and a few lines of script that make the WebGL renderer and start `lib/app.js`.
  - `static/paper/` — the site's landing page and documents, rendered by [MarkdownUp](https://github.com/craigahobbs/markdown-up#readme): `antikythera.md` (the layman's paper, the landing page), `reconstruction.md` (every inference and conjecture, for historians), `inscriptions.md` (the restored text), and `icon.svg`, the site's icon (the main drive wheel, in bronze - its PNGs beside it are rendered by `make icons`, javascript-build's `USE_ICONS`, after changing it). `reconstruction.md` contains `markdown-script` blocks; use the bare-script skill when editing them.
  - `static/downloads/` — the printable-parts zip linked from the paper.
- `research/` — the Python programs and their data files, described for a reader in `research/README.md` (keep it in step when a program, an output or a check changes; the root README only points to it). The package is `research/src/antikythera/`: `sim.py` (gear-train simulator), `layout.py` (layout solver), `parts.py` (STL generator) with `solid.py` (its geometry and assembly-check library) and `lettering.py` (letter outlines from the glyph table `dejavu_sans_bold.json`), `eclipse_marks.py`, `export_js.py`. Tests are in `research/src/tests/`; 100% line and branch coverage is required. `test_parts.py` is the design's gate: it builds the committed design, requires no problems, and plants faults that the checks must catch. Run the programs from `research/` as modules (`build/venv/system/bin/python3 -m antikythera.parts`).
  - `antikythera.export_js` writes `lib/gearData.js`, `lib/layoutData.js` and `research/errors_sampled.csv`; `antikythera.parts` writes the STL files to `build/parts/`, `research/print_manifest.csv` and `research/hardware.csv`, and with `--zip` the release zip, whose README is `research/parts_readme.md`. Do not edit those outputs by hand.
  - `gear_table.csv` gives every pitch diameter at a uniform 0.92 mm module. The sizes as printed are in `layout.csv` and `print_manifest.csv`; do not mix them up.
  - `antikythera.layout` writes the design (`layout.csv`, `layout_meta.json`, `layout.svg`) into the folder given by `--out`, the same on every machine but for the last digit of a number where math libraries differ (`test_design` compares within a tolerance; do not commit such a difference alone): behind the main wheel from the published arrangement (the facts in `BACK`, each with its source in the comment above it), in front of it from `FRONT_DESIGN`, which a search once found. Do not run it with `--search` into `research/`: the search is not reproducible across machines, and its output replaces the design. `static/paper/layout.png` is `layout.svg` rendered at 1.1 times its size; `static/paper/parts.png` is the three oblique views of `antikythera.parts --views` side by side at a height of 1000 pixels. Remake both when the design changes.
  - A change to `parts.py`, `solid.py` or `lettering.py` that is not meant to change the parts must leave every STL file byte-identical: hash `build/parts/` before and after.

## Rules

- Every claim keeps its evidence grade: S, R, P, I, C, E in `static/paper/reconstruction.md`; plain, `\[brackets\]` (scholars' restoration) and `*italics*` (this project's conjecture) in `static/paper/inscriptions.md`; `surviving`, `lost`, `model` for every gear, in the gear table and the app's colors. Keep them in agreement. Never upgrade a grade or change a marking without a source, and never present conjecture as surviving text.
- Section 9 of the reconstruction record logs mistakes found and fixed. Add to it when something is corrected; do not delete entries.
- The planetary gearing is the published Freeth et al. 2021 design. This project claims the restored text, the comparison in section 6 of the cover's day counts with the 2021 gearing (the observations underneath it are the 2016 edition's and are credited there), the printable design and the browser model. It does not claim new readings of the fragments.
- All code is fully tested, at 100% coverage: the JavaScript under javascript-build, the Python in `research/` under python-build.
- Generated files are regenerated, never edited by hand (see `research/` under Layout).
- User-facing text is written for a general reader, in American English.
- `TODO.md` holds the next work only. The project's limits (nothing has been printed, the open frame, conjectured text, what the checks and tests cannot see) are not tasks: state them where a reader meets them, in the README, the papers and `research/parts_readme.md`, and be honest about them wherever they come up.

## Validating the design against the literature

Do this when asked to review the design, and again whenever the layout, the gear table or a claim in the papers changes. The question is always the same: does the design agree with what has been published about the fragments, and where it does not, is the difference stated? The current answer is the subsection "Agreement with the Published Measurements" in section 7 of `static/paper/reconstruction.md`; the review of December 2026 produced it. Update it, do not start a second one.

1. **Say what the design does, from the files, at original scale.** Divide printed sizes by the scale in `research/layout_meta.json`. Take axle positions from `layout_meta.json`, pitch radii and mesh distances from `antikythera.layout` (`rp`, `cd`; the measured radii it starts from are `R_S8`), layers from `layout.csv`, dial geometry from `layout_meta.json`. Do not describe the design from memory or from the papers: the papers are what is being checked. Where two programs hold the same quantity (a pin distance in `sim.py` and in the parts, a spiral's start in `parts.py` and in `lib/scene.js`), compare them: the model that is tested must be the model that is built.
2. **Know what the programs chose.** Behind the main wheel `layout.py` builds the published arrangement from the facts in `BACK` (directions, the two lengths on the center line, the small dials' places) and the mesh distances; every other position follows from those. Check each fact against its source, and remember what the program still chooses: a module floor enlarges fine-toothed gears beyond the scale, the spiral dials are sized so that their scales do not overlap, and the stacking is the program's. In front of the main wheel the positions were found by search. Each such choice is a deviation to compare, not evidence.
3. **Get the published numbers from the primary sources, quoted.** Tooth counts, radii, axle distances, dial dimensions, stacking order, inscription readings. Give author, year and table, figure or page for each. Never supply a number from memory; write "not found" when a source cannot be read. Where authors disagree, report both. Source lookups can be delegated to subagents, one per source, with a brief that demands verbatim quotes and "not found". The dials are described from the back and the gears mostly from the front: record which, for every direction. For the text, compare `static/paper/inscriptions.md` with the edition's translation line by line: what survives, what the editors restore, which readings they mark doubtful.
4. **Compare, part by part.** For each surviving part: published value, design value, difference, and the cause (search, module floor, engineering choice, error). A difference with no stated cause is an error until explained.
5. **Check every inference again, independently.** Recompute the result without the project's programs (by hand or a few lines of arithmetic). Then judge its strength: what else would give the same agreement (the real sky often does), what the inference rests on that is itself uncertain (a doubtful reading, a restored number), and what would show it wrong. An agreement that any correct theory would produce is not evidence about the machine. Before calling a result this project's own, look for it in the commentary of the sources: the editors have usually done the sum.
6. **Write down the outcome where a reader meets it.** Deviations and their causes go in `static/paper/reconstruction.md` (and in the paper and `research/parts_readme.md` where a builder or a general reader would be misled without them). Corrections go in section 9. Grades change only with a source; an inference found weak is restated as weak, not deleted.

Sources that could be read in full in December 2026 (reference list in section 11 of the record):

- Price 1974, *Gears from the Greeks*: the only published account of where axles c, d, e, f, h, i and l stand (stated distances pp. 15-16 and Table 3; directions pp. 30-45; undimensioned plans Figs. 29-31). `https://gwern.net/doc/history/1974-desollaprice.pdf`
- Freeth et al. 2006, Supplementary Information: measured gear radii (p. 15). `https://static-content.springer.com/esm/art%3A10.1038%2Fnature05357/MediaObjects/41586_2006_BFnature05357_MOESM1_ESM.pdf`
- Freeth et al. 2008, Supplementary Notes: back dials. `https://archive.nyu.edu/bitstream/2451/60882/2/Freeth_Jones_Steele_Bitsakis_2008_supplementary.pdf`
- *Almagest* 7.1 (2016), the edition: general preface section 1.5 (measured distances, dial and plate sizes), front dial, back dials, back cover, front cover with translation and commentary. `https://archive.nyu.edu/jspui/bitstream/2451/71597/2/IAM%20Almagest%207.1%202016%20Complete.pdf`
- Iversen and Jones 2019. `https://archive.nyu.edu/bitstream/2451/48012/2/Iversen%20and%20Jones%202019%20BPI%20AHES.pdf`
- Freeth et al. 2021 and its Supplementary Information (Tables S8, S9; Fig. S20). `https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7955085/`
- Not readable then: Efstathiou et al. 2012 (*Mechanism and Machine Theory* 52), which reports axle distances measured on the X-ray data, and the online appendices of Anastasiou et al. 2014. If either becomes readable, it supersedes Price for the positions.

## Conventions

- Angles in `lib/` are clockwise degrees seen from the front of the mechanism, with Aries at the top of the zodiac dial. In the three.js scene, `rotation.z` is the negative of that.
- Rates are exact fractions in turns per year; the main wheel b1 is +1.
