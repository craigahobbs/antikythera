# The research programs

These are the Python programs and data files behind the
[Antikythera mechanism reconstruction](https://craigahobbs.github.io/antikythera/): the gear
table, the positions of the gears, the printable parts and the checks on all three. The
[reconstruction record](https://craigahobbs.github.io/antikythera/#url=reconstruction.md) says
what each result rests on. This page says what is in the folder and how to run it.

Nothing made here has been printed. The programs check shapes and ratios; they cannot check
friction or fit on a real printer.


## The programs

The package is `src/antikythera/`. Run each program from this folder, as a module.

| Program | What it does | What it writes |
|---|---|---|
| `antikythera.sim` | Holds the table of all 69 gears. Works out every axle's exact rate from the tooth counts, checks each dial against its period, and compares the pointers with a modern ephemeris over 36 years | `gear_table.csv`, `errors.csv`, and a report |
| `antikythera.layout` | Places every gear: behind the main wheel as published for the fragments, in front of it in an arrangement found once by a search and kept in the program. Checks that no gear, axle or pillar runs into another | `layout.csv`, `layout_meta.json` and the drawing `layout.svg`, into the folder given by `--out` |
| `antikythera.parts` | Draws every printable part from the layout, assembles the machine, and runs the design checks. It exits with an error if any check fails | STL files in `../build/parts/`, `print_manifest.csv`, `hardware.csv`, and a report. With `--views`, pictures of the assembly. With `--zip`, the release zip |
| `antikythera.export_js` | Hands the gear table and the layout to the browser model | `../lib/gearData.js`, `../lib/layoutData.js`, `errors_sampled.csv` |
| `antikythera.eclipse_marks` | Works out the 49 eclipse marks of the eclipse dial and checks them against the published scheme | A report, with the table used on the inscriptions page |

`solid.py` is the geometry library the parts program is built on: solids, the moving assembly,
the collision check and the pictures. `lettering.py` makes letter outlines for the dials from the
glyph table `dejavu_sans_bold.json` (DejaVu Sans Bold; its license is `LICENSE_DEJAVU`).

~~~
make commit                                                # tests, lint and coverage; installs what is needed
build/venv/system/bin/python3 -m antikythera.sim
build/venv/system/bin/python3 -m antikythera.layout --out /tmp/layout
build/venv/system/bin/python3 -m antikythera.parts
build/venv/system/bin/python3 -m antikythera.export_js
build/venv/system/bin/python3 -m antikythera.eclipse_marks
~~~

The programs need `numpy`, `shapely`, `trimesh`, `mapbox-earcut`, `manifold3d` and `ephem`.
`make commit` installs them in `build/venv/`. Each program explains itself with `--help`.


## The data files

All of these are written by the programs. Regenerate them; do not edit them by hand.

| File | Written by | What it holds |
|---|---|---|
| `gear_table.csv` | `sim` | Every gear: teeth, axle, what drives it, its exact rate, its source (surviving, lost or proposed) |
| `errors.csv` | `sim` | Each pointer's error against the modern sky, every two days for 36 years |
| `errors_sampled.csv` | `export_js` | The same, thinned for the chart in the reconstruction record |
| `layout.csv` | `layout` | Every gear's layer, tooth size and position as printed |
| `layout_meta.json` | `layout` | Axle positions, dial sizes and starting points, plate size, pillars |
| `print_manifest.csv` | `parts` | Every printable part: quantity, size, layer, axle and how it is used |
| `hardware.csv` | `parts` | Every steel pin and screw, with its length and where it goes |

`parts_readme.md` is written by hand. It is the README packed into the parts zip.

Two things are easy to get wrong:

- `gear_table.csv` gives every pitch diameter at one tooth size, 0.92 mm. The sizes as printed
  are in `layout.csv` and `print_manifest.csv`.
- `antikythera.layout` run as shown writes the committed design again, the same on any computer.
  With `--search` it looks for a new arrangement of the gears in front of the main wheel, which
  comes out differently on different computers. Never write a search's result into this folder
  unless you mean to replace the design: the parts, the browser model's data and the zip would
  all have to be made again and rechecked.


## The tests

`make commit` runs the unit tests in `src/tests/`, lint, and coverage, which must be 100 percent
of lines and branches. This folder is a
[python-build](https://github.com/craigahobbs/python-build#readme) package.

The tests are also the design's gate. `test_parts.py` builds every part from the committed
layout and requires that the checks find nothing wrong:

- every part is one closed solid, fits the print bed and has a flat face to print on;
- every pair of meshing gears turns through a tooth without overlap, as designed and again as a
  printer might make it (every tooth surface 0.075 mm fat, the axles 0.1 mm close);
- every pair always has a tooth in mesh, and its axles stand the distance apart its teeth need;
- every axle turns at the rate in the gear table;
- the assembled machine, moved to 120 positions over 76 years, never has two pieces in the same
  place (a piece that only turns in place, or rides on one that does, stays within rings about
  its axis; a pair of pieces that those rings keep apart can never collide, and every other pair
  is tested in all 120 positions);
- the two spiral dials do not run into each other, and each small dial fits inside its spiral.

Then it plants faults in a copy of the design (an axle moved, teeth too fat or too thin, a hole
too wide, a wrong gear ratio, a print bed too small, a dial too large) and requires the checks to
report each one. A check that cannot fail proves nothing.


## Making a release of the parts

~~~
build/venv/system/bin/python3 -m antikythera.parts --zip ../static/downloads/antikythera-parts-v0.5.zip
~~~

The zip holds the STL files, the two lists, pictures of the assembly, `parts_readme.md` as its
README, and these programs. From the project's root, `make parts` does the same, with the
arguments given in `PARTS_ARGS`.

A change to the parts program that is not meant to change the parts must leave every STL file
exactly as it was. Compare checksums of `../build/parts/` before and after.
