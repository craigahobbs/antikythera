import contextlib
import csv
import io
import json
import math
import os
import re
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest import mock
import zipfile

import numpy as np
from shapely.geometry import Polygon, box
import trimesh

from antikythera import layout, parts, sim
from antikythera.solid import Assembly, circle, extrude, gear_polygon, moved, rz, to_manifold, tr


RESEARCH = os.path.join(os.path.dirname(__file__), os.pardir, os.pardir)


@contextlib.contextmanager
def design(change=None):
    """A copy of the design in a temporary folder laid out like the repository. `change` may alter its settings."""
    with TemporaryDirectory() as folder:
        data = os.path.join(folder, 'research')
        os.makedirs(os.path.join(folder, 'static', 'paper'))
        os.makedirs(data)
        for name in ('gear_table.csv', 'layout.csv', 'layout_meta.json', 'parts_readme.md', 'pyproject.toml'):
            shutil.copy(os.path.join(RESEARCH, name), data)
        shutil.copy(os.path.join(RESEARCH, os.pardir, 'static', 'paper', 'layout.png'), os.path.join(folder, 'static', 'paper'))
        if change is not None:
            with open(os.path.join(data, 'layout_meta.json'), encoding='utf-8') as file_:
                meta = json.load(file_)
            change(meta)
            with open(os.path.join(data, 'layout_meta.json'), 'w', encoding='utf-8') as file_:
                json.dump(meta, file_)
        yield folder


def generate(folder, *args):
    """Run the parts generator on the design in `folder`: its exit code, what it printed, and its problems."""
    with contextlib.redirect_stdout(io.StringIO()) as stdout, contextlib.redirect_stderr(io.StringIO()) as stderr:
        try:
            parts.main(['--data', os.path.join(folder, 'research'), *args])
            code = 0
        except SystemExit as exit_:
            code = exit_.code
    printed = stdout.getvalue()
    return code, printed, stderr.getvalue(), [line[4:] for line in printed.splitlines() if line.startswith('  - ')]


def read(*path):
    with open(os.path.join(*path), encoding='utf-8', newline='') as file_:
        return file_.read()


class TestDesign(unittest.TestCase):
    """The committed design, built once with everything turned on: it must have no problems."""

    @classmethod
    def setUpClass(cls):
        stack = contextlib.ExitStack()
        cls.addClassCleanup(stack.close)
        cls.folder = stack.enter_context(design())
        cls.zip = os.path.join(cls.folder, 'antikythera-parts-test.zip')
        cls.code, cls.printed, cls.errors, cls.problems = generate(
            cls.folder, '--zip', cls.zip, '--view-size', '96', '--loose', '0.5', '--tight', '0.3'
        )
        with open(os.path.join(cls.folder, 'research', 'print_manifest.csv'), encoding='utf-8', newline='') as file_:
            cls.manifest = list(csv.DictReader(file_))

    def test_no_problems(self):
        self.assertEqual(self.problems, [])
        self.assertEqual(self.code, 0)
        self.assertIn('PROBLEMS: none\n', self.printed)

    def test_whole_machine_check(self):
        found = re.search(r'Whole-machine check: (\d+) pieces in (\d+) moving frames, 120 positions, (\d+) pair tests, '
                          r'0 overlapping pairs\n', self.printed)
        self.assertIsNotNone(found)
        pieces, frames, tests = (int(number) for number in found.groups())
        self.assertGreater(pieces, 250)
        self.assertGreater(frames, 50)
        self.assertGreater(tests, 60000)
        self.assertIn('  collision check: position 1 of 120, ', self.errors)
        self.assertIn('  collision check: position 111 of 120, ', self.errors)

    def test_gear_checks(self):
        self.assertIn('Tooth sweep on 37 meshing pairs: worst overlap 0.0000 mm2 ', self.printed)
        self.assertRegex(self.printed, r'Printed 0\.075 mm fat on every tooth surface, axles 0\.1 mm close: worst overlap 0\.0000 mm2 '
                         r'\(\w+~\w+\); contact ratios 1\.45 to 1\.76\n')
        self.assertIn('Axles of meshing pairs: farthest from the distance their teeth need 0.0000 mm ', self.printed)
        found = re.search(r'Crown gear a1: teeth ([\d.]+) mm thick at the root, ([\d.]+) mm at mid-height, ([\d.]+) mm near the tip',
                          self.printed)
        root, middle, tip = (float(number) for number in found.groups())
        self.assertGreater(root, middle)
        self.assertGreater(middle, 1.2)
        self.assertGreater(tip, 0.8)

    def test_lists_are_the_committed_ones(self):
        # The print list and the hardware list in the repository are the generator's output for this design
        for name in ('print_manifest.csv', 'hardware.csv'):
            with self.subTest(name=name):
                written = read(self.folder, 'research', name)
                self.assertEqual(written, read(RESEARCH, name))
                self.assertEqual(written, read(self.folder, 'build', 'parts', name))

    def test_manifest(self):
        self.assertEqual(len({row['part'] for row in self.manifest}), len(self.manifest))
        for row in self.manifest:
            with self.subTest(part=row['part']):
                self.assertEqual(row['closed_mesh'], 'yes')
                self.assertEqual(row['fits_bed'], 'yes')
                self.assertGreater(int(row['qty']), 0)
                self.assertGreater(float(row['volume_cm3']), 0)
                self.assertGreater(os.path.getsize(os.path.join(self.folder, 'build', 'parts', row['file'])), 684)
        gears = {row['part'].split('_')[1]: row for row in self.manifest if row['kind'] == 'gear' and row['teeth'].isdigit()}
        self.assertEqual(gears['d2']['teeth'], '127')
        self.assertEqual(gears['d2']['arbor'], 'D')
        for name, row in gears.items():
            self.assertEqual(int(row['teeth']), layout.Z[name], name)

    def test_mesh_test_rig(self):
        # The test piece for the teeth, with its two gears on its posts and turned through three teeth: nothing collides,
        # and the teeth pass with the play they were given
        folder = os.path.join(self.folder, 'build', 'parts')
        rows = {row['part']: row for row in self.manifest}
        self.assertEqual(rows['fit_test_mesh']['kind'], 'test')
        reach = float(rows['gear_h2_15t']['module_mm']) * (15 + 60) / 2
        assembly = Assembly()
        assembly.frame('fixed', lambda t: np.eye(4), axis='rig')
        assembly.frame('h', lambda t: tr(0, 0, 3.4) @ rz(-math.tau * t), axis='h')
        assembly.frame('i', lambda t: tr(reach, 0, 3.4) @ rz(math.pi + math.pi / 60 + math.tau * t / 4), axis='i')
        for name, frame in (('fit_test_mesh', 'fixed'), ('gear_h2_15t', 'h'), ('gear_i1_60t', 'i')):
            mesh = trimesh.load_mesh(os.path.join(folder, name + '.stl'))
            if frame != 'fixed':
                # A part's file is centered on its outline for printing; a gear goes on its post by its bore, the
                # smallest hole in it
                loops = [Polygon(loop) for loop in to_manifold(mesh).slice(2.0).to_polygons()]
                bore = min(loops, key=lambda loop: loop.area).centroid
                mesh = moved(mesh, tr(-bore.x, -bore.y, 0))
            assembly.part(name, mesh, 'test')
            assembly.place(name, frame)
        times = [step / 150 for step in range(31)]
        self.assertEqual(assembly.collisions(times, tolerance=0.01), ([], 3 * 31))
        gaps = {frozenset((first, second)): gap for gap, _, first, second in assembly.tight_spots(times, 0.5, set())}
        self.assertAlmostEqual(gaps[frozenset(('gear_h2_15t', 'gear_i1_60t'))], 0.188, delta=0.005)

    def test_summary(self):
        pieces = sum(int(row['qty']) for row in self.manifest)
        self.assertIn(f'Wrote {len(self.manifest)} part files ({pieces} pieces) to ', self.printed)
        self.assertIn('Scale 1.85x, bed 250 mm, gear thickness 4 mm, layer pitch 5 mm\n', self.printed)
        self.assertRegex(self.printed, r'Hardware: \d+ pins of 3 mm \(\d\.\d\d m in all, longest \d+(\.\d+)? mm\), \d+ pins of 2 mm, '
                         r'\d+ M3 screws\n')
        self.assertRegex(self.errors, r'\(\d+ s\)\n$')

    def test_loose_and_tight(self):
        # Pieces free to slide and close passes are listed, not counted as problems
        self.assertRegex(self.errors, r'  free to slide (either way|toward the \w+): \w+(#\d+)? \(on \w+\)\n')
        gaps = re.findall(r'  gap (\d\.\d\d) mm: (\S+) / (\S+) \(at \d+\.\d\d\d years\)\n', self.errors)
        self.assertGreater(len(gaps), 10)
        for gap, first, second in gaps:
            self.assertLessEqual(float(gap), 0.3)
            self.assertNotEqual(first, second)

    def test_views(self):
        views = os.path.join(self.folder, 'build', 'parts', 'views')
        self.assertEqual(sorted(os.listdir(views)), [
            'back.png', 'back_open.png', 'front.png', 'front_inner.png', 'front_open.png', 'oblique.png', 'oblique_back.png',
            'oblique_open.png', 'side.png'
        ])
        for name in os.listdir(views):
            with open(os.path.join(views, name), 'rb') as file_:
                self.assertEqual(file_.read(8), b'\x89PNG\r\n\x1a\n', name)

    def test_zip(self):
        self.assertRegex(self.printed, r'Packed \d+ files into \S+antikythera-parts-test\.zip \(\d+\.\d MB\)\n')
        with zipfile.ZipFile(self.zip) as packed:
            names = packed.namelist()
            self.assertEqual({name.split('/')[0] for name in names}, {'antikythera-parts-test'})
            inside = [name.split('/', 1)[1] for name in names]
            self.assertEqual(inside[:4], ['README.md', 'layout.png', 'print_manifest.csv', 'hardware.csv'])
            self.assertEqual(sorted(name for name in inside if name.endswith('.stl')), sorted(row['file'] for row in self.manifest))
            self.assertEqual(sum(name.startswith('views/') for name in inside), 9)
            self.assertEqual([name for name in inside if name.startswith('source/')], [
                'source/pyproject.toml', 'source/gear_table.csv', 'source/layout.csv', 'source/layout_meta.json',
                'source/src/antikythera/LICENSE_DEJAVU', 'source/src/antikythera/__init__.py',
                'source/src/antikythera/dejavu_sans_bold.json', 'source/src/antikythera/eclipse_marks.py',
                'source/src/antikythera/export_js.py', 'source/src/antikythera/layout.py', 'source/src/antikythera/lettering.py',
                'source/src/antikythera/parts.py', 'source/src/antikythera/sim.py', 'source/src/antikythera/solid.py'
            ])
            self.assertEqual(len(inside), 4 + len(self.manifest) + 9 + 14)
            self.assertEqual(packed.read('antikythera-parts-test/README.md').decode('utf-8'), read(RESEARCH, 'parts_readme.md'))
            self.assertEqual(packed.read('antikythera-parts-test/print_manifest.csv').decode('utf-8'),
                             read(RESEARCH, 'print_manifest.csv'))
            for info in packed.infolist():
                self.assertEqual(info.date_time, (2026, 1, 1, 0, 0, 0))


class TestPartsOnly(unittest.TestCase):

    def test_parts_only(self):
        # Without the whole-machine check, the pictures and the zip: the parts and the two lists
        with design() as folder:
            out = os.path.join(folder, 'parts')
            code, printed, errors, problems = generate(folder, '--steps', '0', '--out', out)
            names = os.listdir(out)
            self.assertEqual(read(out, 'print_manifest.csv'), read(RESEARCH, 'print_manifest.csv'))
        self.assertEqual((code, problems), (0, []))
        self.assertIn('Whole-machine check: skipped\nPROBLEMS: none\n', printed)
        self.assertNotIn('Packed', printed)
        self.assertNotIn('collision check', errors)
        self.assertNotIn('views', names)
        self.assertIn('gear_b1_b2_main_wheel.stl', names)
        self.assertEqual(sum(name.endswith('.stl') for name in names) + 2, len(names))


class TestFaults(unittest.TestCase):
    """Designs with a fault planted in them: the generator must say so, fail, and pack nothing."""

    def test_teeth_too_thin(self):
        with design() as folder:
            code, printed, _, problems = generate(folder, '--steps', '0', '--backlash', '0.7')
        self.assertEqual(code, 1)
        self.assertIn('Whole-machine check: skipped\n', printed)
        self.assertIn(f'PROBLEMS: {len(problems)}\n', printed)
        self.assertIn('d1: pointed teeth (tip land -0.05 mm)', problems)
        self.assertEqual({problem.split(': ')[1][:13] for problem in problems}, {'pointed teeth'})

    def test_teeth_too_fat(self):
        with design() as folder:
            code, _, _, problems = generate(folder, '--steps', '0', '--backlash', '-0.5')
        self.assertEqual(code, 1)
        self.assertEqual(sum('a1: teeth only ' in problem for problem in problems), 1)
        self.assertIn('teeth of b2 and c1 interfere (overlap 3.474 mm2)', problems)
        self.assertEqual(sum('interfere' in problem for problem in problems), 37)
        self.assertEqual(sum('would bind' in problem for problem in problems), 0)

    def test_teeth_too_close_for_a_printer(self):
        # The clearance of releases 0.1 to 0.3: right on paper, but with no room for a printer's error
        with design() as folder:
            code, printed, _, problems = generate(folder, '--steps', '0', '--backlash', '0.10')
        self.assertEqual(code, 1)
        self.assertIn('Tooth sweep on 37 meshing pairs: worst overlap 0.0000 mm2 ', printed)
        self.assertIn('teeth of b2 and c1 would bind if printed 0.075 mm fat with their axles 0.1 mm close (overlap 0.354 mm2)', problems)
        self.assertEqual(sum('would bind' in problem for problem in problems), 37)
        self.assertEqual(len(problems), 37)

    def test_contact_ratio(self):
        # Every pair has between 1.45 and 1.76 teeth in mesh, so a demand for 1.5 fails some pairs and not others
        with design() as folder, mock.patch.object(parts, 'CONTACT_MIN', 1.5):
            code, _, _, problems = generate(folder, '--steps', '0')
        self.assertEqual(code, 1)
        self.assertIn('teeth of p2 and q1 have a contact ratio of only 1.45', problems)
        self.assertTrue(0 < len(problems) < 37)
        self.assertEqual({problem.split(' have ')[1][:24] for problem in problems}, {'a contact ratio of only '})

    def test_small_bed(self):
        def change(meta):
            meta['bed'] = 100.0
        with design(change) as folder:
            code, _, _, problems = generate(folder, '--steps', '0')
            with open(os.path.join(folder, 'research', 'print_manifest.csv'), encoding='utf-8', newline='') as file_:
                rows = {row['part']: row for row in csv.DictReader(file_)}
        self.assertEqual(code, 1)
        self.assertIn('gear_d2_127t: does not fit a 100 mm bed (119 x 119)', problems)
        self.assertEqual(rows['gear_d2_127t']['fits_bed'], 'NO')
        self.assertEqual(rows['gear_h2_15t']['fits_bed'], 'yes')
        self.assertEqual(sum(row['fits_bed'] == 'NO' for row in rows.values()), len(problems))

    def test_moved_axle(self):
        # An axle 2 mm from where its gears mesh: the gears' spacing is wrong, and one of them now hits a neighbor
        def change(meta):
            meta['back']['D'][0] += 2.0
        with design(change) as folder:
            packed = os.path.join(folder, 'parts.zip')
            code, printed, errors, problems = generate(folder, '--steps', '3', '--zip', packed, '--view-size', '48')
            self.assertFalse(os.path.exists(packed))
        self.assertEqual(code, 1)
        self.assertNotIn('Packed', printed)
        self.assertIn('  collision check: position 1 of 3, ', errors)
        self.assertEqual(problems, [
            'the axles of c2 and d1 are 32.69 mm apart; their teeth need 33.12 mm',
            'the axles of d2 and e2 are 71.91 mm apart; their teeth need 73.14 mm',
            'gear_d2_127t and gear_e2_32t_tube overlap by 18.2 mm3 (at 10.212 years)',
            'gear_c2_48t and gear_d1_24t overlap by 0.4 mm3 (at 10.212 years)'
        ])
        self.assertRegex(printed, r'3 positions, \d+ pair tests, 2 overlapping pairs\n')

    def test_dials_too_large(self):
        # The two spirals' scales may touch along the line between them, and no more: a Metonic spiral 6 mm larger,
        # or an eclipse spiral that starts at the bottom and so ends there, would put one scale's marks in the other's
        def larger(meta):
            meta['dials']['metonic'][1] += 6.0

        def turned(meta):
            meta['dial_start_deg']['saros'] = 270.0
        for change, shared in ((larger, 106), (turned, 59)):
            with self.subTest(change=change.__name__), design(change) as folder:
                code, _, _, problems = generate(folder, '--steps', '0')
                self.assertEqual(code, 1)
                self.assertEqual(problems, [f'the scales of the two spiral dials overlap ({shared} mm2)'])

    def test_small_dials_too_large(self):
        # A small dial must lie inside the first turn of its spiral, clear of the groove
        def change(meta):
            meta['subdial_radius'] = 20.0
        with design(change) as folder:
            code, _, _, problems = generate(folder, '--steps', '0')
        self.assertEqual(code, 1)
        self.assertEqual(problems, [f'the small dial on {arbor} does not fit inside the first turn of its spiral' for arbor in 'OQI'])

    def test_wrong_gear_ratio(self):
        with design() as folder, mock.patch.dict(sim.RATE, {'D': sim.RATE['D'] * 2}):
            code, _, _, problems = generate(folder, '--steps', '0')
        self.assertEqual(code, 1)
        self.assertEqual(problems, ['arbor D turns 3.3684 a year in the assembly, 6.7368 in the gear table'])

    def test_bore_too_wide(self):
        # Wider hexagonal bores leave too little of the small gears, and cut their spacers into pieces
        with design() as folder, mock.patch.object(parts, 'HEX_BORE', 9.0):
            code, _, _, problems = generate(folder, '--steps', '0')
        self.assertEqual(code, 1)
        self.assertIn('h2: only 0.66 mm of material around the bore', problems)
        self.assertIn('spacer_5mm: 6 separate bodies in one part', problems)
        self.assertIn('spacer_5mm: only 0.04 cm2 on the bed', problems)


class TestCheckPart(unittest.TestCase):

    def test_good(self):
        measured, faults = parts.check_part(extrude(box(0, 0, 30, 20), 5), 250.0)
        self.assertEqual(faults, [])
        self.assertEqual(measured, {
            'size_x_mm': '30.0', 'size_y_mm': '20.0', 'height_mm': '5.0', 'volume_cm3': '3.00', 'closed_mesh': 'yes',
            'fits_bed': 'yes', 'on_bed_cm2': '6.0', 'overhang_cm2': '0.0'
        })

    def test_overhang(self):
        # A mushroom: the underside of its cap hangs in the air
        mesh = trimesh.boolean.union([extrude(circle(5, n=64), 10), extrude(circle(15, n=64), 3, 9.9)], engine='manifold')
        measured, faults = parts.check_part(mesh, 250.0)
        self.assertEqual(faults, [])
        self.assertAlmostEqual(float(measured['on_bed_cm2']), math.pi * 0.25, places=1)
        self.assertAlmostEqual(float(measured['overhang_cm2']), math.pi * (2.25 - 0.25), places=1)

    def test_too_large(self):
        measured, faults = parts.check_part(extrude(box(0, 0, 246, 20), 5), 250.0)
        self.assertEqual(faults, ['does not fit a 250 mm bed (246 x 20)'])
        self.assertEqual(measured['fits_bed'], 'NO')
        self.assertEqual(parts.check_part(extrude(box(0, 0, 245, 20), 5), 250.0)[1], [])

    def test_too_tall(self):
        self.assertEqual(parts.check_part(extrude(box(0, 0, 20, 20), 251), 250.0)[1], ['does not fit a 250 mm bed (20 x 20)'])

    def test_open(self):
        mesh = extrude(box(0, 0, 30, 20), 5)
        mesh.update_faces(np.arange(len(mesh.faces)) != 0)
        measured, faults = parts.check_part(mesh, 250.0)
        self.assertEqual(faults[:2], ['mesh not closed', '0 separate bodies in one part'])
        self.assertEqual(measured['closed_mesh'], 'NO')

    def test_separate_bodies(self):
        mesh = trimesh.util.concatenate([extrude(box(0, 0, 10, 10), 5), extrude(box(20, 0, 30, 10), 5)])
        self.assertEqual(parts.check_part(mesh, 250.0)[1], ['2 separate bodies in one part'])

    def test_little_on_the_bed(self):
        measured, faults = parts.check_part(extrude(box(0, 0, 3, 3), 5), 250.0)
        self.assertEqual(faults, ['only 0.09 cm2 on the bed'])
        self.assertEqual(measured['on_bed_cm2'], '0.1')


class TestHelpers(unittest.TestCase):

    def test_wrap(self):
        self.assertAlmostEqual(parts.wrap(0.5), 0.5)
        self.assertAlmostEqual(parts.wrap(math.pi + 0.5), -math.pi + 0.5)
        self.assertAlmostEqual(parts.wrap(-math.pi - 0.5), math.pi - 0.5)

    def test_pol(self):
        x, y = parts.pol(2.0, 90)
        self.assertAlmostEqual(x, 0.0)
        self.assertAlmostEqual(y, 2.0)

    def test_prism(self):
        mesh = parts.prism(box(0, 0, 2, 3), 1.0, 5.0)
        self.assertAlmostEqual(mesh.volume, 24.0)
        self.assertEqual(mesh.bounds[:, 2].tolist(), [1.0, 5.0])

    def test_layers(self):
        # Given out of order; the upper piece starts a hair inside the lower one, so the two join into one solid
        mesh = parts.layers((box(0, 0, 10, 10), 2.0, 3.0), (box(0, 0, 20, 20), 0.0, 2.0))
        self.assertAlmostEqual(mesh.volume, 900.0)
        self.assertEqual(mesh.bounds[:, 2].tolist(), [0.0, 3.0])
        self.assertEqual(parts.check_part(mesh, 250.0)[1], [])

    def test_bore(self):
        self.assertAlmostEqual(parts.bore_shape(('round', 2.0)).area, math.pi * 4, places=1)
        self.assertEqual(parts.bore_radius(('round', 2.0)), 2.0)
        self.assertAlmostEqual(parts.bore_shape(('hex', 6.0)).area, 6.0 * 6.0 * math.sqrt(3) / 2)
        self.assertAlmostEqual(parts.bore_radius(('hex', 6.0)), 6.0 / math.sqrt(3))

    def test_contact_ratio(self):
        # Two standard 20-tooth gears of module 1: about 1.56 with full-height teeth; these teeth are 0.05 shorter
        first = gear_polygon(20, 1.0, 0.0, 0.1)[1]
        self.assertAlmostEqual(parts.contact_ratio(first, first, 20.0, 1.0), 1.4913, places=3)
        # Farther apart, less of each tooth takes part
        self.assertAlmostEqual(parts.contact_ratio(first, first, 20.3, 1.0), 1.2091, places=3)
        large = gear_polygon(60, 1.0, 0.0, 0.1)[1]
        self.assertGreater(parts.contact_ratio(first, large, 40.0, 1.0), parts.contact_ratio(first, first, 20.0, 1.0))

    def test_tooth_overlap(self):
        first, second = gear_polygon(20, 1.0, 0.0, 0.1)[0], gear_polygon(30, 1.0, 0.0, 0.1)[0]
        self.assertEqual(parts.tooth_overlap(first, 20, second, 30, 25.0), 0.0)
        self.assertGreater(parts.tooth_overlap(first, 20, second, 30, 24.5), 0.02)
        fat = gear_polygon(30, 1.0, 0.0, -0.3)[0]
        self.assertGreater(parts.tooth_overlap(first, 20, fat, 30, 25.0), 0.02)


class TestEngrave(unittest.TestCase):

    SLAB = box(0, 0, 10, 10)
    ART = box(2, 2, 4, 4)

    def areas(self, slabs):
        return [(round(shape.area, 6), z0, z1) for shape, z0, z1 in slabs]

    def test_top(self):
        # The slab is split at the engraving's depth and the upper piece is cut
        self.assertEqual(self.areas(parts.engrave([(self.SLAB, 0.0, 3.0)], self.ART, 2.4, 'top')), [(100.0, 0.0, 2.4), (96.0, 2.4, 3.0)])

    def test_bottom(self):
        self.assertEqual(self.areas(parts.engrave([(self.SLAB, 0.0, 3.0)], self.ART, 0.6, 'bottom')), [(100.0, 0.6, 3.0), (96.0, 0.0, 0.6)])

    def test_top_stack(self):
        # Slabs wholly above the depth are cut, slabs wholly below are left alone
        slabs = [(self.SLAB, 0.0, 1.0), (self.SLAB, 1.0, 2.0), (self.SLAB, 2.0, 3.0)]
        self.assertEqual(self.areas(parts.engrave(slabs, self.ART, 1.0, 'top')), [(100.0, 0.0, 1.0), (96.0, 1.0, 2.0), (96.0, 2.0, 3.0)])

    def test_bottom_stack(self):
        slabs = [(self.SLAB, 0.0, 1.0), (self.SLAB, 1.0, 2.0), (self.SLAB, 2.0, 3.0)]
        self.assertEqual(self.areas(parts.engrave(slabs, self.ART, 2.0, 'bottom')), [(96.0, 0.0, 1.0), (96.0, 1.0, 2.0), (100.0, 2.0, 3.0)])


class TestMotion(unittest.TestCase):

    def setUp(self):
        # Two fixed arbors and one carried round on the main wheel, 10 mm from its center
        self.motion = parts.Motion({'B': (0.0, 0.0), 'FIX': (0.0, 0.0), 'C': (30.0, 40.0), 'E3': (0.0, -50.0)},
                                   {'ME1': (10.0, 0.0), 'K1': (3.0, 0.0)}, {})

    def test_main_wheel(self):
        # One turn a year, clockwise seen from the front
        self.assertEqual(self.motion.angle('B', 0.25), -math.pi / 2)
        self.assertEqual(self.motion.angle('FIX', 0.25), 0.0)

    def test_position(self):
        self.assertEqual(self.motion.position('C', 0.25), (30.0, 40.0))
        x, y = self.motion.position('ME1', 0.25)
        self.assertAlmostEqual(x, 0.0)
        self.assertAlmostEqual(y, -10.0)

    def test_place(self):
        self.assertEqual(self.motion.place('C', None), (30.0, 40.0))
        self.assertEqual(self.motion.place('ME1', 'B'), (10.0, 0.0))
        self.assertEqual(self.motion.place('C', 'B'), (0.0, 0.0))

    def test_gear_pair(self):
        # c1 (38 teeth) is driven by b2 (64 teeth) on the main wheel: it turns the other way, 64/38 times as fast
        turned = self.motion.angle('C', 0.1) - self.motion.angle('C', 0.0)
        self.assertAlmostEqual(turned, math.tau * 0.1 * 64 / 38)
        self.assertAlmostEqual(-turned / (math.tau * 0.1), float(sim.RATE['C']))
        self.assertIs(self.motion.angle('C', 0.1), self.motion.angle('C', 0.1))

    def test_matrix(self):
        matrix = self.motion.matrix('C')(0.0)
        self.assertEqual(matrix[:3, 3].tolist(), [30.0, 40.0, 0.0])
        angle = self.motion.angle('C', 0.0)
        self.assertAlmostEqual(matrix[0, 0], math.cos(angle))
        self.assertAlmostEqual(matrix[1, 0], math.sin(angle))
