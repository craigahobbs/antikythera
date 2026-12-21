import math
import os
import struct
import tempfile
import unittest
import zlib
from unittest import mock

import numpy as np
import trimesh
from shapely import affinity
from shapely.geometry import GeometryCollection, LineString, MultiPolygon, Point, Polygon, box

from antikythera import solid

TAU = 2 * math.pi
CIRCLE_48 = 24 * math.sin(TAU / 48)                  # area of a regular 48-gon inscribed in a unit circle
FLAG = Polygon([(0, 0), (2, 0), (0, 1)])             # a shape with no symmetry: right angle at the origin, long side on +x


def block(x0, y0, z0, x1, y1, z1):
    return solid.extrude(box(x0, y0, x1, y1), z1 - z0, z0)


def rod(r, z0, z1, c=(0, 0)):
    return solid.extrude(solid.circle(r, c), z1 - z0, z0)


def radii(shape):
    return np.hypot(*np.array(shape.exterior.coords)[:-1].T)


def common(a, b):
    """The volume two meshes share."""
    return (solid.to_manifold(a) ^ solid.to_manifold(b)).volume()


class TestGearPolygon(unittest.TestCase):

    def pitch_arcs(self, shape, r, z):
        """The pieces of the pitch circle that lie inside teeth. The circle starts in a gap, so no tooth is split."""
        angles = math.pi / z + np.linspace(0, TAU, 36001)
        circle = LineString(np.c_[r * np.cos(angles), r * np.sin(angles)])
        return list(circle.intersection(shape).geoms)

    def test_inv(self):
        self.assertEqual(solid.ALPHA, math.radians(20))
        self.assertEqual(solid.inv(0), 0)
        self.assertAlmostEqual(solid.inv(solid.ALPHA), 0.0149043839, places=9)      # the tabulated value of inv 20 deg

    def test_info(self):
        shape, info = solid.gear_polygon(20, 1.0)
        self.assertEqual(sorted(info), ["r", "ra", "rb", "rf", "tip_land"])
        self.assertAlmostEqual(info["r"], 10.0)
        self.assertAlmostEqual(info["ra"], 10.95)                   # addendum 1 module, less 5% tip relief
        self.assertAlmostEqual(info["rf"], 8.75)                    # dedendum 1.25 modules
        self.assertAlmostEqual(info["rb"], 9.3969262, places=6)     # 10 cos 20 deg
        self.assertEqual(shape.geom_type, "Polygon")
        self.assertTrue(shape.is_valid)
        self.assertEqual(len(shape.interiors), 0)
        self.assertAlmostEqual(radii(shape).max(), info["ra"])
        self.assertAlmostEqual(radii(shape).min(), info["rf"])

    def test_module_scales(self):
        small, info1 = solid.gear_polygon(20, 1.0, backlash=0.0)
        large, info2 = solid.gear_polygon(20, 2.5, backlash=0.0)
        for key, value in info1.items():
            self.assertAlmostEqual(info2[key], 2.5 * value)
        self.assertAlmostEqual(large.area, 2.5 ** 2 * small.area)

    def test_tooth_count(self):
        for z in (12, 20, 60):
            shape, info = solid.gear_polygon(z, 1.0)
            r = radii(shape)

            # Each tooth has one tip land (two corners on the tip circle) and crosses the pitch circle once
            self.assertEqual(int(np.sum(np.isclose(r, info["ra"], atol=1e-9))), 2 * z)
            self.assertEqual(len(self.pitch_arcs(shape, info["r"], z)), z)

            # The outline is unchanged by a turn of one tooth, and changed by a turn of half a tooth
            self.assertLess(shape.symmetric_difference(solid.turn(shape, 360 / z)).area, 1e-9)
            self.assertGreater(shape.symmetric_difference(solid.turn(shape, 180 / z)).area, 0.5 * z)

    def test_tooth_centered_on_x(self):
        shape, info = solid.gear_polygon(20, 1.0)
        self.assertLess(shape.symmetric_difference(affinity.scale(shape, 1, -1, origin=(0, 0))).area, 1e-9)
        self.assertTrue(shape.contains(Point(info["r"], 0)))
        self.assertTrue(shape.contains(Point(info["ra"] - 0.01, 0)))
        self.assertFalse(shape.contains(Point(info["ra"] + 0.01, 0)))
        self.assertFalse(shape.contains(Point(info["r"] * math.cos(math.pi / 20), info["r"] * math.sin(math.pi / 20))))

    def test_tooth_thickness(self):
        # On the pitch circle a tooth is half the pitch thick, less the backlash
        for z, m, backlash in ((20, 1.0, 0.0), (20, 1.0, 0.10), (20, 1.0, 0.25), (60, 0.5, 0.10)):
            shape, info = solid.gear_polygon(z, m, backlash=backlash, n=200)
            arcs = self.pitch_arcs(shape, info["r"], z)
            for arc in arcs:
                self.assertAlmostEqual(arc.length, m * math.pi / 2 - backlash, places=4)

    def test_tooth_thickness_default_backlash(self):
        shape, info = solid.gear_polygon(20, 1.0, n=200)
        self.assertAlmostEqual(self.pitch_arcs(shape, info["r"], 20)[0].length, math.pi / 2 - 0.10, places=4)

    def test_profile_shift(self):
        plain, info0 = solid.gear_polygon(20, 2.0, backlash=0.0, n=200)
        shape, info = solid.gear_polygon(20, 2.0, x=0.3, backlash=0.0, n=200)
        self.assertAlmostEqual(info["r"], info0["r"])
        self.assertAlmostEqual(info["rb"], info0["rb"])
        self.assertAlmostEqual(info["ra"], info0["ra"] + 0.6)       # the whole tooth moves out by x modules
        self.assertAlmostEqual(info["rf"], info0["rf"] + 0.6)
        self.assertLess(info["tip_land"], info0["tip_land"])
        thick = self.pitch_arcs(shape, info["r"], 20)[0].length
        self.assertAlmostEqual(thick, 2.0 * (math.pi / 2 + 2 * 0.3 * math.tan(math.radians(20))), places=4)
        self.assertGreater(thick, self.pitch_arcs(plain, info0["r"], 20)[0].length)

    def test_tip_land(self):
        shape, info = solid.gear_polygon(20, 1.0)
        pts = np.array(shape.exterior.coords)[:-1]
        tips = pts[np.isclose(np.hypot(*pts.T), info["ra"], atol=1e-9)]
        tips = tips[np.abs(np.arctan2(tips[:, 1], tips[:, 0])) < math.pi / 20]      # the two tip corners of the tooth on +x
        self.assertEqual(len(tips), 2)
        angle = abs(math.atan2(tips[0][1], tips[0][0])) + abs(math.atan2(tips[1][1], tips[1][0]))
        self.assertAlmostEqual(angle * info["ra"], info["tip_land"])
        self.assertGreater(info["tip_land"], 0.3)
        self.assertLess(info["tip_land"], math.pi / 2 - 0.10)       # narrower than the tooth is on the pitch circle

    def test_flank_is_an_involute(self):
        # The normal to an involute at any point is tangent to the base circle
        shape, info = solid.gear_polygon(20, 1.0, n=200)
        pts = np.array(shape.exterior.coords)[:-1]
        r, angle = np.hypot(*pts.T), np.arctan2(pts[:, 1], pts[:, 0])
        flank = pts[(angle < 0) & (angle > -math.pi / 20) & (r > info["rb"] + 1e-9)]
        flank = flank[np.argsort(np.hypot(*flank.T))]
        self.assertEqual(len(flank), 199)
        mid, along = (flank[1:] + flank[:-1]) / 2, flank[1:] - flank[:-1]
        along /= np.hypot(*along.T)[:, None]
        np.testing.assert_allclose(np.abs(np.sum(mid * along, axis=1)), info["rb"], atol=1e-3)

    def test_root_below_base_circle(self):
        n = 10
        shape, info = solid.gear_polygon(20, 1.0, n=n)
        self.assertLess(info["rf"], info["rb"])
        pts = np.array(shape.exterior.coords)[:-1]
        r = np.hypot(*pts.T)
        self.assertEqual(len(pts), 20 * (2 * (n + 1) + 1))          # per tooth: two flanks of a root point and n more, and a root
        self.assertEqual(int(np.sum(np.isclose(r, info["rb"], atol=1e-9))), 2 * 20)
        self.assertEqual(int(np.sum(np.isclose(r, info["rf"], atol=1e-9))), 3 * 20)

        # Below the base circle the flank is a radial line
        angle = np.arctan2(pts[:, 1], pts[:, 0])
        tooth = (angle < 0) & (angle > -math.pi / 20 + 1e-9)
        at_base = angle[tooth & np.isclose(r, info["rb"], atol=1e-9)]
        at_root = angle[tooth & np.isclose(r, info["rf"], atol=1e-9)]
        self.assertEqual((len(at_base), len(at_root)), (1, 1))
        self.assertAlmostEqual(at_base[0], at_root[0])

    def test_root_above_base_circle(self):
        n = 10
        shape, info = solid.gear_polygon(60, 1.0, n=n)
        self.assertGreater(info["rf"], info["rb"])
        r = radii(shape)
        self.assertEqual(len(r), 60 * (2 * n + 1))                  # per tooth: two flanks of n points, and a root
        self.assertAlmostEqual(r.min(), info["rf"])
        self.assertEqual(int(np.sum(np.isclose(r, info["rf"], atol=1e-9))), 3 * 60)
        self.assertEqual(int(np.sum(r < info["rf"] - 1e-9)), 0)


class TestOutlines(unittest.TestCase):

    def test_hexagon(self):
        shape = solid.hexagon(5.5)
        self.assertEqual(len(shape.exterior.coords), 7)
        self.assertAlmostEqual(shape.area, math.sqrt(3) / 2 * 5.5 ** 2)
        np.testing.assert_allclose(shape.bounds, (-5.5 / math.sqrt(3), -2.75, 5.5 / math.sqrt(3), 2.75))    # flats above and below
        np.testing.assert_allclose(radii(shape), 5.5 / math.sqrt(3))

    def test_hexagon_turned(self):
        shape = solid.hexagon(5.5, rot=math.pi / 6)
        self.assertAlmostEqual(shape.area, math.sqrt(3) / 2 * 5.5 ** 2)
        np.testing.assert_allclose(shape.bounds, (-2.75, -5.5 / math.sqrt(3), 2.75, 5.5 / math.sqrt(3)))    # flats left and right

    def test_circle(self):
        shape = solid.circle(2.0)
        self.assertEqual(len(shape.exterior.coords), 49)
        np.testing.assert_allclose(radii(shape), 2.0)
        self.assertAlmostEqual(shape.area, CIRCLE_48 * 4.0)
        self.assertAlmostEqual(shape.area, math.pi * 4.0, delta=0.04)
        np.testing.assert_allclose(shape.bounds, (-2, -2, 2, 2))

    def test_circle_center_and_sides(self):
        shape = solid.circle(1.5, (3, -4), n=24)
        self.assertEqual(len(shape.exterior.coords), 25)
        np.testing.assert_allclose(shape.bounds, (1.5, -5.5, 4.5, -2.5))
        self.assertAlmostEqual(shape.area, 12 * math.sin(TAU / 24) * 1.5 ** 2)
        self.assertAlmostEqual(shape.centroid.x, 3)
        self.assertAlmostEqual(shape.centroid.y, -4)

    def test_circle_fewest_sides(self):
        self.assertEqual(len(solid.circle(1.0, n=3).exterior.coords), 9)        # never fewer than eight sides
        self.assertEqual(len(solid.circle(1.0, n=8).exterior.coords), 9)

    def test_ring(self):
        shape = solid.ring(3.0, 1.0)
        self.assertEqual(len(shape.interiors), 1)
        self.assertAlmostEqual(shape.area, CIRCLE_48 * (9.0 - 1.0))
        self.assertFalse(shape.contains(Point(0, 0)))
        self.assertTrue(shape.contains(Point(2, 0)))
        np.testing.assert_allclose(radii(shape), 3.0)
        np.testing.assert_allclose(np.hypot(*np.array(shape.interiors[0].coords).T), 1.0)

    def test_ring_center_and_sides(self):
        shape = solid.ring(3.0, 1.0, (10, 20), n=24)
        self.assertAlmostEqual(shape.area, 12 * math.sin(TAU / 24) * (9.0 - 1.0))
        np.testing.assert_allclose(shape.bounds, (7, 17, 13, 23))
        self.assertEqual(len(shape.exterior.coords), 25)
        self.assertEqual(len(shape.interiors[0].coords), 25)

    def test_slot(self):
        shape = solid.slot(2.0, 7.0, 1.0)
        self.assertEqual(shape.geom_type, "Polygon")
        self.assertAlmostEqual(shape.area, 5.0 * 1.0 + CIRCLE_48 * 0.25)       # a rectangle and two half circles
        np.testing.assert_allclose(shape.bounds, (1.5, -0.5, 7.5, 0.5))
        self.assertTrue(shape.contains(Point(1.6, 0)))
        self.assertFalse(shape.contains(Point(1.55, 0.45)))                     # the ends are round

    def test_bar(self):
        shape = solid.bar((1, 2), (4, 6), 1.0)                                  # 5 long
        self.assertAlmostEqual(shape.area, 5.0 * 1.0 + CIRCLE_48 * 0.25)
        np.testing.assert_allclose(shape.bounds, (0.5, 1.5, 4.5, 6.5), atol=2e-3)       # the round ends are 48-sided
        self.assertTrue(shape.contains(Point(1, 2)))
        self.assertTrue(shape.contains(Point(4, 6)))
        self.assertTrue(shape.contains(Point(2.5, 4)))
        self.assertFalse(shape.contains(Point(4, 2)))
        self.assertAlmostEqual(shape.distance(Point(4, 2)), 12 / 5 - 0.5)       # the corner is 2.4 from the bar's center line

    def test_bar_downward(self):
        shape = solid.bar((0, 0), (0, -3), 2.0)
        np.testing.assert_allclose(shape.bounds, (-1, -4, 1, 1), atol=1e-9)

    def test_turn(self):
        self.assertTrue(solid.turn(FLAG, 90).equals_exact(Polygon([(0, 0), (0, 2), (-1, 0)]), 1e-12))       # counterclockwise
        self.assertTrue(solid.turn(FLAG, -90).equals_exact(Polygon([(0, 0), (0, -2), (1, 0)]), 1e-12))
        self.assertTrue(solid.turn(FLAG, 180, origin=(1, 0)).equals_exact(Polygon([(2, 0), (0, 0), (2, -1)]), 1e-12))

    def test_shift(self):
        self.assertTrue(solid.shift(FLAG, 3, -4).equals_exact(Polygon([(3, -4), (5, -4), (3, -3)]), 1e-12))

    def test_mirror_x(self):
        shape = solid.mirror_x(solid.shift(FLAG, 1, 0))
        self.assertTrue(shape.equals_exact(Polygon([(-1, 0), (-3, 0), (-1, 1)]), 1e-12))
        self.assertAlmostEqual(shape.area, FLAG.area)


class TestText(unittest.TestCase):

    def test_cap_height(self):
        for height in (3.2, 5.0):
            x0, y0, _, y1 = solid.text("H", height).bounds
            self.assertAlmostEqual(y1 - y0, height, delta=0.03 * height)
            self.assertAlmostEqual(y0, 0)                           # the letter stands on the baseline
            self.assertGreaterEqual(x0, 0)                          # and starts at the origin, but for its side bearing
            self.assertLess(x0, 0.2 * height)

    def test_scales(self):
        np.testing.assert_allclose(solid.text("HO", 10).bounds, 2 * np.array(solid.text("HO", 5).bounds), atol=0.02)
        self.assertAlmostEqual(solid.text("HO", 10).area, 4 * solid.text("HO", 5).area, delta=1.0)

    def test_letters(self):
        one, two = solid.text("H", 5), solid.text("HH", 5)
        self.assertFalse(one.is_empty)
        self.assertTrue(one.is_valid)
        self.assertEqual(one.geom_type, "Polygon")
        self.assertEqual(len(one.interiors), 0)
        self.assertEqual(two.geom_type, "MultiPolygon")
        self.assertEqual(len(two.geoms), 2)
        self.assertAlmostEqual(two.area, 2 * one.area)
        self.assertGreater(two.bounds[2], 1.8 * one.bounds[2])      # a longer word is wider

    def test_holes(self):
        shape = solid.text("O", 5)
        self.assertEqual(shape.geom_type, "Polygon")
        self.assertEqual(len(shape.interiors), 1)
        self.assertFalse(shape.contains(shape.envelope.centroid))
        self.assertLess(shape.area, 0.75 * Polygon(shape.exterior).area)
        self.assertEqual(len(solid.text("B", 5).interiors), 2)
        self.assertEqual(len(solid.text("8", 5).interiors), 2)

    def test_space(self):
        self.assertTrue(solid.text("", 5).is_empty)
        self.assertTrue(solid.text(" ", 5).is_empty)
        apart, together = solid.text("H H", 5), solid.text("HH", 5)
        self.assertEqual(len(apart.geoms), 2)
        self.assertAlmostEqual(apart.area, together.area)
        self.assertGreater(apart.bounds[2], together.bounds[2] + 1.0)

    def test_no_small_letters(self):
        with self.assertRaises(ValueError):
            solid.text("a", 3)


class TestTextOnArc(unittest.TestCase):

    def test_clockwise(self):
        # At the top of the circle the letter stands upright on the circle, centered on the direction asked for
        flat = solid.text("L", 5)
        cx = (flat.bounds[0] + flat.bounds[2]) / 2
        shape = solid.text_on_arc("L", 5, 50, 90)
        self.assertFalse(shape.is_empty)
        self.assertLess(shape.symmetric_difference(solid.shift(flat, -cx, 50)).area, 1e-9)
        self.assertAlmostEqual(shape.bounds[1], 50)
        self.assertAlmostEqual(shape.bounds[3] - shape.bounds[1], 5, delta=0.15)
        self.assertAlmostEqual(shape.bounds[0], -shape.bounds[2])

    def test_counterclockwise(self):
        # At the bottom of the circle the letter stands upright with its head on the circle
        flat = solid.text("L", 5)
        cx = (flat.bounds[0] + flat.bounds[2]) / 2
        shape = solid.text_on_arc("L", 5, 50, 270, clockwise=False)
        self.assertFalse(shape.is_empty)
        self.assertLess(shape.symmetric_difference(solid.shift(flat, -cx, -55)).area, 1e-9)
        self.assertAlmostEqual(shape.bounds[1], -55)
        self.assertAlmostEqual(shape.bounds[3] - shape.bounds[1], 5, delta=0.15)

    def test_directions_differ_by_half_a_turn(self):
        # The same place read the other way round is the letter turned upside down within its band
        clockwise = solid.text_on_arc("L", 5, 50, 90)
        other = solid.text_on_arc("L", 5, 50, 90, clockwise=False)
        self.assertGreater(other.symmetric_difference(clockwise).area, 0.5 * clockwise.area)
        self.assertLess(other.symmetric_difference(solid.turn(clockwise, 180, origin=(0, 52.5))).area, 1e-9)

    def test_direction(self):
        # Turning the direction asked for turns the whole word about the center
        for clockwise in (True, False):
            top = solid.text_on_arc("AB", 4, 30, 90, clockwise=clockwise)
            self.assertLess(solid.text_on_arc("AB", 4, 30, 200, clockwise=clockwise).symmetric_difference(solid.turn(top, 110)).area, 1e-9)

    def test_reading_order(self):
        flat = solid.text("LO", 4)
        self.assertEqual(sorted(len(part.interiors) for part in flat.geoms), [0, 1])

        def centers(shape):
            letter_l, letter_o = sorted(shape.geoms, key=lambda part: len(part.interiors))
            return letter_l.envelope.centroid, letter_o.envelope.centroid

        # Clockwise at the top and counterclockwise at the bottom both read from left to right
        for deg, clockwise in ((90, True), (270, False)):
            shape = solid.text_on_arc("LO", 4, 30, deg, clockwise=clockwise)
            first, second = centers(shape)
            self.assertLess(first.x, 0)
            self.assertGreater(second.x, 0)
            self.assertAlmostEqual(shape.area, flat.area)

            # The letters keep their spacing, measured along the circle
            flat_first, flat_second = centers(flat)
            angles = [math.atan2(p.y, p.x) - math.radians(deg) for p in (first, second)]
            self.assertAlmostEqual(abs(angles[1] - angles[0]), (flat_second.x - flat_first.x) / 30, places=2)

        # The other two combinations read from right to left
        for deg, clockwise in ((270, True), (90, False)):
            first, second = centers(solid.text_on_arc("LO", 4, 30, deg, clockwise=clockwise))
            self.assertGreater(first.x, 0)
            self.assertLess(second.x, 0)

    def test_centered(self):
        # A word that is the same from both ends comes out the same on both sides of the direction asked for
        for deg, clockwise in ((90, True), (270, False), (90, False)):
            shape = solid.text_on_arc("HOH", 4, 30, deg, clockwise=clockwise)
            self.assertEqual(len(shape.geoms), 3)
            self.assertLess(shape.symmetric_difference(solid.mirror_x(shape)).area, 0.005 * shape.area)
            self.assertAlmostEqual(shape.centroid.x, 0, places=2)

    def test_band(self):
        # Either way round, the lettering lies in the band from the radius to the radius plus the height
        for clockwise in (True, False):
            for deg in (0, 45, 200):
                shape = solid.text_on_arc("HOLE", 4, 30, deg, clockwise=clockwise)
                self.assertEqual(len(shape.geoms), 4)
                for part in shape.geoms:
                    r = radii(part)
                    self.assertGreater(r.min(), 30 - 0.15)
                    self.assertLess(r.max(), 34 + 0.4)              # a flat letter's top corners stand a little farther out
                mid = shape.envelope.centroid
                self.assertAlmostEqual(math.degrees(math.atan2(mid.y, mid.x)) % 360, deg, delta=2.0)

    def test_empty(self):
        for clockwise in (True, False):
            self.assertTrue(solid.text_on_arc("", 4, 30, 90, clockwise=clockwise).is_empty)
            self.assertTrue(solid.text_on_arc("  ", 4, 30, 90, clockwise=clockwise).is_empty)

    def test_no_small_letters(self):
        with self.assertRaises(ValueError):
            solid.text_on_arc("Aries", 4, 30, 90)


class TestSolids(unittest.TestCase):

    def test_extrude(self):
        shape = solid.hexagon(4.0)
        mesh = solid.extrude(shape, 2.5)
        self.assertTrue(mesh.is_watertight)
        self.assertTrue(mesh.is_volume)
        self.assertAlmostEqual(mesh.volume, shape.area * 2.5)
        np.testing.assert_allclose(mesh.bounds, [[-4 / math.sqrt(3), -2, 0], [4 / math.sqrt(3), 2, 2.5]])

    def test_extrude_nothing(self):
        for shape in (Polygon(), box(0, 0, 1e-4, 1e-4)):
            with self.assertRaises(ValueError) as raised:
                solid.extrude(shape, 2.5)
            self.assertEqual(str(raised.exception), "nothing to extrude: the shape is empty")

    def test_extrude_from_height(self):
        mesh = solid.extrude(box(1, 2, 4, 4), 0.5, z0=-3)
        self.assertTrue(mesh.is_watertight)
        self.assertAlmostEqual(mesh.volume, 3.0)
        np.testing.assert_allclose(mesh.bounds, [[1, 2, -3], [4, 4, -2.5]])

    def test_extrude_with_hole(self):
        shape = solid.ring(3.0, 1.0)
        mesh = solid.extrude(shape, 2.0)
        self.assertTrue(mesh.is_volume)
        self.assertAlmostEqual(mesh.volume, CIRCLE_48 * 8.0 * 2.0)
        self.assertAlmostEqual(common(mesh, rod(0.9, -1, 3)), 0)     # nothing in the hole

    def test_extrude_several(self):
        shape = MultiPolygon([box(0, 0, 1, 1), box(3, 0, 5, 1)])
        mesh = solid.extrude(shape, 2.0, 1.0)
        self.assertTrue(mesh.is_watertight)
        self.assertAlmostEqual(mesh.volume, 6.0)
        np.testing.assert_allclose(mesh.bounds, [[0, 0, 1], [5, 1, 3]])
        self.assertEqual(len(mesh.faces), 24)

    def test_extrude_collection(self):
        # Lines and slivers left over by shapely's set operations are dropped
        shape = GeometryCollection([box(0, 0, 2, 1), LineString([(5, 5), (6, 6)]), box(8, 8, 8.0001, 8.0001)])
        mesh = solid.extrude(shape, 3.0)
        self.assertTrue(mesh.is_watertight)
        self.assertAlmostEqual(mesh.volume, 6.0)
        np.testing.assert_allclose(mesh.bounds, [[0, 0, 0], [2, 1, 3]])
        self.assertEqual(len(mesh.faces), 12)

    def test_union(self):
        a, b = block(0, 0, 0, 2, 2, 2), block(1, 0, 0, 3, 2, 2)
        mesh = solid.union([a, None, b])
        self.assertTrue(mesh.is_watertight)
        self.assertAlmostEqual(mesh.volume, 12.0)
        np.testing.assert_allclose(mesh.bounds, [[0, 0, 0], [3, 2, 2]])
        self.assertAlmostEqual(a.volume, 8.0)

    def test_union_of_one(self):
        a = block(0, 0, 0, 2, 2, 2)
        self.assertIs(solid.union([None, a]), a)
        self.assertIs(solid.union([a]), a)

    def test_cut(self):
        a = block(0, 0, 0, 4, 4, 2)
        mesh = solid.cut(a, [rod(1.0, -1, 3, (2, 2))])
        self.assertTrue(mesh.is_watertight)
        self.assertAlmostEqual(mesh.volume, 32.0 - CIRCLE_48 * 2.0, places=4)
        np.testing.assert_allclose(mesh.bounds, [[0, 0, 0], [4, 4, 2]])

    def test_cut_several(self):
        a = block(0, 0, 0, 4, 4, 2)
        mesh = solid.cut(a, (block(0, 0, 1, 4, 1, 3), block(3, 0, -1, 5, 4, 3)))
        self.assertTrue(mesh.is_watertight)
        self.assertAlmostEqual(mesh.volume, 32.0 - 4.0 - 8.0 + 1.0, places=5)

    def test_tr(self):
        np.testing.assert_array_equal(solid.tr(), np.eye(4))
        np.testing.assert_array_equal(solid.tr(1, 2, 3), [[1, 0, 0, 1], [0, 1, 0, 2], [0, 0, 1, 3], [0, 0, 0, 1]])
        np.testing.assert_array_equal(solid.tr(z=5) @ [1, 1, 1, 1], [1, 1, 6, 1])

    def test_rz(self):
        np.testing.assert_allclose(solid.rz(math.pi / 2), [[0, -1, 0, 0], [1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], atol=1e-15)
        np.testing.assert_allclose(solid.rz(math.pi / 6)[:2, :2], [[math.sqrt(3) / 2, -0.5], [0.5, math.sqrt(3) / 2]])
        np.testing.assert_allclose(solid.rz(math.pi / 2) @ [1, 0, 0, 1], [0, 1, 0, 1], atol=1e-15)      # x turns to y

    def test_rx(self):
        np.testing.assert_allclose(solid.rx(math.pi / 2), [[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], atol=1e-15)
        np.testing.assert_allclose(solid.rx(math.pi / 6)[1:3, 1:3], [[math.sqrt(3) / 2, -0.5], [0.5, math.sqrt(3) / 2]])
        np.testing.assert_allclose(solid.rx(math.pi / 2) @ [0, 1, 0, 1], [0, 0, 1, 1], atol=1e-15)      # y turns to z

    def test_ry(self):
        np.testing.assert_allclose(solid.ry(math.pi / 2), [[0, 0, 1, 0], [0, 1, 0, 0], [-1, 0, 0, 0], [0, 0, 0, 1]], atol=1e-15)
        np.testing.assert_allclose(solid.ry(math.pi / 6)[::2, ::2], [[math.sqrt(3) / 2, 0.5], [-0.5, math.sqrt(3) / 2]])
        np.testing.assert_allclose(solid.ry(math.pi / 2) @ [0, 0, 1, 1], [1, 0, 0, 1], atol=1e-15)      # z turns to x

    def test_rotations_are_right_handed(self):
        for matrix in (solid.rx(0.7), solid.ry(-1.3), solid.rz(2.9)):
            np.testing.assert_allclose(matrix[:3, :3] @ matrix[:3, :3].T, np.eye(3), atol=1e-15)
            self.assertAlmostEqual(np.linalg.det(matrix), 1.0)
            np.testing.assert_array_equal(matrix[3], [0, 0, 0, 1])
            np.testing.assert_array_equal(matrix[:3, 3], [0, 0, 0])

    def test_moved(self):
        a = block(0, 0, 0, 1, 2, 3)
        b = solid.moved(a, solid.tr(10, 0, 0) @ solid.rz(math.pi / 2))
        self.assertIsNot(b, a)
        np.testing.assert_allclose(a.bounds, [[0, 0, 0], [1, 2, 3]])                # the original stays where it was
        np.testing.assert_allclose(b.bounds, [[8, 0, 0], [10, 1, 3]], atol=1e-12)
        self.assertAlmostEqual(b.volume, 6.0)

    def test_manifold_round_trip(self):
        mesh = solid.extrude(solid.ring(3.0, 1.0), 2.0)
        man = solid.to_manifold(mesh)
        self.assertEqual(man.status().name, "NoError")
        self.assertAlmostEqual(man.volume(), mesh.volume, places=4)
        back = solid.from_manifold(man)
        self.assertIsInstance(back, trimesh.Trimesh)
        self.assertTrue(back.is_watertight)
        self.assertTrue(back.is_volume)
        self.assertAlmostEqual(back.volume, mesh.volume, places=4)
        self.assertAlmostEqual(back.area, mesh.area, places=3)
        np.testing.assert_allclose(back.bounds, mesh.bounds)
        self.assertEqual(back.vertices.shape[1], 3)
        self.assertEqual(len(back.faces), len(mesh.faces))

    def test_swept(self):
        cutter = block(0, 0, 0, 1, 1, 1)
        steps = [0.0, 0.5, 1.0, 3.0]
        out = solid.swept(cutter, lambda u: solid.tr(x=u), steps)
        self.assertIsInstance(out, solid.Manifold)
        self.assertEqual(out.status().name, "NoError")
        self.assertAlmostEqual(out.volume(), 3.0, places=5)         # 0 to 2 run together, 3 to 4 stands apart
        for u in steps:                                             # the cutter is covered at every pose
            there = solid.to_manifold(solid.moved(cutter, solid.tr(x=u)))
            self.assertAlmostEqual((out ^ there).volume(), 1.0, places=5)
            self.assertAlmostEqual((there - out).volume(), 0.0, places=5)
        self.assertAlmostEqual((out ^ solid.to_manifold(block(2.1, 0, 0, 2.9, 1, 1))).volume(), 0.0, places=5)
        self.assertAlmostEqual(solid.from_manifold(out).volume, 3.0, places=5)

    def test_swept_turning(self):
        cutter = block(1, -0.1, 0, 2, 0.1, 1)
        steps = np.linspace(0, math.pi / 2, 19)                     # every 5 degrees: each pose runs into the next
        out = solid.swept(cutter, solid.rz, steps)
        for u in steps:
            self.assertAlmostEqual((solid.to_manifold(solid.moved(cutter, solid.rz(u))) - out).volume(), 0.0, places=5)
        self.assertGreater(out.volume(), math.pi / 4 * (4 - 1) * 0.99)             # a quarter of a ring from radius 1 to 2
        self.assertLess(out.volume(), math.pi / 4 * (4 - 1) + 2 * 0.1 + 0.05)      # and half the cutter's width at each end
        self.assertAlmostEqual((out ^ solid.to_manifold(block(-3, -3, 0, -0.5, -0.5, 1))).volume(), 0.0, places=6)


class TestBevelGear(unittest.TestCase):

    def test_teeth_alike_with_root_below_base_circle(self):
        # With few teeth the root is below the base circle. Each tooth, cut out with a wedge, has the same volume
        # (they differed by 0.1 mm3 when the flank below the base circle lay in the plane of the back face)
        for teeth in (20, 24):
            mesh, _ = solid.bevel_gear(teeth, 1.0, 3.5, 2.0, 5.0, 2.0)
            volumes = []
            for i in range(teeth):
                a0, a1 = 2 * math.pi * (i - 0.5) / teeth, 2 * math.pi * (i + 0.5) / teeth
                wedge = solid.extrude(Polygon([(0, 0), (40 * math.cos(a0), 40 * math.sin(a0)), (40 * math.cos(a1), 40 * math.sin(a1))]),
                                      60, -30)
                volumes.append((solid.to_manifold(mesh) ^ solid.to_manifold(wedge)).volume())
            self.assertLess(max(volumes) - min(volumes), 0.01, teeth)
            self.assertAlmostEqual(sum(volumes), mesh.volume, places=4)

    def check_teeth(self, mesh, z, m, cone):
        # Each tooth has two corners on the tip circle at the large end
        r_tip = z * m / 2 + 0.95 * m * math.cos(cone)
        r = np.hypot(mesh.vertices[:, 0], mesh.vertices[:, 1])
        self.assertAlmostEqual(r.max(), r_tip, places=4)
        self.assertEqual(int(np.sum(np.isclose(r, r_tip, atol=1e-4))), 2 * z)

        # The gear is unchanged by a turn of one tooth (to half a percent, the limit of this measure), and changed by a
        # turn of half a tooth
        self.assertAlmostEqual(common(mesh, solid.moved(mesh, solid.rz(TAU / z))), mesh.volume, delta=5e-3 * mesh.volume)
        self.assertLess(common(mesh, solid.moved(mesh, solid.rz(math.pi / z))), mesh.volume - 0.2 * z * m ** 3)

    def test_root_below_base_circle(self):
        z, m, face, cone = 24, 1.0, 4.0, math.radians(45)
        mesh, info = solid.bevel_gear(z, m, face, 2.0, 5.0, 3.0)
        self.assertTrue(mesh.is_watertight)
        self.assertTrue(mesh.is_volume)
        self.assertEqual(sorted(info), ["apex", "back", "cone_dist", "r"])
        self.assertAlmostEqual(info["r"], 12.0)
        self.assertAlmostEqual(info["apex"], 12.0)                  # a 45 degree cone is as tall as it is wide
        self.assertAlmostEqual(info["cone_dist"], 12.0 * math.sqrt(2))
        self.assertAlmostEqual(info["back"], -1.2 / math.sqrt(2) - 0.6 - 3.0)      # root depth, back plate, hub
        self.check_teeth(mesh, z, m, cone)

        # The hub hangs below to the height given; the teeth rise toward the apex and stop at the face width
        k = (info["cone_dist"] - face) / info["cone_dist"]
        self.assertAlmostEqual(mesh.bounds[0][2], info["back"], places=5)
        self.assertAlmostEqual(mesh.bounds[1][2], info["apex"] * (1 - k) + k * 0.95 / math.sqrt(2), places=5)

        # The bore runs right through, and the hub around it is whole
        self.assertAlmostEqual(common(mesh, rod(1.95, -10, 20)), 0, places=6)
        collar = solid.extrude(solid.ring(4.9, 2.1), 2.0, info["back"] + 0.5)
        self.assertAlmostEqual(common(mesh, collar), collar.volume, places=3)
        beside = solid.extrude(solid.ring(6.0, 5.1), 2.0, info["back"] + 0.5)       # nothing beside the hub
        self.assertAlmostEqual(common(mesh, beside), 0, places=6)

    def test_root_above_base_circle(self):
        z, m, cone = 48, 0.5, math.radians(45)
        mesh, info = solid.bevel_gear(z, m, 3.0, 1.5, 0.0, 0)
        self.assertTrue(mesh.is_watertight)
        self.assertTrue(mesh.is_volume)
        self.assertAlmostEqual(info["r"], 12.0)
        self.assertAlmostEqual(info["back"], -0.6 / math.sqrt(2) - 0.6)             # no hub
        self.check_teeth(mesh, z, m, cone)
        self.assertGreater(mesh.bounds[0][2], info["back"])         # the back is a shallow cone, and the bore takes its point
        self.assertLess(mesh.bounds[0][2], info["back"] + 0.6 * 1.5 / 11)
        self.assertAlmostEqual(common(mesh, rod(1.45, -10, 20)), 0, places=6)

    def test_backlash_thins_the_teeth(self):
        tight, _ = solid.bevel_gear(24, 1.0, 4.0, 2.0, 5.0, 3.0, backlash=0.0)
        slack, _ = solid.bevel_gear(24, 1.0, 4.0, 2.0, 5.0, 3.0, backlash=0.3)
        self.assertGreater(tight.volume - slack.volume, 24 * 0.3 * 4.0 * 1.0)       # about 0.3 off each tooth, 4 long, 2 high
        self.assertLess(tight.volume - slack.volume, 24 * 0.3 * 4.0 * 2.2)

    def test_other_cone_and_steps(self):
        cone = math.radians(30)
        mesh, info = solid.bevel_gear(24, 1.0, 4.0, 2.0, 5.0, 2.0, cone=cone, n=3)
        self.assertTrue(mesh.is_watertight)
        self.assertTrue(mesh.is_volume)
        self.assertAlmostEqual(info["apex"], 12.0 * math.sqrt(3))
        self.assertAlmostEqual(info["cone_dist"], 24.0)
        self.assertAlmostEqual(info["back"], -1.2 * 0.5 - 0.6 - 2.0)
        self.check_teeth(mesh, 24, 1.0, cone)


class PngReader:  # pylint: disable=no-member  # mixed into test cases for their assertions

    def read_png(self, path):
        """Decode a PNG file as write_png writes them, checking everything a reader would."""
        with open(path, "rb") as fh:
            data = fh.read()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        chunks, at = [], 8
        while at < len(data):
            (length,) = struct.unpack(">I", data[at:at + 4])
            kind, body = data[at + 4:at + 8], data[at + 8:at + 8 + length]
            self.assertEqual(len(body), length)
            self.assertEqual(struct.unpack(">I", data[at + 8 + length:at + 12 + length]), (zlib.crc32(kind + body),))
            chunks.append((kind, body))
            at += 12 + length
        self.assertEqual(at, len(data))
        self.assertEqual([kind for kind, _ in chunks], [b"IHDR", b"IDAT", b"IEND"])
        self.assertEqual(len(chunks[0][1]), 13)
        w, h, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", chunks[0][1])
        self.assertEqual((depth, color, compression, filtering, interlace), (8, 2, 0, 0, 0))    # 8-bit RGB, not interlaced
        self.assertEqual(chunks[2][1], b"")
        raw = zlib.decompress(chunks[1][1])
        self.assertEqual(len(raw), h * (1 + 3 * w))
        rows = np.frombuffer(raw, dtype=np.uint8).reshape((h, 1 + 3 * w))
        self.assertEqual(set(rows[:, 0].tolist()), {2})             # every row uses the "Up" filter: undo it by adding the rows up
        pixels = (np.cumsum(rows[:, 1:].astype(np.int64), axis=0) % 256).astype(np.uint8).reshape((h, w, 3))
        return pixels, raw


class TestWritePng(PngReader, unittest.TestCase):

    def test_round_trip(self):
        pixels = np.random.default_rng(1).integers(0, 256, size=(7, 5, 3), dtype=np.uint8)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "picture.png")
            solid.write_png(path, pixels)
            got, _ = self.read_png(path)
        self.assertEqual(got.shape, (7, 5, 3))
        np.testing.assert_array_equal(got, pixels)

    def test_bytes(self):
        # Two rows of one pixel: the first is stored as it is, the second as its difference from the first, modulo 256
        pixels = np.array([[[10, 20, 30]], [[5, 25, 30]]], dtype=np.uint8)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "picture.png")
            solid.write_png(path, pixels)
            got, raw = self.read_png(path)
            with open(path, "rb") as fh:
                data = fh.read()
        np.testing.assert_array_equal(got, pixels)
        self.assertEqual(raw, bytes([2, 10, 20, 30, 2, 251, 5, 0]))
        self.assertEqual(data[:16], b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR")
        self.assertEqual(data[16:29], b"\x00\x00\x00\x01\x00\x00\x00\x02\x08\x02\x00\x00\x00")         # 1 wide, 2 high, 8-bit RGB
        self.assertEqual(data[-12:], b"\x00\x00\x00\x00IEND\xae\x42\x60\x82")         # as every PNG file ends
        np.testing.assert_array_equal(pixels, [[[10, 20, 30]], [[5, 25, 30]]])          # the array is not written on

    def test_one_row(self):
        pixels = np.array([[[255, 0, 1], [2, 3, 4], [250, 251, 252]]], dtype=np.uint8)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "picture.png")
            solid.write_png(path, pixels)
            got, raw = self.read_png(path)
        np.testing.assert_array_equal(got, pixels)
        self.assertEqual(raw, bytes([2, 255, 0, 1, 2, 3, 4, 250, 251, 252]))

    def test_rows_alike_pack_small(self):
        # A picture whose rows repeat, as flat-shaded views mostly do, comes to almost nothing
        row = np.random.default_rng(2).integers(0, 256, size=(1, 200, 3), dtype=np.uint8)
        pixels = np.repeat(row, 100, axis=0)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "picture.png")
            solid.write_png(path, pixels)
            size = os.path.getsize(path)
            got, _ = self.read_png(path)
        np.testing.assert_array_equal(got, pixels)
        self.assertGreater(size, 600)                               # the first row cannot be packed
        self.assertLess(size, 1000)                                 # 60,000 bytes of pixels

    def test_not_a_picture(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "picture.png")
            for pixels in (np.zeros((4, 4, 3)), np.zeros((4, 4), dtype=np.uint8), np.zeros((4, 4, 4), dtype=np.uint8),
                           np.zeros((0, 4, 3), dtype=np.uint8), np.zeros((4, 0, 3), dtype=np.uint8), [[[300, 0, 0]]]):
                with self.assertRaises(ValueError) as raised:
                    solid.write_png(path, pixels)
                self.assertEqual(str(raised.exception), "a picture is an array of 8-bit values, rows by columns by 3, and not empty")
            self.assertEqual(os.listdir(folder), [])


class TestAssembly(unittest.TestCase):

    def test_frames(self):
        A = solid.Assembly()
        self.assertEqual(list(A.frames), ["fixed"])
        np.testing.assert_array_equal(A.world("fixed", 3.0), np.eye(4))
        self.assertEqual(A.frames["fixed"][1:], (None, None))
        A.frame("wheel", lambda t: solid.rz(TAU * t), axis="b")
        A.frame("planet", lambda t: solid.tr(x=t), axis="p", host="wheel")
        A.frame("loose", lambda t: solid.tr(y=2 * t))
        self.assertEqual(A.frames["wheel"][1:], ("b", "fixed"))
        self.assertEqual(A.frames["planet"][1:], ("p", "wheel"))
        self.assertEqual(A.frames["loose"][1:], (None, "fixed"))
        np.testing.assert_allclose(A.world("wheel", 0.25), solid.rz(math.pi / 2))
        np.testing.assert_array_equal(A.world("planet", 3.0), solid.tr(x=3.0))
        np.testing.assert_array_equal(A.world("loose", 3.0), solid.tr(y=6.0))

    def test_parts(self):
        A = solid.Assembly()
        mesh = block(0, 0, 0, 1, 1, 1)
        self.assertEqual(A.part("gear_a", mesh, "gear"), "gear_a")
        self.assertEqual(A.part("plate", mesh, "plate", note="flat", nozzle="0.2", teeth=38, up="+z"), "plate")
        self.assertEqual(A.parts["gear_a"], {"mesh": mesh, "kind": "gear", "note": "", "nozzle": "0.4", "extra": {}, "qty": 0})
        self.assertEqual(A.parts["plate"], {"mesh": mesh, "kind": "plate", "note": "flat", "nozzle": "0.2",
                                            "extra": {"teeth": 38, "up": "+z"}, "qty": 0})
        with self.assertRaises(ValueError) as raised:
            A.part("gear_a", mesh, "gear")
        self.assertEqual(str(raised.exception), "part gear_a defined twice")
        self.assertEqual(list(A.parts), ["gear_a", "plate"])

    def test_place(self):
        A = solid.Assembly()
        mesh = block(0, 0, 0, 1, 1, 1)
        A.part("spacer", mesh, "spacer")
        at = solid.tr(z=4)
        self.assertEqual(A.place("spacer", "fixed"), "spacer")
        self.assertEqual(A.place("spacer", "fixed", at), "spacer#2")
        self.assertEqual(A.place("spacer", "fixed", label="top spacer"), "top spacer")
        self.assertEqual(A.place("spacer", "fixed"), "spacer#4")
        self.assertEqual(A.parts["spacer"]["qty"], 4)
        self.assertEqual([item["name"] for item in A.items], ["spacer", "spacer#2", "top spacer", "spacer#4"])
        for item in A.items:
            self.assertIs(item["mesh"], mesh)
            self.assertEqual((item["part"], item["frame"], item["hardware"]), ("spacer", "fixed", False))
        np.testing.assert_array_equal(A.items[0]["at"], np.eye(4))
        self.assertIs(A.items[1]["at"], at)
        with self.assertRaises(KeyError):
            A.place("missing", "fixed")

    def test_hardware(self):
        A = solid.Assembly()
        mesh = rod(1.0, 0, 5)
        at = solid.tr(x=2)
        self.assertEqual(A.hardware("pin: a", mesh, "fixed"), "pin: a")
        self.assertEqual(A.hardware("pin: b", mesh, "fixed", at), "pin: b")
        self.assertEqual(A.hardware("pin: a", mesh, "fixed", solid.tr(x=4)), "pin: a#2")       # a name of its own
        self.assertEqual(A.hardware("pin: a", mesh, "fixed", solid.tr(x=6)), "pin: a#3")
        del A.items[2:]
        self.assertEqual(A.parts, {})
        self.assertEqual([(item["name"], item["part"], item["frame"], item["hardware"]) for item in A.items],
                         [("pin: a", None, "fixed", True), ("pin: b", None, "fixed", True)])
        np.testing.assert_array_equal(A.items[0]["at"], np.eye(4))
        self.assertIs(A.items[1]["at"], at)
        self.assertIs(A.items[0]["mesh"], mesh)

    def test_mate(self):
        A = solid.Assembly()
        A.mate("a", "b")
        A.mate("b", "a")
        A.mate("a", "c")
        self.assertEqual(A.mates, {frozenset(("a", "b")), frozenset(("a", "c"))})

    def test_scene(self):
        A = solid.Assembly()
        A.frame("slide", lambda t: solid.tr(x=10 * t))
        mesh = block(0, 0, 0, 1, 2, 3)
        A.part("a", mesh, "gear")
        A.place("a", "fixed")
        A.place("a", "slide", solid.tr(z=5))
        A.hardware("pin", rod(0.5, 0, 4), "slide")
        scene = A.scene(t=2.0)
        self.assertEqual([name for name, _ in scene], ["a", "a#2", "pin"])
        np.testing.assert_allclose(scene[0][1].bounds, [[0, 0, 0], [1, 2, 3]])
        np.testing.assert_allclose(scene[1][1].bounds, [[20, 0, 5], [21, 2, 8]])
        np.testing.assert_allclose(scene[2][1].bounds, [[19.5, -0.5, 0], [20.5, 0.5, 4]])
        np.testing.assert_allclose(A.scene()[1][1].bounds, [[0, 0, 5], [1, 2, 8]])  # time 0 unless told
        np.testing.assert_allclose(mesh.bounds, [[0, 0, 0], [1, 2, 3]])             # the part itself is not moved
        self.assertAlmostEqual(scene[1][1].volume, 6.0)


def counted(method):
    """Patch a Manifold method to count its calls: the patch, and the list that collects them."""
    calls, real = [], getattr(solid.Manifold, method)

    def counting(*args):
        calls.append(args)
        return real(*args)
    return mock.patch.object(solid.Manifold, method, counting), calls


class TestRings(unittest.TestCase):

    def stack(self, mesh, centre=(0.0, 0.0), slabs=64):
        return solid.rings(np.asarray(mesh.vertices), np.asarray(mesh.faces), centre, slabs)

    def test_tube(self):
        # Inside, the nearest points are the middles of the 48-gon's sides
        np.testing.assert_allclose(self.stack(solid.extrude(solid.ring(3, 2), 2.0, 1.0)), [[1, 3, 2 * math.cos(math.pi / 48), 3]])

    def test_about_another_line(self):
        np.testing.assert_allclose(self.stack(rod(1, 0, 2, (10, 0))), [[0, 2, 9, 11]], atol=1e-12)
        np.testing.assert_allclose(self.stack(rod(1, 0, 2, (10, 0)), centre=(10, 0)), [[0, 2, 0, 1]], atol=1e-12)

    def test_a_ring_for_each_height(self):
        # Two tubes, one above the other: each ring reaches as far as any triangle that touches it, so the one between them
        # takes the top of the lower tube and the bottom of the upper one
        tubes = trimesh.util.concatenate([solid.extrude(solid.ring(3, 2), 1.0), solid.extrude(solid.ring(6, 5), 1.0, 3.0)])
        inside = math.cos(math.pi / 48)
        np.testing.assert_allclose(self.stack(tubes), [[0, 1, 2 * inside, 3], [1, 3, 2 * inside, 6], [3, 4, 5 * inside, 6]])

    def test_line_meets_the_solid(self):
        # A rod on the line, with a tube around its middle: in the tube's ring the rod's triangles are all to one side of the
        # line, but the rod is there. Wherever the line meets the solid, or comes within CLEAR of it, every ring reaches it.
        rod_and_tube = trimesh.util.concatenate([rod(1, 0, 4), solid.extrude(solid.ring(3, 2), 1.0, 1.5)])
        for mesh in (rod_and_tube, block(0.0009, -1, 0, 2, 1, 2)):
            np.testing.assert_array_equal(self.stack(mesh)[:, 2], 0.0)
        np.testing.assert_allclose(self.stack(block(0.0011, -1, 0, 2, 1, 2)), [[0, 2, 0.0011, math.hypot(2, 1)]])

    def test_more_heights_than_slabs(self):
        # Even steps instead; one of them touches nothing, so it reaches nowhere
        pieces = trimesh.util.concatenate([rod(1, 0, 1, (5, 0)), rod(1, 9, 10, (5, 0)), rod(1, 9.5, 10, (8, 0))])
        np.testing.assert_allclose(self.stack(pieces, slabs=4), [[0, 1, 4, 6], [1, 9, 4, 6], [9, 9.5, 4, 9], [9.5, 10, 4, 9]],
                                   atol=1e-12)
        np.testing.assert_allclose(self.stack(pieces, slabs=3), [[0, 10 / 3, 4, 6], [10 / 3, 20 / 3, np.inf, -np.inf],
                                                                 [20 / 3, 10, 4, 9]], atol=1e-12)

    def test_widen(self):
        stack = np.array([[0.0, 1.0, 2.0, 3.0], [1.0, 2.0, 0.0, 1.0]])
        np.testing.assert_array_equal(solid.widen(stack, 10.0), [[0, 1, 7, 13], [1, 2, 9, 11]])
        np.testing.assert_array_equal(solid.widen(stack, 1.0), [[0, 1, 1, 4], [1, 2, 0, 2]])
        np.testing.assert_array_equal(solid.widen(stack, 2.5), [[0, 1, 0, 5.5], [1, 2, 1.5, 3.5]])
        np.testing.assert_array_equal(solid.widen(stack, 0.0), stack)
        np.testing.assert_array_equal(stack, [[0, 1, 2, 3], [1, 2, 0, 1]])                 # the stack itself is unchanged

    def test_rings_apart(self):
        inner, outer = np.array([[0.0, 1.0, 0.0, 1.0]]), np.array([[0.0, 1.0, 2.0, 3.0]])
        for first, second in ((inner, outer), (outer, inner)):
            self.assertTrue(solid.rings_apart(first, second, 1.0))
            self.assertFalse(solid.rings_apart(first, second, 1.01))
        # Rings that overlap across must be that far apart in height
        above = np.array([[1.2, 2.0, 0.0, 3.0]])
        self.assertTrue(solid.rings_apart(outer, above, 0.19))
        self.assertFalse(solid.rings_apart(outer, above, 0.21))
        self.assertFalse(solid.rings_apart(above, outer, 0.21))
        # Every pair of rings counts; a ring that reaches nowhere is apart from everything
        self.assertFalse(solid.rings_apart(np.concatenate([outer, [[1.0, 2.0, 0.5, 1.5]]]), inner, 0.1))
        self.assertTrue(solid.rings_apart(np.array([[0.0, 1.0, np.inf, -np.inf]]), inner, 0.1))


class TestMotions(unittest.TestCase):

    def motions(self, A, times=(0.0, 0.1, 0.35, 2.0)):
        return A.motions([{f: A.world(f, t) for f in A.frames} for t in times])

    def assertMotion(self, motion, kind, centre, height, reach):
        self.assertEqual(motion[0], kind)
        np.testing.assert_allclose(motion[1], centre, atol=1e-12)
        self.assertAlmostEqual(motion[2], height)
        np.testing.assert_allclose(motion[3], reach)

    def test_still(self):
        A = solid.Assembly()
        A.frame("plate", lambda t: solid.tr(1, 2, 3) @ solid.rx(1.0))
        motions = self.motions(A)
        self.assertEqual([(frame, kind) for frame, (kind, _) in motions.items()], [("fixed", "still"), ("plate", "still")])
        np.testing.assert_array_equal(motions["fixed"][1], np.eye(4))
        np.testing.assert_array_equal(motions["plate"][1], solid.tr(1, 2, 3) @ solid.rx(1.0))
        self.assertEqual(A.motions([]), {})                                     # no placements, no motions

    def test_turning(self):
        A = solid.Assembly()
        A.frame("arbor", lambda t: solid.tr(5, -1, 2) @ solid.rz(3 * t))
        self.assertMotion(self.motions(A)["arbor"], "turning", (5, -1), 2, [])

    def test_carried(self):
        # An arbor on a wheel, and one on that: rings about the wheel's axis, once rings about each arbor's own are widened by
        # its distance from the next axis out. Found from the placements, whatever the frames' labels say.
        A = solid.Assembly()
        A.frame("wheel", lambda t: solid.tr(1, 1, 0) @ solid.rz(TAU * t))
        A.frame("planet", lambda t: A.world("wheel", t) @ solid.tr(6, 8, 2) @ solid.rz(-5 * t), axis="b", host="wheel")
        A.frame("moon", lambda t: A.world("planet", t) @ solid.tr(0, 3, 0.5) @ solid.rz(7 * t), host="planet")
        motions = self.motions(A)
        self.assertMotion(motions["wheel"], "turning", (1, 1), 0, [])
        self.assertMotion(motions["planet"], "turning", (1, 1), 2, [10])
        self.assertMotion(motions["moon"], "turning", (1, 1), 2.5, [10, 3])

    def test_other_motions(self):
        # Sliding, tilting, turning about a line away from the frame's origin, carried by a frame that moves in another way,
        # sliding on a wheel, turning with no host named: none of them stays within rings about a line
        A = solid.Assembly()
        A.frame("wheel", lambda t: solid.rz(TAU * t))
        A.frame("slide", lambda t: solid.tr(x=t))
        A.frame("tilted", solid.rx)
        A.frame("off axis", lambda t: solid.rz(t) @ solid.tr(3, 0, 0))
        A.frame("on the slide", lambda t: solid.tr(x=t) @ solid.rz(t), host="slide")
        A.frame("sliding on the wheel", lambda t: A.world("wheel", t) @ solid.tr(10 + t, 0, 0), host="wheel")
        A.frame("no host", lambda t: solid.rz(t) @ solid.tr(3, 0, 0), host=None)
        motions = self.motions(A)
        self.assertEqual([frame for frame, motion in motions.items() if motion is None],
                         ["slide", "tilted", "off axis", "on the slide", "sliding on the wheel", "no host"])


class TestCollisions(unittest.TestCase):

    def pair(self, second, frame="fixed"):
        """A 2 mm cube at the origin and one other piece."""
        A = solid.Assembly()
        A.part("a", block(0, 0, 0, 2, 2, 2), "gear")
        A.part("b", second, "gear")
        A.place("a", "fixed")
        A.place("b", frame)
        return A

    def test_overlap_from_the_start(self):
        A = self.pair(block(1, 0, 0, 3, 2, 2))
        hits, tested = A.collisions([0.0, 1.0, 2.0])
        self.assertEqual(len(hits), 1)
        volume, t, first, second = hits[0]
        self.assertAlmostEqual(volume, 4.0, places=5)
        self.assertEqual((t, first, second), (0.0, "a", "b"))
        self.assertEqual(tested, 1)

    def test_never_touch(self):
        for second in (block(5, 0, 0, 7, 2, 2), block(-7, 0, 0, -5, 2, 2), block(0, 5, 0, 2, 7, 2), block(0, -7, 0, 2, -5, 2),
                       block(0, 0, 5, 2, 2, 7), block(0, 0, -7, 2, 2, -5)):
            self.assertEqual(self.pair(second).collisions([0.0, 1.0, 2.0]), ([], 0))    # their boxes are apart: not even tested

    def test_boxes_overlap_but_solids_do_not(self):
        # An L-shaped piece wrapped around the corner of the cube
        angle = solid.extrude(Polygon([(2.5, -1), (3, -1), (3, 3), (-1, 3), (-1, 2.5), (2.5, 2.5)]), 2.0)
        A = self.pair(angle, "other")
        A.frame("other", lambda t: np.eye(4))
        self.assertEqual(A.collisions([0.0, 1.0, 2.0]), ([], 3))

    def test_piece_between_two_that_meet(self):
        # Along x a third piece lies between the two that overlap, but well to one side or above: it does not end the search
        for between in (block(0.5, 5, 0, 2.5, 7, 2), block(0.5, 0, 5, 2.5, 2, 7)):
            A = self.pair(between)
            A.part("c", block(1, 0, 0, 3, 2, 2), "gear")
            A.place("c", "fixed")
            hits, tested = A.collisions([0.0])
            self.assertEqual(tested, 1)
            self.assertEqual([(round(volume, 4), t, first, second) for volume, t, first, second in hits], [(4.0, 0.0, "a", "c")])

    def test_touching_is_not_overlapping(self):
        A = self.pair(block(2, 0, 0, 4, 2, 2))
        self.assertEqual(A.collisions([0.0]), ([], 1))

    def test_no_times(self):
        A = self.pair(block(1, 0, 0, 3, 2, 2))
        self.assertEqual(A.collisions([]), ([], 0))

    def test_moving_piece_passes_through(self):
        # A cube slides along x through the fixed one, half overlapping it in y: they share (2 - |x|) * 1 * 2
        A = self.pair(block(0, 1, 0, 2, 3, 2), "slide")
        A.frame("slide", lambda t: solid.tr(x=t - 10))
        times = [0.0, 4.0, 8.5, 9.25, 9.75, 10.5, 11.75, 13.0, 20.0]
        hits, tested = A.collisions(times)
        self.assertEqual(len(hits), 1)
        volume, t, first, second = hits[0]
        self.assertAlmostEqual(volume, 3.5, places=5)               # the most they ever share, and when
        self.assertEqual((t, first, second), (9.75, "a", "b"))
        self.assertEqual(tested, 5)                                 # the five steps at which their boxes meet

    def test_moving_piece_found_at_any_one_step(self):
        # Whichever single step brings them together, it is found
        for meeting in range(12):
            A = self.pair(block(0, 1, 0, 2, 3, 2), "slide")
            A.frame("slide", lambda t, meeting=meeting: solid.tr(x=0.5 if t == meeting else 50 + t))
            hits, tested = A.collisions(list(range(12)))
            self.assertEqual(len(hits), 1)
            self.assertAlmostEqual(hits[0][0], 3.0, places=5)
            self.assertEqual(hits[0][1:], (meeting, "a", "b"))
            self.assertEqual(tested, 1)

    def test_turning_piece_meets_a_post(self):
        # An arm turns about z, on an axis fixed in the frame of the post it runs into a quarter turn later
        A = solid.Assembly()
        A.frame("arbor", lambda t: solid.rz(TAU * t), axis="c", host="fixed")
        A.part("arm", block(2, -0.25, 0, 3, 0.25, 1), "pointer")
        A.part("post", block(-0.25, 2, 0, 0.25, 3, 2), "stud")
        A.place("arm", "arbor")
        A.place("post", "fixed")
        times = [i / 40 for i in range(40)]
        hits, tested = A.collisions(times)
        self.assertEqual(len(hits), 1)
        volume, t, first, second = hits[0]
        self.assertAlmostEqual(volume, 0.5, places=4)               # the whole end of the arm is inside the post
        self.assertEqual((t, first, second), (0.25, "arm", "post"))
        self.assertGreater(tested, 2)
        self.assertLess(tested, 12)

    def test_same_frame_is_tested_once(self):
        A = solid.Assembly()
        A.frame("wheel", lambda t: solid.tr(x=100 * t) @ solid.rz(t))
        A.part("a", block(0, 0, 0, 2, 2, 2), "gear")
        A.part("b", block(1, 0, 0, 3, 2, 2), "gear")
        A.place("a", "wheel")
        A.place("b", "wheel")
        hits, tested = A.collisions([3.0, 4.0, 5.0, 6.0, 7.0])
        self.assertEqual(tested, 1)
        self.assertEqual(len(hits), 1)
        self.assertAlmostEqual(hits[0][0], 4.0, places=3)
        self.assertEqual(hits[0][1:], (3.0, "a", "b"))              # at the first step

    def test_envelopes_apart(self):
        # A shaft turning in a fixed tube and collar, and a disc on an arbor carried round by a wheel inside a fixed ring: their
        # boxes meet at every step, but what each sweeps out never meets the other. No solids are intersected; every step counts.
        A = solid.Assembly()
        A.frame("shaft", lambda t: solid.tr(40, 0, 0) @ solid.rz(TAU * t))
        A.frame("wheel", lambda t: solid.rz(TAU * t))
        A.frame("planet", lambda t: solid.rz(TAU * t) @ solid.tr(10, 0, 0) @ solid.rz(-3 * TAU * t), host="wheel")
        A.part("tube", solid.extrude(solid.ring(2, 1.2), 3.0), "tube")
        A.part("shaft", rod(1, -1, 4), "arbor")
        A.part("disc", rod(1, 0, 1, (0.5, 0)), "gear")
        A.part("ring", solid.extrude(solid.ring(13, 12), 1.0), "plate")
        A.place("tube", "fixed", solid.tr(40, 0, 0))
        A.place("tube", "fixed", solid.tr(40, 0, 3.2))
        A.place("shaft", "shaft")
        A.place("disc", "planet")
        A.place("ring", "fixed")
        patch, calls = counted("__xor__")
        with patch:
            self.assertEqual(A.collisions([0.0, 0.3, 0.6]), ([], 9))
        self.assertEqual(calls, [])

    def test_envelopes_meet(self):
        # The same disc in a ring it reaches at some steps: the solids are intersected at every step, and the overlap found
        A = solid.Assembly()
        A.frame("wheel", lambda t: solid.rz(TAU * t))
        A.frame("planet", lambda t: solid.rz(TAU * t) @ solid.tr(10, 0, 0) @ solid.rz(-3 * TAU * t), host="wheel")
        A.part("disc", rod(1, 0, 1, (2, 0)), "gear")
        A.part("ring", solid.extrude(solid.ring(13, 11.5), 1.0), "plate")
        A.place("disc", "planet")
        A.place("ring", "fixed")
        patch, calls = counted("__xor__")
        with patch:
            hits, tested = A.collisions([0.0, 1 / 6, 0.25])
        self.assertEqual((len(calls), tested), (3, 3))
        self.assertEqual([(t, first, second) for _, t, first, second in hits], [(0.0, "disc", "ring")])
        self.assertGreater(hits[0][0], 0.5)

    def test_different_frames_are_tested_at_every_step(self):
        # Even frames that happen to move together
        A = self.pair(block(1, 0, 0, 3, 2, 2), "also fixed")
        A.frame("also fixed", lambda t: np.eye(4), axis="b")
        hits, tested = A.collisions([3.0, 4.0, 5.0, 6.0, 7.0])
        self.assertEqual(tested, 5)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0][1:], (3.0, "a", "b"))

    def test_mate(self):
        for names in (("a", "b"), ("b", "a")):
            A = self.pair(block(1, 0, 0, 3, 2, 2), "slide")
            A.frame("slide", lambda t: solid.tr(x=0.1 * t))
            A.mate(*names)
            self.assertEqual(A.collisions([0.0, 1.0, 2.0]), ([], 0))

    def test_mate_covers_only_its_pair(self):
        A = self.pair(block(1, 0, 0, 3, 2, 2))
        A.part("c", block(0, 0, 1.5, 3, 2, 3), "gear")
        A.place("c", "fixed")
        A.mate("a", "b")
        hits, tested = A.collisions([0.0])
        self.assertEqual(tested, 2)
        self.assertEqual(sorted((first, second, t, round(volume, 4)) for volume, t, first, second in hits),
                         [("a", "c", 0.0, 2.0), ("b", "c", 0.0, 2.0)])

    def test_largest_first(self):
        A = solid.Assembly()
        A.part("a", block(0, 0, 0, 2, 2, 2), "gear")
        A.part("b", block(1.5, 0, 0, 3, 2, 2), "gear")
        A.part("c", block(0, 1, 0, 2, 3, 2), "gear")
        A.part("d", block(20, 0, 0, 22, 2, 2), "gear")
        for name in "abcd":
            A.place(name, "fixed")
        A.place("d", "fixed", solid.tr(x=1.9))
        hits, tested = A.collisions([0.0])
        self.assertEqual(tested, 4)
        self.assertEqual([(round(volume, 4), first, second) for volume, _, first, second in hits],
                         [(4.0, "a", "c"), (2.0, "a", "b"), (1.0, "b", "c"), (0.4, "d", "d#2")])

    def test_placement(self):
        # The same part placed twice: where it is put decides whether the two meet
        for dx, expect in ((1.5, 2.0), (2.5, None)):
            A = solid.Assembly()
            A.frame("slide", lambda t: solid.tr(y=t))
            A.part("a", block(0, 0, 0, 2, 2, 2), "gear")
            A.place("a", "fixed")
            A.place("a", "slide", solid.tr(x=dx))
            hits, _ = A.collisions([0.0, 1.0])
            self.assertEqual([(round(volume, 4), t, first, second) for volume, t, first, second in hits],
                             [(expect, 0.0, "a", "a#2")] if expect else [])

    def test_hardware_shrink(self):
        # A steel pin in a hole of its own size is not reported; one too big for its hole is
        plate = solid.extrude(box(-5, -5, 5, 5).difference(solid.circle(1.5)), 2.0)
        for radius, expect in ((1.5, None), (1.52, None), (1.6, 2.0 * CIRCLE_48 * (1.57 ** 2 - 1.5 ** 2))):
            A = solid.Assembly()
            A.part("plate", plate, "plate")
            A.place("plate", "fixed")
            pin = rod(radius, -2, 4)
            A.hardware("pin", pin, "fixed")
            hits, tested = A.collisions([0.0])
            self.assertEqual(tested, 1)
            if expect is None:
                self.assertEqual(hits, [])
            else:
                self.assertEqual(len(hits), 1)
                self.assertAlmostEqual(hits[0][0], expect, places=3)
                self.assertEqual(hits[0][1:], (0.0, "pin", "plate"))
            np.testing.assert_allclose(pin.bounds, [[-radius, -radius, -2], [radius, radius, 4]])   # the pin itself is not shrunk

    def test_hardware_shrink_amount(self):
        plate = solid.extrude(box(-5, -5, 5, 5).difference(solid.circle(1.5)), 2.0)
        for shrink, radius in ((0.0, 1.52), (0.01, 1.51), (0.03, None)):
            expect = radius and 2.0 * CIRCLE_48 * (radius ** 2 - 1.5 ** 2)
            A = solid.Assembly()
            A.part("plate", plate, "plate")
            A.place("plate", "fixed")
            A.hardware("pin", rod(1.52, -2, 4), "fixed")
            hits, _ = A.collisions([0.0], shrink=shrink)
            if expect is None:
                self.assertEqual(hits, [])
            else:
                self.assertEqual(len(hits), 1)
                self.assertAlmostEqual(hits[0][0], expect, places=3)

    def test_hardware_shrinks_every_way(self):
        # A steel block 0.02 mm into each of six printed pieces around it, wherever it is put
        A = solid.Assembly()
        A.frame("slide", lambda t: solid.tr(x=t))
        near, far = 0.98, 5.0
        A.hardware("steel", block(-1, -1, -1, 1, 1, 1), "slide", solid.tr(10, 20, 30))
        A.part("x+", block(near, -1, -1, far, 1, 1), "stud")
        A.part("x-", block(-far, -1, -1, -near, 1, 1), "stud")
        A.part("y+", block(-1, near, -1, 1, far, 1), "stud")
        A.part("y-", block(-1, -far, -1, 1, -near, 1), "stud")
        A.part("z+", block(-1, -1, near, 1, 1, far), "stud")
        A.part("z-", block(-1, -1, -far, 1, 1, -near), "stud")
        for name in A.parts:
            A.place(name, "slide", solid.tr(10, 20, 30))
        self.assertEqual(A.collisions([0.0], tolerance=0.001)[0], [])
        hits, _ = A.collisions([0.0], tolerance=0.001, shrink=0.0)
        self.assertEqual([(round(volume, 3), first, second) for volume, _, first, second in hits],
                         [(0.08, "steel", name) for name in ("z-", "z+", "y-", "y+", "x-", "x+")])

    def test_printed_pieces_are_not_shrunk(self):
        A = self.pair(block(1.98, 0, 0, 4, 2, 2))
        hits, _ = A.collisions([0.0], tolerance=0.001)
        self.assertEqual(len(hits), 1)
        self.assertAlmostEqual(hits[0][0], 0.08, places=4)

    def test_tolerance(self):
        A = self.pair(block(1.99, 0, 0, 4, 2, 2))                   # 0.04 mm3 shared
        self.assertEqual(A.collisions([0.0]), ([], 1))
        self.assertEqual(A.collisions([0.0], tolerance=0.041), ([], 1))
        hits, tested = A.collisions([0.0], tolerance=0.039)
        self.assertEqual(tested, 1)
        self.assertEqual(len(hits), 1)
        self.assertAlmostEqual(hits[0][0], 0.04, places=4)
        A = self.pair(block(1.98, 0, 0, 4, 2, 2))                   # 0.08 mm3 shared
        self.assertEqual(len(A.collisions([0.0])[0]), 1)

    def test_progress(self):
        A = self.pair(block(0, 1, 0, 2, 3, 2), "slide")
        A.frame("slide", lambda t: solid.tr(x=t - 10))
        A.part("c", block(0, 0, 1.5, 1, 0.5, 3), "gear")
        A.place("c", "fixed")
        calls = []
        hits, tested = A.collisions([0.0, 9.0, 13.0, 9.5, 20.0], progress=lambda *args: calls.append(args))
        self.assertEqual(calls, [(0, 5, 1, 1), (1, 5, 2, 2), (2, 5, 2, 2), (3, 5, 2, 3), (4, 5, 2, 3)])    # step, steps, pairs found, tests
        self.assertEqual(tested, 3)
        self.assertEqual([(round(volume, 4), t, first, second) for volume, t, first, second in hits],
                         [(3.0, 9.5, "a", "b"), (0.25, 0.0, "a", "c")])

    def test_not_closed(self):
        whole = block(1, 0, 0, 3, 2, 2)
        A = self.pair(trimesh.Trimesh(vertices=whole.vertices, faces=whole.faces[:-1], process=False))
        with self.assertRaises(ValueError) as raised:
            A.collisions([0.0])
        self.assertEqual(str(raised.exception), "b: not a valid solid (Not manifold)")

    def test_not_closed_hardware(self):
        whole = rod(1.0, 0, 5)
        A = solid.Assembly()
        A.hardware("pin: open", trimesh.Trimesh(vertices=whole.vertices, faces=whole.faces[:-1], process=False), "fixed")
        with self.assertRaises(ValueError) as raised:
            A.collisions([0.0])
        self.assertEqual(str(raised.exception), "pin: open: not a valid solid (Not manifold)")

    def test_inside_out(self):
        # A closed mesh whose faces all point inward has no inside to overlap anything
        whole = block(1, 0, 0, 3, 2, 2)
        inverted = trimesh.Trimesh(vertices=whole.vertices, faces=whole.faces[:, ::-1], process=False)
        self.assertTrue(inverted.is_watertight)
        A = self.pair(inverted)
        with self.assertRaises(ValueError) as raised:
            A.collisions([0.0])
        self.assertEqual(str(raised.exception), "b: not a valid solid (inside out or empty)")

    def test_empty(self):
        A = self.pair(trimesh.Trimesh(vertices=np.zeros((0, 3)), faces=np.zeros((0, 3), dtype=np.int64), process=False))
        with self.assertRaises(ValueError) as raised:
            A.collisions([0.0])
        self.assertEqual(str(raised.exception), "b: not a valid solid (inside out or empty)")


class TestTightSpots(unittest.TestCase):

    def pair(self, gap=0.2):
        """A fixed cube, and a second one that starts `gap` mm beyond it in x and moves away with time."""
        A = solid.Assembly()
        A.frame("slide", lambda t: solid.tr(x=t))
        A.part("a", block(0, 0, 0, 1, 1, 1), "gear")
        A.part("b", block(1 + gap, 0, 0, 2 + gap, 1, 1), "gear")
        A.place("a", "fixed")
        A.place("b", "slide")
        return A

    def test_gap(self):
        spots = self.pair().tight_spots([0.0, 0.05, 0.5])
        self.assertEqual(len(spots), 1)
        gap, t, first, second = spots[0]
        self.assertAlmostEqual(gap, 0.2, places=6)
        self.assertEqual((t, first, second), (0.0, "a", "b"))

    def test_gap_is_the_smallest_over_time(self):
        spots = self.pair().tight_spots([0.5, 0.08, 0.02, 0.05, 7.0])
        self.assertEqual(len(spots), 1)
        self.assertAlmostEqual(spots[0][0], 0.22, places=6)
        self.assertEqual(spots[0][1:], (0.02, "a", "b"))

    def test_gap_between_slanted_faces(self):
        # Two cubes corner to corner: the gap is measured between the solids, not their boxes
        A = solid.Assembly()
        A.frame("turned", lambda t: solid.tr(x=1.5 + t) @ solid.rz(math.pi / 4))
        A.part("a", block(-1, -1, 0, 0, 1, 1), "gear")
        A.part("b", block(0, 0, 0, 1, 1, 1), "gear")
        A.place("a", "fixed")
        A.place("b", "turned", solid.tr(-0.5, -0.5, 0))
        spots = A.tight_spots([0.0, 1.0], limit=1.0)
        self.assertEqual(len(spots), 1)
        self.assertAlmostEqual(spots[0][0], 1.5 - math.sqrt(0.5), places=5)
        self.assertEqual(spots[0][1:], (0.0, "a", "b"))

    def test_limit(self):
        self.assertEqual(self.pair().tight_spots([0.0, 0.05, 0.5], limit=0.2), [])
        self.assertEqual(self.pair().tight_spots([0.0, 0.05, 0.5], 0.1), [])
        self.assertEqual(len(self.pair().tight_spots([0.0, 0.05, 0.5], limit=0.21)), 1)
        self.assertEqual(self.pair(0.5).tight_spots([0.0]), [])
        spots = self.pair(0.5).tight_spots([0.0, 0.25], limit=0.6)
        self.assertEqual(len(spots), 1)
        self.assertAlmostEqual(spots[0][0], 0.5, places=6)

    def test_limit_is_a_distance_not_a_box(self):
        # 0.25 away in x and in y: the boxes are within the limit of each other, the solids are not
        A = solid.Assembly()
        A.frame("other", lambda t: np.eye(4))
        A.part("a", block(0, 0, 0, 1, 1, 1), "gear")
        A.part("b", block(1.25, 1.25, 0, 2, 2, 1), "gear")
        A.place("a", "fixed")
        A.place("b", "other")
        self.assertEqual(A.tight_spots([0.0]), [])
        spots = A.tight_spots([0.0], limit=0.4)
        self.assertEqual(len(spots), 1)
        self.assertAlmostEqual(spots[0][0], 0.25 * math.sqrt(2), places=6)

    def test_skip(self):
        self.assertEqual(self.pair().tight_spots([0.0], skip={frozenset(("a", "b"))}), [])
        self.assertEqual(self.pair().tight_spots([0.0], 0.3, [frozenset(("b", "a"))]), [])
        self.assertEqual(len(self.pair().tight_spots([0.0], skip={frozenset(("a", "c"))})), 1)

    def test_mate(self):
        A = self.pair()
        A.mate("b", "a")
        self.assertEqual(A.tight_spots([0.0]), [])

    def test_same_frame(self):
        # Pieces of one frame never move past one another, however close they are
        A = solid.Assembly()
        A.part("a", block(0, 0, 0, 1, 1, 1), "gear")
        A.part("b", block(1.1, 0, 0, 2, 1, 1), "gear")
        A.place("a", "fixed")
        A.place("b", "fixed")
        self.assertEqual(A.tight_spots([0.0, 1.0]), [])

    def test_same_axis(self):
        # Pieces of two frames that turn about one axis do: a pointer over a wheel's stud
        A = solid.Assembly()
        A.frame("wheel", lambda t: solid.rz(TAU * t), axis="b")
        A.frame("hand", lambda t: solid.rz(-TAU * t), axis="b")
        A.part("stud", block(4, -0.5, 0, 5, 0.5, 1), "stud")
        A.part("pointer", block(0, -0.5, 1.1, 6, 0.5, 2), "pointer")
        A.place("stud", "wheel")
        A.place("pointer", "hand")
        spots = A.tight_spots([0.25, 0.0])
        self.assertEqual(len(spots), 1)
        self.assertAlmostEqual(spots[0][0], 0.1, places=6)
        self.assertEqual(spots[0][1:], (0.0, "pointer", "stud"))

    def test_far_apart(self):
        for second in (block(5, 0, 0, 6, 1, 1), block(-6, 0, 0, -5, 1, 1), block(0, 5, 0, 1, 6, 1), block(0, -6, 0, 1, -5, 1),
                       block(0, 0, 5, 1, 1, 6), block(0, 0, -6, 1, 1, -5)):
            A = solid.Assembly()
            A.frame("other", lambda t: np.eye(4))
            A.part("a", block(0, 0, 0, 1, 1, 1), "gear")
            A.part("b", second, "gear")
            A.place("a", "fixed")
            A.place("b", "other")
            with mock.patch.object(solid.Manifold, "min_gap", side_effect=AssertionError) as min_gap:
                self.assertEqual(A.tight_spots([0.0]), [])
            min_gap.assert_not_called()

    def test_envelopes(self):
        # A bar turning 0.2 mm below a fixed post is close to it when it passes under it; a disc turning 0.5 mm from it is
        # never close, and its gap is not measured
        A = solid.Assembly()
        A.frame("arbor", lambda t: solid.rz(TAU * t))
        A.frame("other arbor", lambda t: solid.rz(-TAU * t))
        A.part("post", block(4, -0.5, 0, 5, 0.5, 3), "stud")
        A.part("disc", rod(3.5, 1, 2), "gear")
        A.part("bar", block(3.5, -0.5, -1.2, 5.5, 0.5, -0.2), "pointer")
        A.place("post", "fixed")
        A.place("disc", "arbor")
        A.place("bar", "other arbor")
        patch, calls = counted("min_gap")
        with patch:
            spots = A.tight_spots([0.0, 0.25])
        self.assertEqual([(round(gap, 5), t, first, second) for gap, t, first, second in spots], [(0.2, 0.0, "bar", "post")])
        self.assertEqual(len(calls), 1)

    def test_piece_between_two_that_are_close(self):
        # Along x a third piece lies between the two that are close, but well to one side or above: it does not end the search
        for between in (block(0.5, 5, 0, 1.5, 6, 1), block(0.5, 0, 5, 1.5, 1, 6)):
            A = self.pair()
            A.part("c", between, "gear")
            A.place("c", "slide")
            spots = A.tight_spots([0.0])
            self.assertEqual([(round(gap, 5), t, first, second) for gap, t, first, second in spots], [(0.2, 0.0, "a", "b")])

    def test_several(self):
        # Closest first; a piece that overlaps another has no gap at all; hardware counts like any piece
        A = self.pair()
        A.part("c", block(0, 1.1, 0, 1, 2, 1), "gear")
        A.place("c", "slide")
        A.hardware("pin", rod(0.5, 0.5, 2, (0.5, 0.5)), "slide")
        spots = A.tight_spots([0.0, 0.01])
        self.assertEqual([(round(gap, 5), t, first, second) for gap, t, first, second in spots],
                         [(0.0, 0.0, "a", "pin"), (0.1, 0.0, "a", "c"), (0.2, 0.0, "a", "b")])

    def test_no_times(self):
        self.assertEqual(self.pair().tight_spots([]), [])


class TestLoose(unittest.TestCase):

    def shaft(self, front=None, back=None, printed=False):
        """A ring 1 mm thick on a steel shaft, with collars before and behind it at the heights given."""
        A = solid.Assembly()
        A.frame("arbor", lambda t: solid.tr(z=10 * t), axis="c")
        A.hardware("shaft", rod(1.0, -6, 6), "arbor")
        A.part("ring", solid.extrude(solid.ring(3.0, 1.1), 1.0), "gear")
        A.place("ring", "arbor")
        for name, z in (("front collar", front), ("back collar", back)):
            if z is not None:
                collar = solid.extrude(solid.ring(2.0, 1.0), 1.0, z)
                if printed:
                    A.part(name, collar, "spacer")
                    A.place(name, "arbor")
                else:
                    A.hardware(name, collar, "arbor")
        return A

    def test_free_both_ways(self):
        self.assertEqual(self.shaft().loose(), [("ring", "arbor", "both")])

    def test_held_between_shoulders(self):
        self.assertEqual(self.shaft(front=1.1, back=-1.1).loose(), [])

    def test_thin_stop(self):
        # A 1 mm ring pushed 1.2 mm would land clear beyond a stop 0.15 mm thick; it must not jump over it
        A = self.shaft(back=-1.1)
        A.hardware("thin stop", solid.extrude(solid.ring(2.0, 1.0), 0.15, 1.02), "arbor")
        self.assertEqual(A.loose(), [])

    def test_held_one_way(self):
        self.assertEqual(self.shaft(back=-1.1).loose(), [("ring", "arbor", "front")])
        self.assertEqual(self.shaft(front=1.1).loose(), [("ring", "arbor", "back")])

    def test_printed_shoulders(self):
        # A printed collar is checked like any piece: the ring stops it one way only
        self.assertEqual(self.shaft(front=1.1, back=-1.1, printed=True).loose(),
                         [("front collar", "arbor", "front"), ("back collar", "arbor", "back")])

    def test_delta(self):
        # Shoulders 2 mm away are out of reach of a 1.2 mm push, within reach of a 2.5 mm one
        A = self.shaft(front=3.0, back=-3.0)
        self.assertEqual(A.loose(), [("ring", "arbor", "both")])
        self.assertEqual(A.loose(delta=1.9), [("ring", "arbor", "both")])
        self.assertEqual(A.loose(delta=2.5), [])
        self.assertEqual(A.loose(2.5), [])
        self.assertEqual(self.shaft(front=3.0).loose(delta=2.5), [("ring", "arbor", "back")])

    def test_time(self):
        # A stop fixed in the case holds the ring from the front only when the arbor has carried the ring up to it
        A = self.shaft(back=-1.1)
        A.hardware("stop", solid.extrude(solid.ring(2.0, 1.0), 1.0, 11.1), "fixed")
        self.assertEqual(A.loose(), [("ring", "arbor", "front")])
        self.assertEqual(A.loose(t=1.0), [])
        self.assertEqual(A.loose(1.2, 1.0), [])
        self.assertEqual(A.loose(t=0.5), [("ring", "arbor", "front")])

    def test_placement(self):
        A = self.shaft(front=1.1, back=-1.1)
        A.part("washer", solid.extrude(solid.ring(3.0, 1.1), 1.0), "spacer")
        A.place("washer", "arbor", solid.tr(z=3.2))
        A.place("washer", "fixed", solid.tr(x=50))
        self.assertEqual(A.loose(), [("washer", "arbor", "front"), ("washer#2", "fixed", "both")])

    def test_tolerance(self):
        # A stop that would share only 0.2 mm3 with the ring does not count, unless the tolerance is brought down
        A = self.shaft(back=-1.1)
        A.hardware("burr", block(2.0, 0, 1.1, 2.5, 0.4, 2.3), "arbor")
        self.assertEqual(A.loose(), [("ring", "arbor", "front")])
        self.assertEqual(A.loose(tolerance=0.21), [("ring", "arbor", "front")])
        self.assertEqual(A.loose(tolerance=0.19), [])
        self.assertEqual(A.loose(1.2, 0.0, 0.19), [])

    def test_press_fit_is_not_a_stop(self):
        # A shaft too big for the bore overlaps the ring just as much wherever the ring is pushed to
        A = solid.Assembly()
        A.hardware("shaft", rod(1.3, -6, 6), "fixed")
        A.part("ring", solid.extrude(solid.ring(3.0, 1.1), 1.0), "gear")
        A.place("ring", "fixed")
        self.assertGreater(A.collisions([0.0])[0][0][0], 1.0)
        self.assertEqual(A.loose(), [("ring", "fixed", "both")])
        A.hardware("collar", solid.extrude(solid.ring(2.0, 1.0), 1.0, 1.1), "fixed")
        self.assertEqual(A.loose(), [("ring", "fixed", "back")])

    def test_empty(self):
        self.assertEqual(solid.Assembly().loose(), [])


class TestRender(PngReader, unittest.TestCase):

    PLATE, BLOCK, KNOB, PIN = (0, 0, 200), (200, 0, 0), (0, 200, 0), (90, 90, 90)
    COLORS = {"plate": PLATE, "gear": BLOCK, "knob": KNOB, "hardware": PIN}

    # A face square to the eye is lit to this fraction of its color, and each piece in turn has its own tone
    LIT = 0.38 + 0.62 * 0.82 / math.sqrt(0.35 ** 2 + 0.45 ** 2 + 0.82 ** 2)
    TONES = [0.86 + 0.22 * ((index * 0.6180339887) % 1.0) for index in range(4)]

    def machine(self):
        """A plate 20 by 10 lying in z = 0 to 1; on it a block at the middle, a knob to the upper right and a steel pin
        to the left."""
        A = solid.Assembly()
        A.frame("slide", lambda t: solid.tr(x=4 * t))
        A.part("plate", block(-10, -5, 0, 10, 5, 1), "plate")
        A.part("block", block(-2, -2, 1, 2, 2, 3), "gear")
        A.part("knob", block(-1, -1, 0, 1, 1, 1), "gear")
        A.place("plate", "fixed")
        A.place("block", "slide")
        A.place("knob", "fixed", solid.tr(7, 2, 1))
        A.hardware("pin", solid.extrude(solid.circle(0.5, (-6, 0), 24), 2.0, 1.0), "fixed")
        return A

    def picture(self, A, **kwargs):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "view.png")
            A.render(path, **kwargs)
            self.assertEqual(os.listdir(folder), ["view.png"])
            return self.read_png(path)[0]

    def shade(self, color, index, lit=LIT):
        return [int(c * self.TONES[index] * lit) for c in color]

    def assert_color(self, pixel, color):
        np.testing.assert_allclose(pixel, color, atol=1)

    def count(self, img, color):
        """How many pixels are mostly of one primary color: 0 red, 1 green, 2 blue."""
        others = [channel for channel in range(3) if channel != color]
        return int(np.sum((img[:, :, color] > 60) & (img[:, :, others[0]] < 30) & (img[:, :, others[1]] < 30)))

    # With size=120 the plate's 20 mm fill 80 pixels between margins of 20: 4 pixels to the mm, the plate's center at
    # column 60 of row 40, +x to the right and +y upward

    def test_front(self):
        img = self.picture(self.machine(), size=120, colors=self.COLORS)
        self.assertEqual(img.shape, (80, 120, 3))                   # the longer side is the size asked for
        self.assertEqual(img.dtype, np.uint8)
        self.assert_color(img[40, 60], self.shade(self.BLOCK, 1))   # the block at the middle, in front of the plate
        self.assert_color(img[40, 60], (177, 0, 0))
        self.assert_color(img[40, 76], self.shade(self.PLATE, 0))   # the plate
        self.assert_color(img[40, 76], (0, 0, 152))
        self.assert_color(img[32, 88], self.shade(self.KNOB, 2))    # the knob, colored by its name: right of center and above
        self.assert_color(img[40, 36], self.shade(self.PIN, 3))     # the pin, colored as hardware: left of center
        self.assert_color(img[48, 32], self.shade(self.PLATE, 0))   # no knob or pin on the opposite sides
        self.assert_color(img[40, 84], self.shade(self.PLATE, 0))
        for margin in (img[0, 0], img[0, -1], img[-1, 0], img[-1, -1], img[10, 60], img[70, 60], img[40, 10], img[40, 110]):
            self.assert_color(margin, (255, 255, 255))

        # Each piece covers the area it should: 16 mm2 of block, 4 mm2 of knob, the rest of the plate's 200 mm2 less the pin
        self.assertAlmostEqual(self.count(img, 0), 16 * 16, delta=16)
        self.assertAlmostEqual(self.count(img, 1), 4 * 16, delta=8)
        self.assertAlmostEqual(self.count(img, 2), (200 - 16 - 4 - math.pi / 4) * 16, delta=30)

    def test_edges_are_darkened(self):
        img = self.picture(self.machine(), size=120, colors=self.COLORS)
        row = img[40].astype(int)
        plate, piece = self.shade(self.PLATE, 0), self.shade(self.BLOCK, 1)
        np.testing.assert_array_equal(row[:20], [[255, 255, 255]] * 20)
        np.testing.assert_array_equal(row[21:34], [plate] * 13)
        np.testing.assert_array_equal(row[39:52], [plate] * 13)
        np.testing.assert_array_equal(row[53:68], [piece] * 15)
        np.testing.assert_array_equal(row[69:100], [plate] * 31)
        np.testing.assert_array_equal(row[101:], [[255, 255, 255]] * 19)

        # Where one piece ends and another begins, or the background, a line half a pixel wide at 45% of the brightness:
        # the pixel it falls in is left with (1 + 0.45) / 2 of its color
        self.assert_color(row[20], [int(0.725 * c) for c in plate])
        self.assert_color(row[52], [int(0.725 * c) for c in piece])
        self.assert_color(row[68], [int(0.725 * c) for c in plate])
        self.assert_color(row[100], [184, 184, 184])

        # The same up and down
        column = img[:, 60].astype(int)
        self.assert_color(column[20], [int(0.725 * c) for c in plate])
        self.assert_color(column[32], [int(0.725 * c) for c in piece])
        self.assert_color(column[48], [int(0.725 * c) for c in plate])
        self.assert_color(column[60], [184, 184, 184])
        np.testing.assert_array_equal(column[33:48], [piece] * 15)

    def test_time(self):
        img = self.picture(self.machine(), t=1.5, size=120, colors=self.COLORS)
        self.assertEqual(img.shape, (80, 120, 3))
        self.assert_color(img[40, 60], self.shade(self.PLATE, 0))   # the block has moved 6 mm to the right
        self.assert_color(img[40, 84], self.shade(self.BLOCK, 1))

    def test_hide(self):
        plate = self.shade(self.PLATE, 0)
        for hide, knob, pin in ((["block"], True, True), (("gear",), False, True), ({"block", "pin"}, True, False)):
            img = self.picture(self.machine(), size=120, colors=self.COLORS, hide=hide)
            self.assertEqual(img.shape, (80, 120, 3))
            np.testing.assert_array_equal(img[30:50, 50:70], np.broadcast_to(plate, (20, 20, 3)))  # plate where the block was
            self.assertEqual(self.count(img, 0), 0)                 # nothing red, not even an outline
            self.assert_color(img[32, 88], self.shade(self.KNOB, 2) if knob else plate)
            self.assertEqual(self.count(img, 1) > 0, knob)
            self.assert_color(img[40, 36], self.shade(self.PIN, 3) if pin else plate)

    def test_hide_hardware(self):
        img = self.picture(self.machine(), size=120, colors=self.COLORS, hide=["hardware"])
        self.assert_color(img[40, 36], self.shade(self.PLATE, 0))
        self.assert_color(img[40, 60], self.shade(self.BLOCK, 1))   # each piece keeps its own tone when another is hidden
        self.assert_color(img[32, 88], self.shade(self.KNOB, 2))

    def test_hide_changes_the_frame(self):
        # The picture is fitted to what is drawn: without the plate that is 14.5 by 5 mm, from the pin to the knob
        img = self.picture(self.machine(), size=120, colors=self.COLORS, hide=["plate"])
        self.assertEqual(img.shape, (68, 120, 3))
        self.assertEqual(self.count(img, 2), 0)
        self.assertAlmostEqual(self.count(img, 0), 16 * (80 / 14.5) ** 2, delta=30)

    def test_back(self):
        # From behind, the plate hides everything else, and its far side is lit the same as its near side was
        img = self.picture(self.machine(), view=(180, 0), size=120, colors=self.COLORS)
        self.assertEqual(img.shape, (80, 120, 3))
        np.testing.assert_array_equal(img[21:60, 21:100], np.broadcast_to(self.shade(self.PLATE, 0), (39, 79, 3)))
        np.testing.assert_array_equal(np.unique(img[:, :, :2]), [0, 184, 255])     # blue, its outline, and the margin

    def test_back_is_mirrored(self):
        front = self.picture(self.machine(), size=120, colors=self.COLORS, hide=["plate"])
        img = self.picture(self.machine(), view=(180, 0), size=120, colors=self.COLORS, hide=["plate"])
        self.assertEqual(img.shape, front.shape)
        columns, front_columns = np.nonzero(img[:, :, 1] > 2 * img[:, :, 0].astype(int) + 60)[1], \
            np.nonzero(front[:, :, 1] > 2 * front[:, :, 0].astype(int) + 60)[1]
        self.assertGreater(len(front_columns), 60)
        self.assertGreater(front_columns.mean(), 80)                # the knob is on the right from the front
        self.assertLess(columns.mean(), 40)                         # and on the left from the back
        self.assertAlmostEqual(columns.mean() + front_columns.mean(), 119, delta=1)

    def test_from_above(self):
        # Tilted a quarter turn, the picture is 20 mm wide and 3 mm tall: 4 pixels to the mm and the margins. The eye
        # is over the top edge of the machine, whose front is now at the bottom of the picture; the light moves with the eye
        img = self.picture(self.machine(), view=(0, 90), size=120, colors=self.COLORS)
        self.assertEqual(img.shape, (52, 120, 3))
        self.assert_color(img[22, 30], self.shade(self.PLATE, 0))   # the plate's upper edge, 1 mm thick
        self.assert_color(img[28, 60], self.shade(self.BLOCK, 1))   # the block's upper side, 2 mm in front of it
        self.assert_color(img[26, 88], self.shade(self.KNOB, 2))
        self.assert_color(img[28, 20], (255, 255, 255))
        self.assertAlmostEqual(self.count(img, 2), 20 * 16, delta=24)
        self.assertAlmostEqual(self.count(img, 0), 8 * 16, delta=16)

    def test_from_below(self):
        # Tilted the other way the front is at the top
        img = self.picture(self.machine(), view=(0, -90), size=120, colors=self.COLORS)
        self.assertEqual(img.shape, (52, 120, 3))
        self.assert_color(img[30, 30], self.shade(self.PLATE, 0))
        self.assert_color(img[24, 60], self.shade(self.BLOCK, 1))

    def test_from_the_side(self):
        # Turned a quarter turn about the vertical, the picture is 3 mm wide and 10 mm tall: 8 pixels to the mm
        img = self.picture(self.machine(), view=(90, 0), size=120, colors=self.COLORS)
        self.assertEqual(img.shape, (120, 64, 3))
        self.assert_color(img[60, 24], self.shade(self.PLATE, 0))   # the plate's end, 1 mm thick
        self.assertAlmostEqual(self.count(img, 2), 10 * 64, delta=40)

        # The eye is on the left of the machine: of the block's side, 4 mm by 2, the pin in front of it hides 1 mm by 2
        self.assertAlmostEqual(self.count(img, 0), (8 - 2) * 64, delta=20)

        # From the right, the knob in front of it hides 1 mm by 1, and the pin is out of sight
        img = self.picture(self.machine(), view=(-90, 0), size=120, colors=self.COLORS)
        self.assertEqual(img.shape, (120, 64, 3))
        self.assertAlmostEqual(self.count(img, 0), (8 - 1) * 64, delta=20)
        self.assertAlmostEqual(self.count(img, 1), 2 * 64, delta=12)

    def test_default_colors(self):
        img = self.picture(self.machine(), size=120)
        self.assert_color(img[40, 60], self.shade((200, 170, 90), 1))
        self.assert_color(img[40, 76], self.shade((200, 170, 90), 0))
        self.assert_color(img[40, 36], self.shade((200, 170, 90), 3))
        self.assert_color(img[2, 2], (255, 255, 255))

    def test_background(self):
        img = self.picture(self.machine(), size=120, colors=self.COLORS, background=(10, 20, 30))
        np.testing.assert_array_equal(img[:18], np.broadcast_to((10, 20, 30), (18, 120, 3)))
        np.testing.assert_array_equal(img[2, 2], (10, 20, 30))
        self.assert_color(img[40, 60], self.shade(self.BLOCK, 1))

    def test_size(self):
        self.assertEqual(self.picture(self.machine(), size=200).shape, (120, 200, 3))
        A = solid.Assembly()
        A.part("tower", block(0, 0, 0, 1, 4, 1), "gear")
        A.place("tower", "fixed")
        self.assertEqual(self.picture(A, size=100).shape, (100, 55, 3))            # 60 pixels for 4 mm, so 15 for 1 mm

    def test_default_size(self):
        A = solid.Assembly()
        A.part("tile", block(0, 0, 0, 2, 1, 1), "gear")
        A.place("tile", "fixed")
        img = self.picture(A)
        self.assertEqual(img.shape, (820, 1600, 3))
        self.assert_color(img[410, 800], self.shade((200, 170, 90), 0))
        self.assert_color(img[10, 10], (255, 255, 255))

    def test_shading(self):
        # A ball is brightest where it faces the light, up and to the left, and nowhere brighter than its color allows
        A = solid.Assembly()
        A.part("ball", trimesh.creation.icosphere(subdivisions=3, radius=5.0), "ball")
        A.place("ball", "fixed")
        img = self.picture(A, size=140, colors={"ball": (250, 250, 250)}).astype(int)
        self.assertEqual(img.shape, (140, 140, 3))
        rows, columns = np.mgrid[0:140, 0:140]
        inside = img[np.hypot(rows - 69.5, columns - 69.5) < 45]    # the ball is 100 pixels across
        self.assertLessEqual(inside.max(), int(250 * 0.86))
        self.assertGreaterEqual(inside.max(), int(250 * 0.86 * 0.99))
        self.assertGreaterEqual(inside.min(), int(250 * 0.86 * 0.38))               # the shaded side is not black
        self.assertLess(inside.min(), 100)
        self.assertGreater(img[50, 62].sum(), img[70, 70].sum())
        self.assertGreater(img[70, 70].sum(), img[100, 90].sum())
        brightest = np.unravel_index(np.argmax(img[:, :, 0] * (np.hypot(rows - 69.5, columns - 69.5) < 45)), (140, 140))
        self.assertLess(brightest[0], 60)
        self.assertLess(brightest[1], 65)

    def test_nothing_to_draw(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                solid.Assembly().render(os.path.join(folder, "view.png"))
            with self.assertRaises(ValueError):
                self.machine().render(os.path.join(folder, "view.png"), hide=["plate", "gear", "hardware"])
            self.assertEqual(os.listdir(folder), [])
