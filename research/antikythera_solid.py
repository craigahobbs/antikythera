#!/usr/bin/env python3
"""
Antikythera mechanism: solid-geometry helpers for antikythera_parts.py.

  * 2D outlines (involute gear, hexagon, slot, engraved text) as shapely polygons;
  * 3D solids (extrusions, bevel gear, a crown gear cut by the gear it meshes with);
  * Assembly: every printed part and every piece of hardware placed in a moving
    frame, so the whole machine can be stepped through many positions and checked
    for parts that run into each other.

All lengths are printed millimetres. Requires: numpy, shapely, trimesh, mapbox-earcut,
manifold3d, matplotlib (for lettering).
"""
import math

import numpy as np
import trimesh
from manifold3d import Manifold, Mesh
from shapely import affinity
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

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
    return Polygon(pts).buffer(0), dict(r=r, ra=ra, rf=rf, rb=rb, tip_land=2 * tip_half * ra)


def hexagon(af, rot=0.0):
    R = af / math.sqrt(3)
    return Polygon([(R * math.cos(rot + i * math.pi / 3), R * math.sin(rot + i * math.pi / 3)) for i in range(6)])


def circle(r, c=(0, 0), n=48):
    return Point(c).buffer(r, quad_segs=max(2, n // 4))


def ring(r_out, r_in, c=(0, 0), n=48):
    return circle(r_out, c, n).difference(circle(r_in, c, n))


def slot(r1, r2, w):
    return unary_union([box(r1, -w / 2, r2, w / 2), circle(w / 2, (r1, 0)), circle(w / 2, (r2, 0))])


def bar(p, q, w):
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


_FONT = None


def text(s, height, weight="bold"):
    """Lettering as a polygon, cap height roughly `height`, lower-left corner at the origin."""
    global _FONT
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath
    if _FONT is None:
        _FONT = {}
    prop = _FONT.setdefault(weight, FontProperties(family="DejaVu Sans", weight=weight))
    path = TextPath((0, 0), s, size=height / 0.73, prop=prop)
    shape = Polygon()
    for loop in sorted(path.to_polygons(closed_only=True), key=lambda a: -abs(Polygon(a).area) if len(a) > 3 else 0):
        if len(loop) > 3:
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
    return trimesh.Trimesh(vertices=np.asarray(out.vert_properties)[:, :3], faces=np.asarray(out.tri_verts), process=True)


def bevel_gear(z, m, face, bore_r, hub_r, hub_len, backlash=0.15, cone=math.radians(45), n=6):
    """Straight bevel gear (Tredgold's approximation). The pitch circle at the large end lies in z = 0,
    the teeth rise toward the cone's apex on the +z axis, and a hub hangs below. Tooth centred on +x."""
    r = z * m / 2
    cone_dist = r / math.sin(cone)
    rv = r / math.cos(cone)                              # the equivalent spur gear on the back cone
    rb = rv * math.cos(ALPHA)
    ra, rf = rv + 0.95 * m, rv - 1.2 * m
    psi = (m * math.pi / 2 - backlash) / (2 * rv) + inv(ALPHA)

    def half(R):
        return psi - (inv(math.acos(rb / R)) if R > rb else 0.0)
    radii = ([rf] if rf < rb else []) + list(np.linspace(max(rb, rf), ra, n))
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
    return cut(solid, [hole]), dict(r=r, apex=float(apex[2]), back=float(back - hub_len), cone_dist=cone_dist)


def swept(cutter, pose, steps):
    """Everything `cutter` touches as it moves: pose(u) for u in steps gives its placement. A Manifold."""
    import manifold3d
    return Manifold.batch_boolean([to_manifold(moved(cutter, pose(u))) for u in steps], manifold3d.OpType.Add)


# ---------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------
class Assembly:
    """Parts to print, hardware to buy, and where each piece sits. A frame is a moving body: it has a parent
    frame and a function of time (years) that gives its placement in the parent."""

    def __init__(self):
        self.frames = {"fixed": (None, lambda t: np.eye(4))}
        self.parts = {}          # name -> dict(mesh, kind, note, nozzle, extra, qty)
        self.items = []          # placed pieces: dict(name, part, frame, at, man, hardware)
        self.mates = set()       # pairs that are meant to touch (meshing teeth)

    # ---- frames
    def frame(self, name, parent, fn):
        self.frames[name] = (parent, fn)

    def spin(self, name, parent, origin, rate, phase=0.0):
        """A frame turning about a z axis at `origin` in its parent, `rate` turns a year (clockwise seen from the front)."""
        ox, oy = origin
        self.frame(name, parent, lambda t: tr(ox, oy) @ rz(phase - 2 * math.pi * rate * t))

    def world(self, frame, t):
        parent, fn = self.frames[frame]
        return fn(t) if parent is None else self.world(parent, t) @ fn(t)

    # ---- parts
    def part(self, name, mesh, kind, note="", nozzle="0.4", **extra):
        if name in self.parts:
            raise ValueError(f"part {name} defined twice")
        self.parts[name] = dict(mesh=mesh, kind=kind, note=note, nozzle=nozzle, extra=extra, qty=0)
        return name

    def place(self, part, frame, at=None, label=None):
        entry = self.parts[part]
        entry["qty"] += 1
        self.items.append(dict(name=label or f"{part}#{entry['qty']}", part=part, frame=frame,
                               at=np.eye(4) if at is None else at, mesh=entry["mesh"], hardware=False))

    def hardware(self, label, mesh, frame, at=None, what=""):
        """A bought piece (steel pin, screw). It takes part in the collision check but is not printed."""
        self.items.append(dict(name=label, part=None, frame=frame, at=np.eye(4) if at is None else at, mesh=mesh,
                               hardware=True, what=what))

    def mate(self, a, b):
        self.mates.add(frozenset((a, b)))

    # ---- checks
    def collisions(self, times, tolerance=0.05, shrink=0.03, progress=None):
        """Step the machine through `times` and report pairs of pieces whose solids overlap by more than
        `tolerance` mm3. Pieces in the same frame are checked once. Hardware is shrunk by `shrink` mm so that
        a pin sitting in a hole of its own size is not reported."""
        mans = []
        for item in self.items:
            mesh = item["mesh"]
            if item["hardware"]:
                mesh = mesh.copy()
                centre = mesh.bounds.mean(axis=0)
                size = mesh.extents
                mesh.vertices = centre + (mesh.vertices - centre) * (1 - 2 * shrink / np.maximum(size, 1e-6))
            man = to_manifold(mesh)
            if man.status().name != "NoError":
                raise ValueError(f"{item['name']}: not a valid solid ({man.status().name})")
            mans.append(man.transform(item["at"][:3, :]))
        local = [np.array(m.bounding_box()).reshape(2, 3) for m in mans]
        corners = [np.array([[b[i][0], b[j][1], b[k][2], 1.0] for i in (0, 1) for j in (0, 1) for k in (0, 1)]) for b in local]
        found = {}
        for step, t in enumerate(times):
            mats = {f: self.world(f, t) for f in self.frames}
            boxes = []
            for item, c in zip(self.items, corners):
                w = (mats[item["frame"]] @ c.T).T[:, :3]
                boxes.append((w.min(axis=0), w.max(axis=0)))
            placed = {}
            order = sorted(range(len(self.items)), key=lambda i: boxes[i][0][0])
            for n_, i in enumerate(order):
                for j in order[n_ + 1:]:
                    if boxes[j][0][0] > boxes[i][1][0]:
                        break
                    a, b = self.items[i], self.items[j]
                    if step > 0 and a["frame"] == b["frame"]:
                        continue
                    if np.any(boxes[i][0][1:] > boxes[j][1][1:]) or np.any(boxes[j][0][1:] > boxes[i][1][1:]):
                        continue
                    if frozenset((a["name"], b["name"])) in self.mates:
                        continue
                    for q in (i, j):
                        if q not in placed:
                            placed[q] = mans[q].transform(mats[self.items[q]["frame"]][:3, :])
                    volume = (placed[i] ^ placed[j]).volume()
                    if volume > tolerance:
                        key = tuple(sorted((a["name"], b["name"])))
                        if volume > found.get(key, (0, 0))[0]:
                            found[key] = (volume, t)
            if progress:
                progress(step, len(times), len(found))
        return sorted(((v, t, a, b) for (a, b), (v, t) in found.items()), reverse=True)

    def scene(self, t=0.0):
        """The whole machine as one list of placed meshes."""
        out = []
        for item in self.items:
            out.append((item["name"], moved(item["mesh"], self.world(item["frame"], t) @ item["at"])))
        return out
