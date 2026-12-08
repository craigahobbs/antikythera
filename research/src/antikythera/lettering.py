"""
Letter outlines for the engraved dials, from a table of glyphs (dejavu_sans_bold.json) instead of a font library.

The table holds DejaVu Sans Bold (see LICENSE_DEJAVU) as a font library gives it at a size of 100: for each capital
letter, digit, Greek capital and a few punctuation marks, its closed contours of straight segments and quadratic
curves, how far it advances the line, and the kerning between pairs. There are no small letters. The curves are
flattened the way the Anti-Grain Geometry library does it, so the outlines are the same, to the last bit, as those
the parts were first made with.
"""
import json
import os

CURVE, CLOSE = 3, 79                               # path codes in the table; 1 and 2 start and continue a contour
TOLERANCE = 0.25                                   # flattening: (half a unit) squared
CACHE = {}


def table():
    if not CACHE:
        with open(os.path.join(os.path.dirname(__file__), "dejavu_sans_bold.json"), encoding="utf-8") as f:
            CACHE.update(json.load(f))
    return CACHE


def bezier(points, x1, y1, x2, y2, x3, y3):
    """Add the points between the ends of a quadratic curve: split it in half until each half is flat enough.
    The control point must not be in line with the ends (no curve in the table is like that)."""
    x12, y12, x23, y23 = (x1 + x2) / 2, (y1 + y2) / 2, (x2 + x3) / 2, (y2 + y3) / 2
    x123, y123 = (x12 + x23) / 2, (y12 + y23) / 2
    dx, dy = x3 - x1, y3 - y1
    d = abs((x2 - x3) * dy - (y2 - y3) * dx)
    if d * d <= TOLERANCE * (dx * dx + dy * dy):
        points.append((x123, y123))
    else:
        bezier(points, x1, y1, x12, y12, x123, y123)
        bezier(points, x123, y123, x23, y23, x3, y3)


def outline(s, size):
    """The closed loops of the string `s` set at the given font size, starting at the origin."""
    glyphs, kerning = table()["glyphs"], table()["kerning"]
    scale = size / 100
    loops, x, last = [], 0.0, ""
    for char in s:
        if char not in glyphs:
            raise ValueError(f"no outline for the character {char!r}")
        x += kerning.get(last + char, 0.0)
        codes, coords = glyphs[char]["codes"], glyphs[char]["points"]
        points = [((px + x) * scale, py * scale) for px, py in coords]
        loop, at = [], 0
        while at < len(codes):
            if codes[at] == CLOSE:
                loops.append(loop)
                loop = []
            elif codes[at] == CURVE:                   # two entries: the control point, then the end
                bezier(loop, *loop[-1], *points[at], *points[at + 1])
                at += 1
                loop.append(points[at])
            else:
                loop.append(points[at])
            at += 1
        x += glyphs[char]["advance"]
        last = char
    return loops
