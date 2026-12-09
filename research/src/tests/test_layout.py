"""
Tests of the layout program. Most of the numbers expected here were taken from the program itself, so they hold
its results where they are; what the back gearing must agree with in the published studies is tested as such
(TestBuildBack.test_published). Nothing writes outside a temporary folder: the committed layout.csv and
layout_meta.json, which the printable parts are made from, are only read.
"""
import contextlib
import csv
import io
import json
import math
import os
import random
import re
import tempfile
import unittest
from unittest import mock
from xml.etree import ElementTree

from antikythera import layout

RESEARCH = os.path.join(os.path.dirname(__file__), os.pardir, os.pardir)
SVG = "{http://www.w3.org/2000/svg}"

# The committed design (research/layout_meta.json) was made at 1.85 times the original size with a 0.92 mm smallest
# module, a 3.6 mm hub and 0.75 mm of clearance (printed mm). Behind b1 it is built from the published arrangement;
# in front of b1 from these variables, which a search found.
K = 1.85
FLOOR, HUB, CLEAR = 0.92 / K, 3.6 / K, 0.75 / K
DESIGN_FRONT = [-27.254442085016024, -1, 147.79768448982372, 1, 1, 119.68047726536224, -82.1468019437013, 1,
                -21.98982292220454, 1, 17.212982032754507, -1, -177.17574871203163, 1, 1, 1, -1]

# The back arrangement with three of its lengths changed: the dials too near their neighbours, and too near each other
CROWDED = {"yG": 62.0, "nq": 12.0, "gi": 12.0}
# Front variables chosen by hand, inside their bounds: layouts full of collisions
FRONT_A = [0.0, -1, 180.0, -1, -1, 0.0, 90.0, -1, 0.0, 1, 90.0, -1, 180.0, 1, -1, -1, 1]
FRONT_B = [0.0, -1, 180.0, -1, -1, 60.0, 90.0, 1, 0.0, 1, 90.0, -1, 180.0, 1, 1, 1, -1]

BACK_GEARS = ["b1", "b2", "c1", "l1", "c2", "d1", "l2", "m1", "e1", "b3", "m2", "n1", "e2", "d2", "n2", "o1", "e4", "f1", "n3",
              "p1", "e3", "m3", "p2", "q1", "e5", "f2", "g1", "e6", "g2", "h1", "h2", "i1"]
STRAP_GEARS = ["f51", "me2", "ve2", "f49", "dr2", "dr3", "dr4", "me3", "me4", "me5", "ve3", "ve4", "r1"]
CP_GEARS = ["f56", "x52", "su3", "x64", "sa3", "sa4", "sa5", "sa6", "sa7", "ju3", "ju4", "ju5", "ju6", "ju7", "ma3", "ma4",
            "ma5", "ma6", "ma7"]

# What the program prints for the design, and with planetary gearing chosen by hand at another size
STDOUT_DESIGN = """
=== Behind b1 (lunar train, back dials) ===
parts checked: 48; collisions: 0; closure or boundary error: 0.000 mm

=== In front of b1 (Cosmos gearing) ===
parts checked: 82; collisions: 0; closure or boundary error: 0.000 mm

=== Result ===
back axles (original mm): {'C': (-6.1, -24.6), 'D': (-10.5, -42.0), 'E': (14.1, -11.0), 'L': (18.5, 17.4), 'M': (0.0, 49.5), 'N': (0.0, 67.2), 'O': (-29.1, 67.2), 'Pa': (13.0, 80.5), 'Q': (25.0, 67.2), 'F': (20.8, -73.4), 'G': (0.0, -79.5), 'H': (-17.7, -88.7), 'I': (-25.4, -71.7)}
front variables: {'thME': -27.3, 'sMEI': -1, 'thVE': 147.8, 'sVEI': 1, 'strap': 1, 'th52': 119.7, 'th64': -82.1, 'sSU': 1, 'aSA': -22.0, 'sSAI': 1, 'aJU': 17.2, 'sJUI': -1, 'aMA': -177.2, 'sMAI': 1, 'zMA': 1, 'zJU': 1, 'zSA': -1}
Metonic dial centre 67.2 mm above b, Saros centre 79.5 mm below (original scale)
Metonic groove radius 33.0-70.0, Saros 34.4-67.2; gap between the dials' scales 1.2
Back plate 171 x 318 mm original (surviving plate about 171 x 316) -> 316 x 589 mm printed
Pin-train layers on the CP: {'Mars': 'c3', 'Jupiter': 'c5', 'Saturn': 'c5'}; true Sun epicycle 46.6 mm from centre
Layers: 7 behind the Main Plate, 2 + b1 in front of it, 9 to the Strap, 5 to the CP, 1 in front = 25
Printed depth at 5 mm per layer plus plates: about 147 mm; largest gear b1 241 mm across
Wrote layout.csv (64 gears placed), layout_meta.json, layout.svg
Printed tooth modules 0.91 to 1.07 mm; largest gears: b1 241 mm, e3 207 mm, e4 183 mm; bed 250 mm: all gears fit
RESULT: no collisions
"""

STDOUT_CONFLICTS = """
=== Behind b1 (lunar train, back dials) ===
parts checked: 48; collisions: 0; closure or boundary error: 0.000 mm

=== In front of b1 (Cosmos gearing) ===
parts checked: 84; collisions: 26; closure or boundary error: 121.187 mm
   overlap 12.59 mm (31.46 printed): sa3 / ju5
   overlap 11.70 mm (29.25 printed): sa3 / ju4
   overlap 11.67 mm (29.17 printed): sa7 / arbor maI
   overlap 10.60 mm (26.51 printed): sa4 / ju4
   overlap 10.17 mm (25.42 printed): ma7 / arbor maI
   overlap  7.86 mm (19.65 printed): sa7 / arbor juI
   overlap  6.91 mm (17.28 printed): sa7 / arbor saI
   overlap  6.42 mm (16.04 printed): ju7 / arbor maI

=== Result ===
back axles (original mm): {'C': (-5.9, -23.8), 'D': (-9.8, -39.4), 'E': (14.9, -9.9), 'L': (19.5, 14.9), 'M': (0.0, 46.4), 'N': (0.0, 64.1), 'O': (-25.7, 64.1), 'Pa': (12.9, 74.9), 'Q': (25.0, 64.1), 'F': (20.5, -72.3), 'G': (0.0, -79.5), 'H': (-16.8, -85.8), 'I': (-25.4, -71.7)}
front variables: {'thME': 0.0, 'sMEI': -1, 'thVE': 180.0, 'sVEI': -1, 'strap': -1, 'th52': 0.0, 'th64': 90.0, 'sSU': -1, 'aSA': 0.0, 'sSAI': 1, 'aJU': 90.0, 'sJUI': -1, 'aMA': 180.0, 'sMAI': 1, 'zMA': -1, 'zJU': -1, 'zSA': 1}
Metonic dial centre 64.1 mm above b, Saros centre 79.5 mm below (original scale)
Metonic groove radius 32.6-69.7, Saros 34.4-67.2; gap between the dials' scales -1.5
Back plate 171 x 315 mm original (surviving plate about 171 x 316) -> 428 x 788 mm printed
Pin-train layers on the CP: {'Mars': 'c1', 'Jupiter': 'c1', 'Saturn': 'c1'}; true Sun epicycle -46.8 mm from centre
Layers: 7 behind the Main Plate, 2 + b1 in front of it, 9 to the Strap, 5 to the CP, 1 in front = 25
Printed depth at 6 mm per layer plus plates: about 172 mm; largest gear b1 325 mm across
Wrote layout.csv (64 gears placed), layout_meta.json, layout.svg
Printed tooth modules 1.10 to 1.45 mm; largest gears: b1 325 mm, e3 262 mm, e4 247 mm; bed 200 mm: LARGEST GEAR DOES NOT FIT
RESULT: UNRESOLVED CONFLICTS
"""


def committed(name):
    with open(os.path.join(RESEARCH, name), encoding="utf-8", newline="") as f:
        return f.read()


class LayoutTestCase(unittest.TestCase):
    """Puts the tooth modules, which set_modules and main change for the whole program, back after each test."""
    FIELDS = ["gear", "teeth", "zone", "layer", "arbor", "module_original_mm", "module_printed_mm", "pitch_radius_printed_mm",
              "tip_radius_printed_mm", "x_printed_mm", "y_printed_mm", "source"]

    def setUp(self):
        self.addCleanup(self.restore, dict(layout.MOD))

    @staticmethod
    def restore(modules):
        layout.MOD.clear()
        layout.MOD.update(modules)

    def design(self):
        """The committed design, built again from its variables."""
        layout.set_modules(FLOOR)
        return layout.build_back(HUB, CLEAR), layout.build_front(DESIGN_FRONT, HUB, CLEAR)

    def only(self, items):
        """The one item of a list."""
        self.assertEqual(len(items), 1)
        return items[0]

    def assertClose(self, actual, expected, delta=1e-9):
        """Equal structures; numbers may differ by delta."""
        if isinstance(expected, dict):
            self.assertEqual(list(actual), list(expected))
            for key, value in expected.items():
                self.assertClose(actual[key], value, delta)
        elif isinstance(expected, (list, tuple)):
            self.assertEqual(len(actual), len(expected))
            for a, b in zip(actual, expected):
                self.assertClose(a, b, delta)
        elif isinstance(expected, float):
            self.assertAlmostEqual(actual, expected, delta=delta)
        else:
            self.assertEqual(actual, expected)

    def assertSameTable(self, text):
        """The same table as the committed layout.csv; numbers may differ by one in their last place."""
        rows, expected = (list(csv.reader(io.StringIO(t, newline=""))) for t in (text, committed("layout.csv")))
        self.assertEqual(rows[0], self.FIELDS)
        self.assertEqual(len(rows), 65)
        self.assertEqual(text.count("\r\n"), 65)
        for row in rows:
            self.assertEqual(len(row), len(self.FIELDS))
        self.assertEqual([r[:5] + r[11:] for r in rows], [r[:5] + r[11:] for r in expected])
        self.assertClose([[float(v) for v in r[5:11]] for r in rows[1:]], [[float(v) for v in r[5:11]] for r in expected[1:]], delta=0.0011)


class TestModules(LayoutTestCase):

    def test_at_rest(self):
        # what a program that imports the module finds, and what every other test must leave behind
        modules = dict(layout.MOD)
        layout.set_modules()
        self.assertEqual(layout.MOD, modules)
        self.assertEqual((layout.SHAFT, layout.CL), (1.25, 0.4))
        self.assertEqual((layout.STRAP_HALF, layout.R_CP, layout.R_B1, layout.R_PILLAR), (12.65, 65.5, 65.0, 60.0))

    def test_tables(self):
        self.assertEqual(layout.Z, {g[0]: g[1] for g in layout.S.GEARS})
        self.assertEqual(layout.Z["b1"], 223)
        self.assertIn(("a1", "b1"), layout.MESH)
        self.assertIn(("b2", "c1"), layout.MESH)
        self.assertNotIn(("b1", "b2"), layout.MESH)
        for pairs in (layout.MESH, layout.TOUCH):
            self.assertEqual({(b, a) for a, b in pairs}, pairs)
        self.assertEqual(layout.FZ["s9"] + 1, layout.FZ["strap"])
        self.assertEqual(sorted(layout.FZ.values()), list(range(1, 18)))
        self.assertEqual(layout.FRONT_DESIGN, DESIGN_FRONT)
        self.assertEqual(sorted(layout.LZ.values()), [-7, -6, -5, -4, -3, -2, -1, 1, 2, 3])
        self.assertEqual(layout.BACKPLATE, layout.LZ["B7"] - 1)
        self.assertEqual(len(layout.FRONT_VARS), len(layout.FRONT_BOUNDS))
        self.assertEqual([layout.tube_r(n) for n in (1, 5, 10)], [2.5, 4.5, 7.0])

    def test_mesh_sets(self):
        sets = layout.mesh_sets()
        self.assertEqual(sorted(g for grp in sets for g in grp), sorted(layout.Z))
        self.assertIn(["b2", "c1", "l1"], sets)
        self.assertIn(["f56", "x52", "su3", "x64"], sets)
        where = {g: i for i, grp in enumerate(sets) for g in grp}
        for a, b in layout.MESH:
            self.assertEqual(where[a], where[b])
        self.assertEqual(len(sets), 30)

    def test_set_modules(self):
        layout.set_modules()
        mod = layout.MOD
        self.assertEqual(set(mod), set(layout.Z))
        # a stated module holds for the whole set
        self.assertEqual((mod["b1"], mod["a1"]), (0.578, 0.578))
        self.assertEqual((mod["f51"], mod["me2"], mod["ve2"]), (0.52, 0.52, 0.52))
        self.assertEqual((mod["n3"], mod["p1"]), (0.45, 0.45))
        # otherwise the measured radii of the set, shared out over its teeth
        self.assertAlmostEqual(mod["b2"], 2 * (15.3 + 9.8 + 8.6) / (64 + 38 + 38), delta=1e-15)
        self.assertEqual(mod["b2"], 0.4814285714285715)
        self.assertEqual((mod["c1"], mod["l1"]), (mod["b2"], mod["b2"]))
        self.assertEqual((mod["e5"], mod["k1"]), (0.512, 0.512))
        self.assertAlmostEqual(mod["h2"], 2 * (3.4 + 12.9) / (15 + 60), delta=1e-15)
        # the node pair 64~48 closes on the arbor of the pair 49~62
        self.assertEqual(mod["dr3"], 0.4816607142857143)
        self.assertEqual(mod["dr4"], mod["dr3"])
        self.assertAlmostEqual(layout.cd("dr3", "dr4"), layout.cd("f49", "dr2"), delta=1e-12)

    def test_set_modules_floor(self):
        layout.set_modules()
        free = dict(layout.MOD)
        layout.set_modules(FLOOR)
        self.assertEqual(FLOOR, 0.49729729729729727)
        for g, m in layout.MOD.items():
            if g not in ("dr3", "dr4"):
                self.assertEqual(m, max(free[g], FLOOR))
        self.assertEqual((layout.MOD["b2"], layout.MOD["f49"], layout.MOD["b1"]), (FLOOR, FLOOR, 0.578))
        # the node pair follows the raised 49~62 pair, which leaves it a little under the floor
        self.assertEqual(layout.MOD["dr3"], 0.4928571428571428)
        self.assertEqual(layout.MOD["dr4"], layout.MOD["dr3"])
        self.assertAlmostEqual(layout.cd("dr3", "dr4"), layout.cd("f49", "dr2"), delta=1e-12)

    def test_set_modules_unmeasured(self):
        # a set of gears with neither a measured radius nor a stated module takes 0.495 mm
        with mock.patch.dict(layout.Z, {"zz1": 20, "zz2": 30}), \
             mock.patch.object(layout, "MESH", layout.MESH | {("zz1", "zz2"), ("zz2", "zz1")}):
            self.assertIn(["zz1", "zz2"], layout.mesh_sets())
            layout.set_modules()
            self.assertEqual((layout.MOD["zz1"], layout.MOD["zz2"], layout.MOD["b1"]), (0.495, 0.495, 0.578))
            self.assertEqual(layout.cd("zz1", "zz2"), 12.375)
            layout.set_modules(0.6)
            self.assertEqual((layout.MOD["zz1"], layout.MOD["zz2"], layout.MOD["b1"]), (0.6, 0.6, 0.6))

    def test_radii(self):
        self.assertEqual(layout.rp("b1"), 64.44699999999999)
        self.assertEqual(layout.rt("b1"), 65.02499999999999)
        self.assertAlmostEqual(layout.rt("b1") - layout.rp("b1"), 0.578, delta=1e-12)
        self.assertEqual(layout.rt("c1"), 9.62857142857143)
        self.assertEqual(layout.cd("b2", "c1"), 24.552857142857146)
        self.assertEqual(layout.cd("b2", "c1"), layout.rp("b2") + layout.rp("c1"))
        self.assertEqual((layout.cd("f56", "x52"), layout.cd("x52", "su3"), layout.cd("f56", "x64")), (27.0, 27.0, 30.0))


class TestGeometry(LayoutTestCase):

    def test_pol_add_dist(self):
        self.assertClose(layout.pol(2.0, 0), (2.0, 0.0))
        self.assertClose(layout.pol(2.0, 90), (0.0, 2.0))
        self.assertClose(layout.pol(10, -120), (-5.0, -8.660254037844386))
        self.assertClose(layout.pol(7, 400), layout.pol(7, 40))
        self.assertEqual(layout.add((1, 2), (3.5, -4)), (4.5, -2))
        self.assertEqual(layout.dist((1, 2), (4, 6)), 5.0)

    def test_apart(self):
        self.assertEqual(layout.apart(10, 30), 20)
        self.assertEqual(layout.apart(170, -170), 20)
        self.assertEqual(layout.apart(-170, 170), 20)
        self.assertEqual(layout.apart(0, 180), 180)
        self.assertEqual(layout.apart(45, 45 + 720), 0)

    def test_meet(self):
        # two crossing circles: `branch` picks the side of the line of centers
        self.assertClose(layout.meet((0, 0), 5, (6, 0), 5, 1), ((3.0, 4.0), 0.0))
        self.assertClose(layout.meet((0, 0), 5, (6, 0), 5, -1), ((3.0, -4.0), 0.0))
        self.assertClose(layout.meet((0, 0), 5, (6, 0), 5, 0), ((3.0, -4.0), 0.0))
        self.assertClose(layout.meet((0, 0), 5, (0, 6), 5, 0.4), ((-4.0, 3.0), 0.0))
        self.assertClose(layout.meet((1.5, -2), 3.3, (4, 2.2), 2.9, 0.4), ((1.2463954077924781, 1.2902408286949534), 0.0))

    def test_meet_out_of_reach(self):
        # too far apart: the point on the line of centers, and the gap
        self.assertClose(layout.meet((0, 0), 1, (10, 0), 2, 1), ((4.85, 0.0), 7.0))
        # one inside the other: by how much it fails to reach
        self.assertClose(layout.meet((0, 0), 10, (1, 0), 2, -1), ((48.5, 0.0), 7.0))
        # the same center: no direction to go in, so the point stays there
        point, viol = layout.meet((1, 1), 3, (1, 1), 2, 1)
        self.assertAlmostEqual(viol, 1.0, delta=1e-8)
        self.assertEqual(point, (1.0, 1.0))
        self.assertEqual(layout.meet((1, 1), 3, (1, 1), 3, 1), ((1.0, 1.0), 0.0))


class TestModel(LayoutTestCase):

    def test_parts(self):
        m = layout.Model()
        self.assertEqual((m.parts, m.pen_extra, m.soft, m.info), ([], 0.0, 0.0, {}))
        m.gear("b1", (1, 2), 3, "b")
        m.disk("k1 sweep", (3, 4), 7.5, -5, "e")
        m.disk("tubes", (0, 0), 2.5, 1, "b", kind="tube")
        m.shaft("arbor N", (0, 60), -1, -8, "N")
        m.shaft("stud", (5, 6), 2, 4, "s", r=3.0)
        m.sector("mean Sun bar", 3, 150.0, 3.0, 34.0, "b")
        self.assertEqual(m.parts, [
            {"n": "b1", "p": (1, 2), "r": 65.02499999999999, "lo": 3, "hi": 3, "ax": "b", "k": "gear"},
            {"n": "k1 sweep", "p": (3, 4), "r": 7.5, "lo": -5, "hi": -5, "ax": "e", "k": "zone"},
            {"n": "tubes", "p": (0, 0), "r": 2.5, "lo": 1, "hi": 1, "ax": "b", "k": "tube"},
            {"n": "arbor N", "p": (0, 60), "r": 1.25, "lo": -8, "hi": -1, "ax": "N", "k": "shaft"},
            {"n": "stud", "p": (5, 6), "r": 3.0, "lo": 2, "hi": 4, "ax": "s", "k": "shaft"},
            {"n": "mean Sun bar", "p": (0, 0), "r": 34.0, "lo": 3, "hi": 3, "ax": "b", "k": "sector", "dir": 150.0, "half": 3.0}])

    def test_shaft_and_clearance(self):
        m = layout.Model(shaft=2.0, cl=1.0)
        m.shaft("arbor", (0, 0), 1, 1, "a")
        m.disk("x", (10, 0), 5, 1, "x")
        self.assertEqual(m.parts[0]["r"], 2.0)
        self.assertEqual(m.collisions(), [])
        m.disk("y", (-7.5, 0), 5, 1, "y")
        self.assertEqual(m.collisions(), [(0.5, "arbor", "y", 1)])

    def test_overlap(self):
        m = layout.Model()
        m.disk("x", (0, 0), 5, 1, "x")
        m.disk("y", (8, 0), 4, 1, "y")
        over, a, b, layer = self.only(m.collisions())
        self.assertAlmostEqual(over, 1.4, delta=1e-12)       # 5 + 4 + the 0.4 clearance - 8
        self.assertEqual((a, b, layer), ("x", "y", 1))
        m.pen_extra = 2.5
        self.assertAlmostEqual(m.penalty(), 3.9, delta=1e-12)
        m.disk("z", (0, 6), 1, 1, "z")                       # touches x only
        self.assertClose(m.collisions(), [(1.4, "x", "y", 1), (0.4, "x", "z", 1)], delta=1e-12)
        self.assertAlmostEqual(m.penalty(), 4.3, delta=1e-12)

    def test_clear(self):
        m = layout.Model()
        m.disk("x", (0, 0), 5, 1, "x")
        m.disk("just clear", (9.4, 0), 4, 1, "y")
        m.disk("closer by less than a micron", (0, 9.4 - 5e-7), 4, 1, "z")
        m.disk("another layer", (1, 0), 4, 2, "u")
        m.disk("same arbor", (1, 0), 4, 1, "x")
        self.assertEqual(m.collisions(), [])
        self.assertEqual(m.penalty(), 0.0)

    def test_shafts(self):
        m = layout.Model()
        m.shaft("arbor P", (0, 0), 1, 5, "P")
        m.shaft("arbor Q", (0.5, 0), 3, 9, "Q")               # two arbors are never tested against each other
        self.assertEqual(m.collisions(), [])
        m.disk("x", (4, 0), 3, 4, "x")                        # a disk in a layer that both pass through
        m.disk("y", (4, 0), 3, 6, "y")                        # and in a layer that only Q reaches
        self.assertClose(m.collisions(), [(0.65, "arbor P", "x", 4), (1.15, "arbor Q", "x", 4), (1.15, "arbor Q", "y", 6)],
                         delta=1e-12)

    def test_meshing_and_touching(self):
        m = layout.Model()
        m.gear("b2", (0, 0), 1, "b")
        m.gear("c1", (layout.cd("b2", "c1"), 0), 1, "C")       # in mesh: the tip circles overlap by design
        self.assertEqual(m.collisions(), [])
        m.gear("d1", (10, 0), 1, "D")                          # not in mesh with either
        self.assertClose(m.collisions(), [(layout.rt("b2") + layout.rt("d1") + 0.4 - 10, "b2", "d1", 1),
                                          (layout.rt("c1") + layout.rt("d1") + 0.4 - (layout.cd("b2", "c1") - 10), "c1", "d1", 1)],
                         delta=1e-12)
        m = layout.Model()
        m.disk("Venus pin path", (20, 0), 21, 6, "VE2")
        m.sector("Venus follower", 6, 0.0, 40.0, 50.0, "b")    # a follower sweeps over the pin that it tracks
        m.disk("mean Sun block", (0, 30), 3, 6, "sunbar")
        m.disk("mean Sun bar", (0, 31), 3, 6, "bar")
        self.assertEqual(m.collisions(), [])
        m.disk("Mercury pin path", (20, 0), 21, 6, "ME2")      # but not over another pin
        self.assertEqual([c[1:] for c in m.collisions()], [("Venus pin path", "Mercury pin path", 6),
                                                           ("Venus follower", "Mercury pin path", 6)])

    def test_sector(self):
        def overlap(pos, r=2.0, direction=90.0):
            m = layout.Model()
            m.sector("sweep", 1, direction, 10.0, 50.0, "b")
            m.disk("x", pos, r, 1, "x")
            return m.collisions()

        # on the middle line of the sweep: the half angle and the disk's own half width, as an arc at its distance
        over, a, b, layer = self.only(overlap((0, 30)))
        self.assertAlmostEqual(over, 30 * (math.radians(10) + math.asin((2 + 0.4 + 1) / 30)), delta=1e-12)
        self.assertAlmostEqual(over, 8.643308668822067, delta=1e-12)
        self.assertEqual((a, b, layer), ("sweep", "x", 1))
        # 15 degrees off the middle line, on either side: less by that arc
        for deg in (75, 105):
            self.assertAlmostEqual(self.only(overlap(layout.pol(30, deg)))[0], over - 30 * math.radians(15), delta=1e-9)
        # across the direction 180, where angles wrap
        self.assertAlmostEqual(self.only(overlap(layout.pol(30, -175), direction=170.0))[0], over - 30 * math.radians(15), delta=1e-9)
        # outside the angle, beyond the radius, and on the axis: clear
        self.assertEqual(overlap(layout.pol(30, 60)), [])
        self.assertEqual(overlap((30, 0)), [])
        self.assertEqual(overlap((0, 52.5)), [])
        self.assertEqual(overlap((0, 0)), [])
        # reaching in over the outer edge
        self.assertEqual(len(overlap((0, 51.5))), 1)
        # so near the axis that it spans every direction: a quarter turn each side
        self.assertAlmostEqual(self.only(overlap((1, 0)))[0], math.radians(10 + 90 - 90), delta=1e-12)

    def test_sector_order_and_kinds(self):
        m = layout.Model()
        m.disk("x", (0, 30), 2.0, 1, "x")
        m.sector("sweep", 1, 90.0, 10.0, 50.0, "b")           # the sector may come after the part
        m.sector("another sweep", 1, 90.0, 10.0, 50.0, "c")   # two sectors are never tested against each other
        m.disk("tube", (0, 30), 2.0, 1, "b")                  # on the sector's own axis
        m.shaft("arbor", (0, 30), 0, 2, "x")                  # an arbor in the sweep counts, with its own radius
        m.sector("in another layer", 2, 90.0, 10.0, 50.0, "d")
        col = m.collisions()
        self.assertEqual([c[1:] for c in col], [("x", "sweep", 1), ("x", "another sweep", 1), ("x", "tube", 1),
                                                ("sweep", "arbor", 1), ("another sweep", "tube", 1),
                                                ("another sweep", "arbor", 1), ("tube", "arbor", 1), ("arbor", "in another layer", 2)])
        self.assertAlmostEqual(col[0][0], 8.643308668822067, delta=1e-12)
        self.assertAlmostEqual(col[3][0], 30 * (math.radians(10) + math.asin((1.25 + 0.4 + 1) / 30)), delta=1e-12)


class TestBuildBack(LayoutTestCase):

    def test_design(self):
        back, _ = self.design()
        self.assertEqual(len(back.parts), 48)
        self.assertEqual(back.collisions(), [])
        self.assertEqual((back.pen_extra, back.penalty(), back.soft), (0.0, 0.0, 0.0))
        info = back.info
        self.assertEqual(list(info), ["pos", "lay", "rin_m", "rout_m", "rin_s", "rout_s", "gap", "sweep", "layers_behind", "rsub",
                                      "starts", "plate"])
        self.assertClose([info[n] for n in ("rin_m", "rout_m", "rin_s", "rout_s", "gap", "sweep", "layers_behind", "rsub")],
                         [33.04189189189189, 70.0418918918919, 34.437222222222225, 67.23722222222221, 1.2273734983339786,
                          39.588, 7, 7.5])
        self.assertClose(info["pos"]["E"], (14.111273966504676, -11.012808317692965))
        self.assertClose(info["pos"]["L"], (18.452193557944167, 17.39987995475756))
        self.assertClose(info["pos"]["H"], (-17.652727589934884, -88.66889151829523))
        # it is the committed design
        meta = json.loads(committed("layout_meta.json"))
        self.assertClose({n: [p[0] * K, p[1] * K] for n, p in info["pos"].items()}, meta["back"])
        self.assertEqual(info["lay"], meta["back_layers"])
        self.assertClose([info["rin_m"] * K, info["rout_m"] * K, info["rin_s"] * K, info["rout_s"] * K],
                         meta["dials"]["metonic"] + meta["dials"]["saros"])
        self.assertEqual(info["starts"], meta["dial_start_deg"])
        self.assertClose([info["rsub"] * K, *(v * K for v in info["plate"])], [meta["subdial_radius"], *meta["back_plate"]])

    def test_published(self):
        # What has been published about where the axles stand (original mm; the sources are in section 7 of the
        # reconstruction record). Directions are seen from the front, so the dials' left and right are swapped.
        back, _ = self.design()
        pos, lay = back.info["pos"], back.info["lay"]

        def direction(start, end):                        # of one axle from another, degrees anticlockwise from the right
            return math.degrees(math.atan2(pos[end][1] - pos[start][1], pos[end][0] - pos[start][0]))

        def angle(one, corner, other):                    # at the corner, between the other two
            return layout.apart(direction(corner, one), direction(corner, other))
        # g, b, m and n on the centre line, in that order from the bottom; g 79.5 below b
        self.assertEqual([pos[n][0] for n in ("G", "B", "M", "N")], [0.0] * 4)
        self.assertEqual(pos["G"], (0.0, -79.5))
        self.assertTrue(pos["G"][1] < 0 < pos["M"][1] < pos["N"][1])
        # b, c and d in one line, 14 degrees left of straight down
        self.assertAlmostEqual(direction("B", "C"), -90 - 14, delta=1e-9)
        self.assertAlmostEqual(direction("B", "D"), -90 - 14, delta=1e-9)
        # e below the right-hand spoke (at four o'clock), l to the right of b, the angle b-l-m near a right angle
        self.assertAlmostEqual(direction("B", "E"), -38.0, delta=0.1)
        self.assertGreater(pos["L"][0], 0)
        self.assertAlmostEqual(angle("B", "L", "M"), 103.4, delta=0.1)
        # f beside g and a little above it, on the other side from i
        self.assertAlmostEqual(direction("G", "F"), 16.5, delta=0.1)
        self.assertAlmostEqual(180 - direction("G", "I"), 17.0, delta=1e-9)
        self.assertAlmostEqual(layout.dist(pos["G"], pos["I"]), 26.6, delta=1e-9)
        self.assertLess(pos["H"][1], min(pos["G"][1], pos["I"][1]))
        # the games dial level with n on the left (the right, seen from the back), its twin the same on the other side
        self.assertEqual((pos["O"][1], pos["Q"][1]), (pos["N"][1], pos["N"][1]))
        self.assertLess(pos["O"][0], 0)
        self.assertAlmostEqual(pos["Q"][0], 25.0, delta=1e-9)
        # the distances that the sources give, against the design's: larger where the gears are larger than scale
        for a, b, published, design in (("N", "G", 145.5, 146.71), ("B", "N", 65.0, 67.21), ("B", "M", 47.0, 49.53),
                                        ("N", "O", 25.0, 29.09)):
            self.assertAlmostEqual(layout.dist(pos[a], pos[b]), design, delta=0.005)
            self.assertLess(abs(design - published), 4.1)
        # on g and on h the smaller gear is nearer the back plate, and the last pair stands next to it
        order = [layout.LZ[lay[g]] for g in ("f1", "f2", "g1", "g2", "h1", "h2", "i1")]
        self.assertEqual(order, [-3, -5, -5, -6, -6, -7, -7])
        self.assertEqual(back.info["layers_behind"], 7)
        # both spiral pointers turn clockwise seen from the back; the games pointer the other way
        self.assertEqual([layout.spiral_sense(a) for a in ("N", "G", "Q", "I", "O")], [1, 1, 1, 1, -1])
        self.assertEqual(back.info["starts"], {"metonic": 270.0, "saros": 90.0})

    def test_dials(self):
        # A groove starts as near its centre as the small dials inside it allow: where it passes one, a quarter or
        # three quarters of a turn from its start, it has moved out by that share of its pitch
        back, _ = self.design()
        info, pos, facts = back.info, back.info["pos"], layout.BACK
        reach = facts["rsub"] + facts["room"]
        self.assertAlmostEqual(info["rin_m"], layout.dist(pos["N"], pos["O"]) + reach - 0.75 * facts["pitch_m"], delta=1e-9)
        self.assertGreater(info["rin_m"], layout.dist(pos["N"], pos["Q"]) + reach - 0.25 * facts["pitch_m"])
        self.assertAlmostEqual(info["rin_s"], 26.6 + reach - (90 - 17) / 360 * facts["pitch_s"], delta=1e-9)
        self.assertAlmostEqual(info["rout_m"] - info["rin_m"], 5 * 7.4, delta=1e-9)
        self.assertAlmostEqual(info["rout_s"] - info["rin_s"], 4 * 8.2, delta=1e-9)
        # the scales, one pitch wide outside the grooves, face each other with the wider side of one against the
        # narrower side of the other
        self.assertAlmostEqual(info["gap"], layout.dist(pos["N"], pos["G"]) - info["rout_m"] - info["rout_s"] - 8.2, delta=1e-9)
        self.assertGreater(info["gap"], 1.0)
        # were the two pointers to turn opposite ways, the wide sides of both scales would meet, and they would not fit
        with mock.patch.object(layout, "spiral_sense", side_effect=lambda arbor: 1 if arbor == "N" else -1):
            other = layout.build_back(HUB, CLEAR).info
        self.assertLess(other["gap"], 0)
        # the plate: 171 mm wide, and as far beyond each dial's centre as the fragments have it at the bottom
        self.assertEqual(info["plate"], (85.5, -79.5 - 85.75, pos["N"][1] + 85.75))
        for name, rout in (("metonic", info["rout_m"]), ("saros", info["rout_s"])):
            pitch = facts["pitch_" + name[0]]
            self.assertLess(rout + 0.75 * pitch, info["plate"][0], name)          # the scale at its widest, to the side
            self.assertLess(rout + 0.5 * pitch, 85.75, name)                      # and toward the plate's end

    def test_groove_start(self):
        # two small dials 30 mm to the left and 20 mm to the right of the centre, each needing 10 mm; a groove of
        # pitch 8 from the bottom. Turning anticlockwise it passes the right one after a quarter turn; clockwise, the left.
        dials = [(-30.0, 0.0), (20.0, 0.0)]
        self.assertAlmostEqual(layout.groove_start((0, 0), 270.0, 1, 8.0, dials, 10.0), 40 - 6, delta=1e-9)
        self.assertAlmostEqual(layout.groove_start((0, 0), 270.0, -1, 8.0, dials, 10.0), 40 - 2, delta=1e-9)
        self.assertAlmostEqual(layout.groove_start((5, 5), 270.0, 1, 8.0, [(25.0, 5.0)], 10.0), 30 - 2, delta=1e-9)
        self.assertEqual(layout.groove_start((0, 0), 90.0, 1, 8.0, [], 10.0), 0.0)

    def test_meet_by(self):
        above, viol = layout.meet_by((0, 0), 5, (6, 0), 5, lambda p: p[1])
        below, _ = layout.meet_by((0, 0), 5, (6, 0), 5, lambda p: -p[1])
        self.assertClose([above, below, viol], [(3.0, 4.0), (3.0, -4.0), 0.0])
        self.assertEqual(layout.meet_by((0, 0), 5, (12, 0), 5, lambda p: p[1])[1], 2.0)

    def test_design_parts(self):
        back, _ = self.design()
        gears = [p for p in back.parts if p["k"] == "gear"]
        self.assertEqual([p["n"] for p in gears], BACK_GEARS)
        for p in gears:
            self.assertEqual(p["r"], layout.rt(p["n"]))
            self.assertEqual(p["lo"], layout.LZ[back.info["lay"][p["n"]]])
            self.assertEqual(p["hi"], p["lo"])
        # every pair in mesh is at its working distance
        at = {p["n"]: p["p"] for p in gears}
        pairs = [(a, b) for a, b in layout.MESH if a in at and b in at]
        self.assertEqual(len(pairs), 2 * 15)
        for a, b in pairs:
            self.assertAlmostEqual(layout.dist(at[a], at[b]), layout.cd(a, b), delta=1e-9)
        # the arbors: the pointer arbors run to the back plate, the Moon's forward to the front dial
        shafts = {p["n"]: (p["lo"], p["hi"], p["r"]) for p in back.parts if p["k"] == "shaft"}
        thin, thick = HUB, 2.5 * HUB / 1.25
        self.assertEqual(shafts, {
            "arbor b": (-1, 4, thick), "arbor C": (1, 2, thin), "arbor L": (1, 2, thin), "arbor D": (-2, 1, thin),
            "arbor M": (-4, 1, thin), "arbor e": (-6, -1, thick), "arbor N": (-8, -1, thin), "arbor O": (-8, -2, thin),
            "arbor F": (-5, -3, thin), "arbor Pa": (-4, -3, thin), "arbor Q": (-8, -4, thin), "arbor G": (-8, -5, thin),
            "arbor H": (-7, -6, thin), "arbor I": (-8, -7, thin)})
        # the room that the lunar pin-and-slot gears sweep around axis e
        E = back.info["pos"]["E"]
        self.assertEqual([(p["n"], p["p"], p["r"], p["lo"], p["ax"]) for p in back.parts if p["k"] == "zone"],
                         [("k1 sweep", E, back.info["sweep"], -5, "e"), ("k2 sweep", E, back.info["sweep"], -6, "e")])
        self.assertEqual(back.info["sweep"], layout.cd("e5", "k1") + layout.rt("k2"))

    def test_crowded(self):
        # the default arbor radius and clearance, at the original's tooth sizes
        m = layout.build_back(facts=CROWDED)
        self.assertEqual((m.r_shaft, m.cl), (1.25, 0.4))
        self.assertEqual(len(m.parts), 48)
        self.assertClose(sorted(m.collisions(), reverse=True), [
            (3.5999999999999996, "q1", "arbor N", -4), (3.124666666666668, "i1", "arbor G", -7),
            (0.205372697530116, "g1", "k1 sweep", -5)], delta=1e-9)
        self.assertAlmostEqual(m.penalty(), 6.930039364196784, delta=1e-9)
        self.assertEqual(m.pen_extra, 0.0)
        info = m.info
        self.assertEqual((info["pos"]["G"], info["pos"]["Q"][0]), ((0.0, -62.0), 12.0))
        self.assertAlmostEqual(layout.dist(info["pos"]["G"], info["pos"]["I"]), 12.0, delta=1e-9)
        self.assertLess(info["gap"], 0)                    # and the two dials' scales overlap
        self.assertEqual(layout.BACK["yG"], 79.5)          # the design's own lengths are as they were

    def test_arbor_and_clearance(self):
        layout.set_modules(FLOOR)
        m = layout.build_back(HUB, CLEAR, CROWDED)
        self.assertEqual((m.r_shaft, m.cl), (HUB, CLEAR))
        self.assertEqual(len(m.collisions()), 4)
        self.assertAlmostEqual(m.penalty(), 14.75595898791325, delta=1e-9)

    def test_out_of_reach(self):
        # the eclipse dial too far down for f to reach it, q and i too far out for p and h: each miss is charged, 20 per mm
        m = layout.build_back(facts={"yG": 200.0, "nq": 60.0, "gi": 60.0})
        self.assertEqual(m.collisions(), [])
        pos = m.info["pos"]
        misses = [layout.dist(pos["E"], pos["G"]) - layout.cd("e4", "f1") - layout.cd("f2", "g1"),
                  60.0 - layout.cd("n3", "p1") - layout.cd("p2", "q1"), 60.0 - layout.cd("g2", "h1") - layout.cd("h2", "i1")]
        self.assertTrue(all(miss > 0 for miss in misses))
        self.assertAlmostEqual(m.pen_extra, 20 * sum(misses), delta=1e-9)
        self.assertAlmostEqual(m.penalty(), 3181.2257959462568, delta=1e-9)
        # an arrangement that cannot be built says so: m cannot reach the centre line from an e that far to the side
        with mock.patch.dict(layout.MOD, {"e1": 5.0, "b3": 5.0}):
            m = layout.build_back()
        self.assertGreater(abs(m.info["pos"]["E"][0]), layout.cd("m3", "e3"))
        self.assertGreater(m.pen_extra, 0)


class TestBuildFront(LayoutTestCase):

    def test_design(self):
        _, front = self.design()
        self.assertEqual(len(front.parts), 82)
        self.assertEqual(front.collisions(), [])
        self.assertEqual((front.pen_extra, front.penalty()), (0.0, 0.0))
        self.assertAlmostEqual(front.soft, 0.09895746850320507, delta=1e-9)
        self.assertAlmostEqual(front.soft, 0.02 * (layout.apart(DESIGN_FRONT[0], -30) + layout.apart(DESIGN_FRONT[2], 150)), delta=1e-12)
        info = front.info
        self.assertEqual(list(info), ["pos", "ztrain", "zout", "sdir", "sun_i", "pillars"])
        self.assertEqual(info["ztrain"], {"Mars": "c3", "Jupiter": "c5", "Saturn": "c5"})
        self.assertEqual(info["zout"], {"Mars": "c2", "Jupiter": "c3", "Saturn": "c4"})
        self.assertEqual(info["sdir"], -19.0)
        self.assertAlmostEqual(info["sun_i"], 46.614073847359364, delta=1e-9)
        self.assertClose(info["pos"]["SUE"], (-40.368972125697034, 23.30703692367968))
        # it is the committed design
        meta = json.loads(committed("layout_meta.json"))
        self.assertClose({n: [p[0] * K, p[1] * K] for n, p in info["pos"].items()}, meta["front"])
        self.assertEqual((info["ztrain"], info["sdir"]), (meta["cp_train_layers"], meta["strap_direction_deg"]))
        self.assertClose([[n, p[0] * K, p[1] * K] for n, p, _, _ in info["pillars"]], meta["pillars"])

    def test_design_parts(self):
        _, front = self.design()
        gears = [p for p in front.parts if p["k"] == "gear"]
        self.assertEqual([p["n"] for p in gears], STRAP_GEARS + CP_GEARS)
        self.assertEqual([p["lo"] for p in gears], [1, 1, 1, 2, 2, 4, 4, 8, 8, 8, 8, 8, 8, 17, 17, 17, 17,
                                                    15, 15, 15, 14, 14, 15, 15, 15, 13, 13, 13, 13, 13, 12, 12])
        at = {p["n"]: p["p"] for p in gears}
        pairs = [(a, b) for a, b in layout.MESH if a in at and b in at]
        self.assertEqual(len(pairs), 2 * 20)
        for a, b in pairs:
            self.assertAlmostEqual(layout.dist(at[a], at[b]), layout.cd(a, b), delta=1e-9)
        # arbors, studs and pillars
        shafts = {p["n"]: (p["lo"], p["hi"], p["r"]) for p in front.parts if p["k"] == "shaft"}
        self.assertEqual(shafts, {
            "arbor ME1": (1, 8, HUB), "arbor VE1": (1, 8, HUB), "arbor DRE": (1, 4, HUB), "arbor MEI": (8, 10, HUB),
            "arbor ME2": (7, 10, HUB), "arbor VEI": (8, 10, HUB), "arbor VE2": (7, 10, HUB), "mean Sun block": (1, 3, 2.8),
            "short pillar 1": (1, 9, 2.0), "short pillar 2": (1, 9, 2.0), "short pillar 3": (1, 9, 2.0),
            "short pillar 4": (1, 9, 2.0), "long pillar 5": (1, 15, 2.0), "long pillar 6": (1, 15, 2.0),
            "long pillar 7": (1, 15, 2.0), "long pillar 8": (1, 15, 2.0), "stud Saturn": (14, 16, HUB + 1.5 / 2),
            "arbor saI": (15, 16, HUB), "stud Jupiter": (13, 16, HUB + 1.58 / 2), "arbor juI": (15, 16, HUB),
            "stud Mars": (12, 16, HUB + 6.58 / 2), "arbor maI": (13, 16, HUB), "arbor X52": (15, 17, HUB),
            "arbor X64": (13, 17, HUB), "arbor SUE": (11, 17, HUB)})
        # the pin of a pin gear passes through the layer between it and its slot gear
        self.assertEqual([(p["n"], p["lo"], p["r"]) for p in front.parts if p["k"] == "zone" and p["lo"] > 10],
                         [("Jupiter pin path", 14, 8.22 + 1.0)])
        # the tubes on the central axis, one disk per layer
        self.assertEqual([(p["lo"], p["r"]) for p in front.parts if p["k"] == "tube"],
                         [(1, 2.5), (2, 2.5), (3, 3.0), (4, 3.5), (5, 4.0), (6, 4.5), (7, 4.5), (8, 4.5), (9, 4.5), (11, 5.0),
                          (12, 5.5), (13, 6.0), (14, 6.5), (15, 6.5), (17, 7.0)])
        self.assertEqual([(p["n"], p["lo"], p["dir"]) for p in front.parts if p["k"] == "sector"],
                         [("mean Sun bar", 3, 150.0), ("Mercury follower", 5, DESIGN_FRONT[0]), ("Venus follower", 6, DESIGN_FRONT[2]),
                          ("true Sun follower", 11, 150.0)])
        # the short pillars stand at the corners of the Strap, the long ones between the spokes
        pillars = front.info["pillars"]
        self.assertEqual([(n, lo, hi) for n, _, lo, hi in pillars], [("short pillar", 1, 9)] * 4 + [("long pillar", 1, 15)] * 4)
        for _, p, _, _ in pillars[:4]:
            self.assertAlmostEqual(math.hypot(*p), math.hypot(57.0, layout.STRAP_HALF - 2.5), delta=1e-9)
        self.assertClose([p for _, p, _, _ in pillars[4:]], [layout.pol(60.0, deg) for deg in (105, 15, -75, -165)])

    def test_crowded(self):
        # the Strap turned the other way, every pin train in layer c1, the true Sun's arbor on the wrong side
        m = layout.build_front(FRONT_A)
        self.assertEqual((m.r_shaft, m.cl), (1.25, 0.4))
        self.assertEqual(len(m.parts), 84)
        col = m.collisions()
        self.assertEqual(len(col), 26)
        self.assertClose(sorted(col, reverse=True)[:3], [(12.685319699079082, "sa3", "ju5", 11), (11.798030543046806, "sa3", "ju4", 11),
                                                         (11.417788410021522, "sa7", "arbor maI", 14)])
        self.assertAlmostEqual(m.penalty(), 2559.4064191578304, delta=1e-9)
        self.assertAlmostEqual(m.pen_extra, 2423.7436824772876, delta=1e-9)
        self.assertAlmostEqual(m.soft, 1.2, delta=1e-12)
        info = m.info
        self.assertClose([info["pos"][n] for n in ("ME1", "MEI", "SUE", "Saturn5", "SaturnI")], [
            (15.990000000000002, 27.695492413026344), (21.56255266974545, -4.069412068852916),
            (40.50000000000001, -23.38268590217984), (23.000000000000004, 37.23909236273086),
            (7.038186894336022, 15.46248743037619)])
        self.assertEqual(info["sdir"], -41.0)
        self.assertAlmostEqual(info["sun_i"], -46.76537180435969, delta=1e-9)
        self.assertEqual(info["ztrain"], {"Mars": "c1", "Jupiter": "c1", "Saturn": "c1"})
        self.assertEqual([(p["n"], p["lo"]) for p in m.parts if p["k"] == "zone" and p["lo"] > 10],
                         [("Saturn pin path", 12), ("Saturn pin path", 13), ("Jupiter pin path", 12)])
        shafts = {p["n"]: (p["lo"], p["hi"]) for p in m.parts if p["k"] == "shaft"}
        self.assertEqual([shafts[n] for n in ("arbor X52", "arbor X64", "stud Saturn", "stud Jupiter", "stud Mars")],
                         [(11, 17), (11, 17), (11, 16), (11, 16), (11, 16)])

    def test_arbor_and_clearance(self):
        layout.set_modules(FLOOR)
        m = layout.build_front(FRONT_A, HUB, CLEAR)
        self.assertEqual((m.r_shaft, m.cl), (HUB, CLEAR))
        self.assertEqual(len(m.collisions()), 26)
        self.assertAlmostEqual(m.penalty(), 2570.682094833506, delta=1e-9)
        self.assertAlmostEqual(m.pen_extra, 2423.7436824772876, delta=1e-9)

    def test_true_sun_out_of_reach(self):
        # Gears 56 (fixed) and su3 have the same count, so su3 on x52 always reaches the spoke-D line. With a smaller
        # su3 it does not when x52 stands across the line; the miss is charged and the arbor put at the nearest point.
        reach = layout.build_front(FRONT_B)
        with mock.patch.dict(layout.Z, {"su3": 40}):
            self.assertEqual(layout.cd("x52", "su3"), 23.0)
            m = layout.build_front(FRONT_B)
        self.assertAlmostEqual(m.pen_extra, 1771.2789588647129, delta=1e-9)
        self.assertAlmostEqual(m.pen_extra - reach.pen_extra, 20 * math.sqrt(27.0 ** 2 - 23.0 ** 2), delta=1e-4)
        self.assertAlmostEqual(m.info["sun_i"], 0.0, delta=1e-9)
        self.assertClose(m.info["pos"]["SUE"], (0.0, 0.0))


class Bowl:
    """A stand-in for a Model whose cost is the soft term alone."""

    def __init__(self, soft):
        self.soft = soft

    def penalty(self):
        return 0.0


class Scripted:
    """A stand-in for random.Random that starts every run in the middle of the bounds and plays back its steps."""

    def __init__(self, steps, rolls):
        self.steps, self.rolls = iter(steps), iter(rolls)
        self.picks = 0
        self.sigmas = []

    def uniform(self, a, b):
        return (a + b) / 2

    def randrange(self, n):
        self.picks += 1
        return (self.picks - 1) % n

    def gauss(self, mu, sigma):
        self.sigmas.append((mu, sigma))
        return next(self.steps)

    def random(self):
        return next(self.rolls)


class TestSearch(LayoutTestCase):
    BOUNDS = [(-1, 1), (-180, 180), (0, 10)]             # a choice of two, an angle, a length

    @staticmethod
    def bowl(x):
        return Bowl((1 - x[0]) + abs(x[1] + 170) + 1e4 * abs(x[2] - 10))

    @staticmethod
    def steep(x):                                        # so steep that a step uphill is as good as never taken
        return Bowl(1e6 * ((1 - x[0]) + abs(x[1] + 170) + abs(x[2] - 10)))

    def test_scripted(self):
        # Six runs of three steps each (the choice, the angle, the length) from [0, 0, 5]. The choice goes from 0 to 1
        # every time. Then, run by run:
        #   1: the angle 185 wraps to -175, the length rises to 7                              cost 30005
        #   2: the angle 10 is worse by 10 and refused on a roll of 0.999, the length -4 is
        #      held at 0, worse by 50000 and refused on a roll of 0.5                          cost 50170
        #   3: the angle 10 is worse by 10 and taken on a roll of 0.5, the length 14 is held at 10   cost 180
        #   4: the angle -170, the length 10                                                   cost 0
        #   5: the angle 175 is worse by 175 and taken on a roll of 0, the length 10             cost 345
        #   6: as 1                                                                            cost 30005
        rnd = Scripted([185, 2, 10, -9, 10, 9, -170, 5, 175, 5, 185, 2], [0.999, 0.5, 0.5, 0.0])
        seen = []

        def build(x):
            seen.append(list(x))
            return self.bowl(x)
        fake = mock.Mock(Random=mock.Mock(return_value=rnd))
        with mock.patch.object(layout, "random", fake):
            best = layout.search(build, self.BOUNDS, 18, 42)
        fake.Random.assert_called_once_with(42)
        self.assertEqual(best, [1, -170.0, 10.0])
        self.assertEqual(seen, [
            [0.0, 0.0, 5.0], [1, 0.0, 5.0], [1, -175.0, 5.0], [1, -175.0, 7.0],
            [0.0, 0.0, 5.0], [1, 0.0, 5.0], [1, 10.0, 5.0], [1, 0.0, 0],
            [0.0, 0.0, 5.0], [1, 0.0, 5.0], [1, 10.0, 5.0], [1, 10.0, 10],
            [0.0, 0.0, 5.0], [1, 0.0, 5.0], [1, -170.0, 5.0], [1, -170.0, 10.0],
            [0.0, 0.0, 5.0], [1, 0.0, 5.0], [1, 175.0, 5.0], [1, 175.0, 10.0],
            [0.0, 0.0, 5.0], [1, 0.0, 5.0], [1, -175.0, 5.0], [1, -175.0, 7.0]])
        # a quarter of the range at first, shrinking as the run goes on
        self.assertClose(rnd.sigmas, [(0, 90 * (1 - 0.95 / 3)), (0, 2.5 * (1 - 0.95 * 2 / 3))] * 6, delta=1e-12)
        # a roll is made only for a step that is worse, and every roll in the script was used
        self.assertEqual((list(rnd.steps), list(rnd.rolls)), ([], []))

    def test_choice_flips(self):
        # a choice variable that is not 0 changes sign
        rnd = Scripted([], [1.0] * 6)
        rnd.uniform = lambda a, b: 0.25
        seen = []

        def build(x):
            seen.append(list(x))
            return Bowl(x[0])
        with mock.patch.object(layout, "random", mock.Mock(Random=mock.Mock(return_value=rnd))):
            best = layout.search(build, [(-1, 1)], 12, 0)
        self.assertEqual(seen, [[0.25], [-0.25], [0.25]] * 6)       # the second flip is back up, refused
        self.assertEqual(best, [-0.25])
        self.assertEqual(list(rnd.rolls), [])

    def test_starts_only(self):
        # fewer than six steps: the best of the six random starting points
        rnd = random.Random(7)
        starts = [[rnd.uniform(a, b) for a, b in layout.FRONT_BOUNDS] for _ in range(6)]

        def cost(x):
            m = layout.build_front(x)
            return 1000 * m.penalty() + m.soft
        self.assertEqual(layout.search(layout.build_front, layout.FRONT_BOUNDS, 5, 7), min(starts, key=cost))
        self.assertEqual(layout.search(layout.build_front, layout.FRONT_BOUNDS, 0, 7), min(starts, key=cost))

    def test_bowl(self):
        # a real seeded run down a steep bowl: to the better choice, the angle past the wrap at 180, the length to its bound
        seen = []

        def build(x):
            seen.append(list(x))
            return self.steep(x)
        best = layout.search(build, self.BOUNDS, 1200, 1)
        self.assertEqual(len(seen), 6 * (1 + 200))
        for x in seen:
            self.assertTrue(-1 <= x[0] <= 1 and -180 <= x[1] < 180 and 0 <= x[2] <= 10, x)
        self.assertTrue(any(x[1] > 170 for x in seen) and any(x[1] < -170 for x in seen))
        self.assertGreater(best[0], 0)
        self.assertAlmostEqual(best[1], -170, delta=1.0)
        self.assertAlmostEqual(best[2], 10, delta=0.1)
        self.assertEqual(layout.search(self.steep, self.BOUNDS, 1200, 1), best)
        self.assertNotEqual(layout.search(self.steep, self.BOUNDS, 1200, 2), best)

    def check_search(self, build, bounds, iters, seed):
        seen = []

        def recording(x):
            m = build(x)
            seen.append((list(x), 1000 * m.penalty() + m.soft))
            return m
        best = layout.search(recording, bounds, iters, seed)
        # six runs, each a starting point and its steps; the first starting point comes straight from the seed
        self.assertEqual(len(seen), 6 * (1 + iters // 6))
        rnd = random.Random(seed)
        self.assertEqual(seen[0][0], [rnd.uniform(a, b) for a, b in bounds])
        # every candidate is inside the bounds
        for x, _ in seen:
            self.assertEqual(len(x), len(bounds))
            for v, (a, b) in zip(x, bounds):
                self.assertTrue(a <= v <= b, (v, a, b))
        # the result is a candidate, no worse than the first starting point
        costs = [c for x, c in seen if x == best]
        self.assertTrue(costs)
        self.assertLess(min(costs), seen[0][1])
        # and the same again for the same seed
        self.assertEqual(layout.search(build, bounds, iters, seed), best)
        return best

    def test_front(self):
        self.check_search(layout.build_front, layout.FRONT_BOUNDS, 300, 3)


class TestReport(LayoutTestCase):

    def test_report(self):
        m = layout.Model()
        m.shaft("hub", (0, 0), 1, 10, "h", r=10.0)
        for i in range(1, 11):
            m.disk(f"d{i}", (15, 0), 5 + 0.1 * i, i, f"d{i}")      # overlaps of 0.5 to 1.4 mm
        m.pen_extra = 30.0
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            result = layout.report("Ten overlaps", m, 2.0)
        self.assertEqual(result, (10, 30.0))
        self.assertEqual(out.getvalue(), """
=== Ten overlaps ===
parts checked: 11; collisions: 10; closure or boundary error: 1.500 mm
   overlap  1.40 mm ( 2.80 printed): hub / d10
   overlap  1.30 mm ( 2.60 printed): hub / d9
   overlap  1.20 mm ( 2.40 printed): hub / d8
   overlap  1.10 mm ( 2.20 printed): hub / d7
   overlap  1.00 mm ( 2.00 printed): hub / d6
   overlap  0.90 mm ( 1.80 printed): hub / d5
   overlap  0.80 mm ( 1.60 printed): hub / d4
   overlap  0.70 mm ( 1.40 printed): hub / d3
""")

    def test_report_clean(self):
        _, front = self.design()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            result = layout.report("The design", front, K)
        self.assertEqual(result, (0, 0.0))
        self.assertEqual(out.getvalue(), "\n=== The design ===\nparts checked: 82; collisions: 0; closure or boundary error: 0.000 mm\n")


class TestColors(LayoutTestCase):

    def test_viridis(self):
        self.assertEqual(len(layout.VIRIDIS), 11)
        self.assertEqual([layout.viridis(i / 10) for i in range(11)], list(layout.VIRIDIS))
        self.assertEqual((layout.viridis(0), layout.viridis(1)), ("#440154", "#fde725"))
        self.assertEqual((layout.viridis(-0.5), layout.viridis(1.5)), ("#440154", "#fde725"))
        # between two stops: 0x44..0x48, 0x01..0x24, 0x54..0x75
        self.assertEqual(layout.viridis(0.025), "#450a5c")
        self.assertEqual(layout.viridis(0.075), "#471b6d")
        self.assertEqual(layout.viridis(0.975), "#ede525")
        # steadily brighter from one end to the other
        greens = [int(layout.viridis(i / 200)[3:5], 16) for i in range(201)]
        self.assertEqual(greens, sorted(greens))


class TestPanel(LayoutTestCase):

    def test_text(self):
        one = ElementTree.fromstring(layout.svg_text("title", 10, 20.126, ["a < b & c"], 15))
        self.assertEqual(one.attrib, {"class": "title", "x": "10.00", "y": "20.13", "font-size": "15", "fill": "black",
                                      "text-anchor": "middle", "dominant-baseline": "central"})
        self.assertEqual([(t.text, t.attrib) for t in one], [("a < b & c", {"x": "10.00", "dy": "0em"})])
        two = ElementTree.fromstring(layout.svg_text("label", 1, 2, ["b1", 223], 9, fill="gray", anchor="end"))
        self.assertEqual((two.get("fill"), two.get("text-anchor"), two.get("font-size")), ("gray", "end", "9"))
        self.assertEqual([(t.text, t.attrib) for t in two], [("b1", {"x": "1.00", "dy": "-0.5em"}), ("223", {"x": "1.00", "dy": "1em"})])

    def test_fit(self):
        # a square view is as wide as its column and stands in the middle of the height
        p = layout.Panel(0, (0, 100, 0, 100), "Square")
        self.assertEqual((p.s, p.w, p.h, p.left, p.top), (5.6, 560.0, 560.0, 55.0, 215.0))
        self.assertEqual((p.at((0, 0)), p.at((100, 100)), p.at((50, 50))), ((55.0, 775.0), (615.0, 215.0), (335.0, 495.0)))
        # a tall view is as high as the page allows and stands in the middle of its column, here the third
        p = layout.Panel(2, (-10, 10, -50, 50), "Tall")
        self.assertEqual((p.s, p.w, p.h, p.left, p.top), (8.5, 170.0, 850.0, 1490.0, 70.0))
        self.assertEqual((p.at((0, 0)), p.at((-10, 50))), ((1575.0, 495.0), (1490.0, 70.0)))

    def test_shapes(self):
        p = layout.Panel(0, (0, 100, 0, 100), "Square")
        p.circle("gear", (50, 50), 10, 'fill="red"')
        p.rect("plate", (10, 20), 30, 40, 'fill="none"')
        p.line("spoke", (0, 0), (100, 50), 'stroke="gray"')
        p.wedge("sweep", 10, 0, 90, 'fill="blue"')
        p.wedge("sweep", 10, -100, 100, 'fill="blue"')
        p.text("label", (50, 50), ["x"], 9)
        shapes = [ElementTree.fromstring(s) for s in p.shapes]
        self.assertEqual([(s.tag, s.attrib) for s in shapes[:3]], [
            ("circle", {"class": "gear", "cx": "335.00", "cy": "495.00", "r": "56.00", "fill": "red"}),
            ("rect", {"class": "plate", "x": "111.00", "y": "439.00", "width": "168.00", "height": "224.00", "fill": "none"}),
            ("line", {"class": "spoke", "x1": "55.00", "y1": "775.00", "x2": "615.00", "y2": "495.00", "stroke": "gray"})])
        # a quarter turn from east to north, counterclockwise on the page; then a sweep of more than half a turn
        self.assertEqual(shapes[3].get("d"), "M55.00 775.00 L111.00 775.00 A56.00 56.00 0 0 0 55.00 719.00 Z")
        self.assertEqual(shapes[4].get("d"), "M55.00 775.00 L45.28 830.15 A56.00 56.00 0 1 0 45.28 719.85 Z")
        self.assertEqual(len(p.texts), 1)
        self.assertEqual((ElementTree.fromstring(p.texts[0]).get("x"), ElementTree.fromstring(p.texts[0]).get("y")), ("335.00", "495.00"))

    def test_parts(self):
        m = layout.Model()
        m.gear("b2", (10, 20), 2, "b")
        m.gear("c1", (30, 20), 5, "C")                       # not in the layers shown
        m.shaft("arbor through", (1, 1), 0, 9, "t")          # passes through them
        m.shaft("arbor behind", (2, 2), -3, 0, "u")          # stops short of them
        m.shaft("arbor in front", (2, 2), 5, 6, "v")
        m.disk("zone", (5, 5), 4.0, 4, "z")
        m.disk("tubes", (0, 0), 3.0, 2, "b", kind="tube")    # never drawn
        m.sector("sweep", 3, 45.0, 5.0, 20.0, "b")
        p = layout.Panel(0, (0, 100, 0, 100), "Square")
        p.parts(m, 2.0, {1, 2, 3, 4}, 1, 4)
        shapes = [ElementTree.fromstring(s) for s in p.shapes]
        self.assertEqual([s.get("class") for s in shapes], ["gear", "arbor", "zone", "sweep"])
        gear, arbor, zone, sweep = shapes
        # twice the size, at 5.6 px per mm
        self.assertEqual((gear.get("cx"), gear.get("cy"), gear.get("r")), ("167.00", "551.00", f"{layout.rt('b2') * 2 * 5.6:.2f}"))
        self.assertEqual((gear.get("fill"), gear.get("stroke"), gear.get("opacity")), (layout.viridis(1 / 3), "black", "0.45"))
        self.assertEqual((arbor.get("cx"), arbor.get("cy"), arbor.get("r"), arbor.get("fill")), ("66.20", "763.80", "14.00", "black"))
        self.assertEqual((zone.get("r"), zone.get("fill"), zone.get("stroke")), ("44.80", "none", "#fde725"))
        self.assertIn("stroke-dasharray", zone.attrib)
        self.assertEqual((sweep.get("fill"), sweep.get("opacity")), (layout.viridis(2 / 3), "0.25"))
        x, y = 40 * math.cos(math.radians(40)) * 5.6, 40 * math.sin(math.radians(40)) * 5.6
        self.assertTrue(sweep.get("d").startswith(f"M55.00 775.00 L{55 + x:.2f} {775 - y:.2f} A224.00 224.00 0 0 0 "))
        label, = [ElementTree.fromstring(t) for t in p.texts]
        self.assertEqual((label.get("class"), label.get("x"), label.get("y"), [t.text for t in label]),
                         ("label", "167.00", "551.00", ["b2", "64"]))

    def test_svg(self):
        p = layout.Panel(1, (-60, 40, 0, 100), "A <title>")
        p.circle("gear", (0, 50), 10, 'fill="red"')
        p.text("label", (0, 50), ["x"], 9)
        root = ElementTree.fromstring("<svg>" + "".join(p.svg()) + "</svg>")
        clip, group, frame, title = root[:4]
        box = {"x": "675.00", "y": "215.00", "width": "560.00", "height": "560.00"}
        self.assertEqual((clip.tag, clip.get("id"), clip[0].attrib), ("clipPath", "panel1", box))
        self.assertEqual((group.tag, group.get("clip-path"), [s.get("class") for s in group]), ("g", "url(#panel1)", ["gear"]))
        self.assertEqual((frame.tag, frame.attrib),
                         ("rect", {"class": "frame", **box, "fill": "none", "stroke": "black", "stroke-width": "1"}))
        self.assertEqual((title.get("class"), title.get("x"), title.get("y"), title[0].text), ("title", "955.00", "203.00", "A <title>"))
        # a mark and a number every 50 mm along the bottom and up the left side; the lettering last, over everything
        marks = [e for e in root[4:] if e.get("class") == "tick"]
        self.assertEqual(len(root), 4 + len(marks) + 1)
        self.assertEqual(root[-1].get("class"), "label")
        lines = [(e.get("x1"), e.get("y1"), e.get("x2"), e.get("y2")) for e in marks if e.tag == "line"]
        numbers = [(e[0].text, e.get("x"), e.get("y"), e.get("text-anchor")) for e in marks if e.tag == "text"]
        self.assertEqual(lines, [("731.00", "775.00", "731.00", "780.00"), ("1011.00", "775.00", "1011.00", "780.00"),
                                 ("670.00", "775.00", "675.00", "775.00"), ("670.00", "495.00", "675.00", "495.00"),
                                 ("670.00", "215.00", "675.00", "215.00")])
        self.assertEqual(numbers, [("-50", "731.00", "789.00", "middle"), ("0", "1011.00", "789.00", "middle"),
                                   ("0", "667.00", "775.00", "end"), ("50", "667.00", "495.00", "end"), ("100", "667.00", "215.00", "end")])


class TestDraw(LayoutTestCase):

    def setUp(self):
        super().setUp()
        self.back, self.front = self.design()
        with tempfile.TemporaryDirectory() as tmp:
            layout.draw(self.back, self.front, K, os.path.join(tmp, "layout.svg"))
            self.assertEqual(os.listdir(tmp), ["layout.svg"])
            with open(os.path.join(tmp, "layout.svg"), encoding="utf-8", newline="") as f:
                self.text = f.read()
        self.assertNotIn("\r", self.text)
        self.root = ElementTree.fromstring(self.text)
        self.groups = self.root.findall(SVG + "g")
        self.frames = [e for e in self.root.findall(SVG + "rect") if e.get("class") == "frame"]
        # the printed mm that each panel shows
        bi = self.back.info
        self.W, self.bottom, self.top = bi["plate"]
        R = (65.0 + 9) * K
        self.views = [(-self.W * K - 15, self.W * K + 15, self.bottom * K - 15, self.top * K + 15), (-R, R, -R, R), (-R, R, -R, R)]

    def scale(self, i):
        return float(self.frames[i].get("width")) / (self.views[i][1] - self.views[i][0])

    def at(self, i, p):
        """Where the point p (printed mm, y up) of panel i lies on the page."""
        s = self.scale(i)
        x0, _, _, y1 = self.views[i]
        return (float(self.frames[i].get("x")) + (p[0] - x0) * s, float(self.frames[i].get("y")) + (y1 - p[1]) * s)

    def shapes(self, i, kind):
        return [e for e in self.groups[i] if e.get("class") == kind]

    def assertCircle(self, i, element, center, radius):
        self.assertEqual(element.tag, SVG + "circle")
        self.assertClose([float(element.get(n)) for n in ("cx", "cy")], list(self.at(i, center)), delta=0.02)
        self.assertAlmostEqual(float(element.get("r")), radius * self.scale(i), delta=0.02)

    def model_parts(self, i, kind):
        """The parts of one kind that panel i shows: those in its layers, and the arbors that pass through them."""
        model, lo, hi = ((self.back, -8, 3), (self.front, 1, 9), (self.front, 11, 17))[i]
        return [p for p in model.parts if p["k"] == kind and
                (lo <= p["lo"] <= hi or (kind == "shaft" and p["lo"] <= hi and p["hi"] >= lo))]

    def test_page(self):
        self.assertTrue(self.text.startswith('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1900 960" font-family="sans-serif">\n'))
        self.assertTrue(self.text.endswith("\n</svg>\n"))
        self.assertEqual(self.root.tag, SVG + "svg")
        self.assertEqual(self.root.attrib, {"viewBox": "0 0 1900 960", "font-family": "sans-serif"})
        self.assertEqual((self.root[0].tag, self.root[0].attrib),
                         (SVG + "rect", {"class": "page", "width": "1900", "height": "960", "fill": "white"}))
        caption, = [e for e in self.root if e.get("class") == "caption"]
        self.assertEqual(caption[0].text, "Gear layout at 1.85x original size (mm). Color = layer; black dots = arbors and pillars; "
                                          "wedges = follower sweeps")
        self.assertEqual((caption.get("x"), caption.get("text-anchor")), ("950.00", "middle"))
        self.assertEqual({e.tag[len(SVG):] for e in self.root.iter()},
                         {"svg", "rect", "text", "tspan", "clipPath", "g", "circle", "path", "line"})

    def test_panels(self):
        self.assertEqual((len(self.groups), len(self.frames)), (3, 3))
        titles = [e for e in self.root if e.get("class") == "title"]
        self.assertEqual([t[0].text for t in titles], ["Behind b1, seen from the front (dotted red: the grooves' ends and the small dials)",
                                                       "On b1, up to the Strap (Moon, nodes, Mercury, Venus)",
                                                       "On the Circular Plate (Sun, Mars, Jupiter, Saturn)"])
        right = 0.0
        for i, (frame, title, group) in enumerate(zip(self.frames, titles, self.groups)):
            x, y, w, h = (float(frame.get(n)) for n in ("x", "y", "width", "height"))
            x0, x1, y0, y1 = self.views[i]
            # one scale both ways, as large as the panel's room allows; side by side on the page, the title on top
            self.assertAlmostEqual(h / w, (y1 - y0) / (x1 - x0), delta=1e-3)
            self.assertAlmostEqual(max(w / 560, h / 850), 1.0, delta=1e-4)
            self.assertTrue(right < x and x + w < 1900 and 40 < y and y + h < 960 - 20)
            right = x + w
            self.assertAlmostEqual(float(title.get("x")), x + w / 2, delta=0.02)
            self.assertAlmostEqual(float(title.get("y")), y - 12, delta=0.02)
            # the shapes are cut off at the frame
            clip, = [c for c in self.root.findall(SVG + "clipPath") if f"url(#{c.get('id')})" == group.get("clip-path")]
            self.assertEqual([clip[0].get(n) for n in ("x", "y", "width", "height")], [frame.get(n) for n in ("x", "y", "width", "height")])
        self.assertGreater(self.scale(1), self.scale(0))
        self.assertEqual(self.scale(1), self.scale(2))

    def test_gears(self):
        # one circle for each placed gear, at its place and of its tip radius, colored by its layer
        ranges = ((-7, 3), (1, 9), (11, 17))
        for i, names in enumerate((BACK_GEARS, STRAP_GEARS, CP_GEARS)):
            gears = self.model_parts(i, "gear")
            circles = self.shapes(i, "gear")
            self.assertEqual([p["n"] for p in gears], names)
            self.assertEqual(len(circles), len(names))
            for p, c in zip(gears, circles):
                self.assertCircle(i, c, (p["p"][0] * K, p["p"][1] * K), layout.rt(p["n"]) * K)
                self.assertEqual(c.get("fill"), layout.viridis((p["lo"] - ranges[i][0]) / (ranges[i][1] - ranges[i][0])))
                self.assertEqual((c.get("stroke"), c.get("opacity")), ("black", "0.45"))
            # as many colors as layers
            self.assertEqual(len({c.get("fill") for c in circles}), len({p["lo"] for p in gears}))
        self.assertEqual(sum(len(self.shapes(i, "gear")) for i in range(3)), 64)
        fill = {p["n"]: c.get("fill") for p, c in zip(self.model_parts(0, "gear"), self.shapes(0, "gear"))}
        self.assertEqual([fill[g] for g in ("b1", "b2", "c2", "e1", "e2", "e4", "e3", "e5", "e6")],
                         ["#fde725", "#bddf26", "#7ad151", "#22a884", "#21918c", "#2a788e", "#355f8d", "#414487", "#482475"])
        b1 = self.shapes(0, "gear")[0]
        self.assertCircle(0, b1, (0, 0), 65.02499999999999 * K)

    def test_labels(self):
        # each gear's name and tooth count, on its arbor
        labels = [e for e in self.root if e.get("class") == "label"]
        circles = [c for i in range(3) for c in self.shapes(i, "gear")]
        names = BACK_GEARS + STRAP_GEARS + CP_GEARS
        self.assertEqual([[t.text for t in e] for e in labels], [[g, str(layout.Z[g])] for g in names])
        for label, circle, g in zip(labels, circles, names):
            self.assertEqual((label.get("x"), label.get("y")), (circle.get("cx"), circle.get("cy")), g)
            self.assertEqual((label.get("text-anchor"), label.get("font-size")), ("middle", "9"))
        # every arbor that carries a gear has a label on it
        for i in range(3):
            lettered = {(c.get("cx"), c.get("cy")) for c in self.shapes(i, "gear")}
            geared = {p["ax"] for p in self.model_parts(i, "gear")}
            for p, c in zip(self.model_parts(i, "shaft"), self.shapes(i, "arbor")):
                if p["ax"] in geared:
                    self.assertIn((c.get("cx"), c.get("cy")), lettered, p["n"])
        # the lettering of a panel comes after its shapes
        order = [e.tag[len(SVG):] if e.tag == SVG + "g" else e.get("class") for e in self.root]
        self.assertEqual([n for n in order if n in ("g", "label")],
                         ["g"] + ["label"] * 32 + ["g"] + ["label"] * 13 + ["g"] + ["label"] * 19)

    def test_arbors_and_zones(self):
        for i, count in enumerate((14, 16, 13)):
            shafts = self.model_parts(i, "shaft")
            dots = self.shapes(i, "arbor")
            self.assertEqual((len(shafts), len(dots)), (count, count))
            for p, c in zip(shafts, dots):
                self.assertCircle(i, c, (p["p"][0] * K, p["p"][1] * K), p["r"] * K)
                self.assertEqual((c.get("fill"), c.get("opacity")), ("black", "0.85"))
        self.assertEqual([p["n"] for p in self.model_parts(2, "shaft")], [
            "long pillar 5", "long pillar 6", "long pillar 7", "long pillar 8", "stud Saturn", "arbor saI", "stud Jupiter",
            "arbor juI", "stud Mars", "arbor maI", "arbor X52", "arbor X64", "arbor SUE"])
        ranges = ((-7, 3), (1, 9), (11, 17))
        for i, names in enumerate((["k1 sweep", "k2 sweep"],
                                   ["Mercury disk", "Venus disk", "Mercury pin path", "Mercury pin path (s5)", "Venus pin path"],
                                   ["Jupiter pin path"])):
            zones = self.model_parts(i, "zone")
            rings = self.shapes(i, "zone")
            self.assertEqual([p["n"] for p in zones], names)
            self.assertEqual(len(rings), len(names))
            for p, c in zip(zones, rings):
                self.assertCircle(i, c, (p["p"][0] * K, p["p"][1] * K), p["r"] * K)
                self.assertEqual((c.get("fill"), c.get("stroke")),
                                 ("none", layout.viridis((p["lo"] - ranges[i][0]) / (ranges[i][1] - ranges[i][0]))))
                self.assertEqual(c.get("stroke-dasharray"), "6.3 2.7")

    def test_back_dials_and_plate(self):
        bi = self.back.info
        N, G = bi["pos"]["N"], bi["pos"]["G"]
        dials = self.shapes(0, "dial")
        expected = ([(N, bi["rin_m"]), (N, bi["rout_m"]), (G, bi["rin_s"]), (G, bi["rout_s"])] +
                    [(bi["pos"][n], 7.5) for n in ("O", "Q", "I")])
        self.assertEqual(len(dials), 7)
        for c, (center, r) in zip(dials, expected):
            self.assertCircle(0, c, (center[0] * K, center[1] * K), r * K)
            self.assertEqual((c.get("fill"), c.get("stroke")), ("none", "#d62728"))
            self.assertIn("stroke-dasharray", c.attrib)
        plate, = self.shapes(0, "plate")
        self.assertEqual((plate.tag, plate.get("fill"), plate.get("stroke")), (SVG + "rect", "none", "gray"))
        s = self.scale(0)
        self.assertClose([float(plate.get(n)) for n in ("x", "y", "width", "height")],
                         [*self.at(0, (-self.W * K, self.top * K)), 2 * self.W * K * s, (self.top - self.bottom) * K * s], delta=0.02)
        # 15 mm of margin around the plate inside the frame
        self.assertAlmostEqual(float(plate.get("x")) - float(self.frames[0].get("x")), 15 * s, delta=0.02)
        self.assertAlmostEqual(float(plate.get("y")) - float(self.frames[0].get("y")), 15 * s, delta=0.02)
        # only the dials, the parts and the plate; no follower sweeps behind b1
        self.assertEqual(len(self.groups[0]), 7 + 32 + 14 + 2 + 1)
        self.assertEqual(self.shapes(0, "sweep"), [])

    def test_front_plates_spokes_and_sweeps(self):
        numbers = r"-?\d+\.\d\d"
        for i, sweeps in ((1, ["mean Sun bar", "Mercury follower", "Venus follower"]), (2, ["true Sun follower"])):
            s = self.scale(i)
            plate, = self.shapes(i, "plate")
            self.assertCircle(i, plate, (0, 0), 65.0 * K)
            self.assertEqual((plate.get("fill"), plate.get("stroke")), ("none", "gray"))
            # the four spokes of b1, each with its letter just outside the wheel
            spokes = self.shapes(i, "spoke")
            self.assertEqual(len(spokes), 4)
            for line, deg in zip(spokes, (60, -30, -120, 150)):
                self.assertClose([float(line.get(n)) for n in ("x1", "y1", "x2", "y2")],
                                 [*self.at(i, (0, 0)), *self.at(i, layout.pol(65.0 * K, deg))], delta=0.02)
            # the follower sweeps: wedges about the central axis
            sectors = self.model_parts(i, "sector")
            wedges = self.shapes(i, "sweep")
            self.assertEqual([p["n"] for p in sectors], sweeps)
            self.assertEqual(len(wedges), len(sweeps))
            for p, w in zip(sectors, wedges):
                self.assertEqual(w.tag, SVG + "path")
                d = re.fullmatch(f"M({numbers}) ({numbers}) L({numbers}) ({numbers}) A({numbers}) ({numbers}) 0 0 0 "
                                 f"({numbers}) ({numbers}) Z", w.get("d"))
                self.assertIsNotNone(d, w.get("d"))
                r = p["r"] * K
                self.assertClose([float(v) for v in d.groups()],
                                 [*self.at(i, (0, 0)), *self.at(i, layout.pol(r, p["dir"] - p["half"])), r * s, r * s,
                                  *self.at(i, layout.pol(r, p["dir"] + p["half"]))], delta=0.02)
                self.assertEqual((w.get("stroke"), w.get("opacity")), ("black", "0.25"))
            # the plate, the parts (the tubes on the axis are not drawn) and the spokes
            drawn = sum(len(self.model_parts(i, kind)) for kind in ("gear", "shaft", "zone", "sector"))
            self.assertEqual(len(self.groups[i]), 1 + drawn + 4)
            self.assertEqual(self.shapes(i, "dial"), [])
        letters = [e for e in self.root if e.get("class") == "spoke"]
        self.assertEqual([e[0].text for e in letters], ["A", "B", "C", "D"] * 2)
        for n, (e, deg) in enumerate(zip(letters, (60, -30, -120, 150) * 2)):
            self.assertClose([float(e.get("x")), float(e.get("y"))], list(self.at(1 + n // 4, layout.pol((65.0 + 4) * K, deg))), delta=0.02)
            self.assertEqual(e.get("fill"), "gray")

    def test_marks(self):
        # a number every 50 printed mm along the bottom and the left side of each frame
        numbers = [e for e in self.root if e.tag == SVG + "text" and e.get("class") == "tick"]
        lines = [e for e in self.root if e.tag == SVG + "line" and e.get("class") == "tick"]
        self.assertEqual(len(numbers), len(lines))
        across = [(int(e[0].text), float(e.get("x"))) for e in numbers if e.get("text-anchor") == "middle"]
        up = [(int(e[0].text), float(e.get("y"))) for e in numbers if e.get("text-anchor") == "end"]
        self.assertEqual([v for v, _ in across], [-150, -100, -50, 0, 50, 100, 150] + [-100, -50, 0, 50, 100] * 2)
        self.assertEqual([v for v, _ in up], list(range(-300, 251, 50)) + [-100, -50, 0, 50, 100] * 2)
        for n, (v, x) in enumerate(across):
            self.assertAlmostEqual(x, self.at(0 if n < 7 else 1 if n < 12 else 2, (v, 0))[0], delta=0.02)
        for n, (v, y) in enumerate(up):
            self.assertAlmostEqual(y, self.at(0 if n < 12 else 1 if n < 17 else 2, (0, v))[1], delta=0.02)

    def test_scale(self):
        # at another size the picture fills the same frames, and the caption says so
        with tempfile.TemporaryDirectory() as tmp:
            layout.draw(self.back, self.front, 1.0, os.path.join(tmp, "small.svg"))
            self.assertEqual(os.listdir(tmp), ["small.svg"])
            root = ElementTree.parse(os.path.join(tmp, "small.svg")).getroot()
        caption, = [e for e in root if e.get("class") == "caption"]
        self.assertTrue(caption[0].text.startswith("Gear layout at 1x original size (mm). Color = layer;"))
        frames = [e for e in root.findall(SVG + "rect") if e.get("class") == "frame"]
        self.assertEqual([f.attrib for f in frames[1:]], [f.attrib for f in self.frames[1:]])
        b1 = root.findall(SVG + "g")[0].findall(SVG + "circle[@class='gear']")[0]
        self.assertAlmostEqual(float(b1.get("r")), layout.rt("b1") * float(frames[0].get("width")) / (2 * (self.W + 15)), delta=0.02)
        numbers = [int(e[0].text) for e in root if e.tag == SVG + "text" and e.get("class") == "tick"]
        self.assertEqual(numbers[-6:], [-50, 0, 50, -50, 0, 50])


class TestWriteCsv(LayoutTestCase):

    def test_rows(self):
        back, front = layout.Model(), layout.Model()
        back.gear("b1", (1.0, -2.0), layout.LZ["b1"], "b")
        back.shaft("arbor b", (0, 0), -1, 4, "b")
        back.gear("h2", (-3.00049, 0.12345), layout.LZ["B7"], "H")
        front.disk("Venus disk", (5, 5), 21.5, 7, "VE2")
        front.gear("f51", (0.0, 0.0), layout.FZ["s1"], "b")
        front.gear("sa7", (0.0, 0.0), layout.FZ["c4"], "b")
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "gears.csv")
            self.assertEqual(layout.write_csv(back, front, 2.0, path), 4)
            self.assertEqual(os.listdir(tmp), ["gears.csv"])
            with open(path, encoding="utf-8", newline="") as f:
                rows = list(csv.reader(f))
        G = layout.S.G
        self.assertEqual(rows, [
            self.FIELDS,
            ["b1", "223", "behind b1", "b1", G["b1"]["arbor"], "0.5780", "1.1560", "128.894", "130.050", "2.000", "-4.000", G["b1"]["src"]],
            ["h2", "15", "behind b1", "B7", G["h2"]["arbor"], "0.4347", "0.8693", "6.520", "7.389", "-6.001", "0.247", G["h2"]["src"]],
            ["f51", "51", "on b1", "s1", G["f51"]["arbor"], "0.5200", "1.0400", "26.520", "27.560", "0.000", "0.000", G["f51"]["src"]],
            ["sa7", str(layout.Z["sa7"]), "on b1", "c4", G["sa7"]["arbor"], "0.5000", "1.0000", f"{layout.Z['sa7'] / 2:.3f}",
             f"{layout.Z['sa7'] / 2 + 1:.3f}", "0.000", "0.000", G["sa7"]["src"]]])
        self.assertEqual((G["b1"]["arbor"], G["b1"]["src"]), ("B", "surviving (Table S8)"))

    def test_design(self):
        # the committed design, built again from its variables, gives the committed table
        back, front = self.design()
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(layout.write_csv(back, front, K, os.path.join(tmp, "layout.csv")), 64)
            with open(os.path.join(tmp, "layout.csv"), encoding="utf-8", newline="") as f:
                text = f.read()
        self.assertSameTable(text)
        rows = list(csv.DictReader(io.StringIO(text, newline="")))
        self.assertEqual([r["gear"] for r in rows], BACK_GEARS + STRAP_GEARS + CP_GEARS)
        self.assertEqual(set(layout.Z) - {r["gear"] for r in rows}, {"a1", "k1", "k2", "b0", "mp1"})


class TestMain(LayoutTestCase):

    def run_main(self, argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            layout.main(argv)
        return out.getvalue()

    def test_design(self):
        # Run with no arguments but the folder, the program writes the committed design again: there is no search
        before = (committed("layout.csv"), committed("layout_meta.json"))
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(layout, "search") as search:
            stdout = self.run_main(["--out", tmp])
            self.assertEqual(sorted(os.listdir(tmp)), ["layout.csv", "layout.svg", "layout_meta.json"])
            with open(os.path.join(tmp, "layout_meta.json"), encoding="utf-8", newline="") as f:
                meta_text = f.read()
            with open(os.path.join(tmp, "layout.csv"), encoding="utf-8", newline="") as f:
                table = f.read()
            root = ElementTree.parse(os.path.join(tmp, "layout.svg")).getroot()
        self.assertEqual(stdout, STDOUT_DESIGN)
        self.assertEqual(search.call_args_list, [])
        # math libraries differ in the last bit of a sine or cosine, so the numbers are compared within a tolerance
        self.assertSameTable(table)
        self.assertNotIn("\r", meta_text)
        self.assertClose(json.loads(meta_text), json.loads(before[1]))
        self.assertEqual(len(root.findall(f"{SVG}g/{SVG}circle[@class='gear']")), 64)
        # the modules stay as main set them; the arbor radius and clearance of the module are not touched
        self.assertEqual(layout.MOD["b2"], FLOOR)
        self.assertEqual((layout.SHAFT, layout.CL), (1.25, 0.4))
        self.assertEqual((committed("layout.csv"), committed("layout_meta.json")), before)

    def test_conflicts(self):
        argv = ["--scale", "2.5", "--min-module", "1.1", "--hub", "4", "--bed", "200", "--layer", "6", "--search", "--iters", "7",
                "--seed", "9"]
        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.object(layout, "search", return_value=FRONT_A) as search, \
             mock.patch.object(layout, "draw") as draw:
            stdout = self.run_main(argv + ["--out", tmp])
            self.assertEqual(sorted(os.listdir(tmp)), ["layout.csv", "layout_meta.json"])
            with open(os.path.join(tmp, "layout_meta.json"), encoding="utf-8") as f:
                text = f.read()
            with open(os.path.join(tmp, "layout.csv"), encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            (back, front, k, path), = (c.args for c in draw.call_args_list)
            self.assertEqual((k, path), (2.5, os.path.join(tmp, "layout.svg")))
        self.assertEqual(stdout, STDOUT_CONFLICTS)
        # the search was asked for the front alone, with the effort and seed given, at the printed arbor size and clearance
        (build, *rest), = (c.args for c in search.call_args_list)
        self.assertEqual(rest, [layout.FRONT_BOUNDS, 7, 9])
        m = build(FRONT_A)
        self.assertEqual((m.r_shaft, m.cl, len(m.parts)), (1.6, 0.3, 84))
        self.assertEqual((back.r_shaft, back.cl, front.r_shaft, front.cl), (1.6, 0.3, 1.6, 0.3))
        self.assertEqual((len(back.collisions()), len(front.collisions())), (0, 26))
        self.assertEqual((layout.MOD["b2"], layout.MOD["h2"]), (0.4814285714285715, 1.1 / 2.5))       # a floor of 0.44 mm
        meta = json.loads(text)
        self.assertTrue(text.startswith('{\n "scale": 2.5,\n "min_module": 1.1,\n "hub": 4.0,\n "bed": 200.0,\n "layer_pitch": 6.0,\n'
                                        ' "back": {\n'))
        self.assertEqual(list(meta), ["scale", "min_module", "hub", "bed", "layer_pitch", "back", "front", "back_layers", "dials",
                                      "dial_start_deg", "subdial_radius", "back_plate", "cp_train_layers", "strap_direction_deg",
                                      "pillars", "spokes_deg", "k_axis_radius"])
        self.assertEqual(meta["back"], {n: [p[0] * 2.5, p[1] * 2.5] for n, p in back.info["pos"].items()})
        self.assertEqual(meta["front"], {n: [p[0] * 2.5, p[1] * 2.5] for n, p in front.info["pos"].items()})
        self.assertClose(meta["back"]["C"], [-14.849684355969611, -59.55883088394841])
        self.assertClose(meta["back"]["N"], [0.0, 160.15317277552975])
        self.assertEqual(meta["back_layers"]["h2"], "B7")
        self.assertEqual(meta["dials"], {"metonic": [back.info["rin_m"] * 2.5, back.info["rout_m"] * 2.5],
                                         "saros": [back.info["rin_s"] * 2.5, back.info["rout_s"] * 2.5]})
        self.assertClose(meta["dials"]["metonic"], [81.625, 174.125], delta=1e-9)
        self.assertEqual(meta["dial_start_deg"], {"metonic": 270.0, "saros": 90.0})
        self.assertClose([meta["subdial_radius"], *meta["back_plate"]], [18.75, 213.75, -413.125, 374.52817277552975], delta=1e-9)
        self.assertEqual((meta["cp_train_layers"], meta["strap_direction_deg"]), ({"Mars": "c1", "Jupiter": "c1", "Saturn": "c1"}, -41.0))
        self.assertEqual([p[0] for p in meta["pillars"]], ["short pillar"] * 4 + ["long pillar"] * 4)
        self.assertEqual(meta["spokes_deg"], {"A": 60.0, "B": -30.0, "C": -120.0, "D": 150.0})
        self.assertAlmostEqual(meta["k_axis_radius"], 2.5 * layout.cd("e5", "k1"), delta=1e-12)
        self.assertEqual(len(rows), 64)
        self.assertEqual(rows[0], {"gear": "b1", "teeth": "223", "zone": "behind b1", "layer": "b1", "arbor": "B",
                                   "module_original_mm": "0.5780", "module_printed_mm": "1.4450", "pitch_radius_printed_mm": "161.117",
                                   "tip_radius_printed_mm": "162.562", "x_printed_mm": "0.000", "y_printed_mm": "0.000",
                                   "source": "surviving (Table S8)"})

    def test_dials_overlap(self):
        # With a wider Metonic spiral nothing collides, but the two dials' scales would run into each other: not a design
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(layout.BACK, {"pitch_m": 8.0}):
            stdout = self.run_main(["--out", tmp])
        expected = STDOUT_DESIGN.replace("Metonic groove radius 33.0-70.0, Saros 34.4-67.2; gap between the dials' scales 1.2",
                                         "Metonic groove radius 32.6-72.6, Saros 34.4-67.2; gap between the dials' scales -1.3")
        self.assertEqual(stdout, expected.replace("RESULT: no collisions", "RESULT: UNRESOLVED CONFLICTS"))
        self.assertEqual(stdout.count("collisions: 0;"), 2)

    def test_search_into_current_folder(self):
        # the real search, kept short; with no --out the files go to the current folder, here a temporary one
        cwd = os.getcwd()
        self.addCleanup(os.chdir, cwd)
        with tempfile.TemporaryDirectory() as tmp:
            os.chdir(tmp)
            self.assertEqual(os.path.realpath(os.getcwd()), os.path.realpath(tmp))
            stdout = self.run_main(["--search", "--iters", "60", "--seed", "5"])
            self.assertEqual(sorted(os.listdir(tmp)), ["layout.csv", "layout.svg", "layout_meta.json"])
            with open("layout_meta.json", encoding="utf-8") as f:
                meta = json.load(f)
            with open("layout.csv", encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            root = ElementTree.parse("layout.svg").getroot()
            os.chdir(cwd)
        self.assertEqual({n: meta[n] for n in ("scale", "min_module", "hub", "bed", "layer_pitch")},
                         {"scale": 1.85, "min_module": 0.92, "hub": 3.6, "bed": 250.0, "layer_pitch": 5.0})
        # the same search again gives the layout that was written; the back is the design's, whatever the search finds
        xf = layout.search(lambda x: layout.build_front(x, HUB, CLEAR), layout.FRONT_BOUNDS, 60, 5)
        back, front = layout.build_back(HUB, CLEAR), layout.build_front(xf, HUB, CLEAR)
        self.assertNotEqual(xf, DESIGN_FRONT)
        self.assertEqual(meta["back"], json.loads(committed("layout_meta.json"))["back"])
        self.assertEqual(meta["front"], {n: [p[0] * K, p[1] * K] for n, p in front.info["pos"].items()})
        self.assertIn(f"front variables: { {n: round(v, 1) for n, v in zip(layout.FRONT_VARS, xf)} }\n", stdout)
        self.assertIn("parts checked: 48; collisions: 0; closure or boundary error: 0.000 mm\n", stdout)
        self.assertIn("\nWrote layout.csv (64 gears placed), layout_meta.json, layout.svg\n", stdout)
        self.assertIn("; bed 250 mm: all gears fit\n", stdout)
        # sixty steps are far too few to clear a layout
        self.assertEqual(back.collisions(), [])
        self.assertGreater(len(front.collisions()), 0)
        self.assertTrue(stdout.endswith("RESULT: UNRESOLVED CONFLICTS\n"))
        self.assertEqual([r["gear"] for r in rows], BACK_GEARS + STRAP_GEARS + CP_GEARS)
        self.assertEqual([float(r["x_printed_mm"]) for r in rows[:32]],
                         [float(f"{p['p'][0] * K:.3f}") for p in back.parts if p["k"] == "gear"])
        self.assertEqual(len(root.findall(f"{SVG}g/{SVG}circle[@class='gear']")), 64)
