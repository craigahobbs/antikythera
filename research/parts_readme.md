# Antikythera mechanism, printable parts, release 0.5

The whole machine at 1.85 times original size: every gear, the plates and dials, the pointers
and the crank. A print of this release is meant to be operated: turn the handle and read the
dials.

**Nothing in this release has been printed.** Every shape was checked by computer only (see
"What was checked"). Expect to adjust fits on your own printer, and expect that some parts will
need changes once someone builds one. If you build it, please report what binds.


## What is here

- `*.stl`: 174 different parts, 239 pieces in all. Each file lies the way it should print.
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
| sleeve, spacer, bushing, stud | 57 | What the gears turn on, and the rings that keep them in place |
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
- PLA or PETG, about 3.8 kg if everything is printed solid. Half of that is the plates, which
  can be printed with light infill.
- 3 mm steel rod: 36 pins, 1.5 m in all. Most are 10 to 85 mm long; the Moon's rod is 169 mm.
- 2 mm steel rod: 12 pins. Eleven are 8 to 15 mm long; the axle of the eclipse-hour dial is 47 mm.
- M3 screws: 38 of 10 mm and 64 of 6 mm. They cut their own thread in printed holes; no nuts.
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
   manifest's `layer` column: B1 is nearest the plate, B7 farthest. Spacers fill the gaps. The
   sleeves of axles D and M pass through the plate, and a gear pushes onto each from the
   front. On the axle of the big 223-tooth gear, two tubes run one inside the other: the
   stud with the two 50-tooth gears, one carrying a pin and one a slot, is the device that
   makes the Moon speed up and slow down. The axle of the eclipse-hour dial (I) is the one
   2 mm pin among the axles, because the teeth of the 127-tooth gear pass close by it. Press
   `collar_2mm_pin_2p5mm` onto that pin until its near face is 27.6 mm from the plate. The
   collar stops the sleeve that carries the 60-tooth gear i1 from sliding forward.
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

Parts that push on and stay by friction (the gears `d1`, `m1`, `x52`, `x64`, `su3`, and
the Sun's crank) should get a drop of glue once you know the machine runs.


## Setting and using it

Every pointer is held by friction and can be turned by hand. To set the machine for a date,
open the browser model, pick the date, and turn each pointer to match. Then turn the handle:
one turn of the main wheel is one year.

The two big back pointers follow spiral grooves. The upper spiral starts on the inside at the
bottom and the lower one on the inside at the top, as on the original; both end where the two
dials face each other. When a pin reaches the end of its spiral (after 19 years on the upper
dial, 18 on the lower), lift the tip and set it back to the start.
The calendar ring is turned by hand, a quarter of a day each year.


## What was checked

- Every part is a single closed solid, fits a 250 mm bed and has a flat face to print on.
- All 37 pairs of meshing spur gears were turned through a tooth, looking for teeth that
  overlap. None do. The same was done with every tooth surface 0.075 mm fat and the two axles
  0.1 mm too close, as a printer might make them. They still clear.
- Every pair always has a tooth in mesh, with some to spare (between 1.45 and 1.76 teeth on
  average), and the axles of every pair stand the distance apart that their teeth need.
- The assembled machine, 284 pieces including the steel pins, was moved to 120 positions over
  76 years. Every piece was tested against every piece that moves against it, in every
  position. No two occupy the same space in any of them.
- The checks are themselves tested whenever the programs change, by putting faults in on
  purpose: an axle moved, teeth too fat or too thin, a hole too wide, a wrong gear ratio, a
  dial too large for its place. Each must be reported.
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
- **The eclipse-hour dial's axle.** It is a 2 mm pin 47 mm long, held in the main plate at one
  end and steadied at the other only by its sleeve in the back plate. The teeth of the
  127-tooth gear pass 1.3 mm from it.
- **Assembly.** The order above has not been tried.

## How this differs from the original

- It is an open frame. There is no case, no doors, and none of the inscribed cover plates.
- Since release 0.5 the gears behind the main wheel stand where the published studies of the
  fragments put them: the same axles on the center line, the same trains to the left and
  right, the small dials on the same sides, and the same order from front to back for the
  gears of the eclipse train. They are not an exact copy. Ten gears are larger than 1.85 times
  the original, by up to 19 percent, because the original's finest teeth are too fine to print
  at that scale, so some axles stand a few millimeters farther apart than the original's
  (after allowing for the scale). The games dial is the plainest case: its center is 54 mm
  from the calendar dial's, where 1.85 times the original's distance would be 46 mm.
- The two spiral dials are smaller than 1.85 times the original's, the calendar spiral by
  about 7 percent and the eclipse spiral by about 11. On the original the two scales overlap
  where the dials face each other. Here they stop at the line between them. The small dials inside the spirals are 28 mm across; no measurement of the original's
  was found, and the drawings in the 2008 study show them about two-thirds larger for the
  scale. The spirals are even spirals, where the original's were drawn as half circles about
  two centers.
- The machine is deeper in proportion than the original: its layers are 5 mm apart, which is
  2.7 mm at the original's size, against less than 2 mm in the original. Some gears are not
  in the published order from front to back: e4 and f1 stand in front of e3, the games dial's
  gears are near the front of the stack, and the gears of the 76-year dial and of the Moon's
  pin and slot are each one layer farther back. Section 7 of the reconstruction record has
  the whole comparison.
- The teeth are modern involute teeth, not hand-filed triangles.
- Dial lettering is in Latin letters and numbers: sign and month names in English spelling on
  the front, cell numbers on the back. The eclipse dial marks its 49 eclipse months with Σ for
  the Moon and Η for the Sun, as the original does, but leaves out the hours and index letters.
- The planets are shown by seven pointers. The original's cover text speaks of little spheres
  moving through rings.
- The star calendar plates above and below the front dial are left out.
- Which gears survive and which are proposed is not marked on the parts. The paper and the
  reconstruction record say which is which.


## Changes since release 0.4

Release 0.4 worked as a machine but its back gearing was arranged by a search program, not as
the fragments have it. Release 0.5 rebuilds everything behind the main wheel to the published
arrangement. If you printed parts of 0.4, the gears are all still good: no gear changed shape
except `gear_f1_53t` (a different hole) and `gear_e1_32t_tube` (a longer tube). These are the
files to print again:

- All sixteen plate tiles (`main_plate_*`, `back_plate_*`, `front_plate_*`). Every axle hole
  behind the main wheel moved, the plates are 8 mm wider and 18 mm taller, and both spiral
  dials were redrawn: smaller, the upper one now starting at the bottom, and the small dials
  on the sides where the original has them.
- `post_back`: 5 mm longer. There are now seven layers of gears behind the main plate, not
  six, because the last pair of the eclipse train (`gear_h2_15t` and `gear_i1_60t`, the same
  files as before) now sits next to the back plate, as in the original.
- `sleeve_G`, `sleeve_I`, `sleeve_N`, `sleeve_O`, `sleeve_Q`, `gear_e1_32t_tube`, `stud_k1_k2`:
  new lengths for the deeper stack. `sleeve_I` now turns on a 2 mm pin.
- `gear_f1_53t`: now on a six-sided sleeve like most gears (`sleeve_14p8mm`). `sleeve_F` and
  `slimspacer_10mm` are gone.
- `pointer_games`, `pointer_callippic`, `pointer_exeligmos`, `pointer_metonic_bar`,
  `pointer_saros_bar`: new lengths for the new dials.
- `crank_block`, `crank_shaft`: 4 mm longer, to reach the edge of the wider plates.
- New spacers: `collar_2mm_pin_2p5mm`, `pinspacer_10mm`, `pinspacer_15p2mm` (two),
  `pinspacer_25mm`, `studspacer_5mm`, `tubespacer_5p2mm`, `tubespacer_e_5mm`. One more each of
  `sleeve_9p8mm` and `plate_strap`. No longer used: `sleeve_29p8mm`, `spacer_20mm`,
  `pinspacer_5p2mm`, `tubespacer_10p2mm`, and one of the two `pinspacer_10p2mm`.
- Hardware: the 3 mm pin of axle I is now a 2 mm pin, the ten pins that run from the main
  plate to the back plate are 5 mm longer, and there are two more strap screws. Take the
  lengths from `hardware.csv`.

Nothing in front of the main wheel changed except the size of the front plate.


## Changes between releases 0.3 and 0.4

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
and `layout_meta.json`. The layout program (`python3 -m antikythera.layout`) writes those two
files again, the same on any computer. Do not run it with `--search`: that looks for a new
arrangement of the gears in front of the main wheel, which comes out differently on different
computers and is no longer this design.
