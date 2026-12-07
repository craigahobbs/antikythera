#!/usr/bin/env python3
"""
Antikythera mechanism: printable parts, release 0.1 (gear set and test board).

Reads layout.csv and layout_meta.json (written by antikythera_layout.py) and
writes STL files, a print manifest and a check report into ./parts.

What is generated
  * every spur gear (66 of the 69 gears; the three crown gears a1, b0, mp1 are
    not generated yet), as involute gears with 20 degree pressure angle,
    profile shift on pinions under 17 teeth, and backlash allowance;
  * pin holes and slots for the pin-and-slot pairs; pin disks for Mercury and Venus;
  * hexagonal sleeves and spacer rings for the plain arbors (gears on one arbor
    are locked together by a sleeve that turns on a fixed 3 mm steel pin);
  * a test board in bed-sized tiles with a pin hole at every arbor behind b1,
    with joining straps; and a small coupon for tuning pin-hole fit.

What is provisional
  * gears on the two nested axes (b and e), the central output gears, the fixed
    gears and the eccentric pin/slot pairs get a plain 3.3 mm pilot bore: their
    final bores depend on the tube stack and stepped studs, not designed yet;
  * b1's spokes carry the published arbor positions, but its hub is a pilot bore.

Checks run on every part: closed (watertight) mesh, fits the bed, and for every
meshing pair a 2D sweep through one tooth pitch looking for interference.

Usage:  python3 antikythera_parts.py [--thickness 4] [--backlash 0.10]
Requires: numpy, shapely, trimesh, mapbox-earcut, manifold3d
"""
import argparse
import csv
import json
import math
import os

import numpy as np
import trimesh
from shapely import affinity
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

import antikythera_layout as L
import antikythera_sim as S

ALPHA = math.radians(20)
PIN, PIN_FREE, PIN_PRESS = 3.0, 3.3, 3.0       # steel pin, running bore, press-fit hole (mm)
HEX_AF, HEX_BORE_AF = 6.0, 6.2                 # sleeve across flats, gear bore across flats
SMALL_PIN = 2.0                                # pin for pin-and-slot pairs


def inv(a):
    return math.tan(a) - a


def gear_polygon(z, m, x=0.0, backlash=0.10, n=10):
    """Involute spur gear outline, tooth centred on +x. Printed mm."""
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
    return Point(c).buffer(r, quad_segs=n // 4)


def slot(r1, r2, w, ang=0.0):
    sh = unary_union([box(r1, -w / 2, r2, w / 2), circle(w / 2, (r1, 0)), circle(w / 2, (r2, 0))])
    return affinity.rotate(sh, math.degrees(ang), origin=(0, 0))


def extrude(poly, h, z0=0.0):
    polys = list(poly.geoms) if poly.geom_type == "MultiPolygon" else [poly]
    ms = [trimesh.creation.extrude_polygon(p, h) for p in polys]
    msh = trimesh.util.concatenate(ms) if len(ms) > 1 else ms[0]
    msh.apply_translation((0, 0, z0))
    return msh


def union(meshes):
    return meshes[0] if len(meshes) == 1 else trimesh.boolean.union(meshes, engine="manifold")


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--thickness", type=float, default=4.0, help="gear thickness, mm")
    ap.add_argument("--backlash", type=float, default=0.10, help="tooth thinning per gear, mm")
    ap.add_argument("--plate", type=float, default=5.0, help="test board thickness, mm")
    ap.add_argument("--out", default="parts")
    a = ap.parse_args()
    meta = json.load(open("layout_meta.json"))
    k, pitch, bed = meta["scale"], meta["layer_pitch"], meta["bed"]
    L.set_modules(meta["min_module"] / k)
    rows = {r["gear"]: r for r in csv.DictReader(open("layout.csv"))}
    os.makedirs(a.out, exist_ok=True)
    T, boss_h = a.thickness, pitch - a.thickness - 0.2
    mod = {g: L.MOD[g] * k for g in L.Z}

    # profile shift: pinions under 17 teeth, balanced by the wheel
    shift = {g: 0.0 for g in L.Z}
    for g, d in L.MESH:
        if L.Z[g] < 17 and L.Z[g] <= L.Z[d]:
            x = min(0.5, (17 - L.Z[g]) / 17)
            shift[g], shift[d] = x, -x

    nested = {"B", "B3", "E", "E3", "E6", "FIX", "DRT", "MAO", "JUO", "SAO", "K1", "K2", "MA5", "MA6", "JU5",
              "JU6", "SA5", "SA6", "SUE", "ME2", "VE2", "PHB"}
    S9i, S9o = S.S9_INNER, S.S9_OUTER
    pin_feat = {"ma5": ("pin", S9o["Mars"][1] * k), "ju5": ("pin", S9o["Jupiter"][1] * k),
                "sa5": ("pin", S9o["Saturn"][1] * k)}
    for pre, pl in (("ma", "Mars"), ("ju", "Jupiter"), ("sa", "Saturn")):
        o, d = S9o[pl][0] * k, S9o[pl][1] * k
        pin_feat[pre + "6"] = ("slot", d - o - 0.8, d + o + 0.8)
    moon_offset = 1.1 * k                       # axis offset of the lunar pin-and-slot, 1.1 mm originally
    rk = moon_offset / S.E_MOON
    pin_feat["k1"] = ("pin", rk)
    pin_feat["k2"] = ("slot", rk - moon_offset - 0.8, rk + moon_offset + 0.8)

    manifest, profiles, problems = [], {}, []

    def save(name, mesh, kind, qty=1, note="", nozzle="0.4", **extra):
        path = os.path.join(a.out, name + ".stl")
        mesh.export(path)
        ext = mesh.extents
        fits = sorted(ext[:2])[1] <= bed - 5 and ext[2] <= bed
        if not mesh.is_watertight:
            problems.append(f"{name}: mesh not closed")
        if not fits:
            problems.append(f"{name}: does not fit a {bed:.0f} mm bed ({ext[0]:.0f} x {ext[1]:.0f})")
        manifest.append(dict(part=name, file=name + ".stl", kind=kind, qty=qty, size_x_mm=f"{ext[0]:.1f}",
                             size_y_mm=f"{ext[1]:.1f}", height_mm=f"{ext[2]:.1f}",
                             volume_cm3=f"{abs(mesh.volume)/1000:.2f}", closed_mesh="yes" if mesh.is_watertight else "NO",
                             fits_bed="yes" if fits else "NO", nozzle_mm=nozzle, note=note, **extra))

    # ---------------- gears
    spur = [g for g in L.Z if g not in ("a1", "b0", "mp1")]
    for g in spur:
        z, m = L.Z[g], mod[g]
        poly, info = gear_polygon(z, m, shift[g], a.backlash)
        profiles[g] = (poly, info)
        arb = S.G[g]["arbor"]
        pilot = arb in nested
        compound = g in ("p1", "p2")
        bore = circle(PIN_FREE / 2) if (pilot or compound) else hexagon(HEX_BORE_AF)
        cut = [bore]
        note = []
        if pilot:
            note.append("pilot bore 3.3 mm, final bore not designed yet")
        if g in pin_feat:
            f = pin_feat[g]
            if f[0] == "pin":
                cut.append(circle(SMALL_PIN / 2, (f[1], 0)))
                note.append(f"2 mm pin hole at {f[1]:.2f} mm")
            else:
                cut.append(slot(f[1], f[2], SMALL_PIN + 0.3))
                note.append(f"slot {f[1]:.1f} to {f[2]:.1f} mm")
        hub_r = 6.5
        if g == "b1":                                  # four spokes on the published spoke directions
            rim_in = info["rf"] - 15
            pocket = circle(rim_in, n=96).difference(circle(22))
            for ang in meta["spokes_deg"].values():
                pocket = pocket.difference(affinity.rotate(box(0, -13, info["ra"], 13), ang, origin=(0, 0)))
            cut.append(pocket)
            for gg in ("me2", "dr2", "ve2"):              # arbors that stand on the spokes
                cut.append(circle(PIN_PRESS / 2, (float(rows[gg]["x_printed_mm"]), float(rows[gg]["y_printed_mm"]))))
            for _, px, py in meta["pillars"]:
                cut.append(circle(PIN_PRESS / 2, (px, py)))
            note.append("pin holes for the spoke arbors and 8 pillars")
        elif g == "e3":
            cut.append(circle(PIN_PRESS / 2, (meta["k_axis_radius"], 0)))
            note.append("pin hole for the k1/k2 stud")
        elif info["rf"] > 24 and g not in pin_feat:
            rin, rout = hub_r + 3, info["rf"] - 4.5
            if rout - rin > 8:
                pocket = circle(rout, n=96).difference(circle(rin))
                for i in range(6):
                    pocket = pocket.difference(affinity.rotate(box(0, -3, info["ra"], 3), 60 * i + 30, origin=(0, 0)))
                cut.append(pocket)
        body2d = poly.difference(unary_union(cut))
        meshes = [extrude(body2d, T)]
        wall = info["rf"] - (PIN_FREE / 2 if (pilot or compound) else HEX_BORE_AF / math.sqrt(3))
        if wall < 1.2:
            problems.append(f"{g}: only {wall:.2f} mm of material around the bore")
        if info["tip_land"] < 0.25 * m:
            problems.append(f"{g}: pointed teeth (tip land {info['tip_land']:.2f} mm)")
        br = min(hub_r, info["rf"] - 0.3)
        if boss_h > 0 and br > (HEX_BORE_AF / math.sqrt(3) + 1.0) and g not in pin_feat and not compound:
            meshes.append(extrude(circle(br).difference(bore), boss_h + 0.01, T - 0.01))
        profiles[g] = (poly, info)
        if compound:
            profiles[g] = (poly, info, body2d)
            continue
        la = rows[g]["layer"] if g in rows else "on e3"
        save(f"gear_{g}_{z}t", union(meshes), "gear", nozzle="0.2", teeth=z, module_mm=f"{m:.3f}",
             profile_shift=f"{shift[g]:+.2f}", layer=la, arbor=arb, note="; ".join(note))
    # p1 + p2 printed as one piece (the 12-tooth pinion is too small for a hex bore)
    lz = {n_: i for i, n_ in enumerate(["B1", "B2", "B3", "B4", "B5", "B6", "B7"])}
    gap = abs(lz[rows["p1"]["layer"]] - lz[rows["p2"]["layer"]]) * pitch
    comp = union([extrude(profiles["p1"][2], T), extrude(circle(profiles["p2"][1]["rf"]).difference(circle(PIN_FREE / 2)),
                                                          gap - T + 0.02, T - 0.01),
                  extrude(profiles["p2"][2], T, gap)])
    save("gear_p1_p2_compound", comp, "gear", nozzle="0.2", teeth="60+12", module_mm=f"{mod['p1']:.3f}",
         profile_shift=f"{shift['p2']:+.2f} on p2", layer="B3+B4", arbor="Pa", note="turns directly on a 3 mm pin")

    # ---------------- pin disks for the inner planets
    for pl, g in (("Mercury", "me5"), ("Venus", "r1")):
        d = S9i[pl][1] * k
        disk = circle(d + 3.0, n=96).difference(unary_union([circle(PIN_FREE / 2), circle(SMALL_PIN / 2, (d, 0))]))
        save(f"disk_{pl.lower()}", extrude(disk, 2.0), "pin disk", note=f"2 mm pin at {d:.2f} mm; fix to gear {g}; pilot bore")

    # ---------------- sleeves and spacers for plain arbors
    order = ["B7", "B6", "B5", "B4", "B3", "B2", "B1", "plate", "F2", "F1"] + [f"s{i}" for i in range(1, 10)] + \
            ["strap", "c1", "c2", "c3", "c4", "c5", "cp", "p1"]
    idx = {n_: i for i, n_ in enumerate(order)}
    arbors = {}
    for g, r in rows.items():
        arb = r["arbor"]
        if arb in nested or g in ("p1", "p2"):
            continue
        arbors.setdefault(arb, []).append(idx[r["layer"]])
    hexp = hexagon(HEX_AF, rot=math.pi / 6).difference(circle(PIN_FREE / 2))
    ring = circle(4.8).difference(hexagon(HEX_BORE_AF))
    lens, spacers = {}, {}
    for arb, ls in sorted(arbors.items()):
        ls = sorted(ls)
        n_layers = ls[-1] - ls[0] + 1
        through = ls[0] < idx["plate"] < ls[-1] or ls[0] < idx["cp"] < ls[-1] or ls[0] < idx["strap"] < ls[-1]
        length = round(n_layers * pitch - 0.2, 1)
        lens.setdefault(length, []).append(arb + ("*" if through else ""))
        for u, v in zip(ls, ls[1:]):
            if v - u > 1:
                sp = round((v - u - 1) * pitch, 1)
                spacers.setdefault(sp, []).append(arb)
    for length, arbs in sorted(lens.items()):
        save(f"sleeve_{length:g}mm".replace(".", "p"), extrude(hexp, length), "sleeve", qty=len(arbs),
             note="arbors " + " ".join(arbs) + ("; * crosses a plate, which adds its thickness" if any("*" in x for x in arbs) else "")
             + "; print lying down")
    for sp, arbs in sorted(spacers.items()):
        save(f"spacer_{sp:g}mm".replace(".", "p"), extrude(ring, sp), "spacer", qty=len(arbs), note="arbors " + " ".join(arbs))

    # ---------------- test board: a pin hole at every arbor behind b1
    back = meta["back"]
    holes = {n_: p for n_, p in back.items() if n_ not in ("E3", "E6", "B3")}
    rm, rs = meta["dials"]["metonic"][1], meta["dials"]["saros"][1]
    W = 2 * (max(rm, rs) + 6 * k)
    top, bot = back["N"][1] + rm + 6 * k, back["G"][1] - rs - 6 * k
    xs = sorted(p[0] for p in holes.values())
    ys = sorted(p[1] for p in holes.values())

    def best_seam(vals, lo, hi):
        best = (-1, 0)
        for c in np.arange(lo, hi, 0.5):
            dmin = min(abs(c - v) for v in vals)
            if dmin > best[0]:
                best = (dmin, float(c))
        return best[1]
    sx = best_seam(xs, -35, 35)
    hgt = top - bot
    sy1 = best_seam(ys, bot + hgt / 3 - 30, bot + hgt / 3 + 30)
    sy2 = best_seam(ys, bot + 2 * hgt / 3 - 30, bot + 2 * hgt / 3 + 30)
    xcuts, ycuts = [-W / 2, sx, W / 2], [bot, sy1, sy2, top]
    drill = [circle(PIN_PRESS / 2, p) for p in holes.values()]
    screws = []
    for yc in (sy1, sy2):
        for xq in np.linspace(-W / 2 + 20, W / 2 - 20, 6):
            if abs(xq - sx) > 12:
                screws += [(xq, yc - 8), (xq, yc + 8)]
    for i in range(3):
        for yq in np.linspace(ycuts[i] + 25, ycuts[i + 1] - 25, 3):
            screws += [(sx - 8, yq), (sx + 8, yq)]
    screws = [s_ for s_ in screws if all(math.hypot(s_[0] - p[0], s_[1] - p[1]) > 7 for p in holes.values())]
    cutter = unary_union(drill + [circle(1.7, s_) for s_ in screws])
    for i in range(2):
        for j in range(3):
            tile = box(xcuts[i] + 0.1, ycuts[j] + 0.1, xcuts[i + 1] - 0.1, ycuts[j + 1] - 0.1).difference(cutter)
            n_h = sum(1 for p in holes.values() if xcuts[i] < p[0] < xcuts[i + 1] and ycuts[j] < p[1] < ycuts[j + 1])
            save(f"board_tile_r{j+1}_c{i+1}", extrude(tile, a.plate), "test board",
                 note=f"{n_h} arbor pin holes; provisional main plate")
    strap = box(-8, -14, 8, 14).difference(unary_union([circle(1.7, (0, -8)), circle(1.7, (0, 8))]))
    save("board_strap", extrude(strap, 3.0), "test board", qty=len(screws) // 2, note="joins tiles with M3 screws")
    # coupon to tune the press fit and running fit before printing everything
    cdist = (L.rp("m2") + L.rp("n1")) * k
    coupon = box(-10, -10, cdist + 10, 10).difference(unary_union(
        [circle(PIN_PRESS / 2, (0, 0)), circle(PIN_PRESS / 2, (cdist, 0))] +
        [circle(d_ / 2, (cdist / 2 + (i - 1.5) * 6, 6)) for i, d_ in enumerate((2.9, 3.0, 3.1, 3.2))]))
    save("coupon_m2_n1", extrude(coupon, a.plate), "coupon", note=f"pins {cdist:.2f} mm apart for gears m2 and n1; four trial holes 2.9-3.2 mm")

    # ---------------- mesh check: sweep each pair through one tooth pitch
    worst = []
    for g, d in sorted(L.MESH):
        if g > d or g not in profiles or d not in profiles:
            continue
        A, B = profiles[g][0], profiles[d][0]
        za, zb = L.Z[g], L.Z[d]
        dist = (L.rp(g) + L.rp(d)) * k
        mx = 0.0
        for t in np.linspace(0, 2 * math.pi / za, 25):
            Ar = affinity.rotate(A, math.degrees(t), origin=(0, 0))
            Br = affinity.translate(affinity.rotate(B, 180 + 180 / zb - math.degrees(t) * za / zb, origin=(0, 0)), dist, 0)
            mx = max(mx, Ar.intersection(Br).area)
        worst.append((mx, g, d))
        if mx > 0.02:
            problems.append(f"teeth of {g} and {d} interfere (overlap {mx:.3f} mm2)")
    worst.sort(reverse=True)

    with open(os.path.join(a.out, "print_manifest.csv"), "w", newline="") as f:
        keys = ["part", "file", "kind", "qty", "teeth", "module_mm", "profile_shift", "layer", "arbor", "size_x_mm",
                "size_y_mm", "height_mm", "volume_cm3", "closed_mesh", "fits_bed", "nozzle_mm", "note"]
        w = csv.DictWriter(f, fieldnames=keys, restval="")
        w.writeheader()
        w.writerows(manifest)
    vol = sum(float(m_["volume_cm3"]) * int(m_["qty"]) for m_ in manifest)
    ng = sum(1 for m_ in manifest if m_["kind"] == "gear")
    print(f"Scale {k:g}x, bed {bed:.0f} mm, gear thickness {T:g} mm, layer pitch {pitch:g} mm")
    print(f"Wrote {len(manifest)} part files ({sum(int(m_['qty']) for m_ in manifest)} pieces) to {a.out}/: "
          f"{ng} gear files covering {len(spur)} gears")
    print(f"Solid volume {vol:.0f} cm3 = about {vol*1.27/1000:.2f} kg of PETG if printed solid")
    print(f"Test board {W:.0f} x {hgt:.0f} mm in 6 tiles, seams at x={sx:.1f}, y={sy1:.1f} and {sy2:.1f}; "
          f"{len(holes)} pin holes, {len(screws)} screw holes")
    print(f"Tooth sweep on {len(worst)} meshing pairs: worst overlap {worst[0][0]:.4f} mm2 ({worst[0][1]}~{worst[0][2]})")
    tl = sorted((profiles[g][1]["tip_land"], g) for g in profiles)
    print(f"Thinnest tooth tips: " + ", ".join(f"{g} {t_:.2f} mm" for t_, g in tl[:4]))
    print(f"Profile-shifted pinions: " + ", ".join(f"{g} ({L.Z[g]}t, {shift[g]:+.2f})" for g in shift if shift[g] > 0))
    print("PROBLEMS: " + ("none" if not problems else ""))
    for p in problems:
        print("  -", p)
    return profiles, meta


if __name__ == "__main__":
    main()
