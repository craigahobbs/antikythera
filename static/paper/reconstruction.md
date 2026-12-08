# Reconstruction Record

[Back to the paper](#url=antikythera.md) · [The inscriptions, restored](#url=inscriptions.md) ·
[3D working model](app/index.html) · [Printable parts](downloads/antikythera-parts-v0.5.zip)

This page lists every inference and every conjecture in the project, with the evidence for each
and the way each could be shown wrong. It is written for historians of science and of technology
who want to validate or dispute the design and its methods. The [paper](#url=antikythera.md) is
the plain-language account. This is the audit trail.

The project makes no new observation of the fragments. Everything here is reasoning from
published readings and measurements. Where a statement below disagrees with a published edition,
the edition is right and this page has an error.


## 1. Grades of Evidence

Each entry in the register carries one of six grades. The grades are also used in the 3D model
(gear colors) and on the inscriptions page (plain, bracketed, italic).

| Grade | Meaning | Marking elsewhere |
|---|---|---|
| **S** | Survives. Measured or read on the fragments, as reported in a published edition. | Plain text; dark bronze gears |
| **R** | Restored by scholars. A published restoration of lost text or a lost part that the surviving evidence requires. | \[Brackets\]; light bronze gears |
| **P** | Published proposal. A model in the literature that fits the evidence but is not required by it. | Green gears |
| **I** | Inference of this project. Follows from S, R or P by reasoning given here, and can be checked. | Stated in this record |
| **C** | Conjecture of this project. Plausible filler. It could easily have been otherwise. | *Italics* |
| **E** | Engineering choice. A modern decision with no historical claim. | Stated in this record |

One caution applies to grade S on this site. The English is this project's rendering of
published translations, not an independent reading of the Greek.


## 2. Sources and What Was Taken from Each

| Source | Taken from it |
|---|---|
| Price 1974 (*Gears from the Greeks*) | Where the surviving axles stand on the main fragment. Used to check the design and, since release 0.5 of the parts, to place the gears behind the main wheel (section 7) |
| Freeth and others 2006 (*Nature* 444) and its Supplementary Information | Gear scheme behind the main wheel; lunar pin-and-slot on the e3 turntable; eclipse dial; the measured radii of the surviving gears |
| Freeth, Jones, Steele, Bitsakis 2008 (*Nature* 454) | Calendar spiral, month names, games dial, hour dial |
| Carman and Evans 2014; Freeth 2014 (*PLoS ONE* 9) | Eclipse dial structure; start of the eclipse cycle in 205 BC |
| Antikythera Mechanism Research Project 2016 (*Almagest* 7.1) | All inscription readings and published restorations; the numbers 462 and 442; front-cover day counts, and what the editors concluded from them (section 6); the editors' view of what the machine was for (T12); from its general preface, the measured distances between the dial centers and the sizes of the dials and plates, used only to check the design |
| Wright 2005 (*Bulletin of the Scientific Instrument Society* 87); Anastasiou and others 2014 (*Journal for the History of Astronomy* 45) | The center line through four axles; the shape of the two spirals. Used only to check the design |
| Iversen 2017 (*Hesperia* 86) | Calendar family, month order, start of year, the Halieia on the games dial |
| Iversen and Jones 2019 (*Arch. Hist. Exact Sci.* 73) | Back plate text; the 49 eclipse marks, with their hours and index letters |
| Jones, *ISAW Papers* 17 | Epoch dates of the calendar and eclipse dials |
| Freeth and others 2021 (*Scientific Reports* 11) and its Supplementary Information | Tooth counts of surviving gears (Table S8); back cover text, Part I (Table S1, reproduced from the 2016 edition); period relations for all five planets; the complete front gearing (Figs. S21, S23); pin-and-slot dimensions (Table S9); layer structure between main wheel, Strap and Circular Plate |
| Meeus, *Astronomical Algorithms* | Mean elements of Sun, Moon and planets, used to set the model's dials to a date |
| PyEphem | Modern positions, used only to measure the model's error |

Full references are in section 11.


## 3. Method

The project ran in four steps. The order matters, because each step constrains the next.

1. **Structure of the text.** Each inscription was mapped to its plate, with its line count and
   the position of every surviving word. From this a table of contents was drawn up: what each
   lost stretch must have covered, given the stretches on either side of it. The working
   assumption is that the text was planned as a manual, so sections follow one consistent order
   and each plate is described in the order the eye crosses it. That assumption is itself entry
   T1 below.
2. **Restoration.** Lost lines were written to fit the gaps: the right number of lines, the
   surviving words in their places, arithmetic that closes, and the wording of parallel
   surviving passages. Every word was graded S, R or C.
3. **Design.** The restored text was read as a specification of the displays, not of the gears.
   The gearing behind the main wheel follows the surviving gears and, since release 0.5 of the
   parts, their published positions. The gearing in front follows the 2021 published model. The project's own planetary gear trains from an earlier draft were dropped.
4. **Test.** A simulator carries exact rational gear ratios through every mesh, including gears
   that ride on other gears. It checks each output against its target, compares the pointers with
   modern positions, and compares the day counts a user would read off the machine with the day
   counts on the front cover. A second program lays the gears out in space and checks for
   collisions. The JavaScript model in the browser repeats the kinematics independently and is
   tested against the same modern positions.

The simulator, the layout program, the parts generator and their outputs are in the
[research folder](#url=research/README.md). The JavaScript library has its own tests in the project
repository.


## 4. Register: The Text

Line numbers refer to the [inscriptions page](#url=inscriptions.md).

### T1. The Text Is a Planned Manual with One Reading Order (I)

**Claim.** The back cover is a user's guide in two parts, front then back. The front cover is a
set of planet tables. Both covers list the bodies in one order: Moon, Mercury, Venus, Sun, Mars,
Jupiter, Saturn.

**Basis.** The shared order of the two covers is noted in the 2021 study. Surviving words in the
back cover run from the Moon's sphere through the planets' circles to "the cosmos" and the
letters beside the signs, then to the spirals and their pointers.

**Could be wrong if.** A fragment places a surviving phrase out of this order. The claim of
planning, as opposed to order, is a judgment and cannot be tested directly.

### T2. Part I of the Guide Runs from the Center of the Dial Outward (I)

**Claim.** Lines I.9 to I.16 describe the Moon and its black-and-white sphere. Lines I.17 to
I.25 describe the planets, one or two lines each. Lines I.26 and I.27 describe the zodiac ring
and its index letters. Lines I.28 to I.30 concern the "little shields".

**Basis.** Surviving words: "one should understand", "below the", "at the tip", "black" in lines
2 to 14; planet names in 17 to 25; "the cosmos lies" in 26; "letters lying beside" in 27.

**Could be wrong if.** The fragments that carry lines 2 to 14 are placed differently in a future
edition. An earlier draft of this project put the rings and letters first. That was contradicted
by lines 26 and 27 and was corrected.

### T3. Part II of the Guide Reads the Back Plate from Top to Bottom (I)

**Claim.** Lines II.2 to II.16 cover the calendar spiral, II.17 to II.19 the two small dials
inside it, II.20 to II.24 the eclipse spiral. Line II.25 therefore covered the hour dial at the
bottom. The edition's commentary divides lines 2 to 24 the same way; line 25 is this project's.

**Basis.** Surviving phrases in order, from the edition of Bitsakis and Jones 2016: "in the
entire spiral 235 sectors" (II.3), "the omitted days" (II.4), the bearings and their perforations
(II.5 to II.7), the pin "pulled out" (II.15), "two pointers whose tips travel" (II.17), "the
19-year period of the 76-year period" (II.19), "into 223 equal" (II.20), "times of eclipses"
(II.22), "tip travels" (II.24).

**Could be wrong if.** Line 25 turns out to hold something else. The content of line 25 is a
prediction of the method, not a reading.

### T4. The Front Cover Held Planet Entries Only (I)

**Claim.** About 49 lines, all formula entries for the five planets, with no heading, no closing
line, and nothing for the Sun or Moon. Lines 1 to 3 are the end of Mercury's entry.

**Basis.** Venus begins at line 4. With the shared order of T1, what precedes Venus is Mercury.
Five entries of the surviving length fill 49 lines.

**Could be wrong if.** The line estimate is off by more than a few lines, or an entry for the Sun
or Moon is identified.

### T5. Saturn's Lost Day Counts (I)

**Claim.** Saturn's lost intervals were close to 120 days from evening standstill to meeting the
Sun, 120 from meeting the Sun to morning standstill, and 122 of backward motion between two
8-day standstills. The total is 378.

**Basis.** These are computed from a one-circle-on-a-circle model with Saturn's period relation
(427 returns in 442 years), using the same reading of "stands still" that reproduces Jupiter's
surviving numbers (see I1). The surviving "8 days" for Saturn's evening standstill falls on the
right line.

**Could be wrong if.** The ancient numbers came from a table and not from a geometric model, as
Mars's number suggests they may have (see I2). In that case the lost Saturn numbers could differ
by several days.

### T6. Mercury's Lost Day Counts (C)

**Claim.** 36, 22, 22 and 36 days, totaling 116.

**Basis.** Computed from the same model. Nothing of these numbers survives.

**Could be wrong if.** Anything at all is read in lines 1 to 3. Mercury is the planet the simple
model follows worst, so this is the weakest of the planet restorations.

### T7. The Star Calendar's Lost Entries (C)

**Claim.** The upper plate carried 18 entries (letters Α to Σ) and the lower plate 24 (Α to Λ and
Μ to Ω). The lost entries are filled with star risings and settings of the kind that survive, in
season order.

**Basis.** The letter runs fix the number of slots. The surviving entries fix the style. The
events and their dates are taken from the general Greek tradition of such calendars and are
approximate for the latitude of Greece around 150 BC.

**Could be wrong if.** Almost any lost entry is recovered. These lines show what kind of thing
stood there. They do not claim to be the lost lines.

### T8. Which Years of the Calendar Had Thirteen Months (I)

**Claim.** Years 1, 3, 6, 9, 11, 14 and 17.

**Basis.** Year labels survive at cells 1, 39, 88, 138, 175 and 187. The cell counts between
them fix how many thirteen-month years fall in each block: 2, 1, 2, 1, 0, 1. Spreading them as
evenly as possible within those blocks gives the list. The total, 19 × 12 + 7 = 235, closes.

**Could be wrong if.** The spacing inside a block was not even. The block totals are forced by
the surviving labels. The position inside each block is not. The identity of the repeated month
(shown as a second Apellaios) is grade C.

### T9. The 49 Eclipse Marks (S for 20 marks, R for the rest)

**Claim.** Forty-nine cells of the eclipse spiral were marked: 38 for eclipses of the Moon and 28
for eclipses of the Sun, with 17 cells carrying both.

**Basis.** The cells, hours and index letters are those of Iversen and Jones 2019: their section
2.4 for the twenty marks that survive in whole or in part, and their Table 5 for the full list.
The scheme fits every surviving mark and the letter lists of the five surviving back-plate
paragraphs, which are also given here from that edition. This project rebuilt the paper's rule
for the Moon's latitude and confirmed that it puts the 28 solar letters in the order the paper
lists them; the check is [eclipse_marks.py](research/src/antikythera/eclipse_marks.py). Hours for the
lost marks are not restored there or here.

**Could be wrong if.** Another scheme fits the same evidence. Freeth 2014 has 51 marks and
differs in cells 196, 207, 213 and 214, all in a lost part of the spiral. The edition itself
calls the Sun's mark in cell 196 likely, not certain.

This entry replaces an earlier one that failed its own test. See section 9, item 8.

### T10. Back Plate Text for Eclipses of the Moon (C)

**Claim.** The lost areas of the back plate held paragraphs for lunar eclipses in the same form
as the surviving solar ones: winds, size, color, then index letters.

**Basis.** The five surviving paragraphs, down the right side, are all solar. The lunar marks on
the spiral carry index letters too, so they pointed somewhere. The wording, sizes and colors of
the lunar paragraphs are filler. Their letters are sorted the way the edition found the solar
ones to be, by how far north the Moon passes, here into five equal bands.

**Could be wrong if.** The lunar marks' letters point into the same paragraphs as the solar ones.

### T11. Small Items (C)

- The hour dial's first sector is shown blank, on the reasoning that zero needed no numeral.
- The 76-year dial is shown with four quarters numbered 1 to 4.
- The "little shields" of lines I.28 to I.30 are taken as catches holding the dial plate, one
  published guess among several.
- The opening lines I.1 to I.8 and II.1 are filler in the style of an introduction.

### T12. Left Out on Purpose

No surviving word supports instructions for the handle, a maker's name, an owner's name, or a
dedication. The restored text contains none of these.

Nor does any surviving word say what the planets' positions were used for. What the layman's
paper says about that is the 2016 editors' reading (P: it fits the evidence and is not required
by it), not this project's: the cover texts are
"captions" addressed "to the viewer rather than to the operator" (the back cover, p. 221; the
front cover, p. 253), and the notes beside the eclipse dial match what astrological writers say
of eclipses, which the editors take "as an indication that the Mechanism was fashioned to
represent and simulate a Hellenistic cosmology in which astronomy, meteorology, and astral
divination were intertwined" (the back dials, p. 211). The paper's "probably a showpiece, not a
working tool" sums up that reading together with the model's pointer errors (section 7). It is
no stronger than they are, and nothing on the machine mentions a horoscope.


## 5. Register: The Mechanism

### M1. Gears Behind the Main Wheel (S and R)

Thirty surviving gears with the tooth counts of the 2021 Supplementary Table S8, and seven lost
gears that the surviving trains require: m3 (27 teeth), n1 (53), n2 (57), n3 (15), p1 (60),
p2 (12) and q1 (60). Their counts are fixed by the periods of the dials they drive.

**Could be wrong if.** A tooth count in Table S8 is revised. Several surviving gears have a
range of possible counts. The design uses the single values adopted in the 2021 study.

### M2. Gears in Front of the Main Wheel (P)

The 2021 model, as published. This project's gear table lists 32 gears for it. The paper itself
counts 34 gears in front of the main wheel and 35 behind, 69 in all, without listing them. The
totals agree if its 34 are these 32 and the two surviving gears that sit in front of the wheel,
the 63-tooth gear of Fragment D and the Moon-phase crown gear. That matching is this project's
reading, not a statement in the paper.

| Display | Train (tooth counts) | Result |
|---|---|---|
| Mercury | 51 ~ 72 + 89 ~ 40 ~ 20 | 1,513 returns in 480 years |
| Venus | 51 ~ 44 + 34 ~ 26 ~ 63 | 289 returns in 462 years |
| Moon's nodes | 49 ~ 62 + 64 ~ 48 | One backward turn in 18.6 years |
| True Sun | 56 ~ 52 ~ 56 | Holds a fixed direction on the main wheel |
| Mars | 56 ~ 64 + 38 ~ 40 ~ 71, then 80 ~ 80 | 133 returns in 284 years |
| Jupiter | 56 ~ 64 + 45 ~ 40 ~ 43, then 65 ~ 65 | 315 returns in 344 years |
| Saturn | 56 ~ 52 + 61 ~ 40 ~ 68, then 86 ~ 86 | 427 returns in 442 years |

"~" is a mesh and "+" joins two gears on one axle. The 63-tooth gear in the Venus train is the
one identified with Fragment D.

Only the numbers 462 (Venus) and 442 (Saturn) are read on the bronze. The period relations for
Mercury, Mars and Jupiter were derived in the 2021 study by an argument from shared prime
factors and are part of that proposal.

**Could be wrong if.** The planets were not displayed by gearing at all, or were displayed by a
different scheme. Earlier reconstructions by Wright, by Evans, Carman and Thorndike, and by
Freeth and Jones differ from this one and from each other.

### M3. Pin-and-Slot Dimensions (P)

From the 2021 Supplementary Table S9, scaled. For Mercury and Venus the pin sits at 0.390 and
0.720 of the distance from the center to the small circle's axle. For Mars, Jupiter and Saturn
the pin distance is 1.52, 5.20 and 9.58 times the offset between the two axles.

These numbers are not measured on the fragments, and no fragment preserves them. The table says
its parameters "are calculated using modern theory for the planets": they are the sizes of the
planets' orbits as known today. The 2021 paper is as plain about the whole front: the framework
of plates and pillars and the gear of Fragment D rest on evidence, the true Sun and the three
outer planets have "no surviving direct evidence", and "we cannot claim that our model is a
replica of the original".

### M4. The Followers of the Outer Planets Ride on the Main Wheel (I)

An earlier draft of this project held that Mars, Jupiter and Saturn each needed a separate
rotating carrier. That was wrong. With the published trains, each planet's slotted follower
pivots on the plate fixed to the main wheel, and the output is taken to the center through an
equal pair of gears (80 ~ 80, 65 ~ 65, 86 ~ 86). The simulator confirms the rates and directions.

### M5. Moon and Sun Settings (I and E)

The Moon's pin-and-slot is set so the offset between the two axles is 0.11 of the pin's
distance. The 2006 study estimated the offset at about 1.1 mm with the pin 9.6 mm from its axle; a
later measurement of the pin gives 9.9 mm (Voulgaris and others 2022). The design puts the pin at
10 mm. The true-Sun display uses an
eccentricity of 1/24, the value Ptolemy attributes to Hipparchus. Neither number is read on the
fragments.

### M6. Calendar and Eclipse Dial Starting Points (R, with one I)

The calendar spiral starts at the new moon of 23 August 205 BC, and the eclipse spiral four
lunar months earlier, at the new moon of 28 April 205 BC. The dates follow the published epoch
studies. This project confirmed with modern ephemerides that new moons fall on both dates and
that they are four lunations apart.

**Could be wrong if.** The epoch is different. Dates one eclipse cycle earlier or later have
been discussed, and Voulgaris, Mouratidis and Vossinakis (2023) argue for a start in December
178 BC. Changing the epoch
changes which cell a pointer shows on a given date. It does not change any gear.

### M7. The Ring for the Days of the Year (R, disputed)

The model draws a 365-day Egyptian calendar ring, the reading of the main editions. Budiselic
and others (2020) and Woan and Bayley (2024) argue from the spacing of the holes under the ring
for 354 days (Woan and Bayley: 354 or 355), a lunar calendar. This project takes no position. The ring is a hand-set scale and
no gear depends on it.

### M8. Engineering Choices (E)

None of the following is a historical claim.

- Size 1.85 times the original, so that the finest teeth print with a 0.2 mm nozzle. The
  smallest tooth module is 0.91 mm: the layout holds every module to at least 0.92 mm, and then
  makes the teeth of one pair (dr3 and dr4, of the lunar-node train) 1 part in 112 finer,
  because it shares its two axles with another pair whose teeth add up to 111 against its 112.
  The original's finest teeth are finer than that floor, so ten surviving gears come out larger
  than 1.85 times their measured size, by up to 19 percent (section 7).
- Involute teeth with profile shift, in place of the original's hand-filed triangular teeth.
- Gears on one axle joined by hexagonal sleeves turning on fixed 3 mm steel pins.
- A layer spacing of 5 mm. That is 2.7 mm at the original's size, where the 2021 model has
  about 1.7 mm (nine layers in 15.0 mm), so the machine is deeper in proportion than the
  original.
- Where the axles stand behind the main wheel follows the published arrangement, which is
  compared with the design under Agreement with the Published Measurements in section 7. Three
  things there are this design's choice. The lost 76-year dial is put 25 mm from the calendar
  dial's center, the mirror image of the games dial's measured distance. The hour dial's place
  is read off a published drawing, not a measurement. And the order of the gears from front to
  back differs from the published diagram in four places.
- The axle of the hour dial is a 2 mm steel pin where the other axles are 3 mm, because in the
  printed machine the teeth of d2 pass 2.3 mm from its center.
- Positions of the 32 proposed gears on the main wheel were chosen by the layout program to
  avoid collisions, within the published arrangement of four spokes, a strap and a circular
  plate, which the design follows.
- The two spiral dials are even spirals; the original's were drawn as half circles about two
  centers. They are smaller than the original's, the calendar spiral by about 5 mm in radius
  and the eclipse spiral by about 8 mm. On the original the two scales overlap where the dials
  face each other. A printed plate cannot carry two scales in one place, so the design ends
  each scale at the line between the dials. The three small dials have a radius of 7.5 mm so
  that each fits inside the first turn of its spiral.
- In the browser model, dials are set to a date from mean elements, and the gears are then
  driven only by exact ratios.
- The printed machine is an open frame: a main plate, a back plate with the two spiral dials
  and a front dial plate, held apart by posts. The original's case, doors and inscribed cover
  plates are not reproduced, and neither are the star calendar plates of the front.
- The front pointers ride on eight tubes, one inside another, around the Moon's rod. Every
  pointer is held by friction and set by hand. The printed machine shows the planets with
  pointers, not with the little spheres on rings that the cover text describes (T2) and the
  browser model draws.
- The crank's crown gear is cut to the shape that the main wheel's own teeth sweep through it.
  The main wheel's teeth are 2.4 mm thick, thinner than the other gears' 4 mm, to leave the
  crown's teeth enough material. The two gears that turn the Moon-phase ball are printed as
  small bevel gears.
- The slotted gear of the Moon's pin-and-slot (k2) sits off-center on its stud. That brings it
  0.37 mm closer to the gear it drives (e6) than gears of their size normally run, so both have
  their teeth shifted inward to suit.
- Dial lettering is simplified: numbers and English names. The eclipse dial marks the 49
  eclipse months of T9 with Σ and Η and leaves out the hours and index letters.

Release 0.5 of the printable parts is the whole machine: 174 different parts, 239 pieces, with
48 steel pins and 102 screws. Nothing has been printed. What the computer checked is listed
under Fit in Space in section 7.


## 6. Register: Inferences from Comparing Text and Gears

These came from asking what a user would read off the proposed machine and comparing that with
the numbers on the front cover.

A check against the 2016 edition in December 2026 found that its commentary on the front cover
(Anastasiou and others, pages 291 to 294) already makes the main point of I1, I2 and I3. An
earlier version of this record presented them as this project's. They are credited below. What
this project adds is narrower: the same sums done with the 2021 gearing's own numbers, and what
they mean for the 2021 paper's proposal that "the Antikythera Mechanism itself calculated these
synodic intervals", by counting days between events shown on the planets' rings.

Each entry now ends with how much weight it can bear. The test applied is this: an agreement
that any correct theory of the planet would also produce says nothing about the machine.

### I1. Jupiter's Day Counts Are What a One-Circle Model Gives

The surviving text gives 139 days from standstill to meeting the Sun, twice, a pause of 8 days
at each standstill, and a count of 104 days. The editors add these up, 2 × 139 + 2 × 8 + 104 =
398, Jupiter's cycle, and note that 139 days is within a day of what Ptolemy's circle for Jupiter
gives. A single circle on a circle with the ratio used in the model (5.20) gives 139.1 days, and
120.6 days between the two turning points, against the text's 8 + 104 + 8 = 120. So the pauses
are the days on each side of a turning point when the planet moves too little to see, and the
104 days are the motion between. In the model, Jupiter moves about a tenth of a degree in the 8
days after it turns.

If the 104 alone were the whole backward motion, the ratio would have to be about 7.1, which no
ancient or modern value supports. So the reading "120 days between turning points" is preferred.

**Weight: little, as evidence about the machine.** The model's ratio is the modern size of
Jupiter's orbit (M3), and the real planet averages the same 139 and 120 days. Any sound theory of
Jupiter agrees with the cover. The agreement shows that the cover's numbers fit a single circle
on a circle. It does not show that the machine had this gearing, and it would look the same if
the planets had been shown some other way. What the entry does settle is how to read the pauses,
which T5 uses.

### I2. Mars's 82 Days Cannot Be Read off This Kind of Gearing

The surviving text has the number 82 for Mars, just before the words "and it comes to the
evening stopping". The editors take it as the days of backward motion, because 2 × 349 + 82 = 780,
Mars's cycle, and they point out that it is "longer than the time of retrogradation that would be
obtained from any chosen epicycle radius for Mars; the maximum possible is about 77 days", where
an accurate circle gives about 73. This project's sums agree: with 133 returns in 284 years the
most is 77.1 days, at a ratio of 1.37, and the model's ratio (1.52) gives 72.9.

If the 82 is read correctly and belongs to Mars's backward motion, the front cover numbers were
not obtained by turning this machine and counting, which is what the 2021 paper proposes. A
pin and slot is a circle on a circle, and no size of it gives 82. The number came from a separate
source, a table or a tradition of observation. The real Mars varies between about 60 and 81 days,
so 82 is at the long end of what is seen.

**Weight: moderate.** The arithmetic is certain. The reading is not: the last digit of the 82 is
doubtful in the edition, and the words that said what it counts are lost. The editors also
considered that the 82 might include days of standing still, and set that aside because
Jupiter's entry counts its pauses separately. A reading of 72 or 73 in place of 82 would remove
the inference.

This matters for T5 and T6, where lost numbers are restored by computing from the model.

### I3. Venus's Day Counts Imply a Slightly Larger Circle Than the Model's

The surviving 224 days from meeting the Sun to greatest evening distance implies a greatest
distance from the Sun of about 48 degrees, a ratio of 0.744. The editors say so, and note that 48
degrees is attested in ancient sources. The same ratio gives 67.9 days from there to the next
meeting with the Sun, and the text has 68. The model's 0.720, the modern value, gives 220.6 and
71.3 days. The uncertain reading of 49 days from morning standstill to greatest morning distance
implies 0.728; the model gives 50.4, and the ratio 0.744 gives 46, as the editors note.

So if the cover describes the machine, Venus's pin stood at 0.744 of the way out, not at the
0.720 of the 2021 model. At the original's size that is a pin 20.7 mm from its axle in place of
20.0 mm.

**Weight: moderate, on one number.** The 224 and the 68 are one piece of evidence, not two: the
editors chose the reading 224 over 221, which the traces also allow, because 224 and 68 add up
to half of Venus's cycle. If the number is 221, the modern ratio fits and this entry falls. The
49 fits neither ratio well.

### I4. Saturn's "15 Circuits"

For a planet outside the Sun, the years in a period relation equal the returns plus the circuits
of the zodiac. So 442 years and 427 returns mean 15 circuits. In the model, the mean rate of
Saturn's carrier is exactly 15/442 turns a year.

An earlier stage of this project presented this as a new finding about how the maker geared
Saturn. It is not. It is arithmetic that follows from the published period relation, and the
published train already delivers it. What remains is an observation, graded C: 15/442 factors
into small numbers (3 × 5 over 2 × 13 × 17), so Saturn's mean motion alone could have been geared
in two meshes, for example 15 ~ 51 and 12 ~ 104. Mars (151/284) and Jupiter (29/344) have no
such short train. The design does not use this.

### I5. Summary of Day Counts

| Planet | Interval | Model (days) | Front cover (days) |
|---|---|---|---|
| Venus | Meeting the Sun to greatest evening distance | 220.6 | 224 (or 221) |
| Venus | Greatest evening distance to meeting the Sun | 71.3 | 68 |
| Venus | Morning standstill to greatest morning distance | 50.4 | 49 (uncertain) |
| Mars | Standstill to meeting the Sun | 353.5 | 349 |
| Mars | Standstill to standstill | 72.9 | 82 (last digit uncertain) |
| Jupiter | Standstill to meeting the Sun | 139.1 | 139 |
| Jupiter | Standstill to standstill | 120.6 | 8 + 104 + 8 |
| Saturn | Standstill to meeting the Sun | 120.3 | lost |
| Saturn | Standstill to standstill | 137.5 | lost, apart from one "8" |
| Mercury | Meeting the Sun to greatest evening distance | 36.4 | lost |
| Mercury | Greatest evening distance to meeting the Sun | 21.6 | lost |


## 7. Test Results

### Output Rates

Each output's exact rate in turns per year, against its target. All nineteen match, in rate and
in direction of turning.

| Output | Rate (turns per year) | Period (days) | Modern value (days) |
|---|---|---|---|
| Moon pointer | 254/19 | 27.321 | 27.322 |
| Moon's fast-and-slow cycle | 56165/4237 | 27.553 | 27.555 |
| Moon phase ball, against the pointer | 235/19 | 29.530 | 29.531 |
| Calendar pointer | 5/19 | 1,387.9 | |
| 76-year pointer | 1/76 | 27,758 | |
| Games pointer | 1/4 | 1,461.0 | |
| Eclipse pointer | 940/4237 | 1,646.31 | 1,646.33 |
| Hour pointer | 235/12711 | 19,756 | |
| Moon's nodes | −5/93 | 6,793.5 | 6,798.4 |
| Mercury, against the Sun | 1513/480 | 115.873 | 115.877 |
| Venus, against the Sun | 289/462 | 583.882 | 583.921 |
| Mars, against the Sun | 133/284 | 779.916 | 779.936 |
| Jupiter, against the Sun | 315/344 | 398.868 | 398.884 |
| Saturn, against the Sun | 427/442 | 378.073 | 378.092 |
| Mars, mean | 151/284 | 686.95 | |
| Jupiter, mean | 29/344 | 4,332.5 | |
| Saturn, mean | 15/442 | 10,762 | |

The remaining two checks are directions: the Moon's turntable turns the same way as the Moon,
and the true-Sun gear holds a fixed direction. The turntable goes around once in 8.88 years,
against 8.85 for the real Moon.

### Pointer Error Against the Modern Sky

Positions from PyEphem, 6 January 2000 to 3 January 2036, every two days.

| Body | Mean error (degrees) | Typical error (RMS, degrees) | Largest error (degrees) |
|---|---|---|---|
| Sun | 0.00 | 0.34 | 0.49 |
| Moon | 0.99 | 1.58 | 5.10 |
| Mercury | −0.02 | 4.39 | 12.78 |
| Venus | 0.00 | 1.42 | 6.47 |
| Mars | 0.16 | 9.72 | 33.06 |
| Jupiter | −0.28 | 3.96 | 7.25 |
| Saturn | −0.25 | 3.98 | 6.88 |

These are errors of the ideal design with perfect teeth. They are set by the theory the machine
embodies, one uniform circle on another. A real machine adds backlash and tooth error on top.

The charts below are drawn from the same data, thinned to one point every sixteen days. The
slow upward drift of the Moon's error is the ratio 254/19 running slightly fast, by about half a
degree in ten years. An owner would have reset the Moon pointer from time to time.

~~~markdown-script
include <data.bare>
include <dataLineChart.bare>

async function skyErrorCharts():
    text = systemFetch('research/errors_sampled.csv')
    if text == null:
        markdownPrint('', '*The error data could not be loaded.*')
        return
    endif
    data = dataParseCSV(text)
    dataLineChart(data, { \
        'title': 'Sun and Moon Pointer Error (Degrees)', \
        'width': 900, \
        'height': 300, \
        'x': 'date', \
        'y': ['Sun', 'Moon'], \
        'datetime': 'year' \
    })
    dataLineChart(data, { \
        'title': 'Planet Pointer Error (Degrees)', \
        'width': 900, \
        'height': 380, \
        'x': 'date', \
        'y': ['Mercury', 'Venus', 'Mars', 'Jupiter', 'Saturn'], \
        'datetime': 'year' \
    })
endfunction

skyErrorCharts()
~~~

### Eclipse Seasons

At each new and full moon in the same 36 years, the simulator asks whether the model's Moon is
close enough to the model's node hand for an eclipse to be possible. Of 81 solar eclipses in the
span it flags 80, with 5 false alarms. Of 54 lunar eclipses it flags 46, with 7 false alarms.
The thresholds are the simulator's own and are stated in its source.

### Fit in Space

The layout program finds no collision among the 69 gears, their axles, the eight pillars and the
swept paths of the followers, at 1.85 times original size. The back plate comes out 171 by 318 mm
at original size. The parts generator sweeps each meshing pair through a full tooth cycle and
finds no interference, and confirms that the axles of each pair stand the distance apart that
their teeth need and that each pair always has a tooth in mesh (a contact ratio of 1.45 to 1.76).
Since release 0.4 it repeats the sweep with the gears as a printer might make them, every tooth
surface 0.075 mm too fat and the two axles 0.1 mm too close, and they still clear. Each tooth is
0.2 mm thinner than a perfect fit to allow that.

Since release 0.2 the parts generator also builds every part as a solid, now 236 printed pieces
and 48 steel pins, and puts them together as a machine that moves the way the gear trains require,
each gear turned to the exact angle its teeth demand. It moves that machine to 120 positions
spread over 76 years and, in every one, tests each piece against every piece that moves
against it, looking for two that occupy the same space. It finds none.
The test was itself tested: a gear turned half a tooth out of place, and posts put where a
wheel passes, were both reported. Since then the checks are tested every time the programs
change: faults are planted in a copy of the design (an axle moved, teeth too fat or too thin, a
hole too wide, a wrong gear ratio, a print bed too small, a dial too large for its place) and each must be reported. The generator also confirms that every axle of the assembled
machine turns at the rate in the gear table, and that every gear is stopped from sliding along
its axle, apart from the few gears that push onto their sleeves and stay by friction. The two bevel gears of the
Moon-phase ball have simplified teeth and are left out of the collision test.

These are tests of shape. They say nothing about friction, about the strength of the smallest
teeth, about how much play the tooth clearance leaves in the pointers, about how accurately a
given printer makes a hole, or about whether the machine can be assembled in the order planned.
The printer's error that the teeth are checked against is this project's estimate, not a
measurement. Nothing has been printed.

### Agreement with the Published Measurements

In December 2026 the design was compared, part by part, with what has been published about the
fragments. The comparison found that the gears behind the main wheel had been arranged by a
search and did not stand where the fragments have them (section 9, entry 18). Release 0.5 of the
parts rebuilt that half of the machine from the published arrangement, and what follows compares
the rebuilt design. The design's numbers below are taken from the layout files and divided by the scale of
1.85, so everything is in millimeters at the original's size. Each published number was read in
the source named, not recalled. "Seen from the back" and "seen from the front" matter here: the
dials are described from the back, the gears mostly from the front.

**What agrees.**

- Tooth counts, and the 28 gear radii the layout starts from, match the 2021 Supplementary Table
  S8. That table's radii are the middle of the root and tip radii measured in the 2006 study.
  One of them, f1, is 0.9 mm smaller in the 2021 table than in the 2006 one; the design uses the
  2021 value.
- In front of the main wheel the design follows the 2021 paper: Saturn, Jupiter, Mars and the
  true Sun on spokes A, B, C and D; the strap at 11 degrees to the spokes; long pillars halfway
  between the spokes and short ones by spokes B and D; the mean-Sun block 31.8 mm out on spoke D;
  Mercury's and Venus's circles 36.0 and 27.8 mm from the center. The three axle holes on the
  spokes are within 1 mm of the published ones (32.0 against 31.6, 24.7 against 25.6, 27.6
  against 27.0).
- Behind the main wheel the axles stand as published, within the limits set out below: the
  same axles on the center line, the same trains on the same sides, the small dials on their
  published sides, and the gears of the eclipse train in the original's order from front to
  back.
- The calendar spiral's turns are 7.4 mm apart, against a measured 7.3 to 7.5. The eclipse
  spiral's are 8.2 mm apart, the value the edition adopts (8.2 ± 0.5). Both spirals start where
  the original's do.

**Gear sizes.** The layout gives every set of meshing gears one tooth size, taken from the
measured radii, and then holds every tooth size to what a 0.2 mm nozzle can print (M8). The
original's finest teeth are finer than that. Ten surviving gears are therefore more than 5
percent larger than scale: o1 by 19 percent, i1 by 16, c2 by 12, h1 and d1 by 11, g2, h2 and l1
by 10, e2 by 8 and e3 by 7. The other measured gears are within 5 percent. The distances between
meshing axles grow with them:

| Pair of axles | Sum of the published radii | Design |
|---|---|---|
| b and c | 25.2 | 25.4 |
| c and d | 16.2 | 17.9 |
| d and e | 38.6 | 39.5 |
| b and e | 17.9 | 17.9 |
| e and f | 63.6 | 62.7 |
| f and g | 21.7 | 21.7 |
| g and h | 17.9 | 19.9 |
| h and i | 16.3 | 18.7 |
| b and l | 24.0 | 25.4 |
| l and m | 37.1 | 37.1 |
| n and o | 24.4 (25.0 ± 1 measured) | 29.1 |

**Where the axles stand.** The layout program no longer searches for this half of the machine.
It is given a short list of facts from the sources and builds the rest from the distances
between meshing gears. The facts are: g, b, m and n on the vertical center line; g 79.5 mm
below b; b, c and d in one line, 14 degrees left of straight down seen from the front; on which
side of its neighbors each of e, l, f and h stands; the games dial level with n on its published
side, and the lost 76-year dial opposite it; and the hour dial's place beside g. Everything
else in the table is a result, and can be compared with what was published.

| What | Published | Design |
|---|---|---|
| Axles on the vertical center line | g, b, m and n (Wright 2005, p. 9; the 2016 general preface, Fig. 1.5) | g, b, m and n (given) |
| b to g | 79.5 (2016 general preface, p. 26); 78.0 (Price, p. 15) | 79.5 (given) |
| b to m | 47 (2016 general preface, p. 26) | 49.5 |
| b to n | 65, partly inferred (the same); 63.0 (Price, p. 15) | 67.2 |
| g to n, the two dial centers | 145.5 ± 2 (the same, p. 27); 150 in the 2008 model | 146.7 |
| Games dial (axle o) | Level with n, on its right seen from the back (2016 edition: general preface, p. 26; back dials, p. 142); 25.0 ± 1 from n | Level with n, on its right seen from the back (given); 29.1 from n |
| 76-year dial (axle q, lost) | Conjectured on the left seen from the back (the same); drawn about 21 from n in the 2008 Supplementary Notes, Fig. 15 | On the left, 25.0 from n (this design's choice) |
| Hour dial (axle i) | Right of g seen from the back (2016 edition, the same), "slightly above" it (Price, p. 45); drawn about 26.6 from g and 17 degrees above level in the 2008 Supplementary Notes, Fig. 25 | As drawn in 2008 (given) |
| c and d | Nearly in line with b, along a line "about 14° to the left of the central axis" (Price, pp. 30, 42) | In line with b, 14 degrees left of straight down, seen from the front (given) |
| e | Under the main wheel's spoke "in the four o'clock position", seen from the front (Price, p. 32) | 38 degrees below level, 8 degrees past four o'clock |
| l | Right of center seen from the front; b, l and m make "a right angle" (Price, p. 36) | Right of center; the angle is 103 degrees |
| f | Beside g and "slightly above it", on the other side from i (Price, p. 45) | 21.7 from g and 6 mm above it, on the other side from i |

The two numbers taken from the 2008 drawings were measured on the printed figures by this
project. They are a draftsman's placing of the dials, not a measurement of the fragments, and
they are used because nothing better was found.

Where a result differs from the published value, the cause is the size of the gears. The
distance from b to m is the sum of two meshes, and the gears in them are larger than scale, so m
and n stand 2.5 and 2.2 mm too high. The games dial is 4 mm too far from n because its gear o1
is 19 percent oversize. The direction of e follows from three distances; with the published
radii it would be 35 degrees below level, so most of the 8 degrees is the looseness of "four
o'clock" and the rest is the oversize gears. The distance between the two dial centers, which
was 152.2 in release 0.4, is now within the edition's error.

Price's plans of the gearing (his Figs. 29 to 31) carry no dimensions. Read off them by this
project, his axles are all within 6 mm of the design's, and six of the eleven within 3. That is
a rough check and no more.

No published source read for this check gives measured positions for c, d, e, f, h, i or l
from the X-ray data; Price's descriptions and plans are the published record used here, and
they predate the X-ray work. Efstathiou and others (*Mechanism and Machine Theory* 52, 2012)
report distances between axles measured on the X-ray data. That paper could not be read for
this check, and its numbers would supersede Price's. A student thesis (Tsigkros 2015) copies
the paper's table of the 27 surviving gears, with tooth counts and tip and root radii, but not
its distances. At second hand, then: every tooth count is that of Table S8, and the middle of
each tip and root radius agrees with Table S8 within 0.1 mm for 25 of the 27 gears. The two that
differ are f1 (14.1 mm against 13.2) and b3 (8.4 mm against 8.7). Both studies measured the same
X-ray data, so the agreement shows that the two teams read the scans alike, not that the
readings are right.

**Order in depth.** Gears on one axle are numbered from the front in the published scheme, and
Price observed that on axles g and h the smaller gear is the one nearer the back dial. The
design has g1, then g2 with h1, then h2 with i1 next to the back plate, in seven layers behind
the main plate, as in Fig. S20 of the 2021 Supplementary Information. It differs from that
figure in four places. It puts e4 and f1 in the third layer, in front of e3 and m3 in the
fourth, where the figure has them the other way round. It puts the games dial's gears, n2 and
o1, in the second layer, where the figure has them in the fifth. The gears of the lost 76-year
train are one layer farther back than drawn. And the gears of the Moon's pin and slot fill the
fifth and sixth layers, not the fourth and fifth. The figure is a schematic, so none of these
is certainly against the fragments.

**Dials and plates.**

| What | Published | Design |
|---|---|---|
| Calendar spiral, start | Inside, at the bottom (2008 Supplementary Notes, p. 9) | Inside, at the bottom, in the parts and in the browser model |
| Eclipse spiral, start | Inside, at the top (2008 Supplementary Notes, Fig. 25) | Inside, at the top, in both |
| Shape of both spirals | Half circles about two centers, 3.7 mm apart on the calendar dial and 3 to 4.5 mm on the eclipse dial (Anastasiou and others 2014) | Even spirals |
| Calendar spiral, pointer's slot | Radii 73, 65, 58, 51 and 43 on the right-hand side seen from the back (2016 general preface, Table 1.1) | 68.2, 60.8, 53.4, 46.0 and 38.6 on that side; the groove runs from 33.0 to 70.0 |
| Eclipse spiral, pointer's slot | Radii 69, 60.7 and 52.7 on the right-hand side, and 73 ± 2 at its largest, on the left (the same, pp. 28-29) | 61.1, 52.9 and 44.7 on the right and 65.2 at its largest on the left; the groove runs from 34.4 to 67.2 |
| Where the two spirals face each other | The outer slots' radii add up to 146 ± 3, against 145.5 ± 2 between the centers: "Within the errors, the slots would indeed intersect" (the same, p. 32) | The ends of the two grooves are 9.4 apart, and the scales outside them share an edge |
| Small dials | No size found in any source read; drawn with a radius of about 12 (games, 76-year) and 13 (hour) in the 2008 Supplementary Notes, Figs. 15 and 25 | Radius 7.5 |
| Back plate | 171 wide, 313 to 316 tall (the same, p. 32) | 171 by 318 |
| Zodiac scale on the front | Radius 66 to 73, with the day ring outside it to 81 (2016 edition, front dial, p. 74) | Radius 52 to 60, day ring to 66 |
| Main wheel to strap | 15.0 (2021) | 35.1, from the 5 mm layers |
| Moon's pin and slot | Axles 1.1 apart, pin at 9.6 (2006, Fig. 6) or 9.9 (Voulgaris and others 2022) | 1.1 and 10.0 |

Both spirals are smaller than the original's, the calendar spiral by about 5 mm in radius and
the eclipse spiral by about 8. On the original the scale lies outside the slot, and the scales
of the two dials overlap where the dials face each other. The design does not engrave one scale
over another: it sizes the spirals so that the two scales meet along the line between the dials,
and that is the whole of the difference. The small dials are smaller than drawn in 2008 so that
each fits inside the first turn of its smaller spiral. The front dial is smaller so that its
pointers stay short.

**What this does and does not affect.** Every ratio, every pointer's rate and every reading on
the dials depends on tooth counts alone, and those are the published ones. The differences that
remain are in how large some gears and dials are, in a few millimeters of position that follow
from those sizes, and in the depth of the machine. Someone who builds the printed machine gets
the original's back gearing as far as it has been published, at these sizes, and not a
measured copy: the positions beside the main axle rest on Price's descriptions, one small dial
is lost, and nothing has been printed.

### The Browser Model

The JavaScript library repeats the kinematics without sharing code with the simulator. Its tests
compare its pointers with PyEphem positions at five dates from 205 BC to the present, check the
back dials at the epoch, crank the model from 1 March to 8 April 2024 and find the solar eclipse,
and find Mars's backward motion lasting about 73 days.


## 8. The Gear Table

All 69 gears, from the [simulator's output](research/gear_table.csv). "Mounted on" is "frame" for
a fixed axle. Otherwise it names the wheel that carries the axle around. A negative rate means
the gear turns against the main wheel.

~~~markdown-script
include <data.bare>
include <dataTable.bare>

async function gearTable():
    text = systemFetch('research/gear_table.csv')
    if text == null:
        markdownPrint('', '*The gear table could not be loaded.*')
        return
    endif
    data = dataParseCSV(text)
    dataTable(data, { \
        'fields': ['gear', 'teeth', 'arbor', 'mounted_on', 'driven_by', 'turns_per_year_exact', 'period_days', 'source', 'function'], \
        'precision': 2, \
        'formats': { \
            'gear': {'header': 'Gear'}, \
            'teeth': {'header': 'Teeth', 'align': 'right'}, \
            'arbor': {'header': 'Axle'}, \
            'mounted_on': {'header': 'Mounted on'}, \
            'driven_by': {'header': 'Driven by'}, \
            'turns_per_year_exact': {'header': 'Turns per year', 'align': 'right', 'nowrap': true}, \
            'period_days': {'header': 'Period (days)', 'align': 'right'}, \
            'source': {'header': 'Evidence'}, \
            'function': {'header': 'Job'} \
        } \
    })
endfunction

gearTable()
~~~

Positions, layers and printed sizes are in [layout.csv](research/layout.csv) and
[print_manifest.csv](research/print_manifest.csv). The pins and screws are in
[hardware.csv](research/hardware.csv).


## 9. Corrections Made Along the Way

A record that hides its mistakes cannot be trusted with its claims. These were found and fixed
during the project.

1. **Back cover, Part I.** The first restoration ignored surviving words in lines 2 to 14, put
   sections in the wrong order, invented lines about the handle, the date and the nodes, and
   marked some invented words as surviving. It was rewritten against the Greek text and
   translation in the 2021 Supplementary Table S1. A heading and a closing line invented for the
   front cover were removed.
2. **Gear trains.** The trains for the games dial and the 76-year dial were labeled the wrong way
   around, and the main wheel was given 224 teeth instead of 223.
3. **Planet gearing.** The project's own trains were replaced by the published ones.
4. **Carriers.** The claim that the outer planets needed separate carriers was withdrawn (M4).
5. **Saturn's 15 circuits.** Presented as a discovery, then recognized as a consequence of the
   published period relation (I4).
6. **Year numbering.** A date routine was called with the wrong year for 205 BC. The epoch new
   moons were rechecked afterward.
7. **Browser model.** The Moon's fast-and-slow correction first had the wrong sign, and the
   calendar pointer started one cell off. Both were caught by the tests against modern positions.
8. **Eclipse marks.** The first version used a pattern of its own with 51 marks and said that
   only three marks survive. Twenty do. Tested against the published edition, the pattern missed
   six of them (cells 25, 67, 78, 120, 137 and 190) and gave five more the wrong mix of Sun and
   Moon. Its index letters disagreed with the surviving ones, and four of the five surviving
   back-plate paragraphs were missing or shown as conjecture. The table and the solar paragraphs
   were replaced with the edition of Iversen and Jones 2019 (T9).
9. **Back cover, Part II.** Checked line by line against the Greek text and translation of
   Bitsakis and Jones 2016, as Part I had been. Nine lines with surviving words had been shown
   as wholly conjectural (2, 7 to 11, 14, 16 and 21). Five more showed words as surviving that
   do not survive or that belong to a neighboring line (3, 6, 15, 18 and 23). Part II was
   rewritten around the edition's words.
10. **References.** Six citations first written from memory were checked against their
   publishers. Two titles were corrected, and the study behind the 178 BC start date in M6 was
   named.
11. **Printable parts.** Release 0.1 cut the gears k2 and e6 to run at the normal distance for
   their size. In the machine k2 sits 2.0 mm off the center of its stud, which is what makes the
   Moon's speed vary, and that puts the two axles 0.37 mm closer. The teeth as first cut would
   have overlapped. Both gears were recut with shifted teeth. Release 0.1 also gave the main
   wheel teeth 4 mm thick. A crown gear cut to mesh with them had teeth only 0.8 mm thick at
   mid-height, so the main wheel's teeth were thinned to 2.4 mm, which leaves the crown's teeth
   1.5 mm.
12. **Printable parts, release 0.2.** A review found four faults, corrected in release 0.3.
   The numbers on the 76-year dial and the eclipse-hour dial ran the wrong way round for their
   pointers, which turn the opposite way from the games pointer. The collision test reported
   under Fit in Space tested some pairs of pieces in only the first three of its 120 positions,
   which was sound only for a round piece turning in place. Made to test every pair in every
   position, it found the teeth of gear d2 passing 0.1 mm inside a spacer on the next axle;
   the spacer was slimmed and gear f1 now pushes onto its sleeve. And three idler gears that
   turn on round bushings had six-sided holes.
13. **Browser model.** The whole application was put under test, which it had not been. In
   the scenarios that single out a few gears, the other gears were meant to fade and never
   did. Four smaller faults were corrected with it: reading aloud that could not be stopped
   once its panel was closed, two voices at once if the button was pressed twice, "today"
   shown a day ahead in the evening west of Greenwich, and labels appearing for hidden parts.
14. **Small points.** The paper gave one turn of the handle as 78 days; it is 78.6, so about
   79\. This record's instructions for reproducing the numbers included a step that replaces
   the design; it was removed.
15. **Design programs.** The programs that make the gear table, the layout and the printable
   parts were put under test, which they had not been, with faults planted in the design to
   see that each check catches one. Three things were found and corrected. Nothing checked
   that the axles of two meshing gears stand the distance apart that their teeth need: an axle
   moved 2 mm was reported only because one of its gears then struck a neighbor. That is now a
   check of its own. A solid turned inside out would have passed the collision test, touching
   nothing. And the list of close passes between moving pieces had stopped working in release
   0.3. The parts did not change: every file is identical to release 0.3. This record also gave
   the smallest tooth module as 0.92 mm; one pair of gears is at 0.91 mm (M8).
16. **Printable parts, release 0.3.** The teeth had too little room. Each was 0.1 mm thinner
   than a perfect fit, so the tooth sweep found no interference, but a pair would have bound
   if each printed surface came out 0.05 mm fat, which is ordinary for a home printer. Nothing
   tested the design against a printer's error. Release 0.4 doubles the room, gives the crown
   gear the same, and adds the test described under Fit in Space, which release 0.3 fails on
   all 37 pairs. It also adds a test piece for trying a pair of fine-toothed gears first. In the
   two bevel gears of the Moon ball, part of each tooth's flank lay exactly in the plane of the
   gear's back face, which left the teeth very slightly unlike one another; the flank now
   widens toward the root. Several small faults in the programs were corrected with no effect on
   the parts, among them a test for loose gears that could miss a thin stop.
17. **Browser model.** With the machine at rest, turning the mouse wheel or pinching moved the
   camera but drew no new picture until something else changed. The tests had never turned
   the wheel. They now use the mouse, the wheel and fingers as a browser sends them, start the
   model with the page's own script, and check that everything the page loads is published.
18. **Positions of the back gearing.** This record said that the layer assignments of the
   surviving gears "follow the published stacking order", and the paper said that the gear
   arrangement came from the X-ray studies. Neither was true. A comparison with the literature in
   December 2026 found that the layout program had been given only the distances between
   meshing gears, and had placed the axles behind the main wheel by search: the games dial and
   the 76-year dial are on the wrong sides, axle m is off the center line, the trains beside
   the main axle are not where the main fragment has them, and h2 and i1 are at the front of
   the stack, not the back. Ten fine-toothed gears are also larger than scale, which had not
   been stated. The design has not changed yet. The differences are now set out in section 7,
   in M8, in the paper and in the parts' README, and rebuilding the back gearing to the
   published arrangement is the next work.
19. **Inferences credited to this project.** Section 6 presented I1, I2 and I3 as this
   project's findings. The commentary of the 2016 edition already has the main point of each:
   that Jupiter's 139 days fit a circle on a circle, that Mars's 82 days exceed what any such
   circle gives, and that Venus's 224 days imply a greatest distance of 48 degrees. They are now
   credited, and each is given a statement of how much it can bear. I1 in particular was
   presented as support for the model; it is not, because the model's ratio is the modern
   value.
20. **Day counts computed with the wrong ratios.** The simulator computed the model's day
   counts and its pointer errors with modern orbit sizes typed in beside the gear data (Venus
   0.7233), not with the pin distances the model is built with (Venus 0.720). The record gave
   "0.720" and a day count that belongs to 0.7233. The simulator now uses the model's own
   numbers. The largest change is Venus, 221.1 days to 220.6; the pointer errors move in the
   second decimal place.
21. **Front cover text marked wrongly.** On the inscriptions page, four things in the planet
   entries did not match the 2016 edition. The first 349 of Mars and "each return" for Mars and
   Jupiter were in italics, as conjecture, though they survive. The first 68 of Venus was shown
   as surviving; the surviving 68 is the second, and the first is the editors' restoration.
   Venus's 49 was in brackets, though it is a surviving but doubtful reading. And Jupiter's
   cycle was given as 398 days where the editors restore "a little less than 399". The page
   now follows the edition, and shows a doubtful reading with a question mark.
22. **Gear count of the 2021 model.** M2 said the published front gearing has 32 gears. That
   is this project's count of the gears it lists for it. The paper says 34 in front of the
   main wheel.
23. **The back gearing rebuilt (parts release 0.5).** This corrects what entry 18 reported. The
   layout program no longer searches for the gears behind the main wheel. It builds them from
   the published arrangement, and the parts, the browser model and the pictures were made
   again from the result: g, b, m and n on the center line, c and d in line with b, the trains
   beside the main axle on their published sides, the games dial and the hour dial where the
   sources put them, and h2 and i1 next to the back plate. The machine has seven layers behind
   the main plate, not six, and the plates are 171 by 318 mm at the original's size. Three
   further faults were found and fixed on the way. The calendar spiral started at the top in
   the printed parts and at the side in the browser model; the two programs each held their
   own starting direction, and neither had the original's. Both now read it from the layout
   file, and it is the original's: the bottom for the calendar spiral, the top for the eclipse
   spiral. The eclipse spiral's turns were 8.5 mm apart and are now 8.2, the edition's value.
   And section 7 explained the small eclipse spiral by the hour dial sitting "closer to its
   center than the original's did", for which there was no source. What remains different
   from the fragments is listed in section 7 and in M8.
24. **What the paper's title claimed.** The paper was titled "Rebuilt from Its Own
   Instructions" and opened by asking whether building "the machine the writing describes" gives
   a device that works, answering yes. That overstated the text's part. The gears are the
   published reconstruction, which its authors fitted to the same inscriptions, so a working
   machine is not a test of the restored text. The text decides the displays, and is checked
   against the machine afterward (section 6). The title, the opening, the method and the
   pages' descriptions now say so.


## 10. How to Dispute This Record

The quickest ways to show that something here is wrong:

- **Text.** Compare any plain or bracketed word on the [inscriptions page](#url=inscriptions.md)
  with the 2016 edition. A word shown as surviving that the edition does not print is an error
  here.
- **Structure.** Find a surviving phrase whose position on its plate breaks the reading order of
  T2 or T3.
- **Calendar.** Test the thirteen-month years of T8 against any further year label or month
  name.
- **Eclipse marks.** Compare the 49 marks on the inscriptions page with section 2.4 and Table 5
  of Iversen and Jones 2019, or argue for another scheme.
- **Day counts.** Recompute section 6 with other readings of the front cover numbers. The
  program is [sim.py](research/src/antikythera/sim.py).
- **Gears.** Check any tooth count in section 8 against Table S8 and Figures S21 and S23 of the
  2021 Supplementary Information.
- **Fit.** Compare the positions in [layout.csv](research/layout.csv), divided by 1.85, with
  any measured position of an axle. The table in section 7 lists the differences already
  known.

To reproduce the numbers:

~~~
cd research
make commit
build/venv/system/bin/python3 -m antikythera.sim
build/venv/system/bin/python3 -m antikythera.parts
build/venv/system/bin/python3 -m antikythera.export_js
~~~

`make commit` installs what the programs need (numpy, shapely, trimesh, mapbox-earcut, manifold3d
and ephem) and runs their tests, which build every part and run every check described above. The
three programs read the layout stored in `layout.csv` and `layout_meta.json` and give the same
results on any computer. The layout itself comes from `antikythera.layout`, which writes the
same two files on any computer. Behind the main wheel it builds the published arrangement from
the facts listed in section 7, each of which is written in the program with its source. In
front of the main wheel, where nothing survives, it uses an arrangement that a random search
once found. Run with `--search` it looks again, and settles on a different, equally valid
arrangement on a different computer, which the printable parts would no longer match.

The JavaScript tests run with `make commit` in the project repository.


## 11. References

- Anastasiou, Seiradakis, Carman and Efstathiou, "The Antikythera Mechanism: The Construction of the Metonic Pointer and the Back Plate Spirals", *Journal for the History of Astronomy* 45 (2014).
- Antikythera Mechanism Research Project, [*The Inscriptions of the Antikythera Mechanism*](https://archive.nyu.edu/handle/2451/71597), *Almagest* 7.1 (2016). A set of papers by Anastasiou, Bitsakis, Jones, Steele, Zafeiropoulou and colleagues. Cited here by part: the general preface (measurements of the plates and dials), the front dial, the back dials, the back cover and the front cover.
- Budiselic, Thoeni, Dubno and Ramsey, ["The Antikythera Mechanism: Evidence of a Lunar Calendar", parts 1 and 2](https://bhi.co.uk/wp-content/uploads/2020/12/BHI-Antikythera-Mechanism-Evidence-of-a-Lunar-Calendar.pdf), British Horological Institute (2020).
- Carman and Evans, ["On the epoch of the Antikythera mechanism and its eclipse predictor"](https://doi.org/10.1007/s00407-014-0145-5), *Archive for History of Exact Sciences* 68 (2014).
- Freeth, Bitsakis, Moussas, Seiradakis, Tselikas, Mangou, Zafeiropoulou, Hadland, Bate, Ramsey, Allen, Crawley, Hockley, Malzbender, Gelb, Ambrisco and Edmunds, ["Decoding the ancient Greek astronomical calculator known as the Antikythera Mechanism"](https://doi.org/10.1038/nature05357), *Nature* 444 (2006).
- Freeth, Jones, Steele and Bitsakis, ["Calendars with Olympiad display and eclipse prediction on the Antikythera Mechanism"](https://doi.org/10.1038/nature07130), *Nature* 454 (2008).
- Freeth, ["Eclipse prediction on the ancient Greek astronomical calculating machine known as the Antikythera Mechanism"](https://doi.org/10.1371/journal.pone.0103275), *PLoS ONE* 9 (2014).
- Efstathiou, Basiakoulis, Efstathiou, Anastasiou and Seiradakis, ["Determination of the gears geometrical parameters necessary for the construction of an operational model of the Antikythera Mechanism"](https://doi.org/10.1016/j.mechmachtheory.2012.01.020), *Mechanism and Machine Theory* 52 (2012). Not read for this record; its table of gears is known here from Tsigkros 2015.
- Evans, Carman and Thorndike, ["Solar Anomaly and Planetary Displays in the Antikythera Mechanism"](https://doi.org/10.1177/002182861004100101), *Journal for the History of Astronomy* 41 (2010).
- Freeth and Jones, ["The Cosmos in the Antikythera Mechanism"](https://dlib.nyu.edu/awdl/isaw/isaw-papers/4/), *ISAW Papers* 4 (2012).
- Freeth, Higgon, Dacanalis, MacDonald, Georgakopoulou and Wojcik, ["A Model of the Cosmos in the ancient Greek Antikythera Mechanism"](https://doi.org/10.1038/s41598-021-84310-w), *Scientific Reports* 11 (2021), with Supplementary Information.
- Iversen, ["The calendar on the Antikythera Mechanism and the Corinthian family of calendars"](https://ascsa.edu.gr/publications/hesperia/article/86/1/129-203), *Hesperia* 86 (2017).
- Iversen and Jones, ["The Back Plate Inscription and eclipse scheme of the Antikythera Mechanism revisited"](https://link.springer.com/article/10.1007/s00407-019-00229-9), *Archive for History of Exact Sciences* 73 (2019).
- Jones, ["The Epoch Dates of the Antikythera Mechanism"](https://dlib.nyu.edu/awdl/isaw/isaw-papers/17), *ISAW Papers* 17 (2020).
- Meeus, *Astronomical Algorithms*, 2nd edition (1998).
- Price, *Gears from the Greeks: The Antikythera Mechanism, a Calendar Computer from ca. 80 B.C.* (1974).
- Tsigkros, [*Mathematical aspects of the Antikythera Mechanism*](http://dynamics.mi.fu-berlin.de/preprints/TsigkrosBachelorarbeit%202015-02-04.pdf), bachelor's thesis, Freie Universität Berlin (2015). Table 3 reproduces the gear table of Efstathiou and others 2012.
- Voulgaris, Mouratidis and Vossinakis, ["Reconstructing the lost eclipse events of the Saros spiral applying the Draconic gearing on the Antikythera Mechanism"](https://arxiv.org/abs/2208.10997), arXiv:2208.10997 (2022). Page 22 gives the pin distance of the Moon's pin and slot.
- Voulgaris, Mouratidis and Vossinakis, ["The Initial Calibration Date of the Antikythera Mechanism after the Saros spiral mechanical Apokatastasis"](https://arxiv.org/abs/2203.15045), *Almagest* 14.1 (2023).
- Woan and Bayley, ["An Improved Calendar Ring Hole-Count for the Antikythera Mechanism: A Fresh Analysis"](https://arxiv.org/abs/2403.00040), *Horological Journal* (2024).
- Wright, "A planetarium display for the Antikythera mechanism", *Horological Journal* 144 (2002).
- Wright, "Counting Months and Years: The Upper Back Dial of the Antikythera Mechanism", *Bulletin of the Scientific Instrument Society* 87 (2005).
