#!/usr/bin/env python3
"""
Antikythera mechanism: solid-geometry helpers for the parts generator (antikythera.parts).

  * 2D outlines (involute gear, hexagon, slot, engraved text) as shapely polygons;
  * 3D solids (extrusions, bevel gear, a crown gear cut by the gear it meshes with);
  * Assembly: every printed part and every piece of hardware placed in a moving
    frame, so the whole machine can be stepped through many positions and checked
    for parts that run into each other.

All lengths are printed millimetres. Requires: numpy, shapely, trimesh, mapbox-earcut,
manifold3d.
"""
import math
import struct
import zlib

import numpy as np
import trimesh
from manifold3d import Manifold, ManifoldError, Mesh, OpType
from shapely import affinity
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from .lettering import outline

ALPHA = math.radians(20)


# ---------------------------------------------------------------------------
# 2D
# ---------------------------------------------------------------------------
def inv(a):
    return math.tan(a) - a


def gear_polygon(z, m, x=0.0, backlash=0.10, n=10):
    """Involute spur gear outline, tooth centred on +x."""
    r = z * m / 2
    rb = r * math.cos(ALPHA)
    ra = r + m * (1 + x) - 0.05 * m
    rf = r - m * (1.25 - x)
    s = m * (math.pi / 2 + 2 * x * math.tan(ALPHA)) - backlash
    psi = s / (2 * r) + inv(ALPHA)               # half tooth angle at the base circle

    def half(R):
        return psi - (inv(math.acos(rb / R)) if R > rb else 0.0)
    r0 = max(rb, rf)
    radii = [rf] if rf < rb else []
    radii += list(np.linspace(r0, ra, n))
    tip_half = half(ra)
    pts = []
    for i in range(z):
        t = 2 * math.pi * i / z
        for R in radii:
            pts.append((R * math.cos(t - half(R)), R * math.sin(t - half(R))))
        for R in reversed(radii):
            pts.append((R * math.cos(t + half(R)), R * math.sin(t + half(R))))
        tm = t + math.pi / z
        pts.append((rf * math.cos(tm), rf * math.sin(tm)))
    return Polygon(pts).buffer(0), {"r": r, "ra": ra, "rf": rf, "rb": rb, "tip_land": 2 * tip_half * ra}


def hexagon(af, rot=0.0):
    R = af / math.sqrt(3)
    return Polygon([(R * math.cos(rot + i * math.pi / 3), R * math.sin(rot + i * math.pi / 3)) for i in range(6)])


def circle(r, c=(0, 0), n=48):
    return Point(c).buffer(r, quad_segs=max(2, n // 4))


def ring(r_out, r_in, c=(0, 0), n=48):
    return circle(r_out, c, n).difference(circle(r_in, c, n))


def slot(r1, r2, w):
    return unary_union([box(r1, -w / 2, r2, w / 2), circle(w / 2, (r1, 0)), circle(w / 2, (r2, 0))])


def bar(p, q, w):  # pylint: disable=disallowed-name  # a bar is what the shape is
    """A straight bar of width w from p to q, with round ends."""
    length = math.hypot(q[0] - p[0], q[1] - p[1])
    shape = slot(0, length, w)
    return affinity.translate(affinity.rotate(shape, math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])), origin=(0, 0)), p[0], p[1])


def turn(shape, deg, origin=(0, 0)):
    return affinity.rotate(shape, deg, origin=origin)


def shift(shape, x, y):
    return affinity.translate(shape, x, y)


def mirror_x(shape):
    return affinity.scale(shape, xfact=-1, yfact=1, origin=(0, 0))


def text(s, height):
    """Lettering as a polygon, cap height roughly `height`, lower-left corner at the origin."""
    shape = Polygon()
    for loop in sorted(outline(s, height / 0.73), key=lambda a: -abs(Polygon(a).area)):
        shape = shape.symmetric_difference(Polygon(loop).buffer(0))
    return shape


def text_on_arc(s, height, radius, deg, clockwise=True):
    """Lettering centred on the direction `deg` (math angle), reading along a circle of the given radius."""
    shape = text(s, height)
    if shape.is_empty:
        return shape
    x0, _, x1, _ = shape.bounds
    out = []
    parts = list(shape.geoms) if shape.geom_type == "MultiPolygon" else [shape]
    for part in parts:                                   # bend glyph by glyph
        cx = (part.bounds[0] + part.bounds[2]) / 2
        offset = (cx - (x0 + x1) / 2) / radius           # radians along the arc
        a = math.radians(deg) + (-offset if clockwise else offset)
        glyph = shift(part, -cx, 0)
        glyph = turn(glyph, math.degrees(a) + (-90 if clockwise else 90))
        base = radius if clockwise else radius + height
        out.append(shift(glyph, base * math.cos(a), base * math.sin(a)))
    return unary_union(out)


# ---------------------------------------------------------------------------
# 3D
# ---------------------------------------------------------------------------
def extrude(poly, h, z0=0.0):
    polys = list(poly.geoms) if poly.geom_type in ("MultiPolygon", "GeometryCollection") else [poly]
    ms = [trimesh.creation.extrude_polygon(p, h) for p in polys if p.geom_type == "Polygon" and p.area > 1e-6]
    if not ms:
        raise ValueError("nothing to extrude: the shape is empty")
    msh = trimesh.util.concatenate(ms) if len(ms) > 1 else ms[0]
    msh.apply_translation((0, 0, z0))
    return msh


def union(meshes):
    meshes = [m for m in meshes if m is not None]
    return meshes[0] if len(meshes) == 1 else trimesh.boolean.union(meshes, engine="manifold")


def cut(mesh, cutters):
    return trimesh.boolean.difference([mesh] + list(cutters), engine="manifold")


def tr(x=0.0, y=0.0, z=0.0):
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


def rz(a):
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4)
    m[0, 0], m[0, 1], m[1, 0], m[1, 1] = c, -s, s, c
    return m


def rx(a):
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4)
    m[1, 1], m[1, 2], m[2, 1], m[2, 2] = c, -s, s, c
    return m


def ry(a):
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4)
    m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c
    return m


def moved(mesh, matrix):
    out = mesh.copy()
    out.apply_transform(matrix)
    return out


def to_manifold(mesh):
    return Manifold(Mesh(vert_properties=np.asarray(mesh.vertices, dtype=np.float32),
                         tri_verts=np.asarray(mesh.faces, dtype=np.uint32)))


def from_manifold(man):
    out = man.to_mesh()
    return trimesh.Trimesh(vertices=np.asarray(out.vert_properties)[:, :3], faces=np.asarray(out.tri_verts), process=False)


def bevel_gear(z, m, face, bore_r, hub_r, hub_len, backlash=0.15, cone=math.radians(45), n=6):
    """Straight bevel gear (Tredgold's approximation). The pitch circle at the large end lies in z = 0,
    the teeth rise toward the cone's apex on the +z axis, and a hub hangs below. Tooth centred on +x."""
    r = z * m / 2
    cone_dist = r / math.sin(cone)
    rv = r / math.cos(cone)                              # the equivalent spur gear on the back cone
    rb = rv * math.cos(ALPHA)
    ra, rf = rv + 0.95 * m, rv - 1.2 * m
    psi = (m * math.pi / 2 - backlash) / (2 * rv) + inv(ALPHA)

    def half(R):                                         # below the base circle the tooth widens a little toward its root:
        return psi - inv(math.acos(rb / R)) if R > rb else psi + 0.3 * (rb - R) / rb    # a flank straight along a radius
    radii = ([rf] if rf < rb else []) + list(np.linspace(max(rb, rf), ra, n))           # would lie in the back face's plane
    apex = np.array([0.0, 0.0, r / math.tan(cone)])

    def point(rho, tooth_angle, side):
        rt = r + (rho - rv) * math.cos(cone)
        a = tooth_angle + side * half(rho) * rho / rt
        return (rt * math.cos(a), rt * math.sin(a), (rho - rv) * math.sin(cone))
    heel = []
    for i in range(z):
        t = 2 * math.pi * i / z
        heel += [point(rho, t, -1) for rho in radii] + [point(rho, t, 1) for rho in reversed(radii)]
        heel.append(point(rf, t + math.pi / z, 0))
    heel = np.array(heel)
    k = (cone_dist - face) / cone_dist
    toe = apex + k * (heel - apex)
    count = len(heel)
    c_heel = np.array([0.0, 0.0, heel[:, 2].min() - 0.6])
    c_toe = apex + k * (c_heel - apex)
    verts = np.vstack([heel, toe, [c_heel], [c_toe]])
    faces = []
    for i in range(count):
        j = (i + 1) % count
        faces += [(i, j, count + j), (i, count + j, count + i), (2 * count, j, i), (2 * count + 1, count + i, count + j)]
    teeth = trimesh.Trimesh(vertices=verts, faces=faces, process=True)
    trimesh.repair.fix_normals(teeth)
    back = c_heel[2]
    body = [teeth]
    if hub_len > 0:
        body.append(extrude(circle(hub_r), hub_len + 0.6, back - hub_len))
    solid = union(body)
    hole = extrude(circle(bore_r), apex[2] - back + hub_len + 2, back - hub_len - 1)
    return cut(solid, [hole]), {"r": r, "apex": float(apex[2]), "back": float(back - hub_len), "cone_dist": cone_dist}


def swept(cutter, pose, steps):
    """Everything `cutter` touches as it moves: pose(u) for u in steps gives its placement. A Manifold."""
    return Manifold.batch_boolean([to_manifold(moved(cutter, pose(u))) for u in steps], OpType.Add)


# ---------------------------------------------------------------------------
# Pictures
# ---------------------------------------------------------------------------
def write_png(path, pixels):
    """Write `pixels`, an array of 8-bit RGB values (rows, columns, 3), as a PNG file."""
    pixels = np.asarray(pixels)
    if pixels.dtype != np.uint8 or pixels.ndim != 3 or pixels.shape[2] != 3 or pixels.size == 0:
        raise ValueError("a picture is an array of 8-bit values, rows by columns by 3, and not empty")
    h, w = pixels.shape[:2]
    rows = np.empty((h, 1 + 3 * w), dtype=np.uint8)
    rows[:, 0] = 2                                       # the "Up" filter: each row less the row above (the first less zeros)
    rows[:, 1:] = pixels.reshape((h, 3 * w))
    rows[1:, 1:] -= pixels[:-1].reshape((h - 1, 3 * w))  # 8-bit arithmetic wraps around, as the filter requires

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
                 chunk(b"IDAT", zlib.compress(rows.tobytes(), 9)) + chunk(b"IEND", b""))


# ---------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------
CLEAR = 1e-3        # mm: pieces whose envelopes keep this far apart need no closer test (more than rounding a mesh to 32 bits moves it)


def rings(points, faces, centre=(0.0, 0.0), slabs=64):
    """A solid (its vertices and triangles) as a stack of rings about the vertical line through `centre` (x, y): rows of
    (bottom, top, inner radius, outer radius), every point of the solid between those heights lying between those radii.
    The heights are the solid's own, or `slabs` even steps if it has more. Each ring takes the reach of every triangle that
    touches its slab, so it holds the solid with room to spare; if the line comes within CLEAR of the solid, every ring reaches
    in to the line, since the solid might enclose it at any height."""
    flat = (points[:, :2] - centre)[faces]
    low, high = points[faces, 2].min(axis=1), points[faces, 2].max(axis=1)
    outer = np.hypot(flat[..., 0], flat[..., 1]).max(axis=1)
    a, b, c = flat[:, 0], flat[:, 1], flat[:, 2]
    sides = np.array([p[:, 0] * q[:, 1] - p[:, 1] * q[:, 0] for p, q in ((a, b), (b, c), (c, a))])
    over = np.all(sides >= 0, axis=0) | np.all(sides <= 0, axis=0)          # seen from above, the triangle covers the line

    def to_edge(p, q):
        t = np.clip(-np.einsum("ij,ij->i", p, q - p) / np.maximum(np.einsum("ij,ij->i", q - p, q - p), 1e-300), 0.0, 1.0)
        return np.hypot(*(p + t[:, None] * (q - p)).T)
    inner = np.where(over, 0.0, np.minimum(np.minimum(to_edge(a, b), to_edge(b, c)), to_edge(c, a)))
    if inner.min() < CLEAR:
        inner[:] = 0.0
    levels = np.unique(points[:, 2])
    if len(levels) > slabs + 1:
        levels = np.linspace(levels[0], levels[-1], slabs + 1)
    stack = []
    for z0, z1 in zip(levels[:-1], levels[1:]):
        touching = (low <= z1) & (high >= z0)
        stack.append((z0, z1, np.min(inner, where=touching, initial=np.inf), np.max(outer, where=touching, initial=-np.inf)))
    return np.array(stack)


def widen(stack, d):
    """A stack of rings seen from a parallel axis `d` away: the least and greatest distance from it of any point of each ring."""
    out = stack.copy()
    out[:, 2] = np.maximum(np.maximum(stack[:, 2] - d, d - stack[:, 3]), 0.0)
    out[:, 3] = stack[:, 3] + d
    return out


def rings_apart(first, second, margin):
    """Whether two stacks of rings about one axis keep `margin` apart: any two rings closer than that in height are that far
    apart across."""
    a, b = first[:, None, :], second[None, :, :]
    meet = (a[..., 0] <= b[..., 1] + margin) & (b[..., 0] <= a[..., 1] + margin)
    apart = (a[..., 2] >= b[..., 3] + margin) | (b[..., 2] >= a[..., 3] + margin)
    return bool(np.all(apart | ~meet))


class Assembly:
    """Parts to print, hardware to buy, and where each piece sits.

    A frame is a moving body: a function of time (years) gives its placement. Each frame also names the axis
    it turns about and the frame that axis is fixed in. The checks take neither on trust: a pair of pieces in
    different frames is tested at every step, unless the frames' placements show that the pair can never meet
    (see motions)."""

    def __init__(self):
        self.frames = {"fixed": (lambda t: np.eye(4), None, None)}
        self.parts = {}          # name -> dict(mesh, kind, note, nozzle, extra, qty)
        self.items = []          # placed pieces
        self.mates = set()       # pairs that are meant to touch (a press fit, a bevel pair)

    def frame(self, name, fn, axis=None, host="fixed"):
        self.frames[name] = (fn, axis, host)

    def world(self, frame, t):
        return self.frames[frame][0](t)

    def part(self, name, mesh, kind, note="", nozzle="0.4", **extra):
        if name in self.parts:
            raise ValueError(f"part {name} defined twice")
        self.parts[name] = {"mesh": mesh, "kind": kind, "note": note, "nozzle": nozzle, "extra": extra, "qty": 0}
        return name

    def place(self, part, frame, at=None, label=None):
        entry = self.parts[part]
        entry["qty"] += 1
        label = label or (part if entry["qty"] == 1 else f"{part}#{entry['qty']}")
        self.items.append({"name": label, "part": part, "frame": frame, "at": np.eye(4) if at is None else at,
                           "mesh": entry["mesh"], "hardware": False})
        return label

    def hardware(self, label, mesh, frame, at=None):
        """A bought piece (steel pin, screw). It takes part in the collision check but is not printed. A label used
        before gets a number, so that every piece has a name of its own."""
        count = sum(item["hardware"] and item["name"].split("#")[0] == label for item in self.items)
        label = label if count == 0 else f"{label}#{count + 1}"
        self.items.append({"name": label, "part": None, "frame": frame, "at": np.eye(4) if at is None else at, "mesh": mesh,
                           "hardware": True})
        return label

    def mate(self, a, b):
        self.mates.add(frozenset((a, b)))

    def motions(self, placements):
        """How each frame moves, from its placements (one dict of frame -> matrix per time): ("still", matrix) if it never
        moves; ("turning", centre, height, reach) if it turns about an upright axis that stays put in the world, or in a
        host frame that does the same: its pieces then stay within rings about the upright line through `centre` (x, y),
        raised by `height`, once rings about the frame's own axis are widened by each distance in `reach` (from each axis
        to the next one out); None if it moves in any other way. Without placements, no motions."""
        found = {}

        def steady(mats):                                # upright, and turning about the origin's place, which stays put
            return all(np.allclose(m[:3, 2], (0, 0, 1), rtol=0, atol=1e-9) and
                       np.allclose(m[:3, 3], mats[0][:3, 3], rtol=0, atol=1e-9) for m in mats)

        def motion(f):
            if f not in found:
                mats = [p[f] for p in placements]
                host = self.frames[f][2]
                if all(np.array_equal(m, mats[0]) for m in mats):
                    found[f] = ("still", mats[0])
                elif steady(mats):
                    found[f] = ("turning", mats[0][:2, 3], mats[0][2, 3], [])
                elif host is None or motion(host) is None or motion(host)[0] == "still":
                    found[f] = None
                else:
                    rel = [np.linalg.solve(p[host], p[f]) for p in placements]
                    _, centre, height, reach = motion(host)
                    found[f] = ("turning", centre, height + rel[0][2, 3], reach + [math.hypot(*rel[0][:2, 3])]) if steady(rel) else None
            return found[f]
        return {f: motion(f) for f in self.frames} if placements else {}

    def _never_close(self, placements, shapes, margin):
        """A test of whether two pieces (by index) can never come within `margin` mm of each other, whatever their frames'
        positions: both must turn (see motions), or one turn and the other stand still, and their envelopes keep that far
        apart. `shapes` gives each piece's solid in its frame, as (vertices, faces)."""
        motions, own, known = self.motions(placements), {}, {}

        def envelope(q, centre):                         # the piece's envelope about an upright line through `centre`
            motion, (points, faces) = motions[self.items[q]["frame"]], shapes[q]
            if motion[0] == "still":
                return rings(points @ motion[1][:3, :3].T + motion[1][:3, 3], faces, centre)
            _, axis, height, reach = motion
            if q not in own:
                own[q] = rings(points, faces)
            stack = own[q]
            for d in reach + [math.dist(axis, centre)]:
                stack = widen(stack, d)
            return stack + (height, height, 0.0, 0.0)

        def never(i, j):
            key = (min(i, j), max(i, j))
            if key not in known:
                first, second = motions[self.items[i]["frame"]], motions[self.items[j]["frame"]]
                if first is None or second is None or first[0] == second[0] == "still":
                    known[key] = False
                else:
                    centre = (second if second[0] == "turning" else first)[1]
                    known[key] = rings_apart(envelope(i, centre), envelope(j, centre), margin)
            return known[key]
        return never

    def collisions(self, times, tolerance=0.05, shrink=0.03, progress=None):
        """Step the machine through `times` and report pairs of pieces whose solids overlap by more than
        `tolerance` mm3. Hardware is shrunk by `shrink` mm so a pin in a hole of its own size is not reported."""
        mans, shapes = [], []
        for item in self.items:
            mesh = item["mesh"]
            if item["hardware"]:
                mesh = mesh.copy()
                centre = mesh.bounds.mean(axis=0)
                mesh.vertices = centre + (mesh.vertices - centre) * (1 - 2 * shrink / np.maximum(mesh.extents, 1e-6))
            try:
                man = to_manifold(mesh)
            except ManifoldError as error:
                raise ValueError(f"{item['name']}: not a valid solid ({error})") from error
            if man.volume() <= 0:                        # an inside-out solid overlaps nothing, so it would never be reported
                raise ValueError(f"{item['name']}: not a valid solid (inside out or empty)")
            mans.append(man.transform(item["at"][:3, :]))
            shapes.append((mesh.vertices @ item["at"][:3, :3].T + item["at"][:3, 3], mesh.faces))
        corners = []
        for man in mans:
            b = np.array(man.bounding_box()).reshape(2, 3)
            corners.append(np.array([[b[i][0], b[j][1], b[k][2], 1.0] for i in (0, 1) for j in (0, 1) for k in (0, 1)]))
        placements = [{f: self.world(f, t) for f in self.frames} for t in times]
        never = self._never_close(placements, shapes, CLEAR)
        found, tested = {}, 0
        for step, t in enumerate(times):
            mats = placements[step]
            lo, hi = [], []
            for item, c in zip(self.items, corners):
                w = (mats[item["frame"]] @ c.T).T[:, :3]
                lo.append(w.min(axis=0))
                hi.append(w.max(axis=0))
            lo, hi = np.array(lo), np.array(hi)
            order = np.argsort(lo[:, 0])
            placed = {}
            for n_, i in enumerate(order):
                for j in order[n_ + 1:]:
                    if lo[j, 0] > hi[i, 0]:
                        break
                    if lo[i, 1] > hi[j, 1] or lo[j, 1] > hi[i, 1] or lo[i, 2] > hi[j, 2] or lo[j, 2] > hi[i, 2]:
                        continue
                    a, b = self.items[i], self.items[j]
                    # Mates are meant to touch. Pieces of one frame never move against each other: once is enough.
                    if frozenset((a["name"], b["name"])) in self.mates or (a["frame"] == b["frame"] and step > 0):
                        continue
                    tested += 1
                    if never(i, j):
                        continue
                    for q in (i, j):
                        if q not in placed:
                            placed[q] = mans[q].transform(mats[self.items[q]["frame"]][:3, :])
                    volume = (placed[i] ^ placed[j]).volume()
                    if volume > tolerance:
                        pair = tuple(sorted((a["name"], b["name"])))
                        if volume > found.get(pair, (0, 0))[0]:
                            found[pair] = (volume, t)
            if progress:
                progress(step, len(times), len(found), tested)
        return sorted(((v, t, a, b) for (a, b), (v, t) in found.items()), reverse=True), tested

    def tight_spots(self, times, limit=0.3, skip=()):
        """The smallest gap between pieces that move past one another (not ones that share a frame), over `times`;
        pairs closer than `limit` mm. `skip` is a set of name pairs to leave out (meshing teeth)."""
        mans = [to_manifold(item["mesh"]).transform(item["at"][:3, :]) for item in self.items]
        corners = []
        for man in mans:
            b = np.array(man.bounding_box()).reshape(2, 3)
            corners.append(np.array([[b[i][0], b[j][1], b[k][2], 1.0] for i in (0, 1) for j in (0, 1) for k in (0, 1)]))
        placements = [{f: self.world(f, t) for f in self.frames} for t in times]
        never = self._never_close(placements, [(item["mesh"].vertices @ item["at"][:3, :3].T + item["at"][:3, 3], item["mesh"].faces)
                                               for item in self.items], limit + CLEAR)
        best = {}
        for t, mats in zip(times, placements):
            lo, hi = [], []
            for item, c in zip(self.items, corners):
                w = (mats[item["frame"]] @ c.T).T[:, :3]
                lo.append(w.min(axis=0) - limit)
                hi.append(w.max(axis=0) + limit)
            lo, hi = np.array(lo), np.array(hi)
            order = np.argsort(lo[:, 0])
            placed = {}
            for n_, i in enumerate(order):
                for j in order[n_ + 1:]:
                    if lo[j, 0] > hi[i, 0]:
                        break
                    if lo[i, 1] > hi[j, 1] or lo[j, 1] > hi[i, 1] or lo[i, 2] > hi[j, 2] or lo[j, 2] > hi[i, 2]:
                        continue
                    a, b = self.items[i], self.items[j]
                    pair = frozenset((a["name"], b["name"]))
                    if pair in self.mates or pair in skip or a["frame"] == b["frame"] or never(i, j):
                        continue
                    for q in (i, j):
                        if q not in placed:
                            placed[q] = mans[q].transform(mats[self.items[q]["frame"]][:3, :])
                    gap = placed[i].min_gap(placed[j], limit)
                    if gap < limit:
                        key = tuple(sorted(pair))
                        if gap < best.get(key, (9e9, 0))[0]:
                            best[key] = (gap, t)
        return sorted((g, t, a, b) for (a, b), (g, t) in best.items())

    def loose(self, delta=1.2, t=0.0, tolerance=0.3):
        """Which printed pieces could slide along z (the direction of nearly every axis): each is pushed `delta` mm
        forward and back, and is held in a direction if that drives it into another piece. Returns (name, frame,
        "front" / "back" / "both") for every piece not stopped both ways. Press and glue fits do not show up as stops."""
        mats = {f: self.world(f, t) for f in self.frames}
        mans = [to_manifold(item["mesh"]).transform((mats[item["frame"]] @ item["at"])[:3, :]) for item in self.items]
        boxes = [np.array(man.bounding_box()).reshape(2, 3) for man in mans]
        out = []
        for i, item in enumerate(self.items):
            if item["hardware"]:
                continue
            near = [j for j in range(len(mans)) if j != i and np.all(boxes[i][0] - delta <= boxes[j][1]) and
                    np.all(boxes[j][0] <= boxes[i][1] + delta)]
            base = sum((mans[i] ^ mans[j]).volume() for j in near)
            free = []
            for sign, name in ((1, "front"), (-1, "back")):       # pushed in four steps, so as not to jump a thin stop
                for part in (0.25, 0.5, 0.75, 1.0):
                    pushed = mans[i].translate((0.0, 0.0, sign * delta * part))
                    if sum((pushed ^ mans[j]).volume() for j in near) - base > tolerance:
                        break
                else:
                    free.append(name)
            if free:
                out.append((item["name"], item["frame"], "both" if len(free) == 2 else free[0]))
        return out

    def scene(self, t=0.0):
        """The whole machine as a list of (name, mesh) placed at time t."""
        return [(item["name"], moved(item["mesh"], self.world(item["frame"], t) @ item["at"])) for item in self.items]

    def render(self, path, t=0.0, view=(0.0, 0.0), size=1600, hide=(), colors=None, background=(255, 255, 255)):
        """A shaded picture of the machine, drawn with a depth buffer. view = (turn about the vertical axis, tilt) in
        degrees; 0, 0 looks at the front. `hide` names kinds or pieces to leave out. Edges between pieces are darkened."""
        colors = colors or {}
        yaw, pitch = math.radians(view[0]), math.radians(view[1])
        rot = (rx(pitch) @ ry(yaw))[:3, :3]
        light = np.array([-0.35, 0.45, 0.82])
        light /= np.linalg.norm(light)
        tris, col, owner = [], [], []
        for index, item in enumerate(self.items):
            kind = "hardware" if item["hardware"] else self.parts[item["part"]]["kind"]
            if kind in hide or item["name"] in hide:
                continue
            mesh = item["mesh"]
            vary = 0.86 + 0.22 * ((index * 0.6180339887) % 1.0)      # neighbors get different tones
            v = (self.world(item["frame"], t) @ item["at"] @ np.c_[mesh.vertices, np.ones(len(mesh.vertices))].T).T[:, :3] @ rot.T
            f = v[np.asarray(mesh.faces)]
            n = np.cross(f[:, 1] - f[:, 0], f[:, 2] - f[:, 0])
            length = np.linalg.norm(n, axis=1)
            keep = (n[:, 2] > 1e-9 * np.maximum(length, 1e-12)) & (length > 1e-12)
            f, n = f[keep], n[keep] / length[keep][:, None]
            base = np.array(colors.get(item["name"], colors.get(kind, (200, 170, 90))), dtype=float) * vary
            tris.append(f)
            col.append(base[None, :] * (0.38 + 0.62 * np.clip(n @ light, 0, 1))[:, None])
            owner.append(np.full(len(f), index))
        tris, col, owner = np.concatenate(tris), np.concatenate(col), np.concatenate(owner)
        ss = 2                                                      # drawn at twice the size, then averaged
        lo, hi = tris[:, :, :2].reshape(-1, 2).min(axis=0), tris[:, :, :2].reshape(-1, 2).max(axis=0)
        scale = ss * (size - 40) / max(hi - lo)
        w, h = int((hi[0] - lo[0]) * scale) + 40 * ss, int((hi[1] - lo[1]) * scale) + 40 * ss
        w, h = w + w % 2, h + h % 2
        px = (tris[:, :, 0] - lo[0]) * scale + 20 * ss
        py = h - ((tris[:, :, 1] - lo[1]) * scale + 20 * ss)
        pz = tris[:, :, 2]
        det = (py[:, 1] - py[:, 2]) * (px[:, 0] - px[:, 2]) + (px[:, 2] - px[:, 1]) * (py[:, 0] - py[:, 2])
        ok = np.abs(det) > 1e-9
        px, py, pz, det, col, owner = px[ok], py[ok], pz[ok], det[ok], col[ok], owner[ok]
        x0 = np.clip(np.floor(px.min(axis=1)).astype(int), 0, w - 1)
        y0 = np.clip(np.floor(py.min(axis=1)).astype(int), 0, h - 1)
        bw = np.clip(np.ceil(px.max(axis=1)).astype(int), 0, w - 1) - x0 + 1
        bh = np.clip(np.ceil(py.max(axis=1)).astype(int), 0, h - 1) - y0 + 1
        zbuf = np.full(w * h, -np.inf)
        ibuf = np.full(w * h, -1, dtype=np.int64)

        def draw(idx, nx, ny):                                      # triangles idx, all with a box of nx by ny pixels
            gx = (x0[idx, None, None] + np.arange(nx)[None, None, :])
            gy = (y0[idx, None, None] + np.arange(ny)[None, :, None])
            cx, cy = gx + 0.5 - px[idx, 2, None, None], gy + 0.5 - py[idx, 2, None, None]
            l0 = ((py[idx, 1] - py[idx, 2])[:, None, None] * cx + (px[idx, 2] - px[idx, 1])[:, None, None] * cy) / det[idx, None, None]
            l1 = ((py[idx, 2] - py[idx, 0])[:, None, None] * cx + (px[idx, 0] - px[idx, 2])[:, None, None] * cy) / det[idx, None, None]
            l2 = 1.0 - l0 - l1
            inside = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6) & (gx < w) & (gy < h)
            z = l0 * pz[idx, 0, None, None] + l1 * pz[idx, 1, None, None] + l2 * pz[idx, 2, None, None]
            pix = (gy * w + gx + np.zeros_like(z, dtype=np.int64))[inside]
            z = z[inside]
            who = (idx[:, None, None] + np.zeros(inside.shape, dtype=np.int64))[inside]
            order = np.argsort(z, kind="stable")                    # nearest last: the last write to a pixel wins
            pix, z, who = pix[order], z[order], who[order]
            nearer = z > zbuf[pix]
            zbuf[pix[nearer]] = z[nearer]
            ibuf[pix[nearer]] = who[nearer]

        small = (bw <= 24) & (bh <= 24)
        key = bw * 100 + bh
        for kv in np.unique(key[small]):
            idx = np.nonzero(small & (key == kv))[0]
            nx, ny = int(kv) // 100, int(kv) % 100
            step = max(1, 400000 // (nx * ny))
            for s in range(0, len(idx), step):
                draw(idx[s:s + step], nx, ny)
        for i in np.nonzero(~small)[0]:
            draw(np.array([i]), int(bw[i]), int(bh[i]))
        seen = ibuf >= 0
        img = np.empty((w * h, 3))
        img[:] = background
        img[seen] = col[ibuf[seen]]
        img, zb, ob = img.reshape((h, w, 3)), np.where(seen, zbuf, zbuf[seen].min() - 50).reshape((h, w)), \
            np.where(seen, owner[np.maximum(ibuf, 0)], -1).reshape((h, w))
        edge = np.zeros((h, w), dtype=bool)                         # an outline where the piece or the depth changes
        for axis in (0, 1):
            jump = (np.abs(np.diff(zb, axis=axis)) > 0.45) | (np.diff(ob, axis=axis) != 0)
            if axis == 0:
                edge[1:, :] |= jump
            else:
                edge[:, 1:] |= jump
        img[edge] *= 0.45
        img = img.reshape((h // ss, ss, w // ss, ss, 3)).mean(axis=(1, 3))
        write_png(path, np.clip(img, 0, 255).astype(np.uint8))
