import unittest
from unittest import mock

from antikythera import lettering


class TestTable(unittest.TestCase):

    def test_table(self):
        table = lettering.table()
        self.assertIs(lettering.table(), table)
        self.assertIn('DejaVu Sans Bold', table['font'])
        self.assertEqual(
            ''.join(table['glyphs']),
            " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ+-.,:/()'ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ"
        )
        self.assertEqual(table['glyphs'][' '], {'advance': 34.8125, 'codes': [], 'points': []})
        self.assertEqual(table['glyphs']['I']['advance'], 37.203125)
        self.assertEqual(table['kerning']['AV'], -6.78125)
        self.assertNotIn('HH', table['kerning'])

    def test_table_contours(self):
        # What outline() relies on: every contour starts with a move, ends where it started and is then closed,
        # curves come as a control point and an end, and no control point is in line with its curve's ends
        curves = 0
        for char, glyph in lettering.table()['glyphs'].items():
            codes, points = glyph['codes'], glyph['points']
            self.assertEqual(len(codes), len(points), char)
            start = last = None
            at = 0
            while at < len(codes):
                if start is None:
                    self.assertEqual(codes[at], 1, char)
                    start = last = points[at]
                elif codes[at] == 2:
                    last = points[at]
                elif codes[at] == lettering.CURVE:
                    self.assertEqual(codes[at + 1], lettering.CURVE, char)
                    (x1, y1), (x2, y2), (x3, y3) = last, points[at], points[at + 1]
                    self.assertNotEqual((x2 - x3) * (y3 - y1) - (y2 - y3) * (x3 - x1), 0, char)
                    last = points[at + 1]
                    curves += 1
                    at += 1
                else:
                    self.assertEqual(codes[at], lettering.CLOSE, char)
                    self.assertEqual(last, start, char)
                    start = None
                at += 1
            self.assertIsNone(start, char)
        self.assertEqual(curves, 406)


class TestBezier(unittest.TestCase):

    # The expected points are what the Anti-Grain Geometry library (in matplotlib 3.11) gives for the same curves

    def test_flat_enough(self):
        points = []
        lettering.bezier(points, 0, 0, 1, 0.5, 2, 0)
        self.assertEqual(points, [(1.0, 0.25)])

    def test_split(self):
        points = []
        lettering.bezier(points, 0, 0, 4, 6, 8, 0)
        self.assertEqual(points, [(1.0, 1.3125), (3.0, 2.8125), (5.0, 2.8125), (7.0, 1.3125)])


class TestOutline(unittest.TestCase):

    def test_straight(self):
        self.assertEqual(lettering.outline('I', 100), [
            [(9.1875, 72.90625), (27.984375, 72.90625), (27.984375, 0.0), (9.1875, 0.0), (9.1875, 72.90625)]
        ])

    def test_size(self):
        # A size of 50 is half the table's size
        self.assertEqual(lettering.outline('I', 50), [
            [(4.59375, 36.453125), (13.9921875, 36.453125), (13.9921875, 0.0), (4.59375, 0.0), (4.59375, 36.453125)]
        ])

    def test_empty(self):
        self.assertEqual(lettering.outline('', 100), [])
        self.assertEqual(lettering.outline(' ', 100), [])

    def test_curves(self):
        # Large letters get more points on their curves than small ones; the outside and the hole of an O
        large, small = lettering.outline('O', 100), lettering.outline('O', 5)
        self.assertEqual([len(loop) for loop in large], [41, 41])
        self.assertEqual([len(loop) for loop in small], [17, 17])
        for loop in large + small:
            self.assertEqual(loop[0], loop[-1])
        self.assertEqual(max(y for loop in large for _, y in loop), 74.21875)
        self.assertEqual(min(y for loop in large for _, y in loop), -1.421875)

    def test_advance(self):
        once, twice = lettering.outline('I', 100), lettering.outline('II', 100)
        self.assertEqual(twice[0], once[0])
        self.assertEqual(twice[1], [(x + 37.203125, y) for x, y in once[0]])

    def test_space(self):
        once, spaced = lettering.outline('I', 100), lettering.outline(' I', 100)
        self.assertEqual(spaced, [[(x + 34.8125, y) for x, y in once[0]]])

    def test_kerning(self):
        # A V after an A is tucked in under it
        alone, pair = lettering.outline('V', 100), lettering.outline('AV', 100)
        self.assertEqual(alone[0][0], (0.484375, 72.90625))
        self.assertEqual(pair[2][0], (0.484375 + 77.390625 - 6.78125, 72.90625))
        self.assertEqual(len(pair), 3)

    def test_greek(self):
        self.assertEqual(len(lettering.outline('ΗΣ', 4)), 2)

    def test_unknown(self):
        with self.assertRaises(ValueError) as raised:
            lettering.outline('Moon', 4)
        self.assertEqual(str(raised.exception), "no outline for the character 'o'")

    def test_table_read_once(self):
        with mock.patch.dict(lettering.CACHE, clear=True), \
                mock.patch('antikythera.lettering.open', mock.mock_open(read_data=(
                    '{"glyphs": {"L": {"advance": 5.0, "codes": [1, 2, 3, 3, 79], '
                    '"points": [[0, 0], [8, 0], [4, 6], [0, 0], [0, 0]]}}, "kerning": {"LL": -1.0}}'
                )), create=True) as opened:
            self.assertEqual(lettering.outline('LL', 100), [
                [(0.0, 0.0), (8.0, 0.0), (7.0, 1.3125), (5.0, 2.8125), (3.0, 2.8125), (1.0, 1.3125), (0.0, 0.0)],
                [(4.0, 0.0), (12.0, 0.0), (11.0, 1.3125), (9.0, 2.8125), (7.0, 2.8125), (5.0, 1.3125), (4.0, 0.0)]
            ])
            opened.assert_called_once()
        self.assertIn('I', lettering.table()['glyphs'])
