#!/usr/bin/env python3
"""
Antikythera mechanism: printable parts, release 0.5 (the whole machine).

Reads layout.csv and layout_meta.json (written by the layout program) and writes STL files, a print
manifest and a hardware list into ../build/parts, and a check report to the screen. The two lists are also written
in the research folder, where the committed copies live.

What is generated
  * all 69 gears: 66 involute spur gears, the crank's crown gear a1 (cut by the main wheel's own teeth as the two
    turn together), and the Moon-phase pair b0 and mp1 as bevel gears;
  * everything they run on: sleeves, spacers, stepped studs for the pin-and-slot pairs, the nest of tubes on the
    central axis, the Strap and Circular Plate with their pillars;
  * followers, pointers, the front dial with its calendar ring, the back plate with both spiral dials, the main
    plate, posts, the crank and its bearing block.

Every piece is placed in an assembly that moves as the machine does (solid.Assembly). Checks:
closed (watertight) mesh and bed fit for every part; a 2D sweep of every spur pair through one tooth pitch, as
designed and again as a printer might make it (every tooth surface PRINT_FAT too fat, the axles AXLE_OFF too close);
each pair's contact ratio and the distance between its axles; every arbor's rate against the gear table; and the
whole assembly stepped through many positions looking for any two pieces that occupy the same space.

Nothing here has been printed. Fits (press, running, friction) are nominal and need tuning on a real printer.

Usage:  python3 -m antikythera.parts [--steps 120] [--out FOLDER] [--views] [--zip ../static/downloads/antikythera-parts-v0.5.zip]
        (run it from this folder)
Requires: numpy, shapely, trimesh, mapbox-earcut, manifold3d
"""
import argparse
import csv
import functools
import json
import math
import os
import random
import sys
import time
import zipfile

import manifold3d
import numpy as np
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

from . import eclipse_marks as EM
from . import layout as L
from . import sim as S
from .solid import (ALPHA, Assembly, bar, bevel_gear, circle, cut, extrude, from_manifold, gear_polygon,
                               hexagon, inv, mirror_x, moved, ring, rx, ry, rz, shift, slot, swept, text, text_on_arc,
                               to_manifold, tr, turn, union)

TAU = 2 * math.pi
T, BOSS, PITCH = 4.0, 0.8, 5.0                 # gear thickness, hub boss, layer pitch (mm)
RIM = 2.4                                      # thickness of the main wheel's teeth, where the crown gear a1 meets them
PIN_FREE, PIN_PRESS = 3.3, 3.0                 # running bore and press-fit hole for the 3 mm steel pins
HEX_AF, HEX_BORE = 6.0, 6.2                    # sleeve across flats, gear bore across flats (sliding)
HEX2_AF, HEX2_BORE = 5.5, 5.55                 # the thin end of a stepped sleeve, and its push-fit bore
SMALL_PIN, SLOT_W = 2.0, 2.3                   # pin and slot width of the pin-and-slot pairs
RUN = 0.15                                     # radial clearance of a running fit
BACKLASH = 0.20                                # each gear's teeth are this much thinner than a perfect fit, on the pitch circle
PRINT_FAT, AXLE_OFF = 0.075, 0.10              # what the teeth must still clear: each surface this fat, axles this much too close
CROWN_GAP = 0.19                               # room on each side of a main-wheel tooth in the crown gear a1
CONTACT_MIN = 1.2                              # smallest contact ratio: a pair must always have a tooth in mesh, with some to spare
EPS = 0.01
ORDER = ["B7", "B6", "B5", "B4", "B3", "B2", "B1", "plate", "F2", "F1", "b1"] + [f"s{i}" for i in range(1, 10)] + \
        ["strap", "c1", "c2", "c3", "c4", "c5", "cp", "p1"]
ZL = {name: PITCH * (i - 7) for i, name in enumerate(ORDER)}          # where each layer starts, mm in front of the main plate
MAIN, BACK, FRONT = (0.0, 4.6), (-38.4, -35.4), (105.0, 108.0)       # the three fixed plates (z from, to)
STRAP, CP = (65.0, 69.0), (95.0, 99.0)                                # the two plates carried by the main wheel
# central tubes: bore radius, outer radius, top
TUBE = {"T2": (1.65, 3.0, 143.2), "T3": (3.15, 4.5, 135.1), "T4": (4.65, 6.0, 131.4), "T5": (6.15, 7.5, 127.7),
        "T6": (7.65, 9.0, 124.0), "T7": (9.15, 10.5, 120.3), "T8": (10.65, 12.0, 116.6), "T9": (12.15, 13.5, 112.9)}
MONTHS = ["THOTH", "PHAOPHI", "HATHYR", "CHOIAK", "TYBI", "MECHEIR", "PHAMENOTH", "PHARMOUTHI", "PACHON", "PAYNI",
          "EPEIPH", "MESORE"]
SIGNS = ["ARIES", "TAURUS", "GEMINI", "CANCER", "LEO", "VIRGO", "LIBRA", "SCORPIO", "SAGITTARIUS", "CAPRICORN",
         "AQUARIUS", "PISCES"]
UP = {"+z": np.eye(4), "-z": rx(math.pi), "+x": ry(-math.pi / 2), "-x": ry(math.pi / 2), "lay": rx(math.pi / 2)}


PLANETS = {"ma": "Mars", "ju": "Jupiter", "sa": "Saturn"}   # the outer planets' gears are named ma1, ju1, sa1, ...


def wrap(a):
    return (a + math.pi) % TAU - math.pi


def pol(r, deg):
    return (r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg)))


def prism(shape, z0, z1):
    return extrude(shape, z1 - z0, z0)


def layers(*parts):
    """Flat-sided pieces (shape, z from, z to) stacked into one solid."""
    parts = sorted(parts, key=lambda p: p[1])
    return union([prism(shape, z0 - (EPS if i else 0), z1) for i, (shape, z0, z1) in enumerate(parts)])


def engrave(slabs, art, zc, face):
    """Cut `art` into a stack of slabs (shape, z from, z to), from the top face down to zc or from the bottom face up
    to it. A slab that zc passes through is split in two; slabs wholly on the far side are left alone."""
    new = []
    for shape, a0, a1 in slabs:
        if a0 < zc < a1:
            lower, upper = (shape, a0, zc), (shape, zc, a1)
            cut_slab = upper if face == "top" else lower
            keep = lower if face == "top" else upper
            new += [keep, (cut_slab[0].difference(art), cut_slab[1], cut_slab[2])]
        elif (face == "top" and a0 >= zc) or (face == "bottom" and a1 <= zc):
            new.append((shape.difference(art), a0, a1))
        else:
            new.append((shape, a0, a1))
    return new


def check_part(mesh, bed):
    """A part as it lies on the print bed: its measurements for the print list, and whatever is wrong with it."""
    faults = []
    ext = mesh.extents
    fits = sorted(ext[:2])[1] <= bed - 5 and ext[2] <= bed
    if not mesh.is_watertight:
        faults.append("mesh not closed")
    if not fits:
        faults.append(f"does not fit a {bed:.0f} mm bed ({ext[0]:.0f} x {ext[1]:.0f})")
    try:
        bodies = len(to_manifold(mesh).decompose())
    except manifold3d.ManifoldError:                                   # not a solid, so it has no bodies to count
        bodies = 0
    if bodies != 1:
        faults.append(f"{bodies} separate bodies in one part")
    tri = mesh.triangles
    normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    area = np.linalg.norm(normal, axis=1) / 2
    down = normal[:, 2] / np.maximum(2 * area, 1e-12) < -0.7           # faces that look down, steeper than 45 degrees
    low = tri[:, :, 2].max(axis=1) < mesh.bounds[0][2] + 0.05
    footing, overhang = area[down & low].sum() / 100, area[down & ~low].sum() / 100
    if footing < 0.10:
        faults.append(f"only {footing:.2f} cm2 on the bed")
    return {"size_x_mm": f"{ext[0]:.1f}", "size_y_mm": f"{ext[1]:.1f}", "height_mm": f"{ext[2]:.1f}",
            "volume_cm3": f"{abs(mesh.volume) / 1000:.2f}", "closed_mesh": "yes" if mesh.is_watertight else "NO",
            "fits_bed": "yes" if fits else "NO", "on_bed_cm2": f"{footing:.1f}", "overhang_cm2": f"{overhang:.1f}"}, faults


def tooth_overlap(pa, za, pb, zb, dist):
    """The largest overlap (mm2) of two meshing gears' outlines, `dist` apart, as they turn through one tooth of the
    first: a tooth of one starts on the line of centers, in a gap of the other."""
    worst = 0.0
    for t in np.linspace(0, 360 / za, 25):
        worst = max(worst, turn(pa, t).intersection(shift(turn(pb, 180 + 180 / zb - t * za / zb), dist, 0)).area)
    return worst


def contact_ratio(first, second, dist, module):
    """How many pairs of teeth carry the turning, on average, for two gears `dist` apart (their measurements as
    gear_polygon gives them). Below 1 the drive would let go between one tooth and the next."""
    angle = math.acos((first["rb"] + second["rb"]) / dist)
    path = math.sqrt(first["ra"] ** 2 - first["rb"] ** 2) + math.sqrt(second["ra"] ** 2 - second["rb"] ** 2) - dist * math.sin(angle)
    return path / (math.pi * module * math.cos(ALPHA))


def bore_shape(spec):
    return circle(spec[1]) if spec[0] == "round" else hexagon(spec[1])


def bore_radius(spec):
    return spec[1] if spec[0] == "round" else spec[1] / math.sqrt(3)


# ---------------------------------------------------------------------------
# Kinematics: where every arbor is and how far it has turned, t years after the start
# ---------------------------------------------------------------------------
class Motion:
    def __init__(self, fixed, carried, pin_distance):
        self.fixed, self.carried, self.pin_distance = fixed, carried, pin_distance
        self.driven = {g["arbor"]: g for g in S.G.values() if g["by"]}
        self.cache = {}

    def place(self, arbor, carrier):
        """Position of an arbor in its carrier's frame (the central axis and axis e are the carriers' centres)."""
        if carrier is None:
            return self.fixed[arbor]
        return self.carried[arbor] if S.ARBORS.get(arbor) == carrier else (0.0, 0.0)

    def angle(self, arbor, t):
        """Angle of the arbor's body, radians anticlockwise seen from the front."""
        key = (arbor, t)
        if key not in self.cache:
            self.cache[key] = self._angle(arbor, t)
        return self.cache[key]

    def _angle(self, arbor, t):
        if arbor == "B":
            return -TAU * t
        if arbor == "FIX":
            return 0.0
        g = self.driven[arbor]
        d = S.G[g["by"]]
        carrier = S.ARBORS[arbor] or S.ARBORS[d["arbor"]]
        turn_c = self.angle(carrier, t) if carrier else 0.0
        pa, pb = self.place(d["arbor"], carrier), self.place(arbor, carrier)
        ta = self.angle(d["arbor"], t)
        if g["mesh"] == "gear":                       # a tooth of the driver faces a gap of the driven gear
            phi = math.atan2(pb[1] - pa[1], pb[0] - pa[0]) + turn_c
            return phi + math.pi + (d["z"] * (phi - ta) - math.pi) / g["z"]
        local = ta - turn_c                           # pin and slot: the slot points at the pin
        dist = self.pin_distance[d["id"]]
        px, py = pa[0] + dist * math.cos(local), pa[1] + dist * math.sin(local)
        return local + wrap(math.atan2(py - pb[1], px - pb[0]) - local) + turn_c

    def position(self, arbor, t):
        carrier = S.ARBORS.get(arbor)
        if carrier is None:
            return self.fixed[arbor]
        cx, cy = self.fixed["E3"] if carrier == "E3" else (0.0, 0.0)
        a = self.angle(carrier, t)
        x, y = self.carried[arbor]
        return (cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a))

    def matrix(self, arbor):
        return lambda t: tr(*self.position(arbor, t)) @ rz(self.angle(arbor, t))


# ---------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backlash", type=float, default=BACKLASH, help=f"tooth thinning per gear, mm (default {BACKLASH})")
    ap.add_argument("--steps", type=int, default=120, help="positions in the whole-machine collision check (0 = skip)")
    ap.add_argument("--data", default=".", help="the research folder, which holds layout.csv and layout_meta.json (default: here)")
    ap.add_argument("--out", default="", help="folder for the STL files and lists (default: build/parts, beside the research folder)")
    ap.add_argument("--views", action="store_true", help="also draw the assembled machine, into the views folder of --out")
    ap.add_argument("--view-size", type=int, default=1600, help="size of those pictures, pixels (default 1600)")
    ap.add_argument("--zip", default="", help="also pack everything into this release zip (implies --views)")
    ap.add_argument("--loose", type=float, default=0.0, help="list pieces free to slide this many mm along their axis")
    ap.add_argument("--tight", type=float, default=0.0, help="list moving pieces that pass within this many mm of each other")
    a = ap.parse_args(argv)
    started = time.time()
    here = os.path.abspath(a.data)
    a.out = a.out or os.path.join(here, os.pardir, "build", "parts")
    views = os.path.join(a.out, "views") if a.views or a.zip else ""
    with open(os.path.join(here, "layout_meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    k, bed = meta["scale"], meta["bed"]
    assert meta["layer_pitch"] == PITCH
    L.set_modules(meta["min_module"] / k)
    with open(os.path.join(here, "layout.csv"), encoding="utf-8") as f:
        rows = {r["gear"]: r for r in csv.DictReader(f)}
    os.makedirs(a.out, exist_ok=True)
    mod = {g: L.MOD[g] * k for g in L.Z}
    problems, hardware = [], []
    A = Assembly()
    local_at = {}

    # ---------------- positions and motion
    fixed = {n_: tuple(p) for n_, p in meta["back"].items()}
    fixed.update({n_: (0.0, 0.0) for n_ in ("FIX", "DRT", "MAO", "JUO", "SAO")})
    fr = meta["front"]
    moon_offset = S.MOON_OFFSET * k
    rk = moon_offset / S.E_MOON
    carried = {n_: tuple(fr[n_]) for n_ in ("ME1", "MEI", "ME2", "VE1", "VEI", "VE2", "DRE", "X52", "X64", "SUE")}
    for pre, pl in (("MA", "Mars"), ("JU", "Jupiter"), ("SA", "Saturn")):
        carried.update({pre + "5": tuple(fr[pl + "5"]), pre + "6": tuple(fr[pl + "6"]), pre + "I": tuple(fr[pl + "I"])})
    kr = meta["k_axis_radius"]
    carried.update({"K1": (kr, 0.0), "K2": (kr + moon_offset, 0.0)})
    S9i, S9o = S.S9_INNER, S.S9_OUTER
    pin_d = {"k1": rk, "ma5": S9o["Mars"][1] * k, "ju5": S9o["Jupiter"][1] * k, "sa5": S9o["Saturn"][1] * k}
    dM, dV = S9i["Mercury"][1] * k, S9i["Venus"][1] * k
    sun_r = math.hypot(*carried["SUE"])
    sun_crank = sun_r * S.E_SUN
    M = Motion(fixed, carried, pin_d)
    d_block = pol(31.8 * k, meta["spokes_deg"]["D"])

    def planet_pin(arbor, dist, t):                   # an epicycle's pin, in the main wheel's frame
        local = M.angle(arbor, t) - M.angle("B", t)
        x, y = carried[arbor]
        return x + dist * math.cos(local), y + dist * math.sin(local)

    def follower(arbor, dist):
        def fn(t):
            x, y = planet_pin(arbor, dist, t)
            return rz(math.atan2(y, x) + M.angle("B", t))
        return fn

    def sun_follower(t):
        x, y = M.position("SUE", t)
        psi = M.angle("SUE", t)
        return rz(math.atan2(y + sun_crank * math.sin(psi), x + sun_crank * math.cos(psi)))

    crank_x = 0.0                                     # set when a1 is built
    z_a1 = ZL["b1"] + T - RIM / 2 + L.Z["a1"] * mod["a1"] / 2

    A.frame("centre", lambda t: np.eye(4), axis="b")
    A.frame("b1", M.matrix("B"), axis="b")
    for arbor, carrier in S.ARBORS.items():
        if arbor in ("FIX", "B", "A", "PHB"):
            continue
        host = {None: "fixed", "B": "b1", "E3": "E3"}[carrier]
        axis = "b" if fixed.get(arbor) == (0.0, 0.0) else "e" if arbor in ("E", "E3", "E6") else arbor
        A.frame(arbor, M.matrix(arbor), axis=axis, host=host)
    A.frame("MEF", follower("ME2", dM), axis="b")
    A.frame("VEF", follower("VE2", dV), axis="b")
    A.frame("SUF", sun_follower, axis="b")
    A.frame("A", lambda t: tr(crank_x, 0, z_a1) @ rx(-TAU * t * L.Z["b1"] / L.Z["a1"]), axis="a")
    z_apex = 149.0
    moon_spin = float(S.RATE["B3"] - S.RATE["B"])
    A.frame("PHB", lambda t: M.matrix("B3")(t) @ tr(L.Z["mp1"] * mod["mp1"] / 2, 0, z_apex) @ ry(-math.pi / 2) @
            rz(TAU * moon_spin * t), axis="mp", host="B3")

    # ---------------- bookkeeping
    def to_print(mesh, up):
        m = moved(mesh, UP[up])
        lo, hi = m.bounds
        shift_ = tr(-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])
        m.apply_transform(shift_)
        return m, shift_ @ UP[up]

    def one(name, mesh, frame, kind, up="+z", note="", nozzle="0.4", **extra):
        """A part used once: `mesh` is given where it sits in `frame`; it is stored the way it prints."""
        pm, P = to_print(mesh, up)
        A.part(name, pm, kind, note, nozzle, **extra)
        return A.place(name, frame, np.linalg.inv(P))

    def define(name, mesh, kind, up="+z", note="", nozzle="0.4", **extra):
        pm, P = to_print(mesh, up)
        A.part(name, pm, kind, note, nozzle, **extra)
        local_at[name] = np.linalg.inv(P)

    def put(name, frame, at=None):
        return A.place(name, frame, (np.eye(4) if at is None else at) @ local_at[name])

    def steel(d, z0, z1, frame, c=(0.0, 0.0), what="", at=None):
        """A steel pin along z."""
        hardware.append((f"{d:g} mm steel pin", round(abs(z1 - z0), 1), what))
        return A.hardware(f"pin: {what}", prism(circle(d / 2, c, 24), min(z0, z1), max(z0, z1)), frame, at)

    def screws(n, what, size="M3 x 10 screw"):
        hardware.extend([(size, 0, what)] * n)

    def spacer(kind, frame, z0, z1, c=(0.0, 0.0)):
        """Loose rings and tubes that fill the gaps on an arbor. kind: hex (on a sleeve), pin (on a bare pin),
        tube (on the round part of a pointer sleeve), collar (pressed on a pin's end), washer."""
        shape, label = {"hex": (circle(4.8).difference(hexagon(HEX_BORE)), "spacer"),
                        "pin": (ring(4.5, PIN_FREE / 2), "pinspacer"),      # wider than a gear's hexagonal bore, so it stops the gear
                        "slim": (ring(3.0, PIN_FREE / 2), "slimspacer"),    # where a neighbor's teeth pass close by
                        "tube": (ring(4.2, 3.0 + RUN), "tubespacer"),
                        "pillar": (ring(3.5, PIN_FREE / 2), "pillar"),
                        "block": (ring(4.0, PIN_FREE / 2), "pillar_block"),
                        "bush": (ring(4.5, 3.0 + RUN), "bushspacer"),
                        "collar": (ring(4.5, PIN_PRESS / 2), "collar"),
                        "collar2": (ring(3.5, SMALL_PIN / 2), "collar_2mm_pin"),
                        "inner": (ring(5.0, 3.4), "tubespacer_e"),
                        "stud": (ring(4.0, 2.5 + RUN), "studspacer"),
                        "washer": (ring(4.5, PIN_FREE / 2), "washer")}[kind]
        length = round(z1 - z0, 1)
        name = f"{label}_{length:g}mm".replace(".", "p")
        if name not in A.parts:
            notes = {"hex": "slides on a hexagonal sleeve", "pin": "slides on a 3 mm pin", "slim": "slides on a 3 mm pin",
                     "tube": "slides on the round end of a pointer sleeve",
                     "pillar": "slides on a pillar pin between the main wheel and the plate it carries",
                     "block": "under the mean Sun bar", "bush": "slides on a bushing", "collar": "press onto the end of a 3 mm pin",
                     "collar2": "press onto a 2 mm pin", "inner": "slides on the hexagonal end of axis e's inner tube, behind e6",
                     "stud": "slides on the end of the k1/k2 stud, behind k2",
                     "washer": "slides on a 3 mm pin"}
            define(name, prism(shape, 0, length), "spacer", note=notes[kind])
        return put(name, frame, tr(c[0], c[1], z0))

    # ---------------- tooth profiles
    shift_x = {g: 0.0 for g in L.Z}
    for g, d in L.MESH:
        if L.Z[g] < 17 and L.Z[g] <= L.Z[d]:
            x = min(0.5, (17 - L.Z[g]) / 17)
            shift_x[g], shift_x[d] = x, -x
    # k2 and e6 work 2.035 mm closer than their pitch circles allow (k2 sits off-centre on the e3 platform):
    # both get a negative profile shift so that they mesh without backlash to spare or teeth that bottom
    cd_std = (L.rp("k2") + L.rp("e6")) * k
    cd_k2e6 = kr + moon_offset
    alpha_w = math.acos(cd_std * math.cos(ALPHA) / cd_k2e6)
    shift_x["k2"] = shift_x["e6"] = (inv(alpha_w) - inv(ALPHA)) * (L.Z["k2"] + L.Z["e6"]) / (4 * math.tan(ALPHA))
    spur = [g for g in L.Z if g not in ("a1", "b0", "mp1")]
    profiles = {g: gear_polygon(L.Z[g], mod[g], shift_x[g], a.backlash) for g in spur}
    for g in spur:
        if profiles[g][1]["tip_land"] < 0.25 * mod[g]:
            problems.append(f"{g}: pointed teeth (tip land {profiles[g][1]['tip_land']:.2f} mm)")

    def spokes(g, rin, rout=None, n=6, width=6.0):
        info = profiles[g][1]
        rout = info["rf"] - 4.5 if rout is None else rout
        if rout - rin <= 8 or info["rf"] <= 24:
            return None
        pocket = circle(rout, n=96).difference(circle(rin))
        for i in range(n):
            pocket = pocket.difference(turn(box(0, -width / 2, info["ra"], width / 2), 360 / n * i + 30))
        return pocket

    def gear_solid(g, bore, thick=T, boss="front", cbore=None, feats=(), pockets=True):
        """A spur gear lying in z = 0..thick, with its bore, hub boss, lightening pockets and any pin hole or slot."""
        poly, info = profiles[g]
        hole, br_ = bore_shape(bore), bore_radius(bore)
        cuts = [hole] + list(feats)
        pocket = spokes(g, max(9.5, br_ + 4.0)) if pockets and not feats else None
        if pocket is not None:
            cuts.append(pocket)
        if info["rf"] - br_ < 1.2:
            problems.append(f"{g}: only {info['rf'] - br_:.2f} mm of material around the bore")
        parts = [(poly.difference(unary_union(cuts)), 0, thick)]
        rb = min(max(6.5, br_ + 2.0), info["rf"] - 0.3)
        if boss and rb > br_ + 1.0:
            parts.append((circle(rb).difference(hole), thick, thick + BOSS) if boss == "front" else
                         (circle(rb).difference(hole), -BOSS, 0))
        mesh = layers(*parts)
        if cbore:                                      # a recess for a bushing's head or a collar
            side, r, depth = cbore
            mesh = cut(mesh, [prism(circle(r), -1, depth) if side == "back" else prism(circle(r), thick - depth, thick + 1)])
        return mesh

    def gear_info(g):
        return {"teeth": L.Z[g], "module_mm": f"{mod[g]:.3f}", "profile_shift": f"{shift_x[g]:+.2f}",
                "layer": rows[g]["layer"] if g in rows else "on e3", "arbor": S.G[g]["arbor"]}

    def place_gear(g, frame, z0, note="", up=None, **kw):
        mesh = gear_solid(g, **kw)
        flip = kw.get("boss") == "back" or (kw.get("cbore") or ("",))[0] == "back"
        return one(f"gear_{g}_{L.Z[g]}t", moved(mesh, tr(0, 0, z0)), frame, "gear", up=up or ("-z" if flip else "+z"),
                   nozzle="0.2", note=note, **gear_info(g))

    HEXB, HEX2B = ("hex", HEX_BORE), ("hex", HEX2_BORE)
    slots = {}
    for pre, pl in (("ma", "Mars"), ("ju", "Jupiter"), ("sa", "Saturn")):
        o, d = S9o[pl][0] * k, S9o[pl][1] * k
        slots[pre + "6"] = slot(d - o - 0.8, d + o + 0.8, SLOT_W)
    slots["k2"] = slot(rk - moon_offset - 0.8, rk + moon_offset + 0.8, SLOT_W)

    # =======================================================================
    # 1. Behind the main plate, and the two gear layers just in front of it
    # =======================================================================
    zb = BACK[1]                                       # inner face of the back plate

    def pin_note(d):
        return f"2 mm pin hole at {d:.2f} mm"

    # ---- plain arbors: a hexagonal sleeve on a fixed pin
    def hex_sleeve(frame, z0, z1):
        length = round(z1 - z0, 1)
        name = f"sleeve_{length:g}mm".replace(".", "p")
        if name not in A.parts:
            define(name, prism(hexagon(HEX_AF).difference(circle(PIN_FREE / 2)), 0, length), "sleeve", up="lay",
                   note="print lying down")
        return put(name, frame, tr(0, 0, z0))

    for arbor, low, high in (("C", "c2", "c1"), ("L", "l2", "l1")):          # in front of the plate
        place_gear(low, arbor, ZL["F2"], bore=HEXB)
        place_gear(high, arbor, ZL["F1"], bore=HEXB)
        hex_sleeve(arbor, ZL["F2"], ZL["F1"] + T + BOSS)
        steel(3, MAIN[0], ZL["F1"] + T + BOSS, "fixed", fixed[arbor], f"arbor {arbor}, pressed into the main plate")
    # F and H: the eclipse train. On each the gear nearer the back plate is the second of the pair.
    for arbor, first, second in (("F", "f1", "f2"), ("H", "h1", "h2")):
        z1, z2 = ZL[rows[first]["layer"]], ZL[rows[second]["layer"]]
        place_gear(first, arbor, z1, bore=HEXB)
        place_gear(second, arbor, z2, bore=HEXB)
        hex_sleeve(arbor, z2, z1 + T + BOSS)
        if z1 - (z2 + T + BOSS) > 1:
            spacer("hex", arbor, z2 + T + BOSS + 0.1, z1 - 0.1)
        spacer("pin", "fixed", z1 + T + BOSS + 0.1, -0.1, fixed[arbor])
        if z2 - zb > 1:
            spacer("pin", "fixed", zb + 0.1, z2 - 0.1, fixed[arbor])
    # Pa: 76-year train, the 60 and 12 as one piece turning on the pin
    comp = layers((profiles["p2"][0].difference(circle(PIN_FREE / 2)), ZL["B4"], ZL["B4"] + T),
                  (circle(profiles["p2"][1]["rf"]).difference(circle(PIN_FREE / 2)), ZL["B4"] + T, ZL["B3"]),
                  (profiles["p1"][0].difference(unary_union([circle(PIN_FREE / 2), spokes("p1", 9.5)])), ZL["B3"], ZL["B3"] + T))
    one("gear_p1_p2_compound", comp, "Pa", "gear", up="-z", nozzle="0.2", teeth="60+12",
        module_mm=f"{mod['p1']:.3f}", profile_shift=f"{shift_x['p2']:+.2f} on p2", layer="B3+B4", arbor="Pa",
        note="turns directly on a 3 mm pin")
    spacer("pin", "fixed", ZL["B3"] + T + 0.1, -0.1, fixed["Pa"])
    spacer("pin", "fixed", zb + 0.1, ZL["B4"] - 0.1, fixed["Pa"])
    for arbor in ("F", "H", "Pa"):
        steel(3, BACK[0], MAIN[1], "fixed", fixed[arbor], f"arbor {arbor}, pressed into the main plate, through the back plate")

    # ---- arbors that cross the main plate: a stepped sleeve that turns in the plate itself
    def stepped(name, frame, sections, bore, up, note):
        parts = []
        for kind, size, z0, z1 in sections:
            shape = hexagon(size) if kind == "hex" else circle(size)
            parts.append((shape.difference(circle(bore)) if bore else shape, z0, z1))
        return one(name, layers(*parts), frame, "sleeve", up=up, note=note)

    journal = (MAIN[0] - 0.2, MAIN[1] + 0.2)
    place_gear("d2", "D", ZL["B2"], bore=HEXB)
    place_gear("d1", "D", ZL["F2"], bore=HEX2B, note="push fit on the thin end of its sleeve")
    stepped("sleeve_D", "D", [("round", 4.4, ZL["B2"] - 0.8, ZL["B2"] - 0.05), ("hex", HEX_AF, ZL["B2"] - 0.05, journal[0]),
                              ("round", 3.0, journal[0], journal[1]), ("hex", HEX2_AF, journal[1], ZL["F2"] + T + BOSS)],
            0, "+z", "solid; print standing on its head; turns in the main plate")
    spacer("hex", "D", ZL["B2"] + T + BOSS + 0.1, journal[0] - 0.1)
    place_gear("m3", "M", ZL["B4"], bore=HEXB)
    place_gear("m2", "M", ZL["B1"], bore=HEXB)
    place_gear("m1", "M", ZL["F2"], bore=HEX2B, note="push fit on the thin end of its sleeve")
    stepped("sleeve_M", "M", [("hex", HEX_AF, ZL["B4"], journal[0]), ("round", 3.0, journal[0], journal[1]),
                              ("hex", HEX2_AF, journal[1], ZL["F2"] + T + BOSS)], PIN_FREE / 2, "+z",
            "print standing; turns in the main plate and on a pin from the back plate")
    spacer("hex", "M", ZL["B4"] + T + BOSS + 0.1, ZL["B1"] - 0.1)
    spacer("pin", "fixed", zb + 0.1, ZL["B4"] - 0.1, fixed["M"])
    steel(3, BACK[0], ZL["F2"] + T + BOSS, "fixed", fixed["M"], "arbor M, pressed into the back plate")

    # ---- pointer arbors: the sleeve runs out through the back plate and carries a pointer. Each turns on a pin
    # from the main plate. The teeth of d2 pass 2.3 mm from the axis of i, so its pin is a 2 mm one, and what
    # keeps its sleeve back is a collar on the pin behind d2, not a spacer that reaches to the main plate.
    z_ptr = BACK[0] - 4.2                               # where the pointer sleeves end
    for arbor, gears in (("N", ("n1", "n2", "n3")), ("O", ("o1",)), ("Q", ("q1",)), ("G", ("g1", "g2")), ("I", ("i1",))):
        zs = sorted(ZL[rows[g]["layer"]] for g in gears)
        thin = arbor == "I"
        for g in gears:
            place_gear(g, arbor, ZL[rows[g]["layer"]], bore=HEXB)
        stepped(f"sleeve_{arbor}", arbor, [("round", 3.0, z_ptr, zs[0]), ("hex", HEX_AF, zs[0], zs[-1] + T + BOSS)],
                SLOT_W / 2 if thin else PIN_FREE / 2, "lay", "print lying down; the round end takes the pointer" +
                ("; turns on a 2 mm pin" if thin else ""))
        if zs[0] - zb > 1:
            spacer("tube", arbor, zb + 0.1, zs[0] - 0.1)
        if thin:
            spacer("collar2", "fixed", zs[-1] + T + BOSS + 0.1, zs[-1] + T + BOSS + 2.6, fixed[arbor])
        elif -(zs[-1] + T + BOSS) > 1:
            spacer("pin", "fixed", zs[-1] + T + BOSS + 0.1, -0.1, fixed[arbor])
        steel(2 if thin else 3, z_ptr, MAIN[1], "fixed", fixed[arbor], f"arbor {arbor}, pressed into the main plate")

    # ---- axis e: three bodies turning inside one another on one pin
    ze = {g: ZL[rows[g]["layer"]] for g in ("e1", "e2", "e3", "e4", "e5", "e6")}
    r_e6, r_e = 3.2, 5.0                                # outer radii of the two tubes
    e6_hex, e_hex = 5.5, 8.5
    hole = circle(PIN_FREE / 2)
    e1_piece = layers((hexagon(e6_hex).difference(hole), zb + 0.2, ze["e6"] + T + BOSS),
                      (circle(r_e6).difference(hole), ze["e6"] + T + BOSS, ze["e1"] - BOSS),
                      (circle(6.0).difference(hole), ze["e1"] - BOSS, ze["e1"]),
                      (profiles["e1"][0].difference(hole), ze["e1"], ze["e1"] + 4.8))
    one("gear_e1_32t_tube", e1_piece, "E6", "gear", up="-z", nozzle="0.2", note="e1 with the inner tube of axis e; "
        "e6 pushes onto its hexagonal end", **gear_info("e1"))
    hole = circle(r_e6 + RUN)
    e2_piece = layers((hexagon(e_hex).difference(hole), ze["e5"] - 0.2, ze["e5"] + T + BOSS),
                      (circle(r_e).difference(hole), ze["e5"] + T + BOSS, ze["e2"]),
                      (profiles["e2"][0].difference(hole), ze["e2"], ze["e2"] + T))
    one("gear_e2_32t_tube", e2_piece, "E", "gear", up="-z", nozzle="0.2", note="e2 with the outer tube of axis e; "
        "e5 pushes onto its hexagonal end", **gear_info("e2"))
    hole = circle(r_e + RUN)
    stud_af = 14.0
    e3_piece = layers((profiles["e3"][0].difference(unary_union([hole, shift(hexagon(stud_af + 0.1), kr, 0)])), ze["e3"], ze["e3"] + T),
                      (profiles["e4"][0].difference(hole), ze["e3"] + T, ze["e4"] + T),      # e4 runs down to e3: nothing overhangs
                      (circle(9).difference(hole), ze["e4"] + T, ze["e4"] + T + BOSS))
    one("gear_e3_e4_platform", e3_piece, "E3", "gear", nozzle="0.2", teeth="223+188",
        module_mm=f"{mod['e3']:.3f}", profile_shift="+0.00", layer="B4+B3", arbor="E3",
        note="the turning platform for the Moon's pin and slot; hexagonal socket for the k1/k2 stud")
    place_gear("e5", "E", ze["e5"], bore=("hex", e_hex + 0.05), note="push fit on the outer tube")
    place_gear("e6", "E6", ze["e6"], bore=("hex", e6_hex + 0.05), note="push fit on the inner tube; profile shifted to work "
               f"{cd_std - cd_k2e6:.2f} mm closer to k2 than standard")
    steel(3, BACK[0], MAIN[1], "fixed", fixed["E"], "axis e, pressed into the main plate, through the back plate")
    # the stud on e3 that carries k1 and, off-centre, k2
    stud = layers((hexagon(stud_af), ze["e3"] + 0.1, ze["e3"] + T), (circle(4.7), ZL["B5"] - 0.2, ze["e3"] + 0.1),
                  (circle(2.5, (moon_offset, 0)), zb + 0.2, ZL["B5"] - 0.2))
    one("stud_k1_k2", moved(stud, tr(kr, 0, 0)), "E3", "stud", up="-z", note="press and glue into e3; k1 on the wide step, "
        f"k2 on the narrow one, {moon_offset:.3f} mm off-center")
    A.mate("stud_k1_k2", "gear_e3_e4_platform")
    place_gear("k1", "K1", ZL["B5"], bore=("round", 4.7 + RUN), thick=4.8, boss=None, feats=[circle(SMALL_PIN / 2, (rk, 0))],
               note=pin_note(rk))
    place_gear("k2", "K2", ZL["B6"], bore=("round", 2.5 + RUN), boss=None, feats=[slots["k2"]],
               note=f"slot for k1's pin; profile shifted like e6 ({shift_x['k2']:+.2f})")
    steel(2, ZL["B6"], ZL["B5"] + 4.8, "K1", (rk, 0), "Moon pin, pressed into k1, runs in k2's slot")
    # behind e6 and k2 there is a layer more before the back plate: a ring on each keeps it in its place
    spacer("inner", "E6", zb + 0.3, ze["e6"] - 0.1)
    spacer("stud", "E3", zb + 0.3, ZL["B6"] - 0.1, (kr + moon_offset, 0))

    # ---- the Moon's arbor: a rod from b3 to the front
    rod_top = 164.0
    place_gear("b3", "B3", ZL["B1"], bore=("round", PIN_PRESS / 2), thick=4.8, boss=None, note="press and glue onto the Moon rod")
    steel(3, ZL["B1"], rod_top, "B3", (0, 0), "Moon rod, from b3 to the Moon cap")

    # =======================================================================
    # 2. The centre: fixed tube, main wheel, the nest of output tubes
    # =======================================================================
    fix_af, pocket_floor = 20.0, 1.0
    b1_bore = 6.0
    hole = circle(PIN_FREE / 2)
    fixed_tube = layers((hexagon(fix_af - 0.1).difference(hole), MAIN[0] + pocket_floor, MAIN[1]),
                        (circle(9).difference(hole), MAIN[1], ZL["F1"] - 0.2),
                        (circle(b1_bore).difference(hole), ZL["F1"] - 0.2, ZL["b1"] + T + 0.2),
                        (hexagon(10.0).difference(hole), ZL["b1"] + T + 0.2, ZL["s3"] - 0.8))
    one("fixed_tube", fixed_tube, "centre", "tube", note="glue into the main plate's hexagonal pocket; the main wheel "
        "turns on it; carries the fixed gears f51 and f49; the Moon rod runs through it")
    place_gear("f51", "centre", ZL["s1"], bore=("hex", 10.15), boss="back", note="does not turn: sits on the fixed tube")
    place_gear("f49", "centre", ZL["s2"], bore=("hex", 10.15), boss="back", note="does not turn: sits on the fixed tube")

    # main wheel b1 with b2, four spokes on the published directions
    info = profiles["b1"][1]
    hole = circle(b1_bore + RUN)
    pocket = circle(info["rf"] - 15, n=96).difference(circle(52))
    for ang in meta["spokes_deg"].values():
        pocket = pocket.difference(turn(box(0, -13, info["ra"], 13), ang))
    b1_pins = {n_: carried[n_] for n_ in ("ME1", "VE1", "DRE")}
    b1_pins["block"] = d_block
    pillars = [(n_.split()[0], (x, y)) for n_, x, y in meta["pillars"]]
    drill = [circle(PIN_PRESS / 2, p) for p in b1_pins.values()] + [circle(PIN_PRESS / 2, p) for _, p in pillars]
    b1_piece = layers((profiles["b2"][0].difference(hole), ZL["F1"], ZL["F1"] + T),
                      (circle(31).difference(hole), ZL["F1"] + T, ZL["b1"]),
                      (circle(info["rf"] - 1.0, n=192).difference(unary_union([hole, pocket] + drill)), ZL["b1"], ZL["b1"] + T - RIM),
                      (profiles["b1"][0].difference(unary_union([hole, pocket] + drill)), ZL["b1"] + T - RIM, ZL["b1"] + T))
    one("gear_b1_b2_main_wheel", b1_piece, "b1", "gear", up="-z", nozzle="0.2", teeth="223+64", module_mm=f"{mod['b1']:.3f}",
        profile_shift="+0.00", layer="b1+F1", arbor="B",
        note="main wheel with b2; its teeth are 2.4 mm thick (they only meet the crown gear a1); pin "
        "holes for the spoke arbors, the mean Sun block and 8 pillars")

    # the output tubes, innermost first; each is one piece with the thing that drives it
    # T2: the mean Sun. A bar from a block on spoke D turns it with the main wheel; its front end carries b0.
    ri, ro, top = TUBE["T2"]
    z2 = ZL["s3"] - 0.8
    bar_len = math.hypot(*d_block)
    arm = turn(unary_union([box(0, -3, bar_len, 3), circle(5, (bar_len, 0))]).difference(circle(PIN_PRESS / 2, (bar_len, 0))),
               meta["spokes_deg"]["D"])
    t2 = layers((unary_union([circle(6), arm]).difference(circle(ri)), z2, ZL["s3"] + T),
                (circle(6).difference(circle(ri)), ZL["s3"] + T, ZL["s3"] + T + BOSS),
                (circle(ro).difference(circle(ri)), ZL["s3"] + T + BOSS, 136.2),
                (hexagon(5.2).difference(circle(ri)), 136.2, top))
    one("tube_2_mean_sun", t2, "b1", "tube", note="innermost tube, with the bar that ties it to the main wheel; b0 pushes onto its "
        "hexagonal tip; the longest and hardest print")
    steel(3, ZL["b1"], ZL["s3"] + T, "b1", d_block, "mean Sun block, pressed into b1 (spoke D)")
    spacer("block", "b1", ZL["b1"] + T + 0.1, z2 - 0.1, d_block)
    # T3: dragon hand (lunar nodes), driven by dr4
    ri, ro, top = TUBE["T3"]
    hole = circle(ri)
    t3 = layers((profiles["dr4"][0].difference(unary_union([hole, spokes("dr4", 9.5)])), ZL["s4"], ZL["s4"] + T),
                (circle(7).difference(hole), ZL["s4"] + T, ZL["s4"] + T + BOSS), (circle(ro).difference(hole), ZL["s4"] + T + BOSS, top))
    one("gear_dr4_48t_tube_3", t3, "DRT", "gear", nozzle="0.2", note="dr4 with the tube of the dragon hand (lunar nodes)",
        **gear_info("dr4"))
    # T4, T5, T6: followers. A slotted arm on each tube; a pin on the planet's epicycle (or the Sun's crank) swings it.
    me_r, ve_r = math.hypot(*carried["ME2"]), math.hypot(*carried["VE2"])
    for tube, name, frame, lay, hub_r, lo, hi in (
            ("T4", "tube_4_mercury_follower", "MEF", "s5", 9.0, me_r - dM, me_r + dM),
            ("T5", "tube_5_venus_follower", "VEF", "s6", 10.5, ve_r - dV, ve_r + dV),
            ("T6", "tube_6_sun_follower", "SUF", "c1", 12.0, sun_r - sun_crank, sun_r + sun_crank)):
        ri, ro, top = TUBE[tube]
        hole = circle(ri)
        s0, s1 = lo - 0.7, hi + 0.5
        arm = unary_union([circle(hub_r), box(0, -4, s1 + 0.6, 4), circle(4, (s1 + 0.6, 0))]).difference(
            unary_union([hole, slot(s0, s1, SLOT_W)]))
        parts = [(arm, ZL[lay], ZL[lay] + T), (circle(hub_r).difference(hole), ZL[lay] + T, ZL[lay] + T + BOSS)]
        z_from = ZL[lay] + T + BOSS
        if tube == "T5":                               # a collar keeps it from sliding forward to the Strap
            parts.append((circle(8.8).difference(hole), z_from, STRAP[0] - 0.2))
            z_from = STRAP[0] - 0.2
        parts.append((circle(ro).difference(hole), z_from, top))
        one(name, layers(*parts), frame, "tube", note=f"slot {s0:.1f} to {s1:.1f} mm from the center for a 2 mm pin")
    # T7, T8, T9: Mars, Jupiter, Saturn, driven by ma7, ju7, sa7
    for tube, g, hub_r, z_hub in (("T7", "ma7", 13.0, ZL["c2"] + T + BOSS), ("T8", "ju7", 14.5, ZL["c3"] + T + BOSS),
                                  ("T9", "sa7", 15.5, CP[0] - 0.1)):
        ri, ro, top = TUBE[tube]
        hole = circle(ri)
        z0 = ZL[rows[g]["layer"]]
        piece = layers((profiles[g][0].difference(unary_union([hole, spokes(g, hub_r + 3)])), z0, z0 + T),
                       (circle(hub_r).difference(hole), z0 + T, z_hub), (circle(ro).difference(hole), z_hub, top))
        one(f"gear_{g}_{L.Z[g]}t_tube_{tube[1]}", piece, S.G[g]["arbor"], "gear", nozzle="0.2",
            note=f"{g} with the tube of the {PLANETS[g[:2]]} pointer", **gear_info(g))

    # =======================================================================
    # 3. On the main wheel, up to the Strap: Mercury, Venus, the nodes
    # =======================================================================
    zf = ZL["b1"] + T                                  # front face of the main wheel
    for arbor, g_low, g_high in (("ME1", "me2", "me3"), ("VE1", "ve2", "ve3")):
        place_gear(g_low, arbor, ZL["s1"], bore=HEXB)
        place_gear(g_high, arbor, ZL["s8"], bore=HEXB)
        hex_sleeve(arbor, ZL["s1"], ZL["s8"] + T + BOSS)
        spacer("hex", arbor, ZL["s1"] + T + BOSS + 0.1, ZL["s8"] - 0.1)
        spacer("washer", "b1", zf + 0.1, ZL["s1"] - 0.1, carried[arbor])
        spacer("collar", "b1", ZL["s9"], ZL["s9"] + 2.5, carried[arbor])
        steel(3, ZL["b1"], ZL["s9"] + 2.5, "b1", carried[arbor], f"arbor {arbor}, pressed into b1")
    place_gear("dr2", "DRE", ZL["s2"], bore=HEXB)
    place_gear("dr3", "DRE", ZL["s4"], bore=HEXB, boss=None, cbore=("front", 5.0, 2.0), note="recess for the arbor's collar")
    hex_sleeve("DRE", ZL["s2"], ZL["s4"] + 2.0)
    spacer("hex", "DRE", ZL["s2"] + T + BOSS + 0.1, ZL["s4"] - 0.1)
    spacer("pin", "b1", zf + 0.1, ZL["s2"] - 0.1, carried["DRE"])
    spacer("collar", "b1", ZL["s4"] + 2.1, ZL["s4"] + 3.9, carried["DRE"])
    steel(3, ZL["b1"], ZL["s4"] + 3.9, "b1", carried["DRE"], "arbor DRE, pressed into b1")

    # idlers and epicycles hang from the Strap on pins; each turns on a bushing pressed onto its pin
    def bushing(name, plate_frame, c, z_head, z_journal, z_plate, head_r=4.4):
        mesh = layers((circle(head_r).difference(circle(PIN_PRESS / 2)), z_head, z_journal),
                      (circle(3.0).difference(circle(PIN_PRESS / 2)), z_journal, z_plate - 0.1))
        return one(name, moved(mesh, tr(c[0], c[1], 0)), plate_frame, "bushing",
                   note="press onto its pin, head away from the plate; the gear turns on it")

    for arbor, g in (("MEI", "me4"), ("VEI", "ve4")):
        z0 = ZL["s8"]
        place_gear(g, arbor, z0, bore=("round", 3.0 + RUN), boss=None, cbore=("back", 4.7, 1.4), note="turns on a bushing; "
                   "recess for the bushing's head")
        bushing(f"bushing_{g}", "b1", carried[arbor], z0 + 0.05, z0 + 1.3, STRAP[0])
        spacer("bush", "b1", z0 + T + 0.1, STRAP[0] - 0.1, carried[arbor])
        steel(3, z0 + 0.2, STRAP[1], "b1", carried[arbor], f"arbor {arbor}, pressed into the Strap")
    z_disk = (ZL["s7"] + 0.2, ZL["s8"] - 0.3)
    for arbor, g, name, disk_r, dist, head, z_pin in (("ME2", "me5", "mercury", dM + 3.0, dM, 1.4, ZL["s5"] + 0.2),
                                                      ("VE2", "r1", "venus", dV + 2.6, dV, 0.85, ZL["s6"] + 0.2)):
        hole = circle(3.0 + RUN)
        piece = layers((circle(disk_r, n=96).difference(unary_union([hole, circle(SMALL_PIN / 2, (dist, 0))])), z_disk[0], z_disk[1]),
                       (profiles[g][0].difference(hole), z_disk[1], ZL["s8"] + T),
                       (circle(6.5).difference(hole), ZL["s8"] + T, ZL["s8"] + T + BOSS))
        one(f"gear_{g}_{L.Z[g]}t_{name}_epicycle", piece, arbor, "gear", nozzle="0.2",
            note=f"{g} on its pin disk, one piece; 2 mm pin hole at {dist:.2f} mm; turns on a bushing", **gear_info(g))
        bushing(f"bushing_{g}", "b1", carried[arbor], z_disk[0] - 0.1 - head, z_disk[0] - 0.1, STRAP[0])
        spacer("bush", "b1", ZL["s8"] + T + BOSS + 0.1, STRAP[0] - 0.1, carried[arbor])
        steel(3, z_disk[0] - head, STRAP[1], "b1", carried[arbor], f"arbor {arbor}, pressed into the Strap")
        steel(2, z_pin, z_disk[1], arbor, (dist, 0), f"{name.capitalize()} pin, pressed into its disk, runs in the follower's slot")

    # the Strap and its four short pillars
    sdir = meta["strap_direction_deg"]
    half_len, half_w = max(abs(p[0] * math.cos(math.radians(sdir)) + p[1] * math.sin(math.radians(sdir)))
                           for n_, p in pillars if n_ == "short") + 6.0, L.STRAP_HALF * k
    hung = [carried[n_] for n_ in ("MEI", "ME2", "VEI", "VE2")]
    short = [p for n_, p in pillars if n_ == "short"]
    long_ = [p for n_, p in pillars if n_ == "long"]
    strap2d = unary_union([turn(box(-half_len, -half_w, half_len, half_w), sdir)] + [circle(8, p) for p in hung + short])
    strap2d = strap2d.difference(unary_union([circle(TUBE["T5"][1] + RUN)] + [circle(PIN_PRESS / 2, p) for p in hung + short]))
    one("strap", prism(strap2d, *STRAP), "b1", "plate", note="carried by the main wheel on 4 short pillars; press-fit holes for "
        "the pins of the Mercury and Venus idlers and epicycles")
    for i, p in enumerate(short):
        steel(3, ZL["b1"], STRAP[1], "b1", p, "short pillar, b1 to the Strap")
        spacer("pillar", "b1", zf + 0.1, STRAP[0] - 0.1, p)

    # =======================================================================
    # 4. On the Circular Plate: true Sun, Mars, Jupiter, Saturn
    # =======================================================================
    zc = CP[0]
    f56_boss = profiles["f56"][1]["ra"] + 0.5
    cj = (CP[0] - 0.15, CP[1] + 0.15)                   # journal of a sleeve that crosses the Circular Plate
    # X52: x52 in front, sa3 behind
    place_gear("x52", "X52", ZL["p1"], bore=HEX2B, note="push fit on the thin end of its sleeve")
    place_gear("sa3", "X52", ZL["c5"], bore=HEXB)
    stepped("sleeve_X52", "X52", [("round", 4.4, ZL["c5"] - 0.8, ZL["c5"] - 0.05), ("hex", HEX_AF, ZL["c5"] - 0.05, cj[0]),
                                  ("round", 3.0, cj[0], cj[1]), ("hex", HEX2_AF, cj[1], ZL["p1"] + T)], 0, "+z",
            "solid; print standing on its head; turns in the Circular Plate")
    # X64: x64 in front, ju3 and ma3 behind
    place_gear("x64", "X64", ZL["p1"], bore=HEX2B, note="push fit on the thin end of its sleeve")
    place_gear("ju3", "X64", ZL["c5"], bore=HEXB)
    place_gear("ma3", "X64", ZL["c3"], bore=HEXB)
    stepped("sleeve_X64", "X64", [("round", 4.4, ZL["c3"] - 0.8, ZL["c3"] - 0.05), ("hex", HEX_AF, ZL["c3"] - 0.05, cj[0]),
                                  ("round", 3.0, cj[0], cj[1]), ("hex", HEX2_AF, cj[1], ZL["p1"] + T)], 0, "+z",
            "solid; print standing on its head; turns in the Circular Plate")
    spacer("hex", "X64", ZL["c3"] + T + BOSS + 0.1, ZL["c5"] - 0.1)
    # SUE: su3 in front; behind, a crank whose pin drives the true Sun follower
    place_gear("su3", "SUE", ZL["p1"], bore=HEX2B, note="push fit on the thin end of its sleeve; keeps a fixed direction")
    stepped("sleeve_SUE", "SUE", [("hex", HEX_AF, ZL["c3"] - 1.0, cj[0]), ("round", 3.0, cj[0], cj[1]),
                                  ("hex", HEX2_AF, cj[1], ZL["p1"] + T)], 0, "+z", "solid; print standing; turns in the Circular Plate")
    crank = layers((circle(6.5).difference(circle(SMALL_PIN / 2, (sun_crank, 0))), ZL["c2"], ZL["c2"] + T),
                   (circle(5.5).difference(hexagon(HEX_AF + 0.05)), ZL["c2"] + T, ZL["c3"] + T))
    one("sun_crank", crank, "SUE", "crank", note=f"push fit on the back end of the SUE sleeve; 2 mm pin {sun_crank:.2f} mm off-center "
        "(the Sun's eccentricity, 1/24)")
    A.mate("sun_crank", "sleeve_SUE")
    spacer("hex", "SUE", ZL["c3"] + T + 0.1, cj[0] - 0.1)
    steel(2, ZL["c1"] + 0.2, ZL["c2"] + T, "SUE", (sun_crank, 0), "true Sun pin, pressed into the crank, runs in the follower's slot")
    # idlers
    for arbor, g, head in (("MAI", "ma4", 0.7), ("JUI", "ju4", 1.3), ("SAI", "sa4", 1.3)):
        z0 = ZL[rows[g]["layer"]]
        place_gear(g, arbor, z0, bore=("round", 3.0 + RUN), note="turns on a bushing")
        bushing(f"bushing_{g}", "b1", carried[arbor], z0 - 0.1 - head, z0 - 0.1, zc)
        if zc - (z0 + T + BOSS) > 1:
            spacer("bush", "b1", z0 + T + BOSS + 0.1, zc - 0.1, carried[arbor])
        steel(3, z0 - head, CP[1], "b1", carried[arbor], f"arbor {arbor}, pressed into the Circular Plate")
    # pin-and-slot pairs: a stepped stud on the plate carries the pin gear near the plate and the slot gear beyond it
    cp_holes = []
    for pre, pl in (("ma", "Mars"), ("ju", "Jupiter"), ("sa", "Saturn")):
        P5, P6 = np.array(carried[pre.upper() + "5"]), np.array(carried[pre.upper() + "6"])
        off = float(np.linalg.norm(P5 - P6))
        u = (P5 - P6) / off
        z5, z6 = ZL[rows[pre + "5"]["layer"]], ZL[rows[pre + "6"]["layer"]]
        r1 = max(6.5, 3.0 + off + 0.3)
        d = pin_d[pre + "5"]
        key = tuple(P5 + 3.5 * u) if off < 6 else tuple(P5)            # a second pin stops the stud turning
        key_d = SMALL_PIN if off < 6 else PIN_PRESS
        drill = unary_union([circle(PIN_PRESS / 2, tuple(P6)), circle(key_d / 2, key)])
        shoulder = max(r1 + 2.0, 8.5)
        stud = layers((circle(3.0, tuple(P6)).difference(drill), z6 - 0.4, z5 - 0.1),
                      (circle(r1, tuple(P5)).difference(drill), z5 - 0.1, z5 + T + 0.2),
                      (circle(shoulder, tuple(P5)).difference(drill), z5 + T + 0.2, zc))
        one(f"stud_{pl.lower()}", stud, "b1", "stud", up="-z",
            note=f"on the Circular Plate, held by a 3 mm pin and a second pin ({key_d:g} mm) that stops it turning; "
            f"pin gear on the wide step, slot gear on the narrow one, {off:.2f} mm off-center")
        place_gear(pre + "5", pre.upper() + "5", z5, bore=("round", r1 + RUN), boss=None, feats=[circle(SMALL_PIN / 2, (d, 0))],
                   note=pin_note(d))
        place_gear(pre + "6", pre.upper() + "6", z6, bore=("round", 3.0 + RUN), boss=None, feats=[slots[pre + "6"]],
                   note="slot for the pin gear's pin")
        if z5 - (z6 + T) > 1.5:
            spacer("bush", "b1", z6 + T + 0.1, z5 - 0.2, tuple(P6))
        spacer("collar", "b1", z6 - 2.6, z6 - 0.5, tuple(P6))
        steel(3, z6 - 2.6, CP[1], "b1", tuple(P6), f"{pl} stud, pressed into the Circular Plate")
        steel(key_d, z5 + 0.5, CP[1], "b1", key, f"{pl} stud, second pin")
        steel(2, z6 + 0.2, z5 + T, pre.upper() + "5", (d, 0), f"{pl} pin, pressed into {pre}5, runs in {pre}6's slot")
        cp_holes += [circle(PIN_PRESS / 2, tuple(P6)), circle(key_d / 2, key)]
    # the plate and its four long pillars
    cp2d = circle(L.R_CP * k, n=144).difference(unary_union(
        [circle(f56_boss + RUN, n=96)] + [circle(3.0 + RUN, carried[n_]) for n_ in ("X52", "X64", "SUE")] +
        [circle(PIN_PRESS / 2, carried[n_]) for n_ in ("MAI", "JUI", "SAI")] + [circle(PIN_PRESS / 2, p) for p in long_] + cp_holes))
    one("circular_plate", prism(cp2d, *CP), "b1", "plate", note="carried by the main wheel on 4 long pillars; turns on the hub of "
        "the fixed gear f56")
    for p in long_:
        steel(3, ZL["b1"], CP[1], "b1", p, "long pillar, b1 to the Circular Plate")
        spacer("pillar", "b1", zf + 0.1, CP[0] - 0.1, p)
    # f56: fixed to the back of the front plate; its hub is the front bearing of everything the main wheel carries
    f56_bore = TUBE["T9"][1] + RUN
    f56_screws = [pol(20.5, 45 + 90 * i) for i in range(4)]
    hole = circle(f56_bore)
    f56 = layers((circle(f56_boss, n=96).difference(hole), CP[0] + 0.15, ZL["p1"]),
                 (profiles["f56"][0].difference(hole), ZL["p1"], ZL["p1"] + T),
                 (circle(23).difference(hole), ZL["p1"] + T, FRONT[0]), (circle(16).difference(hole), FRONT[0], FRONT[1]))
    f56 = cut(f56, [prism(circle(1.3, p, 16), ZL["p1"] + 0.6, FRONT[1]) for p in f56_screws])
    one("gear_f56_56t_hub", f56, "centre", "gear", nozzle="0.2", note="does not turn: screwed to the back of the front "
        "plate with 4 screws; the Circular Plate turns on its hub; the Saturn tube runs in its bore", **gear_info("f56"))
    screws(4, "f56 to the front plate")

    # =======================================================================
    # 5. Crank: crown gear a1, shaft, bearing block, handle
    # =======================================================================
    b1i = profiles["b1"][1]
    x_face = b1i["ra"] + 0.27                           # a1's toothed face stands this far from the centre line
    tooth_h = x_face - (b1i["rf"] + 0.27)
    crank_x = x_face
    ra1 = L.Z["a1"] * mod["a1"] / 2
    # a1's teeth are as wide as b1's teeth are thick. Inside them a wall, which b1 never reaches, braces their inner ends.
    rin_a, rout_a = ra1 - RIM / 2 - 2.0, ra1 + RIM / 2 + 0.3
    wedge = [(0, 0)] + [pol(b1i["ra"] + 2, deg) for deg in np.linspace(-180 / L.Z["b1"] * 1.02, 180 / L.Z["b1"] * 1.02, 5)]
    tooth = profiles["b1"][0].intersection(Polygon(wedge)).difference(circle(b1i["rf"] - 0.05, n=720)).buffer(CROWN_GAP, join_style=2)
    tooth_solid = prism(tooth, ZL["b1"] + T - RIM - 0.25, ZL["b1"] + T + 0.2)
    a1_at = ry(-math.pi / 2)                            # a1's own coordinates (axis z, teeth toward +z) to the crank frame's
    ratio = L.Z["b1"] / L.Z["a1"]

    def tooth_pose(u):                                 # b1 turned clockwise by u, seen from a1 as it turns with it
        return np.linalg.inv(tr(x_face, 0, z_a1) @ rx(-u * ratio) @ ry(-math.pi / 2)) @ rz(-u)
    span = math.radians(40) / ratio
    sweep = swept(tooth_solid, tooth_pose, np.linspace(-span, span, 81))
    spaces = manifold3d.Manifold.batch_boolean([sweep.rotate((0.0, 0.0, 360.0 / L.Z["a1"] * i)) for i in range(L.Z["a1"])],
                                               manifold3d.OpType.Add)
    blank = to_manifold(prism(ring(rout_a, rin_a, n=192), -EPS, tooth_h))
    shaft_af = 6.9
    disc = prism(circle(rout_a, n=192).difference(hexagon(shaft_af + 0.05)), -6.0, 0)
    crown = blank - spaces
    # rebuilt from its own triangles and simplified: the sweep leaves slivers, a third of the triangles carry the same shape
    a1_mesh = from_manifold(to_manifold(from_manifold(to_manifold(disc) + crown)).simplify(0.003))
    a1_teeth = []
    for h in (0.3, tooth_h / 2, tooth_h - 0.3):         # tooth thickness at the pitch circle: root, middle, tip
        section = unary_union([Polygon(p).buffer(0) for p in crown.slice(h).to_polygons() if len(p) > 2])
        a1_teeth.append(section.intersection(circle(ra1, n=1440).exterior).length / L.Z["a1"])
    if a1_teeth[1] < 1.2:
        problems.append(f"a1: teeth only {a1_teeth[1]:.2f} mm thick at mid-height")
    one("gear_a1_48t_crown", moved(a1_mesh, a1_at), "A", "gear", up="-x", nozzle="0.2", teeth=48, module_mm=f"{mod['a1']:.3f}",
        profile_shift="cut by b1", layer="beside b1", arbor="A", note="crown gear: each tooth space is the path of one b1 tooth; "
        f"teeth {a1_teeth[0]:.1f} mm thick at the root, {a1_teeth[2]:.1f} mm at the tip; push fit on the crank shaft; print teeth up")
    block_x = (x_face + 6.6, meta["back_plate"][0] - 0.4)       # the bearing block ends just inside the plates' edge
    shaft_r = 4.0
    shaft_mesh = layers((hexagon(shaft_af), 0, 6.0), (circle(shaft_r), 6.0, block_x[1] - x_face + 0.8),
                        (hexagon(shaft_af), block_x[1] - x_face + 0.8, block_x[1] - x_face + 8.8))
    shaft_at = ry(math.pi / 2)                          # shaft coordinates (axis z) to the crank frame's (axis x, pointing out)
    one("crank_shaft", moved(shaft_mesh, shaft_at), "A", "crank", up="lay", note="print lying down; a1 on the inner hexagon, the handle on "
        "the outer one")
    A.mate("crank_shaft", "gear_a1_48t_crown")
    block = prism(box(block_x[0], -12, block_x[1], 12), MAIN[1], 55.0)
    block = cut(block, [moved(prism(circle(shaft_r + RUN), 100, 170), tr(0, 0, z_a1) @ ry(math.pi / 2))] +
                [prism(circle(1.3, (x, 0), 16), MAIN[1] - 1, MAIN[1] + 12) for x in (block_x[0] + 7, block_x[1] - 7)])
    one("crank_block", block, "fixed", "frame", up="+x", note="bearing for the crank shaft; 2 screws from behind the main plate")
    block_screws = [(block_x[0] + 7, 0.0), (block_x[1] - 7, 0.0)]
    screws(2, "crank block to the main plate")
    hx = block_x[1] - x_face + 1.0                      # along the shaft
    handle2d = unary_union([circle(8), bar((0, 0), (42, 0), 12)]).difference(unary_union([hexagon(shaft_af + 0.05)]))
    handle = union([prism(handle2d, hx, hx + 6.0), prism(circle(5, (42, 0)), hx + 6.0 - EPS, hx + 30.0)])
    one("crank_handle", moved(handle, shaft_at), "A", "crank", up="+x", note="push fit on the shaft's outer hexagon")
    A.mate("crank_shaft", "crank_handle")

    # =======================================================================
    # 6. Front: pointers, Moon cap with the phase ball
    # =======================================================================
    z_ptr0 = FRONT[1] + 1.5
    names = [("T9", "SAO", "SATURN", 112.0), ("T8", "JUO", "JUPITER", 109.0), ("T7", "MAO", "MARS", 106.0), ("T6", "SUF", "SUN", 121.0),
             ("T5", "VEF", "VENUS", 103.0), ("T4", "MEF", "MERCURY", 100.0), ("T3", "DRT", "NODE", 95.0)]
    for i, (tube, frame, word, tip) in enumerate(names):
        ro = TUBE[tube][1]
        z0 = z_ptr0 + 3.7 * i
        assert abs(z0 + 3.4 - TUBE[tube][2]) < 1e-6
        arm = unary_union([box(0, -3.5, tip - 8, 3.5), Polygon([(tip - 8, -3.5), (tip, 0), (tip - 8, 3.5)])])
        if word == "NODE":
            arm = unary_union([arm, turn(arm, 180)])
        collar = circle(ro + 3.5)
        plan = unary_union([arm, collar]).difference(unary_union([circle(ro), box(-ro - 5, -0.4, -ro + 1, 0.4)]))
        letters = shift(text(word, 4.0), ro + 7, -2.0)
        mesh = layers((plan, z0, z0 + 1.4), (plan.difference(letters), z0 + 1.4, z0 + 2.0),
                      (collar.difference(unary_union([circle(ro), box(-ro - 5, -0.4, -ro + 1, 0.4)])), z0 + 2.0, z0 + 3.4))
        nm = one(f"pointer_{word.lower()}", mesh, frame, "pointer", note="split collar grips its tube by friction; set by hand")
        A.mate(nm, next(n_ for n_ in A.parts if f"tube_{tube[1]}" in n_))
    # b0 on the tip of the mean Sun tube, mp1 in the Moon cap
    r_b = L.Z["b0"] * mod["b0"] / 2
    b0, _ = bevel_gear(L.Z["b0"], mod["b0"], 3.5, 2.0, 5.0, 2.0)
    b0 = cut(b0, [prism(hexagon(5.25), -10, 10)])
    one("gear_b0_20t_bevel", moved(b0, tr(0, 0, z_apex - r_b)), "b1", "gear", nozzle="0.2", teeth=20, module_mm=f"{mod['b0']:.3f}",
        profile_shift="bevel", layer="front", arbor="B", note="mean Sun gear; push fit on the hexagonal tip of tube 2")
    A.mate("gear_b0_20t_bevel", "tube_2_mean_sun")
    mp1, _ = bevel_gear(L.Z["mp1"], mod["mp1"], 3.5, PIN_PRESS / 2, 4.5, 3.0)
    one("gear_mp1_20t_bevel", mp1, "PHB", "gear", nozzle="0.2", teeth=20, module_mm=f"{mod['mp1']:.3f}",
        profile_shift="bevel", layer="front", arbor="PHB", note="Moon-phase gear; press onto the 3 mm pin that carries the ball")
    A.mate("gear_b0_20t_bevel", "gear_mp1_20t_bevel")
    ball_x = 27.0
    ball = from_manifold(manifold3d.Manifold.sphere(5.5, 48) - to_manifold(prism(circle(PIN_PRESS / 2, n=24), -7, 7)) -
                         to_manifold(prism(circle(7), 4.0, 7)))             # a flat to print on, facing the gear
    ball_at = tr(0, 0, -(ball_x - r_b))                # in mp1's frame the shaft runs along -z (outward)
    one("moon_ball", moved(ball, ball_at), "PHB", "ball", up="-z", note="paint one half dark; press onto the outer end of the phase pin, "
        "flat toward the gear")
    steel(3, -(ball_x + 4.0 - r_b), 1.0, "PHB", (0, 0), "Moon-phase pin: mp1, the cap's bearing, the ball")
    # cap: a flat piece standing on edge. Profile in (x, z), 8 mm thick in y.
    zc0, zc1 = TUBE["T2"][2] + 0.4, 166.0
    cap_profile = unary_union([box(-4.5, zc0, 4.5, zc1), box(-4.5, 161.0, 21.0, zc1), box(15.0, 144.2, 20.0, zc1),
                               Polygon([(20.0, zc1), (34.0, zc1), (108.0, 141.0), (108.0, 139.0), (34.0, 162.0), (20.0, 162.0)])])
    cap_xz = to_manifold(moved(prism(cap_profile, -4.0, 4.0), np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])))
    cap = from_manifold(cap_xz - to_manifold(prism(circle(PIN_PRESS / 2, n=24), zc0 - 1, rod_top)) -
                        to_manifold(moved(prism(circle(PIN_FREE / 2, n=24), 10, 25), tr(0, 0, z_apex) @ ry(math.pi / 2))))
    one("moon_cap", cap, "B3", "pointer", up="lay", note="Moon pointer and phase housing in one piece; press onto the Moon rod; "
        "print lying on its side")

    # =======================================================================
    # 7. Plates, dials, posts
    # =======================================================================
    rm, rs = meta["dials"]["metonic"], meta["dials"]["saros"]
    N, G = fixed["N"], fixed["G"]
    half_w, bot, top = meta["back_plate"]

    # ---- back dials: spiral grooves, cells, sub-dials (all on the outer face of the back plate)
    def spiral_dial(arbor, centre, rin, rout, turns, cells, start_deg):
        p = (rout - rin) / turns
        sgn = 1.0 if M.angle(arbor, 1.0) > M.angle(arbor, 0.0) else -1.0

        def at(s, r_extra=0.0):
            ang = math.radians(start_deg) + sgn * s
            r = rin + p * s / TAU + r_extra
            # to a millionth of a mm: the two spirals end on one line, and their last marks must lie on it exactly
            return round(centre[0] + r * math.cos(ang), 6), round(centre[1] + r * math.sin(ang), 6)
        groove = LineString([at(s) for s in np.linspace(0, TAU * turns, 90 * turns + 1)]).buffer(1.2)
        marks, glyphs = [], []
        ds = TAU * turns / cells
        for i in range(cells + 1):
            marks.append(LineString([at(i * ds, 2.2), at(i * ds, p - 2.2)]).buffer(0.3))
        # the scale lies along the outer side of the groove: the ground it covers, and the ground inside the first turn
        edge = [at(s, p) for s in np.linspace(TAU * (turns - 1), TAU * turns, 181)]
        inside = Polygon([at(s) for s in np.linspace(0, TAU, 181)])
        return {"p": p, "sgn": sgn, "at": at, "ds": ds, "groove": groove, "marks": marks, "glyphs": glyphs, "rin": rin, "rout": rout,
                "turns": turns, "centre": centre, "arbor": arbor, "start": math.radians(start_deg), "cells": cells,
                "scale": Polygon(edge).difference(inside), "inside": inside}

    def label(s, height, where, up_deg):
        """Lettering for the back dials: reads correctly from behind, top toward up_deg (a direction in the machine's own
        coordinates, seen from the front)."""
        shape = text(s, height)
        x0, y0, x1, y1 = shape.bounds
        shape = shift(shape, -(x0 + x1) / 2, -(y0 + y1) / 2)
        shape = turn(shape, (180 - up_deg) - 90)          # the same direction as seen from behind
        return mirror_x(shift(shape, -where[0], where[1]))

    def cell_label(dial, i, s, frac, height=3.4):
        mid = (i - 0.5) * dial["ds"]
        where = dial["at"](mid, dial["p"] * frac)
        up = math.degrees(math.atan2(where[1] - dial["centre"][1], where[0] - dial["centre"][0]))
        return label(s, height, where, up)

    metonic = spiral_dial("N", N, rm[0], rm[1], 5, 235, meta["dial_start_deg"]["metonic"])
    saros = spiral_dial("G", G, rs[0], rs[1], 4, 223, meta["dial_start_deg"]["saros"])
    # the two scales end back to back on the centre line, where they share an edge; they must share no ground
    shared = metonic["scale"].intersection(saros["scale"]).area
    if shared > 0.01:
        problems.append(f"the scales of the two spiral dials overlap ({shared:.0f} mm2)")
    for dial in (metonic, saros):
        for i in range(1, dial["cells"] + 1):
            if i == 1 or i % 5 == 0:
                dial["glyphs"].append(cell_label(dial, i, str(i), 0.72))
    for cell, moon, sun in EM.cells:                    # the 49 eclipse months: Σ for the Moon, Η for the Sun
        mark = ("Σ" if moon != "-" else "") + ("Η" if sun != "-" else "")
        saros["glyphs"].append(cell_label(saros, cell, mark, 0.34, 3.6))
    sub_art = []
    sub_r = meta["subdial_radius"]
    for arbor, parts_, labels, dial in (("O", 4, "1234", metonic), ("Q", 4, "1234", metonic), ("I", 3, ["0", "8", "16"], saros)):
        c = fixed[arbor]
        sub_art.append(ring(sub_r, sub_r - 0.6, c, 72))
        if not dial["inside"].difference(dial["groove"]).contains(circle(sub_r + 1.0, c)):
            problems.append(f"the small dial on {arbor} does not fit inside the first turn of its spiral")
        # the numbers run the way the pointer turns: the games pointer one way, the other two the opposite way
        sgn = 1.0 if M.angle(arbor, 1.0) > M.angle(arbor, 0.0) else -1.0
        for i in range(parts_):
            deg = 90 + sgn * 360 / parts_ * i
            sub_art.append(LineString([
                (c[0] + 6 * math.cos(math.radians(deg)), c[1] + 6 * math.sin(math.radians(deg))),
                (c[0] + sub_r * math.cos(math.radians(deg)), c[1] + sub_r * math.sin(math.radians(deg)))
            ]).buffer(0.3))
            mid = math.radians(deg + sgn * 180 / parts_)
            where = (c[0] + (sub_r - 4.5) * math.cos(mid), c[1] + (sub_r - 4.5) * math.sin(mid))
            sub_art.append(label(labels[i], 3.2, where, 90))
    back_deep = unary_union([metonic["groove"], saros["groove"]])
    back_fine = unary_union(metonic["marks"] + saros["marks"] + metonic["glyphs"] + saros["glyphs"] + sub_art).difference(
        back_deep.buffer(0.4))

    # ---- holes
    post_r = 5.0
    back_arbors = [n_ for n_ in fixed if n_ not in ("FIX", "DRT", "MAO", "JUO", "SAO", "E3", "E6", "B3", "B")]
    seam_avoid = [(fixed[n_], 5.0) for n_ in back_arbors] + [((0.0, 0.0), 14.0)]

    def best_seam(axis, lo, hi):
        best = (-1, 0)
        for c in np.arange(lo, hi, 0.5):
            dmin = min(abs(c - p[axis]) - r for p, r in seam_avoid)
            if dmin > best[0]:
                best = (dmin, float(c))
        return best[1]
    sx = best_seam(0, -35, 35)
    hgt = top - bot
    sy1 = best_seam(1, bot + hgt / 3 - 30, bot + hgt / 3 + 30)
    sy2 = best_seam(1, bot + 2 * hgt / 3 - 30, bot + 2 * hgt / 3 + 30)
    xcuts, ycuts = [-half_w, sx, half_w], [bot, sy1, sy2, top]
    px = half_w - 8.0
    back_posts = [(sgn * px, y) for sgn in (-1, 1) for y in
                  (bot + 8, (bot + sy1) / 2, (sy1 + sy2) / 2 + 50, (sy1 + sy2) / 2 - 50, (sy2 + top) / 2, top - 8)]
    front_posts = [(sx_ * 140.0, sy_ * 140.0) for sx_ in (-1, 1) for sy_ in (-1, 1)]

    # straps that tie neighbouring tiles: found by looking for free spots along the seams
    def strap_sites(seam_x, seam_ys, blockers, xr, yr):
        sites = []
        cands = [((seam_x, y), 90.0) for y in np.arange(yr[0] + 16, yr[1] - 15, 8.0)]
        for sy_ in seam_ys:
            cands += [((x, sy_), 0.0) for x in np.arange(xr[0] + 16, xr[1] - 15, 8.0)]
        for c, rot in cands:
            if any(abs(c[1] - sy_) < 22 for sy_ in seam_ys) and rot == 90.0:
                continue
            if rot == 0.0 and abs(c[0] - seam_x) < 22:
                continue
            if any(math.hypot(c[0] - p[0], c[1] - p[1]) < r + 17.5 for p, r in blockers):
                continue
            if any(math.hypot(c[0] - s_[0][0], c[1] - s_[0][1]) < 60 for s_ in sites):
                continue
            sites.append((c, rot))
        return sites

    def tips(layer_names, extra=0.0):
        out = []
        for r in rows.values():
            if r["zone"] == "behind b1" and r["layer"] in layer_names:
                out.append((fixed[r["arbor"]], float(r["tip_radius_printed_mm"]) + extra))
        return out
    arbor_block = [(fixed[n_], 5.0) for n_ in back_arbors]
    post_block = [(p, post_r + 1) for p in back_posts]
    k_sweep = [(fixed["E"], kr + moon_offset + profiles["k2"][1]["ra"])]
    main_back_sites = strap_sites(sx, (sy1, sy2), tips(("B1",)) + arbor_block + post_block + [((0.0, 0.0), 19.0)] +
                                  [(p, 8.0) for p in front_posts] + [(p, 6.0) for p in block_screws], (-half_w, half_w), (bot, top))
    back_sites = strap_sites(sx, (sy1, sy2), tips(("B6", "B7")) + arbor_block + post_block + k_sweep, (-half_w, half_w), (bot, top))
    strap2 = box(-14, -8, 14, 8).difference(unary_union([circle(1.7, (-8, 0), 16), circle(1.7, (8, 0), 16)]))
    define("plate_strap", prism(strap2, 0, 3.0), "frame", note="ties two tiles together across a seam with 2 screws")

    def strap_holes(sites):
        out = []
        for c, rot in sites:
            for dx in (-8, 8):
                out.append((c[0] + dx * math.cos(math.radians(rot + 90)), c[1] + dx * math.sin(math.radians(rot + 90))))
        return out

    def place_straps(sites, z0):
        for c, rot in sites:
            put("plate_strap", "fixed", tr(c[0], c[1], z0) @ rz(math.radians(rot + 90)))
        screws(2 * len(sites), "plate straps", "M3 x 6 screw")

    def tiles(name, outline, z0, z1, xs, ys, through, engrave_deep=None, engrave_fine=None, pockets=(), face="top", note=""):
        """Cut a plate into bed-sized tiles. `through` are holes; engraving is cut into the `face` (top = +z)."""
        solid2d = outline.difference(unary_union(through))
        for i in range(len(xs) - 1):
            for j in range(len(ys) - 1):
                cell = box(xs[i] + 0.1, ys[j] + 0.1, xs[i + 1] - 0.1, ys[j + 1] - 0.1)
                base = solid2d.intersection(cell)
                steps = [(base, z0, z1)]
                for art, depth in ((engrave_fine, 0.6), (engrave_deep, 1.2)) + tuple(pockets):
                    if art is None:
                        continue
                    art_here = art.intersection(cell)
                    if art_here.is_empty:
                        continue
                    steps = engrave(steps, art_here, z1 - depth if face == "top" else z0 + depth, face)
                steps = [s_ for s_ in steps if not s_[0].is_empty]
                one(f"{name}_r{j + 1}_c{i + 1}", layers(*steps), "fixed", "plate", up="+z" if face == "top" else "-z", note=note)

    plate2d = box(-half_w, bot, half_w, top)
    # main plate
    press = [circle(PIN_PRESS / 2, fixed[n_]) for n_ in ("C", "L", "E", "F", "G", "H", "N", "O", "Pa", "Q")] + \
        [circle(SMALL_PIN / 2, fixed["I"])]
    main_through = press + [circle(3.0 + RUN + 0.05, fixed[n_]) for n_ in ("D", "M")] + [circle(PIN_FREE / 2 + 0.1)] + \
        [circle(1.7, p, 16) for p in back_posts + front_posts + block_screws] + [circle(1.3, p, 16) for p in strap_holes(main_back_sites)]
    tiles("main_plate", plate2d, MAIN[0], MAIN[1], xcuts, ycuts, main_through, pockets=((hexagon(fix_af), MAIN[1] - pocket_floor),),
          note="pin holes for every arbor behind the main wheel; hexagonal pocket for the fixed tube")
    place_straps(main_back_sites, MAIN[0] - 3.0)
    # back plate
    back_through = [circle(3.0 + RUN + 0.05, fixed[n_]) for n_ in ("N", "O", "Q", "G", "I")] + \
        [circle(PIN_FREE / 2 - 0.05, fixed[n_]) for n_ in ("E", "F", "H", "Pa")] + [circle(PIN_PRESS / 2, fixed["M"])] + \
        [circle(1.7, p, 16) for p in back_posts] + [circle(1.3, p, 16) for p in strap_holes(back_sites)]
    tiles("back_plate", plate2d, BACK[0], BACK[1], xcuts, ycuts, back_through, engrave_deep=back_deep, engrave_fine=back_fine,
          face="bottom", note="outer face: Metonic spiral (235 months) above, starting on the inside at the bottom; Saros spiral "
          "(223 months, eclipse months marked with Σ for Moon and Η for Sun) below, starting on the inside at the top; three small "
          "dials; print dial face up")
    place_straps(back_sites, BACK[1])
    post = prism(ring(post_r, 1.3, n=32), 0, -BACK[1])
    define("post_back", post, "frame", note="between the main plate and the back plate; a screw into each end")
    for p in back_posts:
        put("post_back", "fixed", tr(p[0], p[1], BACK[1]))
    screws(2 * len(back_posts), "back posts")
    # front plate: zodiac scale engraved, a channel for the calendar ring
    fhw = half_w
    z_ring = (FRONT[1] - 1.0, FRONT[1] + 1.0)
    ring_r = (110.5, 122.0)
    zod = [ring(97.3, 96.7, n=180)]
    for deg in range(360):
        length = 12.7 if deg % 30 == 0 else 4.0 if deg % 10 == 0 else 2.8 if deg % 5 == 0 else 1.6
        ang = math.radians(90 - deg)
        r1_ = ring_r[0] - 0.6
        zod.append(LineString([((r1_ - length) * math.cos(ang), (r1_ - length) * math.sin(ang)),
                               (r1_ * math.cos(ang), r1_ * math.sin(ang))]).buffer(0.25 if deg % 5 else 0.35))
    for i, sign in enumerate(SIGNS):
        zod.append(text_on_arc(sign, 4.2, 99.2, 90 - 30 * i - 15))
    clip_at = [pol(127.5, 45 + 90 * i) for i in range(4)]
    front_strap_sites = [((0.0, 140.0), 90.0), ((0.0, -140.0), 90.0), ((140.0, 0.0), 0.0), ((-140.0, 0.0), 0.0)]
    front_through = [circle(16.1, n=96)] + [circle(1.7, p, 16) for p in f56_screws + front_posts] + \
        [circle(1.3, p, 16) for p in clip_at + strap_holes(front_strap_sites)]
    tiles("front_plate", box(-fhw, -fhw, fhw, fhw), FRONT[0], FRONT[1], [-fhw, 0.0, fhw], [-fhw, 0.0, fhw], front_through,
          engrave_fine=unary_union(zod), pockets=((ring(ring_r[1] + 0.2, ring_r[0] - 0.2, n=180), 1.0),),
          note="zodiac scale, 1 degree per mark, Aries at the top, clockwise; channel for the calendar ring")
    place_straps(front_strap_sites, FRONT[1])
    cal = []
    for day in range(365):
        month, dom = divmod(day, 30)
        length = 5.5 if dom == 0 else 2.6 if dom % 5 == 0 else 1.6
        ang = math.radians(90 - 360 * day / 365)
        cal.append(LineString([((ring_r[0] + 0.4) * math.cos(ang), (ring_r[0] + 0.4) * math.sin(ang)),
                               ((ring_r[0] + 0.4 + length) * math.cos(ang), (ring_r[0] + 0.4 + length) * math.sin(ang))]).buffer(0.25))
    for i, month in enumerate(MONTHS):
        cal.append(text_on_arc(month, 3.2, ring_r[0] + 4.6, 90 - 360 * (30 * i + 15.5) / 365))
    cal_art = unary_union(cal)
    body = ring(ring_r[1], ring_r[0], n=180)
    upper = ring(ring_r[1] - 1.7, ring_r[0], n=180)
    cal_ring = layers((body, z_ring[0], FRONT[1]), (upper, FRONT[1], z_ring[1] - 0.6),
                      (upper.difference(cal_art), z_ring[1] - 0.6, z_ring[1]))
    one("calendar_ring", cal_ring, "fixed", "dial", note="Egyptian calendar: 12 months of 30 days and 5 extra days; turns by hand in "
        "its channel (a quarter day's slip a year); held by 4 clips")
    clip = prism(circle(6.9).difference(circle(1.7, n=16)), 0, 1.5)
    define("ring_clip", clip, "frame", note="holds the calendar ring in its channel; one screw")
    for p in clip_at:
        put("ring_clip", "fixed", tr(p[0], p[1], FRONT[1] + 0.1))
    screws(4, "calendar ring clips", "M3 x 6 screw")
    post_f = prism(ring(6.0, 1.3, n=32), 0, FRONT[0] - MAIN[1])
    define("post_front", post_f, "frame", note="between the main plate and the front plate; a screw into each end")
    for p in front_posts:
        put("post_front", "fixed", tr(p[0], p[1], MAIN[1]))
    screws(2 * len(front_posts), "front posts")

    # ---- back pointers
    def start_turn(arbor, start):
        return lambda t: tr(*fixed[arbor]) @ rz(start + M.angle(arbor, t) - M.angle(arbor, 0.0))
    z_face = BACK[0]
    for arbor, cycle in (("O", "games"), ("Q", "callippic"), ("I", "exeligmos")):
        A.frame(arbor + "P", start_turn(arbor, math.pi / 2), axis=arbor)
        tip = sub_r - 2.2
        plan = unary_union([circle(5.5), Polygon([(0, -2.2), (tip - 4.5, -2.2), (tip, 0), (tip - 4.5, 2.2), (0, 2.2)])]).difference(
            unary_union([circle(3.0), box(-8, -0.4, -2, 0.4)]))
        mesh = layers((plan, z_face - 2.4, z_face - 0.4), (circle(5.5).difference(unary_union([circle(3.0), box(-8, -0.4, -2, 0.4)])),
                                                         z_face - 3.4, z_face - 2.4))
        nm = one(f"pointer_{cycle}", mesh, arbor + "P", "pointer", up="-z",
                 note="split collar grips the round end of its sleeve by friction; set by hand")
        A.mate(nm, f"sleeve_{arbor}")

    def bar_fn(dial, t):                                # a spiral dial's pointer bar slides out as its pointer turns
        arbor = dial["arbor"]
        turned = abs(M.angle(arbor, t) - M.angle(arbor, 0.0)) % (TAU * dial["turns"])
        return start_turn(arbor, dial["start"])(t) @ tr(dial["rin"] + dial["p"] * turned / TAU, 0, 0)
    for dial, nm in ((metonic, "metonic"), (saros, "saros")):
        arbor = dial["arbor"]
        A.frame(arbor + "P", start_turn(arbor, dial["start"]), axis=arbor)
        A.frame(arbor + "BAR", functools.partial(bar_fn, dial), axis=arbor + "bar")
        zt = z_face - 4.2                               # the sleeve's end; the bar's tunnel starts here
        hub = layers((box(-8, -6.2, 8, 6.2).difference(circle(3.0)), zt, z_face - 0.4),
                     (unary_union([box(-8, -6.2, 8, -3.2), box(-8, 3.2, 8, 6.2)]), zt - 2.8, zt),
                     (box(-8, -6.2, 8, 6.2), zt - 4.0, zt - 2.8))
        hub_name = one(f"pointer_{nm}_hub", hub, arbor + "P", "pointer", up="+z", note="grips the round end of its sleeve; the pointer "
                       "bar slides through it")
        A.mate(hub_name, f"sleeve_{arbor}")
        length = dial["rout"] + 16
        plan = unary_union([box(-length, -3.0, 0, 3.0), circle(3.0)]).difference(circle(SMALL_PIN / 2, n=16))
        one(f"pointer_{nm}_bar", prism(plan, zt - 2.6, zt - 0.2), arbor + "BAR", "pointer", up="+z", note="slides through its hub as the "
            "pin in its tip follows the spiral groove; lift the tip to set it back to the start")
        steel(2, zt - 2.6, z_face + 1.0, arbor + "BAR", (0, 0), f"{nm} pointer pin, pressed into the bar's tip, runs in the spiral groove")

    # ---- a fit test to print first: one of every kind of hole in the machine, and a plug with every kind of shaft
    holes = [circle(PIN_PRESS / 2, (8, 0)), circle(PIN_FREE / 2, (15, 0)), circle(SMALL_PIN / 2, (21.5, 0)),
             bar((27, 0), (35, 0), SLOT_W), shift(hexagon(HEX_BORE), 43, 0), shift(hexagon(HEX2_BORE), 53, 0), circle(3.0 + RUN, (63, 0))]
    board = Polygon([(2, -7), (70, -7), (70, 7), (5, 7), (2, 4)]).difference(unary_union(holes))
    A.part("fit_test_board", prism(board, 0, T), "test", "print first. From the cut corner: press hole for a 3 mm pin, running hole "
           "for a 3 mm pin, press hole for a 2 mm pin, slot for a 2 mm pin, sliding hexagon, push-fit hexagon, bearing for a tube")
    plug = layers((hexagon(HEX_AF), 0, 6), (hexagon(HEX2_AF), 6, 12), (circle(3.0), 12, 18))
    A.part("fit_test_plug", plug, "test", "print first. Its three steps go in the board's last three holes: the wide hexagon should "
           "slide, the narrow one should push in and stay, the round end should turn freely")
    # ---- and a test of the teeth: h2 and i1, a pair at the smallest common module, on two posts the right distance apart
    reach = (L.rp("h2") + L.rp("i1")) * k
    rig = layers((bar((0, 0), (reach, 0), 16), 0, 3.0), (unary_union([circle(5.0), circle(5.0, (reach, 0))]), 3.0, 3.4),
                 (unary_union([circle(HEX_AF / 2), circle(HEX_AF / 2, (reach, 0))]), 3.4, 3.4 + T + BOSS + 0.4))
    A.part("fit_test_mesh", rig, "test", "print first, with the gears h2 and i1: one on each post, they should turn each other "
           "freely all the way round, with a little play between the teeth and no tight spot")
    for name in ("fit_test_board", "fit_test_plug", "fit_test_mesh"):
        A.parts[name]["qty"] = 1

    # =======================================================================
    # Checks and output
    # =======================================================================
    manifest = []
    for name, part in A.parts.items():
        mesh = part["mesh"]
        mesh.export(os.path.join(a.out, name + ".stl"))
        measured, faults = check_part(mesh, bed)
        problems += [f"{name}: {fault}" for fault in faults]
        manifest.append({"part": name, "file": name + ".stl", "kind": part["kind"], "qty": part["qty"], **measured,
                         "nozzle_mm": part["nozzle"], "note": part["note"], **part["extra"]})
    keys = ["part", "file", "kind", "qty", "teeth", "module_mm", "profile_shift", "layer", "arbor", "size_x_mm",
            "size_y_mm", "height_mm", "volume_cm3", "closed_mesh", "fits_bed", "on_bed_cm2", "overhang_cm2", "nozzle_mm", "note"]
    tally = {}
    for size, length, what in hardware:
        tally.setdefault((size, length, what), 0)
        tally[(size, length, what)] += 1
    for folder in (a.out, here):                        # the two lists are also kept in the research folder
        with open(os.path.join(folder, "print_manifest.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=keys, restval="")
            w.writeheader()
            w.writerows(manifest)
        with open(os.path.join(folder, "hardware.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["item", "length_mm", "qty", "where"])
            for (size, length, what), n_ in sorted(tally.items()):
                w.writerow([size, f"{length:g}" if length else "", n_, what])

    # tooth sweep: each spur pair through one tooth pitch, in the plane
    worst, apart, printed, ratios = [], [], [], []
    fat = {g: profiles[g][0].buffer(PRINT_FAT, join_style=2) for g in profiles}
    for g, d in sorted(L.MESH):
        if g > d or g not in profiles or d not in profiles:
            continue
        pa_, pb_ = profiles[g][0], profiles[d][0]
        za, zb_ = L.Z[g], L.Z[d]
        dist = cd_k2e6 if {g, d} == {"k2", "e6"} else (L.rp(g) + L.rp(d)) * k
        mx = tooth_overlap(pa_, za, pb_, zb_, dist)
        worst.append((mx, g, d))
        if mx > 0.02:
            problems.append(f"teeth of {g} and {d} interfere (overlap {mx:.3f} mm2)")
        printed.append((tooth_overlap(fat[g], za, fat[d], zb_, dist - AXLE_OFF), g, d))     # the same, as a printer might make it
        if mx <= 0.02 < printed[-1][0]:
            problems.append(f"teeth of {g} and {d} would bind if printed {PRINT_FAT:g} mm fat with their axles {AXLE_OFF:g} mm close "
                            f"(overlap {printed[-1][0]:.3f} mm2)")
        ratios.append((contact_ratio(profiles[g][1], profiles[d][1], dist, mod[g]), g, d))
        if ratios[-1][0] < CONTACT_MIN:
            problems.append(f"teeth of {g} and {d} have a contact ratio of only {ratios[-1][0]:.2f}")
        for t in (0.0, 0.37):                           # and their axles must stand that far apart, wherever they have turned to
            (xa, ya), (xb, yb) = M.position(S.G[g]["arbor"], t), M.position(S.G[d]["arbor"], t)
            apart.append((abs(math.hypot(xb - xa, yb - ya) - dist), g, d))
            if apart[-1][0] > 0.02:
                problems.append(f"the axles of {g} and {d} are {math.hypot(xb - xa, yb - ya):.2f} mm apart; their teeth need {dist:.2f} mm")
                break
    worst.sort(reverse=True)

    # the gear trains as built must turn at the rates of the gear table
    for arbor in S.ARBORS:
        if arbor in ("FIX", "A", "PHB"):
            continue
        span_ = 7.0
        got = -(M.angle(arbor, span_) - M.angle(arbor, 0.0)) / (TAU * span_)
        if abs(got - float(S.RATE[arbor])) > 0.03:
            problems.append(f"arbor {arbor} turns {got:.4f} a year in the assembly, {float(S.RATE[arbor]):.4f} in the gear table")

    hits, tested = [], 0
    if a.steps:
        rnd = random.Random(1)
        times = [i / 97 for i in range(a.steps * 2 // 3)] + [rnd.uniform(0, 76) for _ in range(a.steps - a.steps * 2 // 3)]

        def progress(step, total, found, tested_):
            if step % 10 == 0:
                print(f"  collision check: position {step + 1} of {total}, {tested_} pair tests, {found} overlapping pairs "
                      f"({time.time() - started:.0f} s)", file=sys.stderr)
        hits, tested = A.collisions(times, tolerance=0.3, progress=progress)
        for volume, t, n1, n2 in hits:
            problems.append(f"{n1} and {n2} overlap by {volume:.1f} mm3 (at {t:.3f} years)")
    if a.tight:
        mesh_pairs = set()
        owner = {g: next((n_ for n_ in A.parts if n_.startswith(f"gear_{g}_")), None) for g in L.Z}
        for g, n_ in (("b1", "gear_b1_b2_main_wheel"), ("b2", "gear_b1_b2_main_wheel"), ("e3", "gear_e3_e4_platform"),
                      ("e4", "gear_e3_e4_platform"), ("p1", "gear_p1_p2_compound"), ("p2", "gear_p1_p2_compound")):
            owner[g] = n_
        for g, d in L.MESH:
            mesh_pairs.add(frozenset((owner[g], owner[d])))
        for gap, t, n1, n2 in A.tight_spots([i / 29 for i in range(30)], a.tight, mesh_pairs):
            print(f"  gap {gap:.2f} mm: {n1} / {n2} (at {t:.3f} years)", file=sys.stderr)
    if a.loose:
        for name, frame, way in A.loose(a.loose):
            print(f"  free to slide {'either way' if way == 'both' else 'toward the ' + way}: {name} (on {frame})", file=sys.stderr)
    if views:
        os.makedirs(views, exist_ok=True)
        tint = {"gear": (214, 170, 80), "plate": (190, 196, 204), "frame": (150, 156, 166), "tube": (120, 170, 200),
                "pointer": (200, 80, 60), "sleeve": (120, 130, 140), "spacer": (235, 235, 225), "stud": (130, 160, 120),
                "bushing": (130, 160, 120), "crank": (150, 110, 70), "dial": (225, 215, 180), "ball": (240, 240, 240),
                "hardware": (70, 75, 85)}
        front = [n_ for n_ in A.parts if n_.startswith("front_plate")]
        back = [n_ for n_ in A.parts if n_.startswith("back_plate")]
        front, back = front + [n_ + f"#{i}" for n_ in front for i in range(2, 9)], back + [n_ + f"#{i}" for n_ in back for i in range(2, 9)]
        plates = [n_ for n_ in A.parts if n_.startswith(("front_plate", "back_plate", "main_plate"))]
        for name, view, hide in (("front", (0, 0), []), ("back", (180, 0), []), ("side", (90, 0), []), ("oblique", (-35, 25), []),
                                 ("front_open", (0, 0), front + ["calendar_ring", "pointer", "ring_clip", "plate_strap"]),
                                 ("front_inner", (0, 0),
                                  front + ["calendar_ring", "pointer", "ring_clip", "plate_strap", "circular_plate"]),
                                 ("back_open", (180, 0), back + ["pointer", "plate_strap"]),
                                 ("oblique_open", (-35, 25), plates + ["calendar_ring", "plate_strap", "ring_clip", "frame"]),
                                 ("oblique_back", (145, 20), back + ["plate_strap"])):
            A.render(os.path.join(views, name + ".png"), view=view, size=a.view_size, colors=tint, hide=hide)
    vol = sum(float(m_["volume_cm3"]) * int(m_["qty"]) for m_ in manifest)
    pieces = sum(int(m_["qty"]) for m_ in manifest)
    kinds = {}
    for m_ in manifest:
        kinds[m_["kind"]] = kinds.get(m_["kind"], 0) + int(m_["qty"])
    print(f"Scale {k:g}x, bed {bed:.0f} mm, gear thickness {T:g} mm, layer pitch {PITCH:g} mm")
    print(f"Wrote {len(manifest)} part files ({pieces} pieces) to {a.out}/: "
          + ", ".join(f"{n_} {kind}" for kind, n_ in sorted(kinds.items())))
    print(f"Solid volume {vol:.0f} cm3 = about {vol * 1.27 / 1000:.2f} kg of PETG if printed solid")
    pins3 = [h for h in hardware if h[0].startswith("3 mm")]
    pins2 = [h for h in hardware if h[0].startswith("2 mm")]
    print(f"Hardware: {len(pins3)} pins of 3 mm ({sum(h[1] for h in pins3) / 1000:.2f} m in all, longest {max(h[1] for h in pins3):g} mm), "
          f"{len(pins2)} pins of 2 mm, {sum(1 for h in hardware if 'screw' in h[0])} M3 screws")
    print(f"Plates {2 * half_w:.0f} x {hgt:.0f} mm in 6 tiles each, seams at x={sx:.1f}, y={sy1:.1f} and {sy2:.1f}; "
          f"{len(main_back_sites)} + {len(back_sites)} + {len(front_strap_sites)} straps")
    print(f"Tooth sweep on {len(worst)} meshing pairs: worst overlap {worst[0][0]:.4f} mm2 ({worst[0][1]}~{worst[0][2]})")
    print(f"Printed {PRINT_FAT:g} mm fat on every tooth surface, axles {AXLE_OFF:g} mm close: worst overlap {max(printed)[0]:.4f} mm2 "
          f"({max(printed)[1]}~{max(printed)[2]}); contact ratios {min(ratios)[0]:.2f} to {max(ratios)[0]:.2f}")
    print(f"Axles of meshing pairs: farthest from the distance their teeth need {max(apart)[0]:.4f} mm ({max(apart)[1]}~{max(apart)[2]})")
    tl = sorted((profiles[g][1]["tip_land"], g) for g in profiles)
    print("Thinnest tooth tips: " + ", ".join(f"{g} {t_:.2f} mm" for t_, g in tl[:4]))
    print(f"Crown gear a1: teeth {a1_teeth[0]:.2f} mm thick at the root, {a1_teeth[1]:.2f} mm at mid-height, "
          f"{a1_teeth[2]:.2f} mm near the tip")
    print("Profile-shifted gears: " + ", ".join(f"{g} ({L.Z[g]}t, {shift_x[g]:+.2f})" for g in shift_x if shift_x[g]))
    if a.steps:
        print(f"Whole-machine check: {len(A.items)} pieces in {len(A.frames)} moving frames, {a.steps} positions, {tested} pair tests, "
              f"{len(hits)} overlapping pairs")
    else:
        print("Whole-machine check: skipped")
    print(f"PROBLEMS: {'none' if not problems else len(problems)}")
    for p in problems:
        print("  -", p)
    if problems:                                        # a design with a known fault fails, and is not packed
        sys.exit(1)
    if a.zip:
        release = os.path.splitext(os.path.basename(a.zip))[0]
        files = [(os.path.join(here, "parts_readme.md"), "README.md"),
                 (os.path.join(here, os.pardir, "static", "paper", "layout.png"), "layout.png")]
        files += [(os.path.join(a.out, n_), n_) for n_ in ["print_manifest.csv", "hardware.csv"] + sorted(m_["file"] for m_ in manifest)]
        files += [(os.path.join(views, n_), "views/" + n_) for n_ in sorted(os.listdir(views))]
        package = os.path.dirname(os.path.abspath(__file__))
        files += [(os.path.join(here, n_), "source/" + n_) for n_ in ("pyproject.toml", "gear_table.csv", "layout.csv", "layout_meta.json")]
        files += [(os.path.join(package, n_), "source/src/antikythera/" + n_) for n_ in sorted(os.listdir(package))
                  if n_.endswith((".py", ".json")) or n_.startswith("LICENSE")]
        with zipfile.ZipFile(a.zip, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for path, name in files:                    # fixed dates, so the same parts give the same zip
                info = zipfile.ZipInfo(f"{release}/{name}", date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                with open(path, "rb") as f:
                    z.writestr(info, f.read())
        print(f"Packed {len(files)} files into {a.zip} ({os.path.getsize(a.zip) / 1e6:.1f} MB)")
    print(f"({time.time() - started:.0f} s)", file=sys.stderr)


if __name__ == "__main__":  # pragma: no cover
    main()
