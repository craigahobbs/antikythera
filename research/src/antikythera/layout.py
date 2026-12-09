#!/usr/bin/env python3
"""
Antikythera mechanism: gear layout, layer stack and collision check.

Works at the original scale (mm) and multiplies by --scale for the printed size.
Gear data come from sim.py. Sizes and positions use:
  * measured pitch radii of the surviving gears (Freeth et al. 2021, Table S8),
    averaged within each set of meshing gears so that a set shares one module
    (needed for modern involute teeth);
  * the published architecture in front of b1: fixed gears 51 and 49 on a tube
    through b1, arbors on spokes A, B, C, the Strap and Circular Plate (CP),
    nine layers between b1 and the Strap, five between the Strap and the CP,
    one in front of the CP; epicycle distances and pin offsets from Table S9.
Behind b1 the axles stand where the fragments have them, as far as that is
published (see "Back module" below): nothing there is searched for. In front
of b1 the paper leaves the idlers and the angles on the CP open. Those were
found by search, subject to exact mesh distances, no two gears overlapping in
a layer and no arbor passing through another gear, and the result is kept
here (FRONT_DESIGN), because the search does not give the same result on
every machine.

Outputs: layout.csv, layout_meta.json and the picture layout.svg (in the --out folder), and a printed report.
Run as it is, the program writes the design that the parts are made from. With --search it looks for the front
gearing again: write that to a folder of its own (--out), not over files that parts have been made from.
Usage:  python3 -m antikythera.layout [--scale 1.85] [--search [--iters 40000]] [--out FOLDER]
"""
import argparse
import csv
import json
import math
import os
import random
from xml.sax.saxutils import escape

from . import sim as S

CL = 0.4          # clearance between parts that must not touch, original mm
SHAFT = 1.25      # arbor radius, original mm

# ---- measured pitch radii, Table S8 (original mm)
R_S8 = {"b1": 64.4, "b2": 15.3, "b3": 8.7, "c1": 9.8, "c2": 10.7, "d1": 5.4, "d2": 31.2, "e1": 9.2,
        "e2": 7.4, "e3": 51.9, "e4": 49.5, "e5": 12.6, "e6": 13.4, "f1": 13.2, "f2": 7.8, "g1": 13.9,
        "g2": 4.5, "h1": 13.4, "h2": 3.4, "i1": 12.9, "k1": 13.0, "k2": 13.5, "l1": 8.6, "l2": 12.9,
        "m1": 24.1, "m2": 3.9, "o1": 12.5, "r1": 16.4}
# modules for sets with no measured gear, or where the paper states one
MOD_SET = {"f51": 0.52, "me3": 0.50, "f49": 0.486, "dr3": 0.486 * 111 / 112, "ve3": 0.521, "f56": 0.50,
           "ma3": 0.50, "ma6": 0.50, "ju3": 0.50, "ju6": 0.50, "sa3": 0.50, "sa6": 0.50,
           "n3": 0.45, "p2": 0.45, "b0": 0.50, "b1": 0.578}

Z = {g[0]: g[1] for g in S.GEARS}
MESH = {(g[0], g[3]) for g in S.GEARS if g[4] == "gear"}
MESH |= {(b, a) for a, b in MESH}
# pairs that are meant to touch: a follower and the pin it tracks, a bar and its block
TOUCH = {("Mercury follower", "Mercury pin path (s5)"), ("Venus follower", "Venus pin path"),
         ("true Sun follower", "arbor SUE"), ("mean Sun bar", "mean Sun block")}
TOUCH |= {(b, a) for a, b in TOUCH}


def mesh_sets():
    parent = {g: g for g in Z}

    def find(a):
        while parent[a] != a:
            a = parent[a]
        return a
    for a, b in MESH:
        parent[find(a)] = find(b)
    sets = {}
    for g in Z:
        sets.setdefault(find(g), []).append(g)
    return list(sets.values())


MOD = {}


def set_modules(floor=0.0):
    """One module per set of meshing gears, from the measured radii; never below
    `floor` (original mm), so that the smallest teeth stay printable."""
    for grp in mesh_sets():
        meas = [g for g in grp if g in R_S8]
        fixed = [MOD_SET[g] for g in grp if g in MOD_SET]
        if fixed:
            m = fixed[0]
        elif meas:
            m = 2 * sum(R_S8[g] for g in meas) / sum(Z[g] for g in meas)
        else:
            m = 0.495
        for g in grp:
            MOD[g] = max(m, floor)
    # the 64~48 node pair must close on the arbor set by the 49~62 pair
    MOD["dr3"] = MOD["dr4"] = MOD["f49"] * (Z["f49"] + Z["dr2"]) / (Z["dr3"] + Z["dr4"])


set_modules()


def rp(g):
    return Z[g] * MOD[g] / 2


def rt(g):
    return rp(g) + MOD[g]


def cd(a, b):
    return rp(a) + rp(b)


# ---- small geometry helpers
def pol(r, deg):
    return (r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg)))


def add(p, q):
    return (p[0] + q[0], p[1] + q[1])


def dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def meet(p1, r1, p2, r2, branch):
    """Intersection of two circles; returns (point, violation in mm)."""
    d = dist(p1, p2) or 1e-9
    ux, uy = (p2[0] - p1[0]) / d, (p2[1] - p1[1]) / d
    viol = max(0.0, d - (r1 + r2), abs(r1 - r2) - d)
    a = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
    h2 = r1 * r1 - a * a
    h = math.sqrt(h2) if h2 > 0 else 0.0
    s = 1 if branch > 0 else -1
    return (p1[0] + a * ux - s * h * uy, p1[1] + a * uy + s * h * ux), viol


SPOKE = {"A": 60.0, "B": -30.0, "C": -120.0, "D": 150.0}   # degrees, seen from the front


class Model:
    """A set of parts placed in layers; computes collision penalties. `shaft` is the arbor radius and `cl` the
    clearance between parts that must not touch (original mm)."""

    def __init__(self, shaft=SHAFT, cl=CL):
        self.parts = []
        self.pen_extra = 0.0
        self.soft = 0.0
        self.info = {}
        self.r_shaft = shaft
        self.cl = cl

    def gear(self, g, pos, layer, axis):
        self.parts.append({"n": g, "p": pos, "r": rt(g), "lo": layer, "hi": layer, "ax": axis, "k": "gear"})

    def disk(self, name, pos, r, layer, axis, kind="zone"):
        self.parts.append({"n": name, "p": pos, "r": r, "lo": layer, "hi": layer, "ax": axis, "k": kind})

    def shaft(self, name, pos, lo, hi, axis, r=None):
        self.parts.append({"n": name, "p": pos, "r": self.r_shaft if r is None else r, "lo": min(lo, hi), "hi": max(lo, hi),
                           "ax": axis, "k": "shaft"})

    def sector(self, name, layer, direction, half, rmax, axis):
        self.parts.append({"n": name, "p": (0, 0), "r": rmax, "lo": layer, "hi": layer, "ax": axis, "k": "sector",
                           "dir": direction, "half": half})

    def collisions(self):
        out = []
        for i, a in enumerate(self.parts):
            for b in self.parts[i + 1:]:
                if a["hi"] < b["lo"] or b["hi"] < a["lo"] or a["ax"] == b["ax"]:
                    continue
                if a["k"] == "shaft" and b["k"] == "shaft":
                    continue
                if (a["n"], b["n"]) in MESH or (a["n"], b["n"]) in TOUCH:
                    continue
                if a["k"] == "sector" or b["k"] == "sector":
                    s, o = (a, b) if a["k"] == "sector" else (b, a)
                    if o["k"] == "sector":
                        continue
                    rho = math.hypot(*o["p"])
                    if rho - o["r"] > s["r"] or rho < 1e-6:
                        continue
                    ang = abs((math.degrees(math.atan2(o["p"][1], o["p"][0])) - s["dir"] + 180) % 360 - 180)
                    need = s["half"] + math.degrees(math.asin(min(1.0, (o["r"] + self.cl + 1.0) / rho)))
                    over = (need - ang) * math.radians(1) * rho
                else:
                    over = a["r"] + b["r"] + self.cl - dist(a["p"], b["p"])
                if over > 1e-6:
                    out.append((over, a["n"], b["n"], max(a["lo"], b["lo"])))
        return out

    def penalty(self):
        return sum(c[0] for c in self.collisions()) + self.pen_extra


# ---------------------------------------------------------------------------
# Back module: everything behind b1. Layers: F1, F2 in front of the Main
# Plate (F1 next to b1), B1..B7 behind it (B1 next to the plate).
#
# The axles stand where the fragments have them, as far as that is published. Nothing here is searched for. Lengths
# are original mm and directions are seen from the front; the sources describe the dials from the back, so their
# left and right are swapped here. The reconstruction record (section 7, "Agreement with the Published
# Measurements") gives each source with its page.
#   * g, b, m and n on the vertical centre line (Wright 2005; the 2016 edition, general preface 1.5).
#   * b, c and d in one line, 14 degrees left of straight down (Price 1974).
#   * e, l and f to the right of that line: e below the right-hand spoke, l beside b with b-l-m nearly a right
#     angle, f beside g and a little above it (Price 1974).
#   * the games dial o level with n, on the left; its lost twin q the same on the right (the 2016 edition).
#   * the hour dial i up and to the left of g, with h below the two (the drawing in Freeth et al. 2008; Price 1974).
#   * on g and on h the smaller gear is the one nearer the back plate (Price 1974): g1, then g2 and h1, then h2 and i1.
#   * the calendar spiral starts on the inside at the bottom and the eclipse spiral on the inside at the top, and
#     both pointers turn clockwise seen from the back (Freeth et al. 2008).
# What decides a distance that the sources also give is the size of the gears as printed: where a pair of gears is
# larger than scale (set_modules), its axles stand further apart than in the fragments.
# ---------------------------------------------------------------------------
BACK = {
    "bcd": -104.0,          # the direction of c and d from b, degrees
    "yG": 79.5,             # g below b
    "nq": 25.0,             # q from n: the distance measured from n to o, the surviving one of the pair
    "gi": 26.6,             # i from g ...
    "gi_up": 17.0,          # ... and its direction above the horizontal, degrees
    "pitch_m": 7.4,         # between the turns of the calendar spiral's groove (measured: 7.3 to 7.5)
    "pitch_s": 8.2,         # between the turns of the eclipse spiral's groove (measured: 8.2)
    "rsub": 7.5,            # the radius of a small dial
    "room": 2.0,            # between a small dial and the groove that passes it
    "plate_half": 85.5,     # half the width of the back plate (measured: 171 across)
    "plate_end": 85.75,     # from the centre of a spiral to the near end of the plate (measured at the bottom)
}
LZ = {"b1": 3, "F1": 2, "F2": 1, "B1": -1, "B2": -2, "B3": -3, "B4": -4, "B5": -5, "B6": -6, "B7": -7}
BACKPLATE = -8
SPIRALS = {"metonic": ("N", 270.0, 5, "pitch_m", ("O", "Q")),      # arbor, where the groove starts (degrees), turns,
           "saros": ("G", 90.0, 4, "pitch_s", ("I",))}             # pitch, the small dials inside it


def meet_by(p1, r1, p2, r2, key):
    """The intersection of two circles for which `key` is greater; returns (point, violation in mm)."""
    (a, viol), (b, _) = meet(p1, r1, p2, r2, 1), meet(p1, r1, p2, r2, -1)
    return (a if key(a) >= key(b) else b), viol


def spiral_sense(arbor):
    """The way a back pointer turns, seen from the front: 1 anticlockwise, -1 clockwise (b1 turns clockwise)."""
    return 1 if S.RATE[arbor] < 0 else -1


def groove_start(centre, start_deg, sense, pitch, dials, reach):
    """The least radius at which a spiral groove can start, so that it passes each of the small dials at `dials`
    with `reach` (the dial's radius and the room beside it) between the dial's centre and the groove. The groove
    starts in the direction start_deg and moves out by `pitch` in each turn."""
    r0 = 0.0
    for p in dials:
        turned = ((math.degrees(math.atan2(p[1] - centre[1], p[0] - centre[0])) - start_deg) * sense) % 360 / 360
        r0 = max(r0, dist(centre, p) + reach - pitch * turned)
    return r0


def build_back(shaft=SHAFT, cl=CL, facts=None):
    v = dict(BACK, **(facts or {}))
    m = Model(shaft, cl)
    B = (0.0, 0.0)
    C = pol(cd("b2", "c1"), v["bcd"])
    Dp = pol(cd("b2", "c1") + cd("c2", "d1"), v["bcd"])
    E, e1 = meet_by(B, cd("e1", "b3"), Dp, cd("d2", "e2"), lambda p: p[0])
    reach = cd("m3", "e3") ** 2 - E[0] ** 2                 # m on the centre line, above e
    Mp, e2 = (0.0, E[1] + math.sqrt(max(reach, 0.0))), math.sqrt(max(-reach, 0.0))
    N, Gp = (0.0, Mp[1] + cd("m2", "n1")), (0.0, -v["yG"])
    L, e3 = meet_by(B, cd("b2", "l1"), Mp, cd("l2", "m1"), lambda p: p[0])
    F, e4 = meet_by(E, cd("e4", "f1"), Gp, cd("f2", "g1"), lambda p: p[0])
    O, Q = add(N, (-cd("n2", "o1"), 0.0)), add(N, (v["nq"], 0.0))
    Pa, e5 = meet_by(N, cd("n3", "p1"), Q, cd("p2", "q1"), lambda p: p[1])
    I = add(Gp, pol(v["gi"], 180 - v["gi_up"]))
    Hh, e6 = meet_by(Gp, cd("g2", "h1"), I, cd("h2", "i1"), lambda p: -p[1])
    m.pen_extra = 20 * (e1 + e2 + e3 + e4 + e5 + e6)
    lay = {"b1": "b1", "b2": "F1", "c1": "F1", "l1": "F1", "c2": "F2", "d1": "F2", "l2": "F2", "m1": "F2",
           "e1": "B1", "b3": "B1", "m2": "B1", "n1": "B1", "e2": "B2", "d2": "B2", "n2": "B2", "o1": "B2",
           "e4": "B3", "f1": "B3", "n3": "B3", "p1": "B3", "e3": "B4", "m3": "B4", "p2": "B4", "q1": "B4",
           "e5": "B5", "f2": "B5", "g1": "B5", "e6": "B6", "g2": "B6", "h1": "B6", "h2": "B7", "i1": "B7"}
    pos = {"B": B, "C": C, "D": Dp, "E": E, "E3": E, "E6": E, "B3": B, "L": L, "M": Mp, "N": N, "O": O,
           "Pa": Pa, "Q": Q, "F": F, "G": Gp, "H": Hh, "I": I}
    axis = {"E3": "e", "E6": "e", "E": "e", "B3": "b", "B": "b"}
    span = {}
    for g, la in lay.items():
        arb = S.G[g]["arbor"]
        ax = axis.get(arb, arb)
        m.gear(g, pos[arb], LZ[la], ax)
        lo, hi = span.get(ax, (99, -99))
        span[ax] = (min(lo, LZ[la]), max(hi, LZ[la]))
    for ax in ("N", "O", "Q", "G", "I"):            # pointer arbors run to the back dial
        span[ax] = (BACKPLATE, span[ax][1])
    span["b"] = (LZ["B1"], 4)                      # Moon arbor: from b3 forward to the front dial
    for ax, (lo, hi) in span.items():
        m.shaft("arbor " + ax, pos["B" if ax == "b" else "E" if ax == "e" else ax], lo, hi, ax,
                r=2.5 * shaft / 1.25 if ax in ("b", "e") else shaft)
    # lunar pin-and-slot gears sweep an annulus around axis e in B5 and B6
    sweep = cd("e5", "k1") + rt("k2")
    m.disk("k1 sweep", E, sweep, LZ["B5"], "e")
    m.disk("k2 sweep", E, sweep, LZ["B6"], "e")
    # The dials. A groove starts as near its centre as the small dials inside it allow. Its scale lies along its
    # outer side, one pitch wide, so a dial reaches one pitch beyond its groove just before the groove's end and
    # only to the groove just after it. The two grooves end facing each other on the centre line; turning the same
    # way, each has its wider side facing the other's narrower one.
    dials = {}
    for name, (arbor, start, turns, pitch, subs) in SPIRALS.items():
        rin = groove_start(pos[arbor], start, spiral_sense(arbor), v[pitch], [pos[n] for n in subs], v["rsub"] + v["room"])
        dials[name] = (rin, rin + turns * v[pitch])
    pitches = (v["pitch_m"], v["pitch_s"])
    wide = max(pitches) if spiral_sense("N") == spiral_sense("G") else sum(pitches)
    gap = N[1] - Gp[1] - dials["metonic"][1] - dials["saros"][1] - wide
    m.info = {"pos": pos, "lay": lay, "rin_m": dials["metonic"][0], "rout_m": dials["metonic"][1],
              "rin_s": dials["saros"][0], "rout_s": dials["saros"][1], "gap": gap, "sweep": sweep, "layers_behind": 7,
              "rsub": v["rsub"], "starts": {name: spec[1] for name, spec in SPIRALS.items()},
              "plate": (v["plate_half"], Gp[1] - v["plate_end"], N[1] + v["plate_end"])}
    return m


# ---------------------------------------------------------------------------
# Front module: on b1 (frame turning with b1). Layers s1..s9 between b1 and
# the Strap, c1..c5 between the Strap and the CP (c1 next to the Strap), p1 in
# front of the CP.
# ---------------------------------------------------------------------------
FRONT_VARS = ["thME", "sMEI", "thVE", "sVEI", "strap", "th52", "th64", "sSU", "aSA", "sSAI", "aJU", "sJUI",
              "aMA", "sMAI", "zMA", "zJU", "zSA"]
FRONT_BOUNDS = [(-180, 180), (-1, 1), (-180, 180), (-1, 1), (-1, 1), (-180, 180), (-180, 180), (-1, 1),
                (-180, 180), (-1, 1), (-180, 180), (-1, 1), (-180, 180), (-1, 1), (-1, 1), (-1, 1), (-1, 1)]
# what the search found in 2026, at 1.85 times the original size with a 0.92 mm smallest module: the design
FRONT_DESIGN = [-27.254442085016024, -1, 147.79768448982372, 1, 1, 119.68047726536224, -82.1468019437013, 1,
                -21.98982292220454, 1, 17.212982032754507, -1, -177.17574871203163, 1, 1, 1, -1]
FZ = {f"s{i}": i for i in range(1, 10)}
FZ.update({"strap": 10, "c1": 11, "c2": 12, "c3": 13, "c4": 14, "c5": 15, "cp": 16, "p1": 17})
S9 = S.S9_INNER
S9o = S.S9_OUTER
R_B1, R_PILLAR, R_CP = 65.0, 60.0, 65.5
STRAP_HALF = 12.65


def tube_r(n):                 # nested tubes at the central axis, original mm
    return 2.0 + 0.5 * n


def apart(a, b):               # the angle between two directions, degrees, 0 to 180
    return abs((a - b + 180) % 360 - 180)


def build_front(x, shaft=SHAFT, cl=CL):
    v = dict(zip(FRONT_VARS, x))
    m = Model(shaft, cl)
    c = (0.0, 0.0)
    extra = 0.0
    # --- b1 to Strap
    ME1 = pol(cd("f51", "me2"), SPOKE["A"])
    VE1 = pol(cd("f51", "ve2"), SPOKE["C"])
    DRE = pol(cd("f49", "dr2"), SPOKE["B"])
    ME2 = pol(S9["Mercury"][0], v["thME"])
    VE2 = pol(S9["Venus"][0], v["thVE"])
    MEI, e = meet(ME1, cd("me3", "me4"), ME2, cd("me4", "me5"), v["sMEI"])
    extra += e
    VEI, e = meet(VE1, cd("ve3", "ve4"), VE2, cd("ve4", "r1"), v["sVEI"])
    extra += e
    sdir = SPOKE["B"] + (11 if v["strap"] > 0 else -11)
    for g, p, la, ax in (("f51", c, "s1", "b"), ("me2", ME1, "s1", "ME1"), ("ve2", VE1, "s1", "VE1"),
                         ("f49", c, "s2", "b"), ("dr2", DRE, "s2", "DRE"),
                         ("dr3", DRE, "s4", "DRE"), ("dr4", c, "s4", "b"),
                         ("me3", ME1, "s8", "ME1"), ("me4", MEI, "s8", "MEI"), ("me5", ME2, "s8", "ME2"),
                         ("ve3", VE1, "s8", "VE1"), ("ve4", VEI, "s8", "VEI"), ("r1", VE2, "s8", "VE2")):
        m.gear(g, p, FZ[la], ax)
    m.shaft("arbor ME1", ME1, FZ["s1"], FZ["s8"], "ME1")
    m.shaft("arbor VE1", VE1, FZ["s1"], FZ["s8"], "VE1")
    m.shaft("arbor DRE", DRE, FZ["s1"], FZ["s4"], "DRE")
    for n_, p in (("MEI", MEI), ("ME2", ME2), ("VEI", VEI), ("VE2", VE2)):
        m.shaft("arbor " + n_, p, FZ["s7"] if n_ in ("ME2", "VE2") else FZ["s8"], FZ["strap"], n_)
    Dblock = pol(31.8, SPOKE["D"])
    m.shaft("mean Sun block", Dblock, FZ["s1"], FZ["s3"], "sunbar", r=2.8)
    m.sector("mean Sun bar", FZ["s3"], SPOKE["D"], 3.0, 34.0, "b")
    dM, dV = S9["Mercury"][1], S9["Venus"][1]
    m.disk("Mercury disk", ME2, dM + 1.5, FZ["s7"], "ME2")
    m.disk("Venus disk", VE2, 21.5, FZ["s7"], "VE2")
    m.disk("Mercury pin path", ME2, dM + 1.0, FZ["s6"], "ME2")
    m.disk("Mercury pin path (s5)", ME2, dM + 1.0, FZ["s5"], "ME2")
    m.disk("Venus pin path", VE2, dV + 1.0, FZ["s6"], "VE2")
    m.sector("Mercury follower", FZ["s5"], v["thME"], math.degrees(math.asin(dM / S9["Mercury"][0])) + 2,
             S9["Mercury"][0] + dM + 1.5, "b")
    m.sector("Venus follower", FZ["s6"], v["thVE"], math.degrees(math.asin(dV / S9["Venus"][0])) + 2,
             S9["Venus"][0] + dV + 1.5, "b")
    # parts hung from the Strap must sit under it
    for n_, p, w in (("ME2", ME2, STRAP_HALF), ("MEI", MEI, STRAP_HALF), ("VE2", VE2, STRAP_HALF), ("VEI", VEI, 20.0)):
        off = abs(-p[0] * math.sin(math.radians(sdir)) + p[1] * math.cos(math.radians(sdir)))
        extra += max(0.0, off - (w - 2.0))
    # short pillars at the Strap's corners, long pillars between the spokes
    pill = []
    for sx in (1, -1):
        for sy in (1, -1):
            a = math.radians(sdir)
            lx, ly = sx * 57.0, sy * (STRAP_HALF - 2.5)
            pill.append(("short pillar", (lx * math.cos(a) - ly * math.sin(a), lx * math.sin(a) + ly * math.cos(a)),
                         FZ["s1"], FZ["s9"]))
    for sp in SPOKE.values():
        pill.append(("long pillar", pol(R_PILLAR, sp + 45), FZ["s1"], FZ["c5"]))
    for i, (n_, p, lo, hi) in enumerate(pill):
        m.shaft(f"{n_} {i+1}", p, lo, hi, f"pillar{i}", r=2.0)
    # --- Circular Plate
    X52 = pol(cd("f56", "x52"), v["th52"])
    X64 = pol(cd("f56", "x64"), v["th64"])
    ua = pol(1.0, SPOKE["D"])                       # true Sun epicycle on the spoke-D line
    r52 = cd("x52", "su3")
    b_ = X52[0] * ua[0] + X52[1] * ua[1]
    disc = b_ * b_ - (X52[0] ** 2 + X52[1] ** 2 - r52 ** 2)
    if disc < 0:
        extra += math.sqrt(-disc)
        disc = 0
    tsu = b_ + (1 if v["sSU"] > 0 else -1) * math.sqrt(disc)
    if tsu < 20:
        extra += 20 - tsu
    SUE = (tsu * ua[0], tsu * ua[1])
    out = {}
    for pl, spoke, g3, g4, g5, g6, g7, carrier, avar, svar in (
            ("Saturn", "A", "sa3", "sa4", "sa5", "sa6", "sa7", X52, "aSA", "sSAI"),
            ("Jupiter", "B", "ju3", "ju4", "ju5", "ju6", "ju7", X64, "aJU", "sJUI"),
            ("Mars", "C", "ma3", "ma4", "ma5", "ma6", "ma7", X64, "aMA", "sMAI")):
        P6 = pol(cd(g6, g7), SPOKE[spoke])
        P5 = add(P6, pol(S9o[pl][0], v[avar]))
        PI, e = meet(carrier, cd(g3, g4), P5, cd(g4, g5), v[svar])
        extra += e
        out[pl] = (P5, P6, PI)
    zout = {"Mars": "c2", "Jupiter": "c3", "Saturn": "c4"}
    # A pin gear need not sit next to its slot gear: its pin can pass through a layer in between.
    ztrain = {"Mars": "c1" if v["zMA"] < 0 else "c3", "Jupiter": "c1" if v["zJU"] < 0 else "c5",
              "Saturn": "c5" if v["zSA"] < 0 else "c1"}
    for g, p, ax in (("f56", c, "b"), ("x52", X52, "X52"), ("su3", SUE, "SUE"), ("x64", X64, "X64")):
        m.gear(g, p, FZ["p1"], ax)
    lo52 = lo64 = FZ["p1"]
    for pl, pre in (("Saturn", "sa"), ("Jupiter", "ju"), ("Mars", "ma")):
        P5, P6, PI = out[pl]
        zt, zo = FZ[ztrain[pl]], FZ[zout[pl]]
        car = "X52" if pl == "Saturn" else "X64"
        m.gear(pre + "3", X52 if pl == "Saturn" else X64, zt, car)
        m.gear(pre + "4", PI, zt, pre + "I")
        m.gear(pre + "5", P5, zt, pre + "5")
        m.gear(pre + "6", P6, zo, pre + "5")          # same stepped stud as the pin gear
        m.gear(pre + "7", c, zo, "b")
        m.shaft("stud " + pl, P5, min(zt, zo), FZ["cp"], pre + "5", r=shaft + S9o[pl][0] / 2)
        for zz in range(min(zt, zo) + 1, max(zt, zo)):
            m.disk(pl + " pin path", P5, S9o[pl][1] + 1.0, zz, pre + "5")
        m.shaft("arbor " + pre + "I", PI, zt, FZ["cp"], pre + "I")
        if pl == "Saturn":
            lo52 = min(lo52, zt)
        else:
            lo64 = min(lo64, zt)
    m.shaft("arbor X52", X52, lo52, FZ["p1"], "X52")
    m.shaft("arbor X64", X64, lo64, FZ["p1"], "X64")
    m.shaft("arbor SUE", SUE, FZ["c1"], FZ["p1"], "SUE")
    m.sector("true Sun follower", FZ["c1"], SPOKE["D"], 6.0, tsu + 3.0, "b")
    # central tube stack: nothing off-axis may come too close to the axis
    ntube = {**{k: 1 for k in ("s1", "s2")}, "s3": 2, "s4": 3, "s5": 4, "s6": 5, "s7": 5, "s8": 5, "s9": 5,
             "c1": 6, "c2": 7, "c3": 8, "c4": 9, "c5": 9, "p1": 10}
    for la, n_ in ntube.items():
        m.disk("tubes", c, tube_r(n_), FZ[la], "b", kind="tube")
    for p_ in m.parts:                               # everything stays inside b1 / the CP
        if p_["k"] in ("gear", "zone") and p_["ax"] != "b":
            lim = R_B1 if p_["lo"] <= FZ["s9"] else R_CP
            extra += max(0.0, math.hypot(*p_["p"]) + p_["r"] - lim)
    m.pen_extra = 20 * extra
    m.soft = 0.02 * (apart(v["thME"], SPOKE["B"]) + apart(v["thVE"], SPOKE["D"]))   # as in the paper's figures
    m.info = {"pos": {"ME1": ME1, "MEI": MEI, "ME2": ME2, "VE1": VE1, "VEI": VEI, "VE2": VE2, "DRE": DRE, "X52": X52, "X64": X64,
                      "SUE": SUE, **{f"{k}5": o[0] for k, o in out.items()},
                      **{f"{k}6": o[1] for k, o in out.items()}, **{f"{k}I": o[2] for k, o in out.items()}},
              "ztrain": ztrain, "zout": zout, "sdir": sdir, "sun_i": tsu, "pillars": pill}
    return m


# ---------------------------------------------------------------------------
def search(build, bounds, iters, seed):
    rnd = random.Random(seed)

    def cost(x):
        mm = build(x)
        return 1000 * mm.penalty() + mm.soft
    best = None
    for _ in range(6):
        x = [rnd.uniform(a, b) for a, b in bounds]
        fx = cost(x)
        step = [0.25 * (b - a) for a, b in bounds]
        T = 2000.0
        n = iters // 6
        for it in range(n):
            i = rnd.randrange(len(x))
            y = list(x)
            a, b = bounds[i]
            if (a, b) == (-1, 1):
                y[i] = -y[i] if y[i] else 1
            else:
                y[i] = y[i] + rnd.gauss(0, step[i] * (1 - 0.95 * it / n))
                if (a, b) == (-180, 180):
                    y[i] = (y[i] + 180) % 360 - 180
                else:
                    y[i] = min(b, max(a, y[i]))
            fy = cost(y)
            if fy < fx or rnd.random() < math.exp(-(fy - fx) / max(T, 1e-9)):
                x, fx = y, fy
            T *= 0.9993
        if best is None or fx < best[0]:
            best = (fx, x)
    return best[1]


def report(name, m, k):
    col = m.collisions()
    print(f"\n=== {name} ===")
    print(f"parts checked: {len(m.parts)}; collisions: {len(col)}; closure or boundary error: {m.pen_extra/20:.3f} mm")
    for over, a, b, _ in sorted(col, reverse=True)[:8]:
        print(f"   overlap {over:5.2f} mm ({over*k:5.2f} printed): {a} / {b}")
    return len(col), m.pen_extra


# ---------------------------------------------------------------------------
# The picture: an SVG file of three panels, written as plain text. Lengths on the page are in px; the parts are
# given in printed mm with y up, and each panel maps them into its box at one scale.
# ---------------------------------------------------------------------------
VIRIDIS = ("#440154", "#482475", "#414487", "#355f8d", "#2a788e", "#21918c", "#22a884", "#44bf70", "#7ad151", "#bddf26",
           "#fde725")                   # the viridis color map at 0, 0.1, ... 1
PAGE_W, PAGE_H = 1900, 960
PANEL_W, PANEL_H = 560, 850             # the most room that a panel takes
PANEL_LEFT, PANEL_TOP, PANEL_STEP = 55, 70, 620
TICK = 50                               # printed mm between the marks on a panel's edges
DIAL = 'fill="none" stroke="#d62728" stroke-width="1.4" stroke-dasharray="1.4 2.3"'
SUBDIAL = 'fill="none" stroke="#d62728" stroke-width="1.1" stroke-dasharray="1.1 1.8"'
PLATE = 'fill="none" stroke="gray" stroke-width="1.7"'


def viridis(t):
    """The viridis color at t (0 to 1) as "#rrggbb", by linear interpolation in the table."""
    t = min(1.0, max(0.0, t)) * (len(VIRIDIS) - 1)
    i = min(int(t), len(VIRIDIS) - 2)
    lo, hi = ([int(c[j:j + 2], 16) for j in (1, 3, 5)] for c in VIRIDIS[i:i + 2])
    return "#" + "".join(f"{round(u + (v - u) * (t - i)):02x}" for u, v in zip(lo, hi))


def svg_text(kind, x, y, lines, size, fill="black", anchor="middle"):
    """An SVG text element of one or more lines, centered on the height y."""
    spans = "".join(f'<tspan x="{x:.2f}" dy="{dy:g}em">{escape(str(t))}</tspan>'
                    for dy, t in zip([(1 - len(lines)) / 2] + [1] * len(lines), lines))
    return (f'<text class="{kind}" x="{x:.2f}" y="{y:.2f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
            f'dominant-baseline="central">{spans}</text>')


class Panel:
    """One panel of the picture: a box on the page that shows the printed mm x0 to x1 by y0 to y1 (`lim`). Shapes are
    cut off at the box; lettering lies over all the shapes."""

    def __init__(self, column, lim, title):
        self.column, self.lim, self.title = column, lim, title
        x0, x1, y0, y1 = lim
        self.s = min(PANEL_W / (x1 - x0), PANEL_H / (y1 - y0))          # px per printed mm
        self.w, self.h = (x1 - x0) * self.s, (y1 - y0) * self.s
        self.left = PANEL_LEFT + column * PANEL_STEP + (PANEL_W - self.w) / 2
        self.top = PANEL_TOP + (PANEL_H - self.h) / 2
        self.shapes = []
        self.texts = []

    def at(self, p):
        return (self.left + (p[0] - self.lim[0]) * self.s, self.top + (self.lim[3] - p[1]) * self.s)

    def circle(self, kind, p, r, style):
        x, y = self.at(p)
        self.shapes.append(f'<circle class="{kind}" cx="{x:.2f}" cy="{y:.2f}" r="{r * self.s:.2f}" {style}/>')

    def rect(self, kind, p, w, h, style):                 # p is the corner with the least x and y
        x, y = self.at((p[0], p[1] + h))
        self.shapes.append(f'<rect class="{kind}" x="{x:.2f}" y="{y:.2f}" width="{w * self.s:.2f}" height="{h * self.s:.2f}" {style}/>')

    def line(self, kind, p, q, style):
        (xa, ya), (xb, yb) = self.at(p), self.at(q)
        self.shapes.append(f'<line class="{kind}" x1="{xa:.2f}" y1="{ya:.2f}" x2="{xb:.2f}" y2="{yb:.2f}" {style}/>')

    def wedge(self, kind, r, deg0, deg1, style):          # about the origin, counterclockwise from deg0 to deg1
        (x, y), (xa, ya), (xb, yb) = self.at((0, 0)), self.at(pol(r, deg0)), self.at(pol(r, deg1))
        self.shapes.append(f'<path class="{kind}" d="M{x:.2f} {y:.2f} L{xa:.2f} {ya:.2f} A{r * self.s:.2f} {r * self.s:.2f} 0 '
                           f'{int(deg1 - deg0 > 180)} 0 {xb:.2f} {yb:.2f} Z" {style}/>')

    def text(self, kind, p, lines, size, fill="black"):
        self.texts.append(svg_text(kind, *self.at(p), lines, size, fill))

    def parts(self, m, k, layers, zmin, zmax):
        """The parts of a model that lie in `layers`, and the arbors that pass through them; colors run from zmin to zmax."""
        for p in m.parts:
            if not (p["lo"] in layers or (p["k"] == "shaft" and p["lo"] <= max(layers) and p["hi"] >= min(layers))):
                continue
            col = viridis((p["lo"] - zmin) / max(1, zmax - zmin))
            c = (p["p"][0] * k, p["p"][1] * k)
            if p["k"] == "gear":
                self.circle("gear", c, p["r"] * k, f'fill="{col}" stroke="black" stroke-width="0.8" opacity="0.45"')
                self.text("label", c, [p["n"], Z[p["n"]]], 9)
            elif p["k"] == "shaft":
                self.circle("arbor", c, p["r"] * k, 'fill="black" opacity="0.85"')
            elif p["k"] == "zone":
                self.circle("zone", c, p["r"] * k, f'fill="none" stroke="{col}" stroke-width="1.7" stroke-dasharray="6.3 2.7"')
            elif p["k"] == "sector":
                self.wedge("sweep", p["r"] * k, p["dir"] - p["half"], p["dir"] + p["half"],
                           f'fill="{col}" stroke="black" stroke-width="0.7" opacity="0.25"')

    def svg(self):
        """The panel as a list of SVG elements: the shapes, the box with its marks every TICK mm, the title, the lettering."""
        x0, x1, y0, y1 = self.lim
        box = f'x="{self.left:.2f}" y="{self.top:.2f}" width="{self.w:.2f}" height="{self.h:.2f}"'
        out = [f'<clipPath id="panel{self.column}"><rect {box}/></clipPath>',
               f'<g clip-path="url(#panel{self.column})">', *self.shapes, "</g>",
               f'<rect class="frame" {box} fill="none" stroke="black" stroke-width="1"/>',
               svg_text("title", self.left + self.w / 2, self.top - 12, [self.title], 15)]
        for v in range(math.ceil(x0 / TICK) * TICK, math.floor(x1 / TICK) * TICK + 1, TICK):
            x, y = self.left + (v - x0) * self.s, self.top + self.h
            out.append(f'<line class="tick" x1="{x:.2f}" y1="{y:.2f}" x2="{x:.2f}" y2="{y + 5:.2f}" stroke="black"/>')
            out.append(svg_text("tick", x, y + 14, [v], 10))
        for v in range(math.ceil(y0 / TICK) * TICK, math.floor(y1 / TICK) * TICK + 1, TICK):
            x, y = self.left, self.top + (y1 - v) * self.s
            out.append(f'<line class="tick" x1="{x - 5:.2f}" y1="{y:.2f}" x2="{x:.2f}" y2="{y:.2f}" stroke="black"/>')
            out.append(svg_text("tick", x - 8, y, [v], 10, anchor="end"))
        return out + self.texts


def draw(back, front, k, path):
    """Write the picture of a layout to the SVG file `path`: behind b1, on b1 up to the Strap, on the Circular Plate."""
    bi = back.info
    N, Gp = bi["pos"]["N"], bi["pos"]["G"]
    W, bot, top = bi["plate"]
    pan = Panel(0, (-W * k - 15, W * k + 15, bot * k - 15, top * k + 15),
                "Behind b1, seen from the front (dotted red: the grooves' ends and the small dials)")
    for cen, rin, rout in ((N, bi["rin_m"], bi["rout_m"]), (Gp, bi["rin_s"], bi["rout_s"])):
        for r in (rin, rout):
            pan.circle("dial", (cen[0] * k, cen[1] * k), r * k, DIAL)
    for nm in ("O", "Q", "I"):
        pan.circle("dial", (bi["pos"][nm][0] * k, bi["pos"][nm][1] * k), bi["rsub"] * k, SUBDIAL)
    pan.parts(back, k, set(range(BACKPLATE, 4)), -7, 3)
    pan.rect("plate", (-W * k, bot * k), 2 * W * k, (top - bot) * k, PLATE)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {PAGE_W} {PAGE_H}" font-family="sans-serif">',
           f'<rect class="page" width="{PAGE_W}" height="{PAGE_H}" fill="white"/>',
           svg_text("caption", PAGE_W / 2, 24, [f"Gear layout at {k:g}x original size (mm). Color = layer; black dots = arbors and "
                                                "pillars; wedges = follower sweeps"], 15),
           *pan.svg()]
    lim = (R_B1 + 9) * k
    for column, layers, title in ((1, set(range(1, 10)), "On b1, up to the Strap (Moon, nodes, Mercury, Venus)"),
                                  (2, set(range(11, 18)), "On the Circular Plate (Sun, Mars, Jupiter, Saturn)")):
        pan = Panel(column, (-lim, lim, -lim, lim), title)
        pan.circle("plate", (0, 0), R_B1 * k, PLATE)
        pan.parts(front, k, layers, min(layers), max(layers))
        for s_, a_ in SPOKE.items():
            pan.line("spoke", (0, 0), pol(R_B1 * k, a_), 'stroke="gray" stroke-width="0.7"')
            pan.text("spoke", pol((R_B1 + 4) * k, a_), [s_], 14, "gray")
        out += pan.svg()
    with open(path, "w", newline="\n", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n</svg>\n")


def write_csv(back, front, k, path):
    names = {v_: n for n, v_ in list(LZ.items())}
    fn = {v_: n for n, v_ in FZ.items()}
    rows = []
    for mdl, zone, lz in ((back, "behind b1", names), (front, "on b1", fn)):
        for p in mdl.parts:
            if p["k"] != "gear":
                continue
            g = p["n"]
            rows.append({"gear": g, "teeth": Z[g], "zone": zone, "layer": lz[p["lo"]], "arbor": S.G[g]["arbor"],
                         "module_original_mm": f"{MOD[g]:.4f}", "module_printed_mm": f"{MOD[g]*k:.4f}",
                         "pitch_radius_printed_mm": f"{rp(g)*k:.3f}", "tip_radius_printed_mm": f"{rt(g)*k:.3f}",
                         "x_printed_mm": f"{p['p'][0]*k:.3f}", "y_printed_mm": f"{p['p'][1]*k:.3f}",
                         "source": S.G[g]["src"]})
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scale", type=float, default=1.85, help="printed size / original size (default 1.85)")
    ap.add_argument("--min-module", type=float, default=0.92, help="smallest printed tooth module, mm (default 0.92)")
    ap.add_argument("--hub", type=float, default=3.6, help="printed radius of an arbor with its sleeve, mm")
    ap.add_argument("--bed", type=float, default=250.0, help="usable print bed, mm (square)")
    ap.add_argument("--search", action="store_true", help="look again for the gearing in front of b1, in place of the "
                    "design's (the result differs from machine to machine)")
    ap.add_argument("--iters", type=int, default=40000, help="steps of that search (default 40000)")
    ap.add_argument("--seed", type=int, default=3, help="its random seed (default 3)")
    ap.add_argument("--layer", type=float, default=5.0, help="printed layer pitch in mm (gear + spacer)")
    ap.add_argument("--out", default=".", help="the folder to write layout.csv, layout_meta.json and layout.svg to "
                    "(default: here)")
    a = ap.parse_args(argv)
    k = a.scale
    set_modules(a.min_module / k)
    shaft = a.hub / k           # arbor radius and clearance at the printed size, in original mm
    cl = 0.75 / k
    xf = search(lambda x: build_front(x, shaft, cl), FRONT_BOUNDS, a.iters, a.seed) if a.search else FRONT_DESIGN
    back, front = build_back(shaft, cl), build_front(xf, shaft, cl)
    nb, eb = report("Behind b1 (lunar train, back dials)", back, k)
    nf, ef = report("In front of b1 (Cosmos gearing)", front, k)
    bi, fi = back.info, front.info
    print("\n=== Result ===")
    print("back axles (original mm):", {n: (round(p[0], 1), round(p[1], 1)) for n, p in bi["pos"].items()
                                        if n not in ("B", "B3", "E3", "E6")})
    print("front variables:", {n: round(v, 1) for n, v in zip(FRONT_VARS, xf)})
    print(f"Metonic dial centre {bi['pos']['N'][1]:.1f} mm above b, Saros centre {-bi['pos']['G'][1]:.1f} mm below (original scale)")
    print(f"Metonic groove radius {bi['rin_m']:.1f}-{bi['rout_m']:.1f}, Saros {bi['rin_s']:.1f}-{bi['rout_s']:.1f}; "
          f"gap between the dials' scales {bi['gap']:.1f}")
    W, Hh = 2 * bi["plate"][0], bi["plate"][2] - bi["plate"][1]
    print(f"Back plate {W:.0f} x {Hh:.0f} mm original (surviving plate about 171 x 316) -> {W*k:.0f} x {Hh*k:.0f} mm printed")
    print(f"Pin-train layers on the CP: {fi['ztrain']}; true Sun epicycle {fi['sun_i']:.1f} mm from centre")
    nl = bi["layers_behind"] + 2 + 1 + 9 + 5 + 1
    depth = nl * a.layer + 4 * 4 + 2 * 3
    print(f"Layers: {bi['layers_behind']} behind the Main Plate, 2 + b1 in front of it, 9 to the Strap, 5 to the CP, 1 in front = {nl}")
    print(f"Printed depth at {a.layer:g} mm per layer plus plates: about {depth:.0f} mm; largest gear b1 {2*rt('b1')*k:.0f} mm across")
    meta = {"scale": k, "min_module": a.min_module, "hub": a.hub, "bed": a.bed, "layer_pitch": a.layer,
            "back": {n_: [p[0] * k, p[1] * k] for n_, p in bi["pos"].items()},
            "front": {n_: [p[0] * k, p[1] * k] for n_, p in fi["pos"].items()},
            "back_layers": bi["lay"], "dials": {"metonic": [bi["rin_m"] * k, bi["rout_m"] * k],
                                                "saros": [bi["rin_s"] * k, bi["rout_s"] * k]},
            "dial_start_deg": bi["starts"], "subdial_radius": bi["rsub"] * k, "back_plate": [v * k for v in bi["plate"]],
            "cp_train_layers": fi["ztrain"], "strap_direction_deg": fi["sdir"],
            "pillars": [[n_, p[0] * k, p[1] * k] for n_, p, _, _ in fi["pillars"]],
            "spokes_deg": SPOKE, "k_axis_radius": cd("e5", "k1") * k}
    with open(os.path.join(a.out, "layout_meta.json"), "w", newline="\n", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)
    n = write_csv(back, front, k, os.path.join(a.out, "layout.csv"))
    draw(back, front, k, os.path.join(a.out, "layout.svg"))
    print(f"Wrote layout.csv ({n} gears placed), layout_meta.json, layout.svg")
    mods = sorted(set(round(MOD[g] * k, 3) for g in Z))
    big = sorted(((2 * rt(g) * k, g) for g in Z), reverse=True)[:3]
    print(f"Printed tooth modules {mods[0]:.2f} to {mods[-1]:.2f} mm; largest gears: "
          + ", ".join(f"{g} {d:.0f} mm" for d, g in big) + f"; bed {a.bed:.0f} mm: "
          + ("all gears fit" if big[0][0] <= a.bed - 5 else "LARGEST GEAR DOES NOT FIT"))
    print("RESULT:", "no collisions" if nb + nf == 0 and eb + ef < 1e-6 and bi["gap"] >= 0 else "UNRESOLVED CONFLICTS")


if __name__ == "__main__":  # pragma: no cover
    main()
