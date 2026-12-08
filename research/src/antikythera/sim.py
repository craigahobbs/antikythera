#!/usr/bin/env python3
"""
Antikythera mechanism: master gear table and kinematic simulator.

Gear data
  * 35 gears for a1, b1 and everything behind b1: tooth counts of the surviving
    gears are from Freeth et al. 2021, Supplementary Table S8; the seven lost
    gears needed to complete those trains (m3, n1, n2, n3, p1, p2, q1) are the
    accepted hypothetical ones, with counts fixed here by the dial periods.
  * 34 gears in front of b1: the Cosmos model of Freeth et al. 2021
    (Supplementary Figs. S21 and S23, Table S9), including the surviving
    63-tooth gear of Fragment D and the Moon-phase crown gear of Fragment C.
  Total 69, as in that paper.

What it does
  1. Propagates exact rotation rates (fractions, signed) through fixed-axis and
     epicyclic meshes, starting from the main wheel b1 = +1 turn per year.
  2. Checks every output against its target period and direction.
  3. Simulates pointer positions, including the pin-and-slot anomalies, and
     compares them with PyEphem over a test span; checks eclipse seasons.
  4. Compares the day counts a user would read off the model with the
     Front Cover Inscription.
  5. Writes gear_table.csv and errors.csv.

Usage
  python3 -m antikythera.sim
  python3 -m antikythera.sim --module 0.92 --start 2000/1/6 --years 36 --step 2
Requires: numpy, ephem

Conventions
  Rates are turns per tropical year; b1 is +1. A positive rate on the central
  axis means motion in the same sense as the Sun through the zodiac.
"""
import argparse
import csv
import math
from fractions import Fraction as Fr

import ephem
import numpy as np

# ---------------------------------------------------------------------------
# 1. Arbors. Value = the rotating part the arbor's axis is mounted on
#    (None = axis fixed in the frame). FIX is the frame itself (rate 0).
#    The Strap and Circular Plate are pinned to b1 by pillars, so anything on
#    them is "mounted on B".
# ---------------------------------------------------------------------------
ARBORS = {
    "FIX": None, "A": None, "B": None, "C": None, "D": None, "E": None,
    "E3": None, "K1": "E3", "K2": "E3", "E6": None, "B3": None,
    "L": None, "M": None, "N": None, "O": None, "Pa": None, "Q": None,
    "F": None, "G": None, "H": None, "I": None,
    # between b1 and the Strap
    "ME1": "B", "MEI": "B", "ME2": "B",
    "DRE": "B", "DRT": None,
    "VE1": "B", "VEI": "B", "VE2": "B",
    "PHB": "B3",
    # on the Circular Plate
    "X52": "B", "X64": "B", "SUE": "B",
    "MAI": "B", "MA5": "B", "MA6": "B", "MAO": None,
    "JUI": "B", "JU5": "B", "JU6": "B", "JUO": None,
    "SAI": "B", "SA5": "B", "SA6": "B", "SAO": None,
}

# ---------------------------------------------------------------------------
# 2. Gears, in dependency order.
#    (id, teeth, arbor, driven_by, mesh, source, function)
#    mesh: "gear" = ordinary mesh; "pin" = pin-and-slot (same mean rate);
#          None = rides on an arbor whose rate is already known.
# ---------------------------------------------------------------------------
S, H, M = "surviving (Table S8)", "lost, accepted reconstruction", "Freeth et al. 2021 model"
GEARS = [
    # main drive
    ("b1", 223, "B", None, None, S, "Main wheel, 1 turn per year; carries Strap and Circular Plate"),
    ("b2", 64, "B", None, None, S, "Drives lunar and back-dial trains"),
    ("a1", 48, "A", "b1", "gear", S, "Crank input (contrate gear)"),
    # lunar train
    ("c1", 38, "C", "b2", "gear", S, "Lunar train"),
    ("c2", 48, "C", None, None, S, "Lunar train"),
    ("d1", 24, "D", "c2", "gear", S, "Lunar train"),
    ("d2", 127, "D", None, None, S, "Lunar train (127 = half of 254)"),
    ("e2", 32, "E", "d2", "gear", S, "Moon mean sidereal rate, 254 in 19 years"),
    ("e5", 50, "E", None, None, S, "Drives pin gear on the e3 platform"),
    # back-dial train
    ("l1", 38, "L", "b2", "gear", S, "Back-dial train"),
    ("l2", 53, "L", None, None, S, "Back-dial train"),
    ("m1", 96, "M", "l2", "gear", S, "Back-dial train"),
    ("m2", 15, "M", None, None, S, "Drives Metonic pointer"),
    ("m3", 27, "M", None, None, H, "Drives e3 platform"),
    # lunar anomaly platform
    ("e3", 223, "E3", "m3", "gear", S, "Platform for the lunar pin-and-slot; turns with the Moon's apsides"),
    ("e4", 188, "E3", None, None, S, "Drives Saros train"),
    ("k1", 50, "K1", "e5", "gear", S, "Carries pin (lunar anomaly)"),
    ("k2", 50, "K2", "k1", "pin", S, "Slotted gear, eccentric to k1"),
    ("e6", 50, "E6", "k2", "gear", S, "Returns varying Moon motion to axis e"),
    ("e1", 32, "E6", None, None, S, "Moon output"),
    ("b3", 32, "B3", "e1", "gear", S, "Moon pointer arbor"),
    # Metonic, games, Callippic
    ("n1", 53, "N", "m2", "gear", H, "Metonic pointer: 5 turns in 19 years"),
    ("n2", 57, "N", None, None, H, "Drives games dial"),
    ("n3", 15, "N", None, None, H, "Drives 76-year train"),
    ("o1", 60, "O", "n2", "gear", S, "Games (4-year) pointer; Fragment B"),
    ("p1", 60, "Pa", "n3", "gear", H, "76-year train"),
    ("p2", 12, "Pa", None, None, H, "76-year train"),
    ("q1", 60, "Q", "p2", "gear", H, "Callippic (76-year) pointer"),
    # Saros and exeligmos
    ("f1", 53, "F", "e4", "gear", S, "Saros train"),
    ("f2", 30, "F", None, None, S, "Saros train"),
    ("g1", 54, "G", "f2", "gear", S, "Saros pointer: 4 turns in 223 months"),
    ("g2", 20, "G", None, None, S, "Exeligmos train"),
    ("h1", 60, "H", "g2", "gear", S, "Exeligmos train"),
    ("h2", 15, "H", None, None, S, "Exeligmos train"),
    ("i1", 60, "I", "h2", "gear", S, "Exeligmos pointer: 1 turn in 3 Saros"),
    # ---- between b1 and the Strap (Supplementary Fig. S21)
    ("f51", 51, "FIX", None, None, M, "Fixed gear shared by Mercury and Venus; on a tube through b1 fixed to the Main Plate"),
    ("me2", 72, "ME1", "f51", "gear", M, "Mercury, arbor on spoke A"),
    ("me3", 89, "ME1", None, None, M, "Mercury"),
    ("me4", 40, "MEI", "me3", "gear", M, "Mercury idler, on the Strap"),
    ("me5", 20, "ME2", "me4", "gear", M, "Mercury epicycle; pin on attached disk; 1513 returns in 480 years"),
    ("f49", 49, "FIX", None, None, M, "Fixed gear for the nodes (no physical evidence for a node display)"),
    ("dr2", 62, "DRE", "f49", "gear", M, "Nodes, arbor on spoke B"),
    ("dr3", 64, "DRE", None, None, M, "Nodes"),
    ("dr4", 48, "DRT", "dr3", "gear", M, "Dragon hand tube: -5/93 turn per year"),
    ("ve2", 44, "VE1", "f51", "gear", M, "Venus, arbor on spoke C"),
    ("ve3", 34, "VE1", None, None, M, "Venus"),
    ("ve4", 26, "VEI", "ve3", "gear", M, "Venus idler, on the D-plate"),
    ("r1", 63, "VE2", "ve4", "gear", S, "Venus epicycle with attached disk and pin; Fragment D; 289 returns in 462 years"),
    ("b0", 20, "B", None, None, M, "Mean Sun gear (bar from spoke D) feeding the Moon phase"),
    ("mp1", 20, "PHB", "b0", "gear", S, "Moon-phase crown gear, Fragment C (listed as q1 in Table S8)"),
    # ---- on the Circular Plate (Supplementary Fig. S23)
    ("f56", 56, "FIX", None, None, M, "Fixed gear for true Sun and outer planets; on a sub-plate behind the Front Plate"),
    ("x52", 52, "X52", "f56", "gear", M, "Shared by true Sun and Saturn; front of the Circular Plate"),
    ("su3", 56, "SUE", "x52", "gear", M, "True Sun epicycle: keeps a fixed direction; eccentric pin drives a follower"),
    ("x64", 64, "X64", "f56", "gear", M, "Shared by Mars and Jupiter; front of the Circular Plate"),
    ("ma3", 38, "X64", None, None, M, "Mars"),
    ("ma4", 40, "MAI", "ma3", "gear", M, "Mars idler"),
    ("ma5", 71, "MA5", "ma4", "gear", M, "Mars pin gear: 133 returns in 284 years"),
    ("ma6", 80, "MA6", "ma5", "pin", M, "Mars slot gear, eccentric to the pin gear"),
    ("ma7", 80, "MAO", "ma6", "gear", M, "Mars output tube: 151 circuits in 284 years"),
    ("ju3", 45, "X64", None, None, M, "Jupiter"),
    ("ju4", 40, "JUI", "ju3", "gear", M, "Jupiter idler"),
    ("ju5", 43, "JU5", "ju4", "gear", M, "Jupiter pin gear: 315 returns in 344 years"),
    ("ju6", 65, "JU6", "ju5", "pin", M, "Jupiter slot gear"),
    ("ju7", 65, "JUO", "ju6", "gear", M, "Jupiter output tube: 29 circuits in 344 years"),
    ("sa3", 61, "X52", None, None, M, "Saturn"),
    ("sa4", 40, "SAI", "sa3", "gear", M, "Saturn idler"),
    ("sa5", 68, "SA5", "sa4", "gear", M, "Saturn pin gear: 427 returns in 442 years"),
    ("sa6", 86, "SA6", "sa5", "pin", M, "Saturn slot gear"),
    ("sa7", 86, "SAO", "sa6", "gear", M, "Saturn output tube: 15 circuits in 442 years"),
]

G = {g[0]: dict(zip(("id", "z", "arbor", "by", "mesh", "src", "fn"), g)) for g in GEARS}


def propagate():
    rate = {"FIX": Fr(0), "B": Fr(1)}
    for g in GEARS:
        gid, z, arb, by, mesh, *_ = g
        if by is None:
            if arb not in rate:
                raise ValueError(f"{gid}: arbor {arb} has no rate yet")
            continue
        d = G[by]
        car = ARBORS[arb] or ARBORS[d["arbor"]]
        c = rate[car] if car else Fr(0)
        wd = rate[d["arbor"]]
        w = wd if mesh == "pin" else c - Fr(d["z"], z) * (wd - c)
        if arb in rate and rate[arb] != w:
            raise ValueError(f"{gid}: conflicting rate on {arb}")
        rate[arb] = w
    return rate


RATE = propagate()


def rel(arb):
    car = ARBORS[arb]
    return RATE[arb] - (RATE[car] if car else 0)


# ---------------------------------------------------------------------------
# 3. Checks (exact). signed=True also tests the direction.
# ---------------------------------------------------------------------------
SYN = Fr(235, 19)
CHECKS = [
    # name, measured, target, signed, note
    ("Moon pointer", RATE["B3"], Fr(254, 19), True, "254 sidereal months in 19 years, same sense as the Sun"),
    ("Moon anomaly (pin vs platform)", abs(RATE["E"] - RATE["E3"]), Fr(254, 19) - Fr(477, 4237), False, "anomalistic month"),
    ("Apsides platform sense", RATE["E3"] / RATE["E"], Fr(477, 4237) / Fr(254, 19), True, "same sense as the Moon on axis e"),
    ("Moon phase ball (vs pointer)", abs(rel("PHB")), SYN, False, "1 turn per synodic month"),
    ("Metonic pointer", abs(RATE["N"]), Fr(5, 19), False, "5-turn spiral, 235 cells in 19 years"),
    ("Callippic pointer", abs(RATE["Q"]), Fr(1, 76), False, "1 turn in 76 years"),
    ("Games pointer", abs(RATE["O"]), Fr(1, 4), False, "1 turn in 4 years"),
    ("Saros pointer", abs(RATE["G"]), SYN * 4 / 223, False, "4-turn spiral, 223 months"),
    ("Exeligmos pointer", abs(RATE["I"]), SYN / (3 * 223), False, "1 turn in 669 months"),
    ("Nodes (dragon hand)", RATE["DRT"], Fr(-5, 93), True, "regresses once in 18.6 years"),
    ("Mercury epicycle (vs b1)", rel("ME2"), Fr(1513, 480), True, "prograde on its epicycle"),
    ("Venus epicycle (vs b1)", rel("VE2"), Fr(289, 462), True, "462 read on the front cover"),
    ("True Sun epicycle (absolute)", RATE["SUE"], Fr(0), True, "holds a fixed direction"),
    ("Mars ring, mean", RATE["MAO"], Fr(151, 284), True, "284 years - 133 returns"),
    ("Jupiter ring, mean", RATE["JUO"], Fr(29, 344), True, "344 years - 315 returns"),
    ("Saturn ring, mean", RATE["SAO"], Fr(15, 442), True, "442 years - 427 returns; 442 read on the front cover"),
    ("Mars anomaly (ring vs b1)", RATE["MAO"] - 1, Fr(-133, 284), True, "reversed by the 80~80 pair"),
    ("Jupiter anomaly (ring vs b1)", RATE["JUO"] - 1, Fr(-315, 344), True, "reversed by the 65~65 pair"),
    ("Saturn anomaly (ring vs b1)", RATE["SAO"] - 1, Fr(-427, 442), True, "reversed by the 86~86 pair"),
]

TROP = 365.24219
REAL_DAYS = {
    "Moon pointer": 27.321662, "Moon anomaly (pin vs platform)": 27.554550,
    "Moon phase ball (vs pointer)": 29.530589, "Saros pointer": 223 * 29.530589 / 4,
    "Nodes (dragon hand)": 6798.38, "Mercury epicycle (vs b1)": 115.8775,
    "Venus epicycle (vs b1)": 583.9214, "Mars anomaly (ring vs b1)": 779.9361,
    "Jupiter anomaly (ring vs b1)": 398.8840, "Saturn anomaly (ring vs b1)": 378.0919,
}


def report_checks():
    print("\n=== Output checks (exact gear ratios; 'dir' = direction also tested) ===")
    print(f"{'Output':32} {'turns/yr':>14} {'target':>14}  ok  dir  period (d)   real (d)")
    bad = 0
    for name, m, t, signed, note in CHECKS:
        ok = m == t
        bad += not ok
        per = f"{TROP/abs(float(m)):10.3f}" if m and name != "Apsides platform sense" else "         -"
        real = REAL_DAYS.get(name)
        rs = f"{real:10.3f}" if real else "         -"
        print(f"{name:32} {str(m):>14} {str(t):>14}  {'yes' if ok else 'NO ':3} {'yes' if signed else ' - ':3} {per} {rs}   {note}")
    ap = 1 / float(abs(RATE["E3"]))
    print(f"\nLunar apsides (e3 platform): one turn in {ap:.4f} yr (real 8.8504 yr, {100*(ap-8.8504)/8.8504:+.2f}%)")
    print(f"Crank: {abs(RATE['A'])} = {float(abs(RATE['A'])):.3f} turns per year")
    print(f"{len(CHECKS)-bad} of {len(CHECKS)} checks pass")
    return bad


# ---------------------------------------------------------------------------
# 4. Gear table for CAD
# ---------------------------------------------------------------------------
def write_table(path, module):
    rows = []
    for gid, z, arb, by, mesh, src, fn in GEARS:
        w = RATE[arb]
        cd = ""
        if by and mesh == "gear":
            cd = f"{module * (z + G[by]['z']) / 2:.2f}"
        elif by and mesh == "pin":
            cd = "eccentric (see pin-and-slot report)"
        rows.append({
            "gear": gid, "teeth": z, "arbor": arb,
            "mounted_on": {None: "frame", "B": "b1 / Strap / Circular Plate", "E3": "e3 platform", "B3": "Moon pointer"}[ARBORS[arb]]
            if arb != "FIX" else "frame (does not turn)",
            "driven_by": by or "", "mesh": mesh or "same arbor",
            "turns_per_year_exact": str(w), "turns_per_year": f"{float(w):.8f}",
            "period_days": f"{TROP/abs(float(w)):.4f}" if w else "fixed",
            "pitch_diameter_mm": f"{module*z:.2f}", "center_distance_to_driver_mm": cd,
            "source": src, "function": fn,
        })
    with open(path, "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)
    n = {k: sum(1 for g in GEARS if g[5] == k) for k in (S, H, M)}
    print(f"\nWrote {path}: {len(GEARS)} gears ({n[S]} surviving, {n[H]} lost but accepted, "
          f"{n[M]} from the 2021 Cosmos model), module {module} mm")
    print(f"Tooth size against the original (mean module 0.495 mm): {module/0.495:.2f}x; "
          f"b1 pitch diameter {module*223:.0f} mm (original 128.8 mm)")


# ---------------------------------------------------------------------------
# 5. Simulation
# ---------------------------------------------------------------------------
D = math.radians
J2000 = 2451545.0
SUN_L0, SUN_APOGEE = 280.46646, 102.94
MOON_L0, MOON_M0, NODE0 = 218.3165, 134.963, 125.0446
# Supplementary Table S9, original scale (mm)
S9_INNER = {"Mercury": (36.0, 14.04), "Venus": (27.8, 20.01)}      # centre to epicycle, pin distance
S9_OUTER = {"Mars": (6.58, 10.00), "Jupiter": (1.58, 8.22), "Saturn": (1.50, 14.37)}  # offset, pin distance
# The size of each planet's circle in the model: the pin's distance over the epicycle's distance from the centre
# (Mercury, Venus) or over the offset between the two axes (Mars, Jupiter, Saturn). The 2021 study took these from
# modern orbit sizes, so they are close to the orbit radii in AU, but the model is tested with its own numbers.
PIN_RATIO = {**{name: d / i for name, (i, d) in S9_INNER.items()}, **{name: d / o for name, (o, d) in S9_OUTER.items()}}
# name: heliocentric mean longitude J2000, pin ratio, epicycle/pin arbor, inner?, output arbor
PLANETS = {
    "Mercury": (252.2509, PIN_RATIO["Mercury"], "ME2", True, None),
    "Venus": (181.9798, PIN_RATIO["Venus"], "VE2", True, None),
    "Mars": (355.4330, PIN_RATIO["Mars"], "MA5", False, "MAO"),
    "Jupiter": (34.3515, PIN_RATIO["Jupiter"], "JU5", False, "JUO"),
    "Saturn": (50.0774, PIN_RATIO["Saturn"], "SA5", False, "SAO"),
}
# Sun: Hipparchus's eccentricity. Moon: axis offset 1.1 mm over a pin distance of 10 mm, which
# gives the Moon's true swing of about 6.3 degrees (the pin distance is this project's choice).
E_SUN, E_MOON, INCL = 1 / 24, 0.11, 5.145
MOON_OFFSET = 1.1          # axis offset of the lunar pin-and-slot, original mm


def anomaly_rate(name):
    """Signed rate of the planet-minus-Sun angle, taken from the gears."""
    _, _, arb, inner, out = PLANETS[name]
    return float(rel(arb)) if inner else float(RATE[out] - RATE["B"])


def mech(t):
    """Pointer longitudes (deg) at t tropical years from J2000, from gear rates."""
    out = {}
    lsm = SUN_L0 + 360 * float(RATE["B"]) * t
    Ms = D(lsm - SUN_APOGEE)
    out["Sun"] = lsm + math.degrees(math.atan2(-E_SUN * math.sin(Ms), 1 + E_SUN * math.cos(Ms)))
    lm = MOON_L0 + 360 * float(RATE["B3"]) * t
    peri = (MOON_L0 - MOON_M0) + 360 * float(abs(RATE["E3"])) * t
    Mm = D(lm - peri)
    out["Moon"] = lm + math.degrees(math.atan2(E_MOON * math.sin(Mm), 1 - E_MOON * math.cos(Mm)))
    for name, (L0, a, _, _, _) in PLANETS.items():
        anom = D((L0 - (SUN_L0 - 180)) - 180 + 360 * anomaly_rate(name) * t)
        out[name] = lsm + math.degrees(math.atan2(a * math.sin(anom), 1 + a * math.cos(anom)))
    out["Node"] = NODE0 + 360 * float(RATE["DRT"]) * t
    return out


def wrap(x):
    return (x + 180) % 360 - 180


def run_ephem(start, years, step, err_path):
    bodies = {"Sun": ephem.Sun(), "Moon": ephem.Moon(), "Mercury": ephem.Mercury(),
              "Venus": ephem.Venus(), "Mars": ephem.Mars(), "Jupiter": ephem.Jupiter(),
              "Saturn": ephem.Saturn()}
    d0 = ephem.Date(start)
    n = int(years * 365.25 / step)
    if n < 1:
        raise ValueError("the test span is shorter than one step")
    names = list(bodies)
    err = {k: np.zeros(n) for k in names}
    with open(err_path, "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["date"] + [f"{k}_error_deg" for k in names])
        for i in range(n):
            d = ephem.Date(d0 + i * step)
            t = (float(d) + 2415020.0 - J2000) / TROP
            m = mech(t)
            row = [str(d).split()[0]]
            for k, b in bodies.items():
                b.compute(d)
                lon = math.degrees(float(ephem.Ecliptic(b, epoch=d).lon))
                err[k][i] = wrap(m[k] - lon)
                row.append(f"{err[k][i]:.3f}")
            wr.writerow(row)
    print(f"\n=== Pointer error vs PyEphem, {start} + {years} yr, every {step} d ===")
    print(f"{'Body':9} {'mean':>7} {'RMS':>7} {'max |err|':>10}  (degrees)")
    for k in names:
        e = err[k]
        print(f"{k:9} {e.mean():7.2f} {np.sqrt((e**2).mean()):7.2f} {np.abs(e).max():10.2f}")
    print("\n=== Eclipse possibilities at syzygy (latitude test) ===")
    moon = ephem.Moon()
    lim = {"solar": 1.55, "lunar": 1.0}
    end = ephem.Date(d0 + years * 365.25)
    for kind, fn in (("solar", ephem.next_new_moon), ("lunar", ephem.next_full_moon)):
        r = [0, 0, 0, 0]
        d = d0
        while True:
            d = fn(d)
            if d > end:
                break
            moon.compute(d)
            beta = math.degrees(float(ephem.Ecliptic(moon, epoch=d).lat))
            m = mech((float(d) + 2415020.0 - J2000) / TROP)
            bm = INCL * math.sin(D(m["Moon"] - m["Node"]))
            real, pred = abs(beta) < lim[kind], abs(bm) < lim[kind]
            r[0] += real
            r[1] += real and pred
            r[2] += real and not pred
            r[3] += pred and not real
            d = ephem.Date(d + 1)
        print(f"{kind:5}: {r[0]} real, model flags {r[1]} of them, misses {r[2]}, false alarms {r[3]} "
              f"(|lat| < {lim[kind]} deg)")


def pin_report(module):
    k = module / 0.495
    print(f"\n=== Pin-and-slot geometry: published (Table S9) and at this tooth size ({k:.2f}x) ===")
    for name, (i, d) in S9_INNER.items():
        print(f"{name:8} follower on central axis: epicycle {i:5.1f} mm from centre, pin at {d:5.2f} mm "
              f"(ratio {d/i:.3f}) -> {i*k:5.1f} and {d*k:5.1f} mm")
    for name, (o, d) in S9_OUTER.items():
        print(f"{name:8} eccentric gear pair:      axis offset {o:5.2f} mm, pin at {d:5.2f} mm "
              f"(ratio {d/o:.2f}) -> {o*k:5.2f} and {d*k:5.1f} mm")
    print(f"Moon     eccentric gear pair k1/k2: offset about {MOON_OFFSET} mm originally -> {MOON_OFFSET*k:.1f} mm")


FCI = {  # front-cover day counts (Anastasiou et al. 2016); None = lost
    "Venus": {"superior conjunction to greatest evening elongation": 224,
              "greatest elongation to inferior conjunction": 68,
              "morning station to greatest morning elongation": 49},
    "Mars": {"station to conjunction": 349, "retrograde (station to station)": 82},
    "Jupiter": {"station to conjunction": 139, "retrograde (station to station)": 120},
    "Saturn": {"station to conjunction": None, "retrograde (station to station)": None},
    "Mercury": {"superior conjunction to greatest evening elongation": None,
                "greatest elongation to inferior conjunction": None},
}


def inscription_test():
    """Day counts read off an ideal version of this gear model, against the front
    cover. Jupiter's 120 = 8 + 104 + 8 (pauses included)."""
    print("\n=== Front-cover day counts: ideal gear model vs inscription ===")
    for name, rows in FCI.items():
        _, a, _, inner, _ = PLANETS[name]
        sig = abs(anomaly_rate(name))
        T = TROP / sig
        t = np.linspace(0, T, 200001)
        ty = t / TROP
        n = 1 + sig if inner else 1 - sig
        v = np.exp(2j * np.pi * ty) + a * np.exp(2j * np.pi * n * ty)
        lam = np.unwrap(np.angle(v))
        el = np.angle(v * np.exp(-2j * np.pi * ty))
        retro = t[np.gradient(lam, t) < 0]
        vals = {"station to conjunction": T - retro[-1],
                "retrograde (station to station)": retro[-1] - retro[0],
                "superior conjunction to greatest evening elongation": t[np.argmax(el)],
                "greatest elongation to inferior conjunction": T / 2 - t[np.argmax(el)],
                "morning station to greatest morning elongation": t[np.argmin(el)] - retro[-1]}
        for key, insc in rows.items():
            print(f"{name:8} {key:52} model {vals[key]:6.1f} d   inscription {insc if insc else 'lost'}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--module", type=float, default=0.92, help="gear module in mm (default 0.92)")
    ap.add_argument("--start", default="2000/1/6", help="test start date, PyEphem format")
    ap.add_argument("--years", type=float, default=36.0, help="test span in years (default 36, two Saros)")
    ap.add_argument("--step", type=float, default=2.0, help="sample step in days")
    ap.add_argument("--table", default="gear_table.csv")
    ap.add_argument("--errors", default="errors.csv")
    a = ap.parse_args(argv)
    if a.years * 365.25 < a.step:
        ap.error("--years must cover at least one --step")
    failed = report_checks()
    write_table(a.table, a.module)
    pin_report(a.module)
    inscription_test()
    run_ephem(a.start, a.years, a.step, a.errors)
    if failed:
        raise SystemExit(f"{failed} gear-train checks failed")


if __name__ == "__main__":  # pragma: no cover
    main()
