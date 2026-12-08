# Antikythera mechanism, printable parts, release 0.4

The whole machine at 1.85 times original size: every gear, the plates and dials, the pointers
and the crank. A print of this release is meant to be operated: turn the handle and read the
dials.

**Nothing in this release has been printed.** Every shape was checked by computer only (see
"What was checked"). Expect to adjust fits on your own printer, and expect that some parts will
need changes once someone builds one. If you build it, please report what binds.


## What is here

- `*.stl`: 172 different parts, 235 pieces in all. Each file lies the way it should print.
- `print_manifest.csv`: every part with its quantity, size, layer, axle, nozzle and a note on
  how it is used. Read the notes; they are the assembly instructions for each part.
- `hardware.csv`: every steel pin and screw, with its length and where it goes.
- `views/`: pictures of the assembled machine from the front, back and side, with and without
  the plates. Use them to see where things go.
- `layout.png`: where each gear sits, layer by layer.
- `source/`: the programs and data that made the parts.

The parts, by kind:

| Kind | Files | What they are |
|---|---|---|
| gear | 66 | All 69 gears. A few files hold two gears made as one piece, or a gear with its tube |
| sleeve, spacer, bushing, stud | 55 | What the gears turn on, and the rings that keep them in place |
| tube | 5 | The nest of tubes on the center axle that carries the front pointers |
| plate | 18 | The main plate, the back plate with its two spiral dials and the front dial plate, in tiles; the Strap and the Circular Plate that ride on the main wheel |
| frame | 5 | Posts and straps that hold the plates, the calendar ring's clips, the crank's bearing block |
| pointer | 15 | Seven front pointers, the Moon pointer, and the pointers of the five back dials |
| crank, dial, ball | 5 | The handle and its shaft, the Sun's small crank, the ring for the days of the year, the Moon-phase ball |
| test | 3 | Two fit tests, one of the holes and one of the teeth. Print them first |


## What you need

- A printer with a bed of at least 245 mm square. The largest parts are the calendar ring
  (244 mm), the plate that carries the outer planets' gears (242 mm) and the main wheel (241 mm).
- A 0.2 mm nozzle for the gears. The teeth are small (module 0.91 to 1.07 mm, and the thinnest
  tooth tip is 0.24 mm). A 0.4 mm nozzle is untested for the teeth. Everything else is drawn for
  a 0.4 mm nozzle.
- PLA or PETG, about 3.7 kg if everything is printed solid. Half of that is the plates, which
  can be printed with light infill.
- 3 mm steel rod: 37 pins, 1.5 m in all. Most are 10 to 85 mm long; the Moon's rod is 169 mm.
- 2 mm steel rod: 11 pins, 8 to 15 mm long.
- M3 screws: 38 of 10 mm and 62 of 6 mm. They cut their own thread in printed holes; no nuts.
- Glue for plastic, and paint for one half of the Moon ball.


## Print these first

1. `fit_test_board` and `fit_test_plug`. The board has one of every kind of hole in the
   machine. From its cut corner: a hole that should grip a 3 mm pin, a hole a 3 mm pin should
   turn in, a hole that should grip a 2 mm pin, a slot a 2 mm pin should slide along, a hexagon
   the plug's wide step should slide through, a hexagon its narrow step should push into and
   stay, and a round hole its round end should turn in. Adjust your slicer's hole and outline
   compensation until all seven are right. Every fit in the machine is one of these.
2. `fit_test_mesh` with `gear_h2_15t` and `gear_i1_60t`, a pair with teeth about as fine as
   any in the machine. Put
   one gear on each post and turn the large one all the way round. The small one should follow
   freely, with a little play between the teeth and no tight spot. The teeth leave room for
   every printed surface to come out 0.075 mm fat. If the pair is tight, your printer is
   outside that: reduce the outline (the slicer's XY size or horizontal expansion setting), and
   turn on its compensation for the first layer spreading ("elephant's foot"), which is the
   usual cause. Do not print the other gears until this pair runs.
3. One train of gears, for example `c1`, `c2`, `d1`, `d2`, with the main plate tiles they
   stand on. Check that they turn freely before printing 60 more.
4. `gear_a1_48t_crown` and the main wheel. The crown gear's teeth are the most delicate in the
   machine (0.9 mm thick at the tip).
5. `tube_2_mean_sun`, the hardest print: 114 mm tall and 6 mm across, printed standing.

Print gears flat, 0.1 mm layers. Sleeves marked "print lying down" lie on a flat of their
hexagon. A few parts have small overhangs (the `overhang_cm2` column of the manifest): the
sleeves with round ends, the crank shaft, the two bevel gears, the Moon cap and the two spiral
pointer hubs. They may need supports.


## How it goes together

This order is the designer's plan. Nobody has assembled one, so treat it as a guide.

1. **Main plate.** Join its six tiles with straps and screws. Press the pins of
   `hardware.csv` marked "pressed into the main plate" into their holes. Glue `fixed_tube`
   into the six-sided pocket on the front.
2. **Behind the main plate.** Stack each axle's gears on its sleeve in the order of the
   manifest's `layer` column: B1 is nearest the plate, B6 farthest. Spacers fill the gaps. The
   sleeves of axles D and M pass through the plate, and a gear pushes onto each from the
   front. On the axle of the big 223-tooth gear, two tubes run one inside the other: the
   stud with the two 50-tooth gears, one carrying a pin and one a slot, is the device that
   makes the Moon speed up and slow down.
3. **Back plate.** Screw the 12 back posts to the main plate, join the back plate's tiles,
   and screw it on. The round ends of five sleeves come through it. Push the three small
   pointers onto theirs, and a hub onto each of the other two. Slide a pointer bar through
   each hub and press a 2 mm pin into its tip so that the pin rides in the spiral groove.
4. **Front of the main plate.** Fit the gears of axles C and L, the two fixed gears on the
   fixed tube, and then the main wheel, which turns on the fixed tube. Press the pins marked
   "pressed into b1" into the main wheel first. The Moon's rod runs through the fixed tube
   from the 32-tooth gear at the back to the front of the machine.
5. **On the main wheel.** The gears for Mercury, Venus and the Moon's nodes; then the Strap
   on its four short pillars. Slide the center tubes on, smallest first. Tubes 4, 5 and 6 each
   have an arm with a slot. The arms of tubes 4 and 5 take the pins of Mercury and Venus.
6. **Circular Plate.** Fit its studs, sleeves and gears, then mount it on the four long
   pillars. The pin of the Sun's small crank goes in the slot of tube 6. Tubes 7, 8 and 9
   carry the last gears of Mars, Jupiter and Saturn.
7. **Front plate.** Screw the 56-tooth fixed gear's hub to the back of the front plate, then
   the plate to its four posts. Lay the calendar ring in its channel and screw on its clips.
8. **Pointers.** Push the seven pointers onto their tubes, longest tube last: Saturn,
   Jupiter, Mars, Sun, Venus, Mercury, and the two-ended pointer of the Moon's nodes. Then the
   small gear on the tip of tube 2, and the Moon cap on the Moon's rod.
9. **Crank.** Screw the bearing block to the edge of the main plate, pass the shaft through,
   and push the crown gear and the handle onto its ends.

Parts that push on and stay by friction (the gears `d1`, `f1`, `m1`, `x52`, `x64`, `su3`, and
the Sun's crank) should get a drop of glue once you know the machine runs.


## Setting and using it

Every pointer is held by friction and can be turned by hand. To set the machine for a date,
open the browser model, pick the date, and turn each pointer to match. Then turn the handle:
one turn of the main wheel is one year.

The two big back pointers follow spiral grooves. When a pin reaches the end of its spiral
(after 19 years on the upper dial, 18 on the lower), lift the tip and set it back to the start.
The calendar ring is turned by hand, a quarter of a day each year.


## What was checked

- Every part is a single closed solid, fits a 250 mm bed and has a flat face to print on.
- All 37 pairs of meshing spur gears were turned through a tooth, looking for teeth that
  overlap. None do. The same was done with every tooth surface 0.075 mm fat and the two axles
  0.1 mm too close, as a printer might make them. They still clear.
- Every pair always has a tooth in mesh, with some to spare (between 1.45 and 1.76 teeth on
  average), and the axles of every pair stand the distance apart that their teeth need.
- The assembled machine, 280 pieces including the steel pins, was moved to 120 positions over
  76 years. Every piece was tested against every piece that moves against it, in every
  position. No two occupy the same space in any of them.
- The checks are themselves tested whenever the programs change, by putting faults in on
  purpose: an axle moved, teeth too fat or too thin, a hole too wide, a wrong gear ratio. Each
  must be reported.
- Every axle turns at the rate the gear table requires.
- Every gear is stopped from sliding along its axle by a shoulder, a spacer or a plate, apart
  from the push fits listed above.

## What was not checked, and the main risks

- **Friction.** One handle drives 69 gears, seven pin-and-slot devices and eight tubes inside
  one another. Whether a printed machine turns smoothly is the open question of the whole
  design.
- **Fits.** Clearances are nominal: 0.15 mm around a turning shaft, and each tooth thinned by
  0.2 mm. Printers differ, which is why the two fit tests come first.
- **The center tubes.** Eight tubes nest with 0.15 mm between each pair, so small errors add
  up. The innermost is long and thin.
- **The crown gear.** Its teeth were shaped by sweeping the main wheel's teeth through them,
  and the main wheel's teeth were made thinner (2.4 mm) to leave the crown's teeth enough
  material. They are still thin.
- **The two bevel gears** that turn the Moon ball have simplified teeth and were left out of
  the collision check. They carry almost no load.
- **The spiral pointers.** Each pin has to cross the seams between plate tiles.
- **Assembly.** The order above has not been tried.

## How this differs from the original

- It is an open frame. There is no case, no doors, and none of the inscribed cover plates.
- The gears behind the main wheel turn as the original's did, but they do not stand where the
  fragments have them. The layout program was given the distances between meshing gears and
  found its own arrangement: two of the small dials on the back are on the opposite sides from
  the original's, and the last pair of gears of the eclipse train (h2 and i1) is at the front
  of the stack, where the original has it next to the back plate. Section 7 of the
  reconstruction record has the comparison.
- Ten gears are larger than 1.85 times the original, by up to 19 percent, because the
  original's finest teeth are too fine to print at that scale. The machine is also deeper in
  proportion: its layers are 5 mm apart, which is 2.7 mm at the original's size, against less
  than 2 mm in the original.
- The teeth are modern involute teeth, not hand-filed triangles.
- Dial lettering is in Latin letters and numbers: sign and month names in English spelling on
  the front, cell numbers on the back. The eclipse dial marks its 49 eclipse months with Σ for
  the Moon and Η for the Sun, as the original does, but leaves out the hours and index letters.
- The planets are shown by seven pointers. The original's cover text speaks of little spheres
  moving through rings.
- The star calendar plates above and below the front dial are left out.
- Which gears survive and which are proposed is not marked on the parts. The paper and the
  reconstruction record say which is which.


## Changes since release 0.3

Release 0.3 left the teeth too little room. Each tooth was 0.1 mm thinner than a perfect fit,
which on paper is enough, but it meant a pair would bind if each printed surface came out just
0.05 mm fat. No part of 0.3 is wrong in shape; a print of it is simply likely to be tight. If
you printed gears from 0.3 and they run, keep them. Do not mix gears of the two releases in one
pair without trying them.

- Every spur gear (`gear_*`): each tooth is now 0.2 mm thinner than a perfect fit, twice the
  room. The generator now also checks every pair as a printer might make it (see "What was
  checked").
- `gear_a1_48t_crown`: 0.19 mm of room on each side of a main-wheel tooth; it was 0.10 mm.
- `fit_test_mesh` is new: two posts for trying a pair of fine-toothed gears before printing the
  rest.
- `gear_b0_20t_bevel` and `gear_mp1_20t_bevel` (the Moon ball's pair): the flanks below the
  base circle now widen slightly toward the root. Before, they lay exactly in the plane of the
  gear's back face, and the teeth came out very slightly unlike one another.

Nothing else changed.


## Changes between releases 0.2 and 0.3

Release 0.2 was reviewed and four faults were corrected. If you printed anything from 0.2,
these are the files that changed:

- `back_plate_*`: the numbers on the 76-year dial and the eclipse-hour dial ran the wrong way
  round for their pointers. They now run the way each pointer turns.
- `gear_f1_53t`, `sleeve_F` (was `sleeve_14p8mm`) and `slimspacer_10mm`: the teeth of gear d2
  grazed the spacer in front of f1 by about 0.1 mm. The spacer is now 6 mm across, and f1
  pushes onto a thin end of its sleeve.
- `gear_ma4_40t`, `gear_ju4_40t`, `gear_sa4_40t`: these turn on round bushings and now have
  round holes. They had six-sided ones.

The graze was missed because the collision check tested some pairs of pieces in only three
positions. It now tests every pair in all 120.


## Regenerating

From the `source` folder, with Python 3:

    pip install .
    python3 -m antikythera.parts

That installs `numpy`, `shapely`, `trimesh`, `mapbox-earcut`, `manifold3d` and `ephem`, and
writes the parts to a `build/parts` folder beside `source`. The parts are drawn from `layout.csv`
and `layout_meta.json` as they are. Do not rerun the layout program (`antikythera.layout`) first: its search gives a different arrangement on different
computers, and these parts belong to this one.
