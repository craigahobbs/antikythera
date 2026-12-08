# TODO

## Known gaps (be honest about these anywhere they come up)

- The parts zip (static/downloads/antikythera-parts-v0.4.zip) is the whole machine, 172 parts, and none of it has been printed. It is checked for shape only: closed solids, tooth sweeps (as designed, and with every tooth surface 0.075 mm fat and axles 0.1 mm close), contact ratios, axle distances and rates, a 120-position collision check of the moving assembly, and gears held on their axles. The tolerance figures are this project's estimate of what a tuned home printer holds, not a measurement. Not checked: friction, real printer fits, tooth strength (the crown gear's teeth are 0.9 mm at the tip and the 12-tooth pinion p2 has 0.24 mm tips), the assembly order in research/parts_readme.md, and the bevel pair b0/mp1 (simplified teeth, left out of the collision check). Biggest risks: the eight nested center tubes, the long thin tube 2, the crown gear's thin teeth, the spiral pointers crossing tile seams. The wider tooth clearance of release 0.4 means more play in the pointers (not measured).
- The printed design is an open frame. No case, doors, cover plates or star calendar plates, and the dial lettering is simplified (numbers and English names).
- The app's code is unit tested in jsdom with a stand-in renderer (100% coverage), which cannot see the picture. The picture was checked in headless Chrome via screenshots, and Craig has tried dragging and the read-aloud in a browser by hand; both work. No automated test runs the app in a real browser. The phone layout is usable but cramped.
- The lunar back-plate paragraphs in static/paper/inscriptions.md are still this project's filler (T10). Only their letter groups follow a rule (research/src/antikythera/eclipse_marks.py).
- The gear_table.csv pitch diameters are at a uniform 0.92 mm module; printed sizes are in print_manifest.csv and layout.csv. Don't mix them up.
- The layout search in research/src/antikythera/layout.py does not give the same answer on every machine. Run with the README's arguments on macOS with Python 3.14, it finds a different collision-free arrangement from the committed one. The committed layout.csv, layout_meta.json and lib/layoutData.js come from the original cloud run, and print_manifest.csv, hardware.csv and the parts zip are built on them. Rerunning the layout replaces the design, so don't do it by accident.

## Next work, in rough priority

1. Print the two fit tests (holes, then the h2/i1 mesh test), then one gear train on the main plate, then the crown gear and tube 2; record what binds. Friction is the main open risk for the whole design.
2. Build one. Correct the parts and the assembly order in research/parts_readme.md from what is learned, and log the corrections in section 9.
3. A test that runs the app in a real browser, so that passing tests mean it works there. Then the phone layout.
4. A case, and dial lettering closer to the original.
