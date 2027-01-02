"""Sculpted landmarks, wildlife, and diorama miniatures for the South Island 3D map.

Run with:
    python map3d/tools/modeler/build_landmarks.py
Writes GLBs into map3d/assets/ and base64 JSON wrappers into map3d/web_assets/
(plus distant sheep LOD in atlas/distant/sheep.json).
"""
from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Dict, List

import numpy as np

from glb_kit import (
    ASSET_DIR,
    PROJECT_ROOT,
    WEB_ASSET_DIR,
    NodeBuilder,
    catmull_rom,
    export_glb,
    make_mat,
    normalize_root,
)


def _arch_voussoirs(
    k: NodeBuilder,
    center,
    width: float,
    spring: float,
    rise: float,
    outward,
    mat,
    depth: float = 0.016,
    count: int = 11,
):
    x, y, z = center
    ox, oy = outward
    tx, ty = -oy, ox
    for i in range(count):
        a = math.pi * i / count + 0.015
        b = math.pi * (i + 1) / count - 0.015
        pts = []
        for d in (0.0, depth):
            for ang, extra in ((a, 0.0), (b, 0.0), (b, 0.015), (a, 0.015)):
                px = x + tx * math.cos(ang) * (width + extra) + ox * d
                py = y + ty * math.cos(ang) * (width + extra) + oy * d
                pz = z + spring + math.sin(ang) * (rise + extra)
                pts.append((px, py, pz))
        k.add_mesh(
            pts,
            [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
            mat,
            smooth=False,
            outward_center=np.mean(pts, axis=0),
        )


# =====================================================================
# 1. SHEEP (High-Country South Island Merino Ram — with curled horns & cloven hooves)
# =====================================================================
def build_sheep(distant: bool = False) -> NodeBuilder:
    k = NodeBuilder("Sheep")
    fleece = make_mat("#ece6d4", roughness=0.92)
    fleece_shade = make_mat("#ded6c1", roughness=0.92)
    face_wool = make_mat("#d2c8b2", roughness=0.84)
    muzzle = make_mat("#9d9082", roughness=0.72)
    ear_inner = make_mat("#bfa799", roughness=0.80)
    horn_mat = make_mat("#c8b287", roughness=0.52)
    horn_ridge = make_mat("#a89167", roughness=0.58)
    hoof = make_mat("#3b3833", roughness=0.45)
    eye = make_mat("#1e1d1b", roughness=0.14, metallic=0.1)

    # Crimped Merino fleece body (anatomical barrel, brisket, hindquarters)
    n, m = (24, 14) if distant else (68, 34)
    verts = [(0.0, 0.0, 0.305)]
    for j in range(1, m):
        lat = -math.pi / 2.0 + math.pi * j / m
        cl, sl = math.cos(lat), math.sin(lat)
        for i in range(n):
            a = math.tau * i / n
            ca, sa = math.cos(a), math.sin(a)
            # Subtle anatomical taper: slightly fuller chest (+Y) and rounded rump (-Y)
            chest = 1.0 + 0.06 * math.exp(-((sa - 0.55) / 0.45) ** 2)
            locks = (
                math.cos(14 * a + 1.2 * math.sin(8 * lat)) * math.cos(15 * lat + 1.1 * math.sin(5 * a))
                if not distant
                else 0.3 * math.cos(8 * a) * math.cos(7 * lat)
            )
            puff = 1.0 + 0.052 * locks * cl
            rx = 0.258 * chest
            ry = 0.405
            rz = 0.235
            verts.append((rx * cl * ca * puff, ry * cl * sa * puff, 0.535 + rz * sl * puff))
    verts.append((0.0, 0.0, 0.775))
    faces = [(0, 1 + (i + 1) % n, 1 + i) for i in range(n)]
    for j in range(m - 2):
        for i in range(n):
            a = 1 + j * n + i
            b = 1 + j * n + (i + 1) % n
            faces.append((a, b, b + n, a + n))
    faces.extend((1 + (m - 2) * n + i, 1 + (m - 2) * n + (i + 1) % n, len(verts) - 1) for i in range(n))
    k.add_mesh(verts, faces, fleece, smooth=True)

    # Thick neck ruff blending head cleanly into fleece shoulders
    k.ellipsoid((0.0, 0.305, 0.585), (0.165, 0.165, 0.185), fleece, n=18 if not distant else 10, rings=8 if not distant else 4)
    # Brisket fleece apron
    k.ellipsoid((0.0, 0.25, 0.43), (0.17, 0.15, 0.13), fleece_shade, n=14 if not distant else 8, rings=6 if not distant else 3)

    # Integrated legs with smooth woollen upper sleeves -> tapered cannons -> split cloven hooves at Z=0
    for sx in (-1, 1):
        for sy, y_pos, toe_shift in ((1, 0.215, 0.014), (-1, -0.220, -0.012)):
            x0 = sx * 0.132
            # Smooth continuous leg path from inside the fleece down to ankle
            leg_pts = catmull_rom([
                (x0 * 0.92, y_pos, 0.44),
                (x0 * 1.00, y_pos + toe_shift * 0.3, 0.31),
                (x0 * 0.98, y_pos + toe_shift * 0.7, 0.18),
                (x0 * 0.98, y_pos + toe_shift, 0.07),
            ], samples_per_seg=4 if distant else 6)
            # Woollen upper thigh sleeve (tapers organically from fleece into cannon)
            n_up = len(leg_pts) // 2 + 1
            r_up = np.linspace(0.088, 0.044, n_up)
            k.sweep_tube(leg_pts[:n_up], r_up, fleece_shade, n=8 if distant else 14, smooth=True)
            # Lower cannon bone with fetlock bulge
            low_pts = leg_pts[n_up - 2 :]
            t_low = np.linspace(0.0, 1.0, len(low_pts))
            r_low = 0.032 - 0.005 * t_low + 0.007 * np.exp(-((t_low - 0.78) / 0.16) ** 2)
            k.sweep_tube(low_pts, r_low, face_wool, n=8 if distant else 12, smooth=True)

            # True split cloven hooves (two distinct angled hoof claws resting flat on Z=0!)
            hx = x0 * 0.98
            hy = y_pos + toe_shift + 0.010
            if distant:
                k.frustum((hx, hy, 0.030), 0.034, 0.028, 0.060, hoof, n=8)
            else:
                for claw in (-1, 1):
                    cx = hx + claw * 0.017
                    # Sculpted wedge-shaped claw with flat sole at z=0
                    claw_rings = [
                        [(cx + claw * 0.002 + 0.015 * math.cos(a), hy + 0.008 + 0.032 * math.sin(a), 0.0) for a in np.linspace(0, math.tau, 10, endpoint=False)],
                        [(cx + claw * 0.001 + 0.015 * math.cos(a), hy + 0.005 + 0.030 * math.sin(a), 0.024) for a in np.linspace(0, math.tau, 10, endpoint=False)],
                        [(cx + 0.014 * math.cos(a), hy - 0.003 + 0.025 * math.sin(a), 0.056) for a in np.linspace(0, math.tau, 10, endpoint=False)],
                        [(cx + 0.013 * math.cos(a), hy - 0.005 + 0.022 * math.sin(a), 0.074) for a in np.linspace(0, math.tau, 10, endpoint=False)],
                    ]
                    k.loft(claw_rings, hoof, smooth=True)

    # Sculpted Merino Head, Roman nose, Forelock & Muzzle
    k.ellipsoid((0.0, 0.435, 0.635), (0.108, 0.172, 0.118), face_wool, n=22 if not distant else 10, rings=10 if not distant else 5, rot=(-0.34, 0.0, 0.0))
    k.ellipsoid((0.0, 0.562, 0.586), (0.076, 0.082, 0.060), muzzle, n=18 if not distant else 8, rings=7 if not distant else 4, rot=(-0.22, 0.0, 0.0))
    # Fluffy woollen crown/topknot
    k.ellipsoid((0.0, 0.388, 0.722), (0.118, 0.125, 0.072), fleece, n=18 if not distant else 8, rings=6 if not distant else 3)

    # Curled Corrugated Merino Ram Horns! (Spiralling out, back, down and forward past the cheeks)
    for sx in (-1, 1):
        steps = 18 if distant else 56
        ts = np.linspace(0.0, 1.0, steps)
        horn_pts = []
        horn_rads = []
        for idx, t in enumerate(ts):
            ang = t * 1.48 * math.tau  # ~1.48 spiral turns
            # Sweeps up-out from crown, arcs back behind ears, curls down past jaw and flares outward
            x = sx * (0.062 + 0.105 * t + 0.042 * math.sin(ang * 0.55) + 0.022 * t * t)
            y = 0.415 - 0.095 * math.sin(ang) + 0.032 * t * math.cos(ang * 0.6)
            z = 0.668 + 0.095 * math.cos(ang) - 0.055 * t
            horn_pts.append((x, y, z))
            # Tapered triangular-oval horn with periodic transverse growth ridges!
            base_r = 0.040 * ((1.0 - 0.84 * t) ** 0.75)
            ridge = 1.0 + (0.0 if distant else 0.13 * math.sin(t * 28.0 * math.pi) * (1.0 - 0.4 * t))
            horn_rads.append(base_r * ridge)
        k.sweep_tube(horn_pts, horn_rads, horn_mat, n=7 if distant else 12, smooth=not distant, elliptic=(1.15, 0.82))
        if not distant:
            # Subtle darker ridge rings near horn base for tactile detail
            for frac in (0.08, 0.16, 0.24, 0.33, 0.42):
                pi = int(frac * (steps - 1))
                d_tan = np.asarray(horn_pts[min(steps - 1, pi + 1)]) - np.asarray(horn_pts[max(0, pi - 1)])
                k.frustum(horn_pts[pi], horn_rads[pi] * 1.05, horn_rads[pi] * 1.05, 0.008, horn_ridge, n=10, axis=d_tan)

    # Ears, Eyes, Nostrils, Woolly Tail
    for sx in (-1, 1):
        k.ellipsoid((sx * 0.128, 0.372, 0.652), (0.082, 0.040, 0.026), face_wool, n=14 if not distant else 8, rings=5 if not distant else 3, rot=(-0.15, sx * 0.35, -sx * 0.22))
        if not distant:
            k.ellipsoid((sx * 0.132, 0.386, 0.646), (0.058, 0.018, 0.014), ear_inner, n=10, rings=4, rot=(-0.15, sx * 0.35, -sx * 0.22))
            k.ellipsoid((sx * 0.095, 0.486, 0.664), (0.017, 0.023, 0.019), eye, n=12, rings=5)
            k.ellipsoid((sx * 0.032, 0.632, 0.594), (0.014, 0.009, 0.008), hoof, n=10, rings=4)
    # Woolly sheep tail
    k.ellipsoid((0.0, -0.378, 0.478), (0.062, 0.088, 0.106), fleece, n=14 if not distant else 8, rings=6 if not distant else 3, rot=(0.25, 0.0, 0.0))
    return k


# =====================================================================
# 2. GLACIER ICE (Franz Josef Glacier — Sculpted Alpine Icefall & Crevasses)
# =====================================================================
def build_glacier() -> NodeBuilder:
    k = NodeBuilder("GlacierIce")
    rng = random.Random(375)

    ice_deep = make_mat("#1e6d88", roughness=0.22, metallic=0.05)
    ice_mid = make_mat("#4ca9be", roughness=0.26, metallic=0.04)
    ice_light = make_mat("#9cdbe4", roughness=0.30)
    snow_cap = make_mat("#edf6f7", roughness=0.68)
    rock_dark = make_mat("#586568", roughness=0.92)
    rock_mid = make_mat("#7a8584", roughness=0.90)
    rock_light = make_mat("#9ea7a1", roughness=0.88)
    meltwater = make_mat("#5cb8c2", roughness=0.18, metallic=0.05)

    # Sculpted valley icefall heightfield flowing from +Y (high névé) down to -Y (snout)
    nx, ny = 60, 76
    xs = np.linspace(-1.0, 1.0, nx)
    ys = np.linspace(-1.0, 1.0, ny)

    def valley_center(y):
        return 0.14 * math.sin(y * 2.4 + 0.3)

    def half_width(y):
        # Broad upper névé narrowing into a curved rocky glacier tongue snout
        t = (y + 1.0) * 0.5  # 0 at snout, 1 at upper névé
        return 0.48 + 0.34 * (t ** 0.7) - 0.12 * math.exp(-((t) / 0.18) ** 2)

    verts = np.zeros((ny, nx, 3), dtype=np.float64)
    crevasse_depth = np.zeros((ny, nx), dtype=np.float64)
    in_ice = np.zeros((ny, nx), dtype=bool)

    for j, y in enumerate(ys):
        t = (y + 1.0) * 0.5  # 0 snout -> 1 top
        cx = valley_center(y)
        hw = half_width(y)
        # Stepped icefall profile (classic Franz Josef steep cascades)
        cascade = 0.14 + 0.88 * (t ** 1.18) + 0.065 * math.sin(t * 10.5)
        for i, u in enumerate(xs):
            x = cx + u * hw * 1.18
            edge_dist = abs(u)
            # Taper sides gracefully down into moraine flanks
            crown = max(0.0, 1.0 - (edge_dist / 1.02) ** 2.6)
            snout_taper = min(1.0, (t / 0.11) ** 0.65) if t < 0.11 else 1.0
            # Transverse arcuate crevasses curving downstream in the center!
            arc_y = y + 0.16 * (u * u)
            crev = 0.0
            for cy_pos, cw, cd in [
                (-0.52, 0.052, 0.16),
                (-0.22, 0.058, 0.21),
                (0.08, 0.062, 0.24),
                (0.36, 0.056, 0.20),
                (0.64, 0.050, 0.16),
            ]:
                d = (arc_y - cy_pos) / cw
                # Sharp V-shaped fissure cut
                crev = max(crev, cd * math.exp(-d * d * 2.2))
            # Secondary diagonal serac fractures
            fract = (
                0.042 * math.sin(x * 11.0 + y * 9.0) * math.cos(x * 7.0 - y * 13.0)
                + 0.028 * abs(math.sin(x * 17.0 - y * 14.0))
            )
            # Glacial ice cave arch carved at the very front snout
            cave = 0.16 * math.exp(-((x - cx) / 0.15) ** 2) * math.exp(-((t) / 0.06) ** 2)

            z = max(0.02, (cascade * (0.28 + 0.72 * crown) * snout_taper) - crev * crown + fract * crown - cave)
            if edge_dist > 0.96:
                z = max(0.0, z * max(0.0, (1.18 - edge_dist) / 0.22))
            verts[j, i] = (x * 0.92, y * 1.05, z)
            crevasse_depth[j, i] = crev * crown
            in_ice[j, i] = edge_dist < 0.92 and z > 0.05

    # Emit faceted icefall triangles with stratified crevasse & elevation coloring
    flat_v = verts.reshape(-1, 3)
    by_mat: Dict = {ice_deep: [], ice_mid: [], ice_light: [], snow_cap: [], rock_dark: [], rock_mid: []}
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i
            b = a + 1
            c = a + nx + 1
            d = a + nx
            for tri in ((a, b, c), (a, c, d)):
                p0, p1, p2 = flat_v[tri[0]], flat_v[tri[1]], flat_v[tri[2]]
                nrm = np.cross(p1 - p0, p2 - p0)
                nl = np.linalg.norm(nrm)
                nz = nrm[2] / nl if nl > 1e-12 else 1.0
                cz = (p0[2] + p1[2] + p2[2]) / 3.0
                cd = (crevasse_depth[j, i] + crevasse_depth[j + 1, i + 1]) * 0.5
                edge = max(abs(xs[i]), abs(xs[i + 1]))
                if edge > 0.95 or cz < 0.055:
                    m = rock_dark if nz < 0.65 else rock_mid
                elif cd > 0.115 or (nz < 0.45 and cz < 0.55):
                    m = ice_deep
                elif cd > 0.052 or nz < 0.68:
                    m = ice_mid
                elif nz < 0.84 or cz < 0.34:
                    m = ice_light
                else:
                    m = snow_cap
                by_mat[m].append(tri)

    for mat, tris in by_mat.items():
        if tris:
            k.add_mesh(flat_v, np.asarray(tris, dtype=np.int64), mat, smooth=False)

    # Solid geological base skirt sealing the perimeter smoothly down to Z=0
    perim = (
        [(0, i) for i in range(nx)]
        + [(j, nx - 1) for j in range(1, ny)]
        + [(ny - 1, i) for i in range(nx - 2, -1, -1)]
        + [(j, 0) for j in range(ny - 2, 0, -1)]
    )
    skirt_top = [verts[j, i] for j, i in perim]
    skirt_bot = [(p[0] * 1.01, p[1] * 1.01, 0.0) for p in skirt_top]
    m_p = len(perim)
    k.add_mesh(
        skirt_top + skirt_bot,
        [(i, i + m_p, (i + 1) % m_p + m_p, (i + 1) % m_p) for i in range(m_p)],
        rock_dark,
        smooth=False,
    )
    # Bottom closing cap
    c_bot = (0.0, 0.0, 0.0)
    k.add_mesh(skirt_bot + [c_bot], [(m_p, (i + 1) % m_p, i) for i in range(m_p)], rock_dark, smooth=False)

    # Sculpted jagged serac ice fins leaning down-valley along the main icefall steps
    for _ in range(36):
        t = rng.uniform(0.14, 0.88)
        y = -1.0 + 2.0 * t
        cx = valley_center(y)
        hw = half_width(y) * 0.72
        x = cx + rng.uniform(-hw, hw)
        # Look up approx surface height
        j = int(np.clip(t * (ny - 1), 0, ny - 1))
        i = int(np.clip(((x - cx) / (half_width(y) * 1.18) + 1.0) * 0.5 * (nx - 1), 0, nx - 1))
        z0 = verts[j, i, 2]
        if crevasse_depth[j, i] > 0.11:
            continue
        h = rng.uniform(0.08, 0.21)
        w = rng.uniform(0.045, 0.11)
        d = rng.uniform(0.025, 0.055)
        lean_y = -0.26 - rng.uniform(0.0, 0.18)
        # Wedge-shaped angled ice fin
        pts = [
            (-w, -d, 0.0), (w, -d, 0.0), (w * 0.9, d, 0.0), (-w * 0.9, d, 0.0),
            (-w * 0.5, lean_y * h - d * 0.3, h), (w * 0.45, lean_y * h + d * 0.2, h * 0.92),
        ]
        ang = rng.uniform(-0.35, 0.35)
        ca, sa = math.cos(ang), math.sin(ang)
        wx = verts[j, i, 0]
        wy = verts[j, i, 1]
        wpts = [(wx + px * ca - py * sa, wy + px * sa + py * ca, z0 - 0.03 + pz) for px, py, pz in pts]
        k.add_mesh(
            wpts,
            [(0, 1, 5, 4), (1, 2, 5), (2, 3, 4, 5), (3, 0, 4), (3, 2, 1, 0)],
            rng.choice([ice_light, snow_cap, ice_mid]),
            smooth=False,
            outward_center=(wx, wy, z0 + h * 0.3),
        )

    # Lateral & terminal moraine boulders framing the glacier tongue
    for idx in range(72):
        side = -1 if idx % 2 == 0 else 1
        t = rng.uniform(0.02, 0.94)
        y = -1.0 + 2.0 * t
        cx = valley_center(y)
        hw = half_width(y)
        x = (cx + side * hw * rng.uniform(0.95, 1.18)) * 0.92
        s = rng.uniform(0.032, 0.085)
        k.ellipsoid(
            (x, y * 1.05, s * 0.38),
            (s * 1.15, s * 0.85, s * 0.62),
            rng.choice([rock_dark, rock_mid, rock_light]),
            n=7,
            rings=3,
            smooth=False,
            rot=(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, math.tau)),
        )

    # Glacial meltwater stream emerging from the terminal ice cave
    snout_x = valley_center(-1.0) * 0.92
    k.frustum((snout_x, -1.03, 0.014), 0.16, 0.14, 0.028, meltwater, n=18, smooth=False)
    return k


# =====================================================================
# 3. SKI LIFT (Coronet Peak Alpine Chairlift — Full Bullwheel Loop + Sculpted Snow Slope)
# =====================================================================
def build_ski_lift() -> NodeBuilder:
    k = NodeBuilder("SkiLift")
    rng = random.Random(801)
    snow = make_mat("#eef4f6", roughness=0.72)
    snow_track = make_mat("#d8e6ea", roughness=0.68)
    rock = make_mat("#687378", roughness=0.92)
    concrete = make_mat("#9ea39d", roughness=0.88)
    steel = make_mat("#4e595e", roughness=0.42, metallic=0.45)
    steel_dark = make_mat("#2d3438", roughness=0.38, metallic=0.55)
    chair_red = make_mat("#c93d2b", roughness=0.36, metallic=0.12)
    seat_pad = make_mat("#2b3237", roughness=0.75)
    hut_wood = make_mat("#8c6242", roughness=0.80)
    hut_roof = make_mat("#3f494e", roughness=0.55)
    window_glow = make_mat("#ffdfa0", roughness=0.25, emissive="#ffcb6e", emissive_strength=1.4)
    marker_orange = make_mat("#e56d2e", roughness=0.45)
    yellow_wheel = make_mat("#d9a536", roughness=0.40, metallic=0.25)

    # Sculpted sloped snow ridge with deep rock skirt (NOT a flat paper coaster!)
    nx, ny = 30, 38
    xs = np.linspace(-0.76, 0.76, nx)
    ys = np.linspace(-1.02, 1.02, ny)

    def slope_z(x, y):
        # Smooth downhill piste rising along +Y
        base = 0.24 + 0.30 * (y + 1.02) / 2.04
        # Gentle concave ski trail center + snowbanks along edges
        berm = 0.045 * (abs(x) / 0.76) ** 2.2
        undul = 0.022 * math.sin(y * 3.8 + x * 2.1) + 0.012 * math.cos(x * 6.0 - y * 2.5)
        return base + berm + undul

    verts = np.zeros((ny, nx, 3), dtype=np.float64)
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            verts[j, i] = (x, y, slope_z(x, y))

    flat_v = verts.reshape(-1, 3)
    snow_tris, track_tris = [], []
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i
            b = a + 1
            c = a + nx + 1
            d = a + nx
            cx = 0.5 * (xs[i] + xs[i + 1])
            target = track_tris if abs(cx - 0.26) < 0.22 else snow_tris
            target.extend([(a, b, c), (a, c, d)])
    k.add_mesh(flat_v, np.asarray(snow_tris, dtype=np.int64), snow, smooth=False)
    k.add_mesh(flat_v, np.asarray(track_tris, dtype=np.int64), snow_track, smooth=False)

    # Tapered alpine rock/snow skirt down to Z=0 so the base seats cleanly even on steep slopes
    perim = (
        [(0, i) for i in range(nx)]
        + [(j, nx - 1) for j in range(1, ny)]
        + [(ny - 1, i) for i in range(nx - 2, -1, -1)]
        + [(j, 0) for j in range(ny - 2, 0, -1)]
    )
    top_ring = [verts[j, i] for j, i in perim]
    mid_ring = [(p[0] * 1.07, p[1] * 1.05, p[2] - 0.08) for p in top_ring]
    bot_ring = [(p[0] * 1.24, p[1] * 1.18, -0.26) for p in top_ring]
    mp = len(perim)
    scree = make_mat("#9b9f9b", roughness=0.90)
    k.add_mesh(top_ring + mid_ring, [(i, i + mp, (i + 1) % mp + mp, (i + 1) % mp) for i in range(mp)], snow_track, smooth=False)
    k.add_mesh(mid_ring + bot_ring, [(i, i + mp, (i + 1) % mp + mp, (i + 1) % mp) for i in range(mp)], scree, smooth=False)
    k.add_mesh(bot_ring + [(0.0, 0.0, -0.26)], [(mp, (i + 1) % mp, i) for i in range(mp)], scree, smooth=False)

    # Lift axis runs cleanly along X = -0.14 from y = -0.84 (base station) to y = +0.84 (top station)
    lx = -0.14
    cable_half = 0.175
    y_bot, y_top = -0.84, 0.84
    z_bot_bw = slope_z(lx, y_bot) + 0.34
    z_top_bw = slope_z(lx, y_top) + 0.34

    # Bottom & Top Bullwheel Terminal Stations
    for ys_pos, zb, is_bottom in ((y_bot, z_bot_bw, True), (y_top, z_top_bw, False)):
        gz = slope_z(lx, ys_pos)
        k.box((lx, ys_pos, gz - 0.01), (0.34, 0.24, 0.14), concrete, bevel=0.015)
        k.frustum((lx, ys_pos, gz + 0.18), 0.048, 0.038, 0.36, steel, n=12)
        # Canopy housing & portal over bullwheel
        k.box((lx, ys_pos + (-0.03 if is_bottom else 0.03), zb + 0.07), (0.44, 0.34, 0.06), steel_dark, bevel=0.01)
        # Large horizontal spoked return bullwheel
        k.annulus((lx, ys_pos, zb), cable_half + 0.015, cable_half - 0.025, 0.026, yellow_wheel, n=28)
        k.frustum((lx, ys_pos, zb), 0.042, 0.042, 0.048, steel_dark, n=14)
        for sp in range(6):
            a = sp * math.tau / 6
            k.beam((lx, ys_pos, zb), (lx + (cable_half - 0.01) * math.cos(a), ys_pos + (cable_half - 0.01) * math.sin(a), zb), 0.011, steel)

    # Small warm alpine lift-operator hut beside bottom station
    hx, hy = lx - 0.34, y_bot + 0.04
    hz = slope_z(hx, hy)
    k.box((hx, hy, hz + 0.06), (0.24, 0.22, 0.18), hut_wood, bevel=0.008)
    k.gable_roof((hx, hy, hz + 0.15), 0.28, 0.26, 0.09, hut_roof, thickness=0.015)
    k.box((hx + 0.121, hy, hz + 0.09), (0.012, 0.11, 0.07), window_glow)

    # Three Intermediate Pylon Towers with Concrete Footings, Ladders, Braces & Dual Sheave Trains
    tower_ys = (-0.42, 0.0, 0.42)
    tower_tops = []
    for ty in tower_ys:
        gz = slope_z(lx, ty)
        top_z = z_bot_bw + (z_top_bw - z_bot_bw) * (ty - y_bot) / (y_top - y_bot) + 0.13
        tower_tops.append((lx, ty, top_z))
        # Concrete pier
        k.frustum((lx, ty, gz + 0.03), 0.068, 0.052, 0.14, concrete, n=8, smooth=False)
        # Tapered steel pylon
        k.frustum((lx, ty, (gz + top_z) * 0.5), 0.034, 0.025, top_z - gz, steel, n=12)
        # Cross-arm beam + diagonal braces
        k.box((lx, ty, top_z - 0.02), (cable_half * 2.38, 0.055, 0.038), steel_dark, bevel=0.006)
        for sx in (-1, 1):
            k.beam((lx, ty, top_z - 0.14), (lx + sx * cable_half * 0.95, ty, top_z - 0.02), 0.010, steel, n=8)
            # 4-wheel sheave train cleanly mounted at the outer end of the cross-arm
            sx_pos = lx + sx * cable_half
            k.box((sx_pos, ty, top_z + 0.005), (0.024, 0.14, 0.020), steel, bevel=0.003)
            for dy in (-0.048, -0.016, 0.016, 0.048):
                k.frustum((sx_pos, ty + dy, top_z + 0.016), 0.018, 0.018, 0.014, steel_dark, n=14, axis=(1, 0, 0))
        # Climbing ladder on the downhill face of tower
        for ox in (-0.022, 0.022):
            k.beam((lx + ox, ty - 0.034, gz + 0.06), (lx + ox, ty - 0.028, top_z - 0.03), 0.004, steel_dark, n=6)
        steps = 8
        for r in range(steps):
            rz = gz + 0.08 + r * (top_z - gz - 0.13) / steps
            k.beam((lx - 0.022, ty - 0.032, rz), (lx + 0.022, ty - 0.032, rz), 0.003, steel, n=6)

    # Continuous Steel Haul Rope Loop (left uphill, right downhill, wrapping cleanly around both bullwheels!)
    def cable_z(y):
        # Smooth catenary sag between stations/towers
        anchors = [y_bot, *tower_ys, y_top]
        zs = [z_bot_bw, *(t[2] + 0.024 for t in tower_tops), z_top_bw]
        for a0, a1, z0, z1 in zip(anchors, anchors[1:], zs, zs[1:]):
            if a0 - 1e-6 <= y <= a1 + 1e-6:
                u = (y - a0) / (a1 - a0)
                return z0 * (1 - u) + z1 * u - 0.022 * math.sin(math.pi * u)
        return z_bot_bw

    for sx in (-1, 1):
        cpts = [(lx + sx * cable_half, y, cable_z(y)) for y in np.linspace(y_bot, y_top, 36)]
        k.sweep_tube(cpts, 0.0075, steel_dark, n=6, smooth=False)
    # Semicircular cable wraps around bottom and top bullwheels
    for ys_pos, zb, sign in ((y_bot, z_bot_bw, -1), (y_top, z_top_bw, 1)):
        angs = np.linspace(0.0, math.pi, 16)
        arc = [(lx + cable_half * math.cos(a), ys_pos + sign * cable_half * math.sin(a), zb) for a in angs]
        k.sweep_tube(arc, 0.0075, steel_dark, n=6, smooth=False)

    # 6 Detailed Alpine 2-Seater Chairs on BOTH sides (3 ascending left, 3 descending right)
    for sx, face_y in ((-1, 1.0), (1, -1.0)):
        for cy in (-0.60, -0.18, 0.24) if sx < 0 else (-0.24, 0.18, 0.60):
            cx = lx + sx * cable_half
            cz = cable_z(cy)
            # Grip & curved J-hanger arm
            k.box((cx, cy, cz), (0.022, 0.036, 0.022), steel_dark)
            hanger = [
                (cx, cy, cz),
                (cx, cy - face_y * 0.015, cz - 0.08),
                (cx, cy - face_y * 0.042, cz - 0.15),
                (cx, cy - face_y * 0.042, cz - 0.20),
            ]
            k.sweep_tube(hanger, 0.007, steel_dark, n=6)
            # Chair frame + backrest + cushioned bench
            seat_z = cz - 0.21
            k.box((cx, cy, seat_z), (0.145, 0.082, 0.022), chair_red, bevel=0.005)
            k.box((cx, cy, seat_z + 0.013), (0.135, 0.072, 0.008), seat_pad)
            k.box((cx, cy - face_y * 0.038, seat_z + 0.048), (0.145, 0.018, 0.082), chair_red, bevel=0.004)
            # Symmetric U-shaped overhead safety bar + armrests
            for ax in (-0.072, 0.072):
                k.beam((cx + ax, cy - face_y * 0.036, seat_z + 0.080), (cx + ax, cy + face_y * 0.038, seat_z + 0.045), 0.005, steel, n=6)
            k.beam((cx - 0.072, cy + face_y * 0.038, seat_z + 0.045), (cx + 0.072, cy + face_y * 0.038, seat_z + 0.045), 0.005, steel, n=6)

    # Alpine ski piste markers & rocky schist outcrops along the run
    for px, py in ((0.44, -0.58), (0.48, -0.05), (0.44, 0.48), (0.08, 0.62)):
        pz = slope_z(px, py)
        k.beam((px, py, pz - 0.02), (px, py, pz + 0.14), 0.007, marker_orange, n=8)
        k.ellipsoid((px, py, pz + 0.145), (0.016, 0.016, 0.016), marker_orange, n=10, rings=5)
    for rx, ry, s in ((0.56, 0.72, 0.075), (-0.56, 0.35, 0.085), (0.60, -0.78, 0.068), (-0.54, -0.35, 0.062)):
        rz = slope_z(rx, ry)
        k.ellipsoid((rx, ry, rz - s * 0.12), (s * 1.3, s, s * 0.68), rock, n=7, rings=3, smooth=False)
    return k


# =====================================================================
# 4. LONE TREE (That Wānaka Tree — Smooth Organic Leaning Willow & Shingle Shoal)
# =====================================================================
def build_lone_tree() -> NodeBuilder:
    k = NodeBuilder("LoneTree")
    rng = random.Random(724)
    water_deep = make_mat("#3b8a91", roughness=0.18, metallic=0.06)
    water_rim = make_mat("#54a8ad", roughness=0.20, metallic=0.04)
    ripple_mat = make_mat("#b5ded8", roughness=0.35)
    shingle_a = make_mat("#8e8c7e", roughness=0.88)
    shingle_b = make_mat("#75766c", roughness=0.90)
    shingle_c = make_mat("#a8a290", roughness=0.86)
    bark = make_mat("#635443", roughness=0.90)
    bark_twig = make_mat("#76684f", roughness=0.86)
    leaf_mats = [
        make_mat("#789054", roughness=0.78, double_sided=True),
        make_mat("#8fa767", roughness=0.76, double_sided=True),
        make_mat("#a8b978", roughness=0.76, double_sided=True),
        make_mat("#5e7844", roughness=0.80, double_sided=True),
    ]

    # Chamfered shallow Lake Wānaka lens plinth
    k.frustum((0.0, 0.0, 0.018), 0.50, 0.49, 0.036, water_deep, n=56)
    k.frustum((0.0, 0.0, 0.038), 0.485, 0.485, 0.008, water_rim, n=56)

    # Shingle shoal stones emerging & partly submerged around the roots
    for j in range(28):
        a = rng.random() * math.tau
        r = rng.uniform(0.05, 0.36)
        sx = rng.uniform(0.022, 0.052)
        sy = sx * rng.uniform(0.62, 0.92)
        sz = sx * rng.uniform(0.32, 0.54)
        k.ellipsoid(
            (-0.04 + r * math.cos(a), r * math.sin(a), 0.036 + sz * 0.25),
            (sx, sy, sz),
            rng.choice([shingle_a, shingle_b, shingle_c]),
            n=9,
            rings=4,
            smooth=False,
            rot=(0.0, 0.0, rng.random() * math.tau),
        )

    # Smooth continuous leaning willow trunk (ZERO step-breaks!) + buttress roots
    trunk_ctrl = [
        (-0.06, -0.01, 0.025),
        (-0.085, 0.00, 0.13),
        (-0.105, 0.012, 0.25),
        (-0.065, 0.020, 0.36),
        (0.012, 0.026, 0.45),
        (0.085, 0.032, 0.52),
    ]
    trunk_pts = catmull_rom(trunk_ctrl, samples_per_seg=7)
    t_u = np.linspace(0.0, 1.0, len(trunk_pts))
    trunk_r = 0.072 * (1.0 - 0.58 * t_u) + 0.024 * np.exp(-((t_u) / 0.12) ** 2)
    k.sweep_tube(trunk_pts, trunk_r, bark, n=14, smooth=True)

    # Flared submerged buttress roots gripping the shoal
    for ra in (0.3, 1.4, 2.5, 3.8, 5.1):
        root_pts = catmull_rom([
            (-0.065, -0.005, 0.11),
            (-0.065 + 0.06 * math.cos(ra), -0.005 + 0.06 * math.sin(ra), 0.055),
            (-0.065 + 0.13 * math.cos(ra), -0.005 + 0.13 * math.sin(ra), 0.032),
        ], samples_per_seg=4)
        k.sweep_tube(root_pts, np.linspace(0.028, 0.009, len(root_pts)), bark, n=8, smooth=True)

    # Iconic asymmetric arching willow boughs + lush cascading weeping foliage curtains
    bough_specs = [
        # (start_idx_frac, az, reach, lift, droop_len)
        (0.55, 2.75, 0.32, 0.18, 0.25),
        (0.62, 3.45, 0.30, 0.16, 0.24),
        (0.68, 1.95, 0.28, 0.21, 0.23),
        (0.74, 4.20, 0.27, 0.19, 0.22),
        (0.80, 0.65, 0.31, 0.22, 0.25),
        (0.84, 5.40, 0.29, 0.20, 0.24),
        (0.90, 1.25, 0.26, 0.23, 0.22),
        (0.95, -0.25, 0.33, 0.19, 0.26),
        (0.98, 2.25, 0.24, 0.25, 0.21),
        (0.88, 4.85, 0.25, 0.22, 0.22),
    ]
    leaf_verts: List[List] = [[] for _ in leaf_mats]
    leaf_faces: List[List] = [[] for _ in leaf_mats]

    for frac, az, reach, lift, droop_len in bough_specs:
        p0 = trunk_pts[int(frac * (len(trunk_pts) - 1))]
        dx, dy = math.cos(az), math.sin(az)
        p1 = p0 + np.array([dx * reach * 0.52, dy * reach * 0.52, lift * 0.78])
        p2 = p0 + np.array([dx * reach, dy * reach, lift * 0.92])
        bpts = catmull_rom([p0, p1, p2], samples_per_seg=5)
        k.sweep_tube(bpts, np.linspace(0.026, 0.008, len(bpts)), bark, n=8, smooth=True)

        # Secondary weeping shoots cascading downward from each bough
        for q in range(8):
            bf = rng.uniform(0.32, 1.0)
            orig = bpts[int(bf * (len(bpts) - 1))]
            saz = az + rng.uniform(-1.05, 1.05)
            sdx, sdy = math.cos(saz), math.sin(saz)
            s_reach = rng.uniform(0.07, 0.15)
            s_high = orig + np.array([sdx * s_reach * 0.55, sdy * s_reach * 0.55, rng.uniform(0.035, 0.075)])
            s_end = s_high + np.array([sdx * s_reach * 0.55, sdy * s_reach * 0.55, -droop_len * rng.uniform(0.70, 1.12)])
            # Keep hanging shoots gracefully above water surface
            s_end[2] = max(0.11, s_end[2])
            spts = catmull_rom([orig, s_high, s_end], samples_per_seg=4)
            k.sweep_tube(spts, np.linspace(0.007, 0.0025, len(spts)), bark_twig, n=5, smooth=False)

            # Hanging lanceolate willow leaves along each shoot (natural diamond blades with gentle curl)
            for p in range(14):
                u = rng.uniform(0.15, 1.0)
                idx_s = min(len(spts) - 1, int(u * (len(spts) - 1)))
                c = spts[idx_s] + np.array([rng.uniform(-0.024, 0.024), rng.uniform(-0.024, 0.024), rng.uniform(-0.014, 0.014)])
                llen = rng.uniform(0.034, 0.068)
                lwid = llen * rng.uniform(0.24, 0.34)
                la = rng.uniform(0.0, math.tau)
                wx, wy = math.cos(la) * lwid, math.sin(la) * lwid
                # Tapered drooping willow leaf diamond
                mi = rng.randrange(len(leaf_mats))
                lv = leaf_verts[mi]
                lf = leaf_faces[mi]
                v0 = len(lv)
                d_vec = np.array([rng.uniform(-0.012, 0.012), rng.uniform(-0.012, 0.012), -llen])
                mid = c + d_vec * 0.45 + np.array([wx * 0.15, wy * 0.15, 0.0])
                lv.extend([
                    c,
                    mid + np.array([wx, wy, 0.004]),
                    c + d_vec,
                    mid - np.array([wx, wy, 0.004]),
                ])
                lf.append((v0, v0 + 1, v0 + 2))
                lf.append((v0, v0 + 2, v0 + 3))

    for mat, lv, lf in zip(leaf_mats, leaf_verts, leaf_faces):
        if lf:
            k.add_mesh(lv, lf, mat, smooth=False)

    # Gentle concentric ripple arcs around the base of the trunk
    for r_idx, rad in enumerate((0.15, 0.23, 0.32)):
        for arc0 in (-0.8 + r_idx * 0.4, 2.2 + r_idx * 0.3):
            angs = np.linspace(arc0, arc0 + 1.35, 14)
            rpts = [(-0.06 + rad * math.cos(a), rad * math.sin(a), 0.043) for a in angs]
            k.sweep_tube(rpts, 0.0028, ripple_mat, n=5, smooth=False)
    return k


# =====================================================================
# 5. GLOWWORM CAVE (Te Anau Karst Grotto — Dramatic Bioluminescent Constellations!)
# =====================================================================
def build_glowworm_cave() -> NodeBuilder:
    k = NodeBuilder("Cave")
    rng = random.Random(821)

    limestone = [
        make_mat("#6d726a", roughness=0.92),
        make_mat("#7c7d71", roughness=0.90),
        make_mat("#8c8979", roughness=0.88),
        make_mat("#596260", roughness=0.92),
    ]
    vault_dark = make_mat("#1c2b2e", roughness=0.92)
    vault_deep = make_mat("#0e191c", roughness=0.95)
    moss = make_mat("#4a6e47", roughness=0.88)
    water = make_mat("#1e4f59", roughness=0.14, metallic=0.08)
    water_glint = make_mat("#26c9ba", roughness=0.18, emissive="#1ecbb8", emissive_strength=0.9)
    glow_bright = make_mat("#32f5dc", roughness=0.15, emissive="#1eead4", emissive_strength=2.1)
    glow_soft = make_mat("#24b8c8", roughness=0.20, emissive="#1ebcd0", emissive_strength=1.5)
    silk = make_mat("#4e9490", roughness=0.50, emissive="#2c8882", emissive_strength=0.45)
    wood_hull = make_mat("#8e6442", roughness=0.76)
    wood_trim = make_mat("#b58c5f", roughness=0.72)
    lantern_glow = make_mat("#ffdf94", roughness=0.20, emissive="#ffc757", emissive_strength=3.2)

    # Vaulted limestone karst arch opening toward -Y (so in Three.js it opens toward +Z!)
    n, m = 44, 20
    inner = np.zeros((m, n, 3))
    outer = np.zeros((m, n, 3))
    for j in range(m):
        v = j / (m - 1)
        y = -0.34 + v * 0.72
        for i in range(n):
            a = i * math.pi / (n - 1)
            ca, sa = math.cos(a), math.sin(a)
            rip = 0.022 * math.sin(6 * a + j * 0.35) + 0.012 * math.cos(13 * a - j * 0.42)
            # Taper inward gently deeper inside the cave
            inner[j, i] = (
                (0.41 - 0.07 * v + rip) * ca + 0.02 * math.sin(j * 0.25),
                y,
                0.045 + (0.44 - 0.05 * v + rip) * (sa ** 0.84),
            )
            outer[j, i] = (
                (0.58 + rip + 0.04 * math.sin(v * math.pi)) * ca,
                y,
                0.030 + (0.61 + 0.045 * math.sin(a * 3 + j * 0.25) + rip) * (sa ** 0.76),
            )

    # Outer weathered karst shell + contiguous organic mossy crown (OUTWARD normals, zero checkerboard!)
    ov = outer.reshape(-1, 3)
    by_out: Dict = {mat: [] for mat in limestone + [moss]}
    for j in range(m - 1):
        for i in range(n - 1):
            a = j * n + i
            p0 = 0.25 * (outer[j, i] + outer[j, i + 1] + outer[j + 1, i] + outer[j + 1, i + 1])
            moss_line = 0.515 + 0.045 * math.sin(p0[0] * 7.5 + p0[1] * 5.2) + 0.025 * math.cos(p0[1] * 9.0)
            if p0[2] > moss_line:
                mat = moss
            else:
                # Natural horizontal limestone strata bands rather than checkerboard patches
                band = int((p0[2] + 0.025 * math.sin(p0[0] * 4.5 + p0[1] * 3.5)) / 0.14) % len(limestone)
                mat = limestone[band]
            # (a, a+n+1, a+1) gives outward normal (+Z at crown, +X on right, -X on left)!
            by_out[mat].extend([(a, a + n + 1, a + 1), (a, a + n, a + n + 1)])
    for mat, tris in by_out.items():
        if tris:
            k.add_mesh(ov, np.asarray(tris, dtype=np.int64), mat, smooth=False)

    # Dark inner cavern vault (INWARD normals facing the underground stream!)
    iv = inner.reshape(-1, 3)
    in_tris_a, in_tris_b = [], []
    for j in range(m - 1):
        for i in range(n - 1):
            a = j * n + i
            target = in_tris_b if j > m // 2 else in_tris_a
            target.extend([(a, a + 1, a + n + 1), (a, a + n + 1, a + n)])
    k.add_mesh(iv, np.asarray(in_tris_a, dtype=np.int64), vault_dark, smooth=False)
    k.add_mesh(iv, np.asarray(in_tris_b, dtype=np.int64), vault_deep, smooth=False)

    # Sculpted stratified limestone entrance rim bridging inner and outer arches at front (j=0, facing -Y) and back (j=m-1, facing +Y)
    for j_end, flip in ((0, True), (m - 1, False)):
        ring_v = []
        for s in range(6):
            u = s / 5.0
            for i in range(n):
                p = inner[j_end, i] * (1.0 - u) + outer[j_end, i] * u
                bulge = (0.015 * math.sin(u * math.pi) + 0.012 * math.sin(i * 0.55 + u * 2.0) * math.sin(u * math.pi)) * (-1 if j_end == 0 else 1)
                ring_v.append((p[0], p[1] + bulge, p[2]))
        faces = []
        for s in range(5):
            for i in range(n - 1):
                a = s * n + i
                if flip:
                    faces.extend([(a, a + n + 1, a + 1), (a, a + n, a + n + 1)])
                else:
                    faces.extend([(a, a + 1, a + n + 1), (a, a + n + 1, a + n)])
        k.add_mesh(ring_v, faces, limestone[1], smooth=False)

    # Pitch-dark back wall deep inside the passage (facing -Y toward cave entrance!)
    end_pts = list(inner[m - 1]) + [(0.0, float(inner[m - 1, 0, 1]), 0.04)]
    k.add_mesh(end_pts, [(i, i + 1, n) for i in range(n - 1)], vault_deep, smooth=False)

    # Deep reflective underground pool plinth
    k.frustum((0.0, -0.02, 0.022), 0.59, 0.58, 0.044, water, n=64)

    # Hanging calcite stalactites + vivid delicate bioluminescent cyan-turquoise glowworm constellations!
    for idx in range(78):
        col = rng.randint(5, n - 6)
        row = rng.randint(0, m - 3)
        x, y, z = inner[row, col]
        h = rng.uniform(0.032, 0.105)
        rad = rng.uniform(0.005, 0.015)
        k.frustum((x, y, z - h * 0.44), 0.0015, rad, h, rng.choice(limestone), n=7, smooth=False)
        if idx % 2 == 0 or row < 8:
            drop = rng.uniform(0.016, 0.046)
            k.beam((x, y, z - h * 0.65), (x, y, z - h * 0.65 - drop), 0.0012, silk, n=5)
            gr = rng.uniform(0.0045, 0.0082)
            k.ellipsoid((x, y, z - h * 0.65 - drop), (gr, gr, gr * 1.15), glow_bright if idx % 3 != 0 else glow_soft, n=8, rings=4)

    # Extra starry ceiling constellation clearly visible right inside the dark arch vault!
    for idx in range(52):
        a = rng.uniform(0.28, math.pi - 0.28)
        y = rng.uniform(-0.24, 0.24)
        x = 0.365 * math.cos(a)
        z = 0.06 + 0.405 * math.sin(a) - rng.uniform(0.012, 0.045)
        gr = rng.uniform(0.0042, 0.0078)
        k.ellipsoid((x, y, z), (gr, gr, gr), glow_bright if idx % 2 == 0 else glow_soft, n=8, rings=4)

    # Subtle bioluminescent glints reflected on the dark cavern water
    for idx in range(18):
        gx = rng.uniform(-0.28, 0.28)
        gy = rng.uniform(-0.32, 0.18)
        if abs(gx) < 0.09 and -0.38 < gy < -0.02:
            continue
        k.ellipsoid((gx, gy, 0.045), (rng.uniform(0.012, 0.026), rng.uniform(0.005, 0.009), 0.002), water_glint, n=8, rings=3)

    # Wet karst boulders along the side banks + organic leafy fern/beech tufts atop the cave ridge
    for idx in range(48):
        side = -1 if idx % 2 == 0 else 1
        y = rng.uniform(-0.36, 0.36)
        x = side * rng.uniform(0.36, 0.54)
        s = rng.uniform(0.022, 0.060)
        k.ellipsoid((x, y, 0.042 + s * 0.22), (s * 1.1, s * 0.65, s * 0.48), rng.choice(limestone), n=7, rings=3, smooth=False)
    moss_b = make_mat("#3a5d3b", roughness=0.86)
    for mx, my, mz, ms in ((-0.26, -0.04, 0.56, 0.062), (0.24, 0.06, 0.58, 0.068), (-0.04, 0.16, 0.62, 0.058), (0.34, -0.14, 0.48, 0.052)):
        for dx, dy, dz, f in ((0, 0, 0, 1.0), (0.55, 0.25, -0.25, 0.72), (-0.45, -0.2, -0.2, 0.68)):
            k.ellipsoid((mx + dx * ms, my + dy * ms, mz + dz * ms), (ms * f, ms * f * 0.92, ms * f * 0.75), moss if f > 0.8 else moss_b, n=8, rings=4, smooth=False)

    # Detailed wooden cave tender boat gliding toward the grotto with warm bow lantern!
    rings_spec = [(-0.42, 0.006), (-0.36, 0.054), (-0.27, 0.082), (-0.10, 0.084), (-0.02, 0.058)]
    bverts = []
    for y, w in rings_spec:
        bverts.extend([
            (-w * 0.52, y, 0.044), (-w, y, 0.095), (-w * 0.84, y, 0.102), (-w * 0.52, y, 0.058),
            (w * 0.52, y, 0.058), (w * 0.84, y, 0.102), (w, y, 0.095), (w * 0.52, y, 0.044),
        ])
    bfaces = []
    for j in range(len(rings_spec) - 1):
        for i in range(8):
            bfaces.append((j * 8 + i, (j + 1) * 8 + i, (j + 1) * 8 + (i + 1) % 8, j * 8 + (i + 1) % 8))
    k.add_mesh(bverts, bfaces, wood_hull, smooth=False, outward_center=(0.0, -0.22, 0.07))
    for y in (-0.30, -0.21, -0.12):
        k.box((0.0, y, 0.086), (0.128, 0.026, 0.010), wood_trim)
    # Warm glowing bow lantern on small post
    k.beam((0.0, -0.37, 0.095), (0.0, -0.37, 0.145), 0.004, vault_dark, n=6)
    k.ellipsoid((0.0, -0.37, 0.152), (0.013, 0.013, 0.016), lantern_glow, n=10, rings=5)
    # Subtle V-wake behind the tender
    for sx in (-1, 1):
        k.beam((sx * 0.05, -0.38, 0.045), (sx * 0.15, -0.50, 0.045), 0.003, water_glint, n=5)
    return k


# =====================================================================
# 6. OBSERVATORY (Mount John University Observatory — True Slotted Dome & Telescope!)
# =====================================================================
def build_observatory() -> NodeBuilder:
    k = NodeBuilder("Observatory")
    plinth = make_mat("#7a8286", roughness=0.88)
    concrete = make_mat("#9ea39d", roughness=0.86)
    drum = make_mat("#e5dcc5", roughness=0.78)
    drum_rib = make_mat("#bfb6a0", roughness=0.82)
    dome_white = make_mat("#f1f5f6", roughness=0.38, metallic=0.14)
    dome_seam = make_mat("#9aa5a8", roughness=0.45, metallic=0.28)
    shutter_mat = make_mat("#cfd7da", roughness=0.42, metallic=0.22)
    steel = make_mat("#4e595e", roughness=0.40, metallic=0.50)
    interior = make_mat("#121a21", roughness=0.92)
    tube_mat = make_mat("#3b4a54", roughness=0.32, metallic=0.58)
    brass = make_mat("#caa052", roughness=0.30, metallic=0.72)
    lens_glass = make_mat("#1c4c6b", roughness=0.08, metallic=0.35)
    door_cedar = make_mat("#8a5838", roughness=0.76)
    porch_glow = make_mat("#ffd580", roughness=0.25, emissive="#ffbe55", emissive_strength=2.8)

    # Solid circular stone plinth & service walkway deck
    k.frustum((0.0, 0.0, 0.042), 0.49, 0.47, 0.084, plinth, n=40)
    k.annulus((0.0, 0.0, 0.088), 0.475, 0.315, 0.014, concrete, n=40)

    # Fluted cylindrical observatory drum
    k.frustum((0.0, 0.0, 0.255), 0.325, 0.325, 0.34, drum, n=36)
    for i in range(24):
        a = i * math.tau / 24
        if abs(a - 1.5 * math.pi) < 0.24:
            continue
        k.beam((0.327 * math.cos(a), 0.327 * math.sin(a), 0.09), (0.327 * math.cos(a), 0.327 * math.sin(a), 0.415), 0.005, drum_rib, n=6)
    # Revolving steel ring girder & track under the dome
    k.annulus((0.0, 0.0, 0.428), 0.362, 0.316, 0.036, steel, n=44)

    # TRUE SLOTTED HEMISPHERICAL DOME (opening cleanly along -Y meridian!)
    # Dark inner shell (slightly inset) so the open slot reveals a deep dark observatory interior
    k.ellipsoid((0.0, 0.0, 0.440), (0.320, 0.320, 0.312), interior, n=36, rings=12, dome=True)

    # Outer dome shell built with an actual carved observation slot (|x| < 0.068 on -Y side!)
    R = 0.352
    H_d = 0.342
    n_az, n_el = 56, 18
    dome_verts = np.zeros((n_el + 1, n_az, 3))
    for j in range(n_el + 1):
        el = (math.pi * 0.5) * j / n_el
        ce, se = math.cos(el), math.sin(el)
        for i in range(n_az):
            az = i * math.tau / n_az
            dome_verts[j, i] = (R * ce * math.cos(az), R * ce * math.sin(az), 0.442 + H_d * se)
    dv = dome_verts.reshape(-1, 3)
    dome_faces = []
    for j in range(n_el):
        for i in range(n_az):
            ii = (i + 1) % n_az
            a = j * n_az + i
            b = j * n_az + ii
            c = (j + 1) * n_az + ii
            d = (j + 1) * n_az + i
            # Skip quads inside the observation slit (y < 0.08, |x| < 0.068)
            mid = (dv[a] + dv[b] + dv[c] + dv[d]) * 0.25
            if mid[1] < 0.09 and abs(mid[0]) < 0.068:
                continue
            dome_faces.append((a, b, c, d))
    k.add_mesh(dv, dome_faces, dome_white, smooth=True)

    # Meridian dome ribs
    for i in range(16):
        az = i * math.tau / 16
        pts = [(R * 1.006 * math.cos(el) * math.cos(az), R * 1.006 * math.cos(el) * math.sin(az), 0.442 + H_d * 1.006 * math.sin(el))
               for el in np.linspace(0.0, math.pi * 0.47, 14)]
        pts = [p for p in pts if not (p[1] < 0.09 and abs(p[0]) < 0.072)]
        if len(pts) >= 2:
            k.sweep_tube(pts, 0.0045, dome_seam, n=6, smooth=False)

    # Twin curved sliding shutter arch rails & slightly parted curved shutter doors!
    for sx in (-1, 1):
        rail_pts = []
        for t in np.linspace(0.02, 0.62, 22):
            ang = t * math.pi  # 0 at -Y horizon -> pi/2 at zenith -> slightly past zenith
            y = -R * 1.02 * math.cos(ang)
            z = 0.442 + H_d * 1.02 * math.sin(ang)
            x = sx * 0.072
            rail_pts.append((x, y, z))
        k.sweep_tube(rail_pts, 0.011, steel, n=8, smooth=True)
        # Curved shutter door panel sitting smoothly outside the rail
        s_verts = []
        for t in np.linspace(0.03, 0.58, 16):
            ang = t * math.pi
            for ox, rad_s in ((0.068, 1.015), (0.128, 1.028)):
                rr = math.sqrt(max(0.01, (R * rad_s) ** 2 - ox * ox))
                s_verts.append((sx * ox, -rr * math.cos(ang), 0.442 + H_d * rad_s * math.sin(ang)))
        s_faces = []
        for j in range(15):
            a = j * 2
            s_faces.append((a, a + 1, a + 3, a + 2) if sx > 0 else (a, a + 2, a + 3, a + 1))
        # Give shutter door real thickness by duplicating slightly outward
        k.add_mesh(s_verts, s_faces, shutter_mat, smooth=True)

    # Detailed Optical Telescope peering cleanly out of the open dome slit!
    # Fork mount inside dome + main optical tube + brass rings + glossy blue objective lens
    k.frustum((0.0, -0.02, 0.48), 0.065, 0.048, 0.14, steel, n=12)
    tel_a = np.array([0.0, 0.05, 0.51])
    tel_b = np.array([0.0, -0.35, 0.72])
    tel_dir = tel_b - tel_a
    k.beam(tel_a, tel_b, 0.044, tube_mat, n=18, r2=0.048)
    # Brass decorative rings & dew shield collar
    for f in (0.28, 0.72, 0.96):
        p = tel_a + tel_dir * f
        k.frustum(p, 0.051, 0.051, 0.016, brass, n=18, axis=tel_dir)
    # Dark optical aperture / coated objective lens
    k.frustum(tel_b + tel_dir / np.linalg.norm(tel_dir) * 0.005, 0.040, 0.040, 0.008, lens_glass, n=18, axis=tel_dir)
    # Piggyback finder scope
    k.beam(tel_a + np.array([0.045, 0.0, 0.032]), tel_b + np.array([0.045, 0.03, 0.032]), 0.011, brass, n=10)

    # Continuous 360° Perimeter Service Walkway Railing (clean opening ONLY at front stair -Y!)
    n_posts = 24
    gap_half = 0.25  # radians around -pi/2 (-Y)
    post_angles = []
    for i in range(n_posts):
        a = -math.pi * 0.5 + gap_half + (math.tau - 2 * gap_half) * i / (n_posts - 1)
        post_angles.append(a)
        px, py = 0.445 * math.cos(a), 0.445 * math.sin(a)
        k.beam((px, py, 0.084), (px, py, 0.185), 0.0055, steel, n=6)
    for rail_z in (0.142, 0.182):
        rpts = [(0.445 * math.cos(a), 0.445 * math.sin(a), rail_z) for a in post_angles]
        k.sweep_tube(rpts, 0.0055, concrete, n=6, smooth=False)

    # Entry Door (on -Y front face), Porch Lantern, Concrete Steps & Handrails
    k.box((0.0, -0.324, 0.205), (0.126, 0.024, 0.24), door_cedar, bevel=0.005)
    k.box((0.0, -0.338, 0.205), (0.142, 0.012, 0.256), steel, bevel=0.003)
    k.box((0.0, -0.340, 0.205), (0.114, 0.016, 0.232), door_cedar)
    # Warm glowing night porch light above the door
    k.ellipsoid((0.0, -0.346, 0.352), (0.018, 0.014, 0.014), porch_glow, n=10, rings=5)
    for j in range(3):
        k.box((0.0, -0.455 - j * 0.038, 0.068 - j * 0.024), (0.185, 0.048, 0.028), concrete, bevel=0.004)
    for sx in (-0.105, 0.105):
        k.beam((sx, -0.54, 0.02), (sx, -0.54, 0.135), 0.006, steel, n=6)
        k.beam((sx, -0.54, 0.135), (sx, -0.435, 0.182), 0.006, steel, n=6)
    return k


# =====================================================================
# 7. CHURCH OF THE GOOD SHEPHERD (Lake Tekapo — Altar Window, Clean Buttresses, Schist!)
# =====================================================================
def build_church() -> NodeBuilder:
    k = NodeBuilder("StoneChurch")
    rng = random.Random(422)

    stone_base = make_mat("#ada18d", roughness=0.90)
    schist_a = make_mat("#a89b86", roughness=0.92)
    schist_b = make_mat("#bcb09b", roughness=0.90)
    schist_c = make_mat("#948c7d", roughness=0.92)
    quoin_mat = make_mat("#c7ba9f", roughness=0.86)
    roof_zinc = make_mat("#454e52", roughness=0.48, metallic=0.35)
    roof_seam = make_mat("#646f73", roughness=0.42, metallic=0.42)
    glass = make_mat("#224457", roughness=0.14, metallic=0.28)
    altar_glow = make_mat("#355c6e", roughness=0.12, metallic=0.22, emissive="#f4c57a", emissive_strength=0.45)
    mullion = make_mat("#dfd4bb", roughness=0.72)
    oak = make_mat("#87593a", roughness=0.78)
    iron = make_mat("#2f3536", roughness=0.42, metallic=0.58)
    bell_bronze = make_mat("#c69c52", roughness=0.34, metallic=0.72)

    # Stepped Mackenzie stone plinth foundation
    k.box((0.0, 0.02, 0.036), (0.72, 1.00, 0.072), stone_base, bevel=0.010)
    # Main Nave
    k.box((0.0, -0.06, 0.30), (0.50, 0.72, 0.48), stone_base, bevel=0.008)
    # Gable Roof with clean standing seams & ridge cap
    k.gable_roof((0.0, -0.06, 0.54), 0.59, 0.80, 0.22, roof_zinc, thickness=0.022)
    k.beam((0.0, -0.46, 0.778), (0.0, 0.34, 0.778), 0.014, roof_seam, n=8)
    for side in (-1, 1):
        for tile in range(10):
            y = -0.425 + tile * 0.084
            k.beam((0.0, y, 0.772), (side * 0.292, y, 0.556), 0.007, roof_seam, n=6)
        # Neat gutters & downspouts terminating right onto the stone plinth (no floating overhang!)
        k.beam((side * 0.295, -0.45, 0.548), (side * 0.295, 0.32, 0.548), 0.009, roof_seam, n=8)
        k.beam((side * 0.274, -0.40, 0.542), (side * 0.274, -0.40, 0.072), 0.009, roof_seam, n=8)

    # Roof cross on the lake-facing gable
    k.beam((0.0, -0.42, 0.76), (0.0, -0.42, 0.90), 0.011, iron, n=8)
    k.beam((-0.048, -0.42, 0.852), (0.048, -0.42, 0.852), 0.011, iron, n=8)

    # Bell Tower (clean quoins, no sticking-out slat shelves!)
    k.box((0.0, 0.33, 0.48), (0.26, 0.26, 0.82), stone_base, bevel=0.008)
    k.gable_roof((0.0, 0.33, 0.89), 0.31, 0.31, 0.13, roof_zinc, thickness=0.018)
    # Recessed belfry opening + sculpted bronze bell
    k.box((0.0, 0.460, 0.74), (0.125, 0.022, 0.16), iron)
    k.lathe((0.0, 0.464, 0.69), [(0.045, 0.0), (0.036, 0.022), (0.030, 0.055), (0.018, 0.074), (0.005, 0.080)], bell_bronze, n=16)
    # Subtle staggered corner quoins on the bell tower
    for side in (-1, 1):
        for i in range(9):
            z = 0.13 + i * 0.078
            lx = 0.068 if i % 2 == 0 else 0.048
            ly = 0.048 if i % 2 == 0 else 0.068
            for ty in (0.215, 0.445):
                k.box((side * 0.118, ty, z), (lx, ly, 0.052), quoin_mat, bevel=0.004)

    # ICONIC LAKESIDE ALTAR WINDOW on the back gable (y = -0.422)!
    # The Church of the Good Shepherd is famous for this wide arched sanctuary window facing Lake Tekapo!
    k.box((0.0, -0.423, 0.315), (0.195, 0.020, 0.215), altar_glow)
    k.ellipsoid((0.0, -0.423, 0.420), (0.098, 0.014, 0.095), altar_glow, n=16, rings=6)
    _arch_voussoirs(k, (0.0, -0.428, 0.0), 0.102, 0.420, 0.098, (0, -1), quoin_mat, depth=0.018, count=13)
    k.box((0.0, -0.432, 0.205), (0.235, 0.036, 0.024), quoin_mat, bevel=0.004)
    # Window gothic mullions & cross transom
    for mx in (-0.045, 0.045):
        k.beam((mx, -0.434, 0.210), (mx, -0.434, 0.495), 0.0055, mullion, n=6)
    k.beam((-0.095, -0.434, 0.355), (0.095, -0.434, 0.355), 0.0055, mullion, n=6)
    # Coursed schist stonework framing the altar gable cleanly around the window
    for row in range(8):
        z = 0.095 + row * 0.054
        for col in range(6):
            x = (col - 2.5) * 0.080 + (0.014 if row % 2 else -0.010)
            if abs(x) > 0.22:
                continue
            if abs(x) < 0.135 and 0.18 < z < 0.54:
                continue
            k.box((x, -0.421, z), (0.070, 0.018, 0.042), rng.choice([schist_a, schist_b, schist_c]), bevel=0.003)

    # Nave side walls: staggered schist masonry, 3 arched windows, and CLEAN NON-CLIPPING stepped buttresses!
    win_ys = (-0.27, -0.05, 0.17)
    butt_ys = (-0.385, -0.16, 0.06)  # Placed strictly BETWEEN windows — ZERO clipping!
    for side in (-1, 1):
        for y in win_ys:
            k.box((side * 0.252, y, 0.325), (0.020, 0.086, 0.19), glass)
            k.ellipsoid((side * 0.252, y, 0.420), (0.014, 0.044, 0.045), glass, n=14, rings=5)
            _arch_voussoirs(k, (side * 0.255, y, 0.0), 0.048, 0.420, 0.048, (side, 0), quoin_mat, depth=0.014, count=9)
            k.box((side * 0.262, y, 0.228), (0.036, 0.118, 0.022), quoin_mat, bevel=0.003)
            k.beam((side * 0.264, y, 0.236), (side * 0.264, y, 0.458), 0.0045, mullion, n=6)
            k.beam((side * 0.264, y - 0.042, 0.345), (side * 0.264, y + 0.042, 0.345), 0.0045, mullion, n=6)
        for y in butt_ys:
            # Stepped two-tier stone buttress
            k.box((side * 0.272, y, 0.19), (0.056, 0.058, 0.24), stone_base, bevel=0.005)
            k.box((side * 0.265, y, 0.35), (0.042, 0.054, 0.14), quoin_mat, bevel=0.005)
        for row in range(6):
            z = 0.105 + row * 0.072
            for bay in range(6):
                y = -0.37 + bay * 0.125 + (0.025 if row % 2 else 0.0)
                if any(abs(y - wy) < 0.075 for wy in win_ys) and row in (2, 3, 4):
                    continue
                if any(abs(y - by) < 0.042 for by in butt_ys):
                    continue
                k.box((side * 0.251, y, z), (0.016, 0.106, 0.052), [schist_a, schist_b, schist_c][(row + bay) % 3], bevel=0.003)

    # Oak plank entrance door, stone arch, wrought-iron strap hinges & entry steps (on +Y)
    k.box((0.0, 0.462, 0.275), (0.128, 0.018, 0.285), oak, bevel=0.003)
    _arch_voussoirs(k, (0.0, 0.462, 0.0), 0.072, 0.400, 0.052, (0, 1), quoin_mat, depth=0.016, count=11)
    for x in (-0.045, -0.022, 0.0, 0.022, 0.045):
        k.box((x, 0.472, 0.275), (0.017, 0.010, 0.265), oak)
    for z in (0.215, 0.335):
        k.box((0.0, 0.478, z), (0.118, 0.009, 0.013), iron)
    k.ellipsoid((0.040, 0.484, 0.268), (0.009, 0.009, 0.009), bell_bronze, n=10, rings=4)
    for i in range(3):
        k.box((0.0, 0.505 + i * 0.048, 0.070 - i * 0.020), (0.24 + i * 0.030, 0.068, 0.046), stone_base, bevel=0.005)
    return k


# =====================================================================
# 8. HOT TUB (Onsen Hot Pools — ZERO Z-fighting hoops, Cliff Deck, Lantern & Steam!)
# =====================================================================
def build_hot_tub() -> NodeBuilder:
    k = NodeBuilder("HotTub")
    rock_a = make_mat("#687074", roughness=0.92)
    rock_b = make_mat("#7e8482", roughness=0.90)
    cedar_a = make_mat("#a87349", roughness=0.78)
    cedar_b = make_mat("#b78458", roughness=0.76)
    cedar_dark = make_mat("#895936", roughness=0.82)
    cedar_rim = make_mat("#c29668", roughness=0.72)
    iron = make_mat("#2c3235", roughness=0.38, metallic=0.65)
    brass = make_mat("#c79d54", roughness=0.32, metallic=0.75)
    water = make_mat("#4bc2ca", roughness=0.14, metallic=0.06)
    bubble = make_mat("#c9ebe4", roughness=0.35)
    linen = make_mat("#ece4d4", roughness=0.86)
    lantern_glow = make_mat("#ffd785", roughness=0.22, emissive="#ffbe52", emissive_strength=2.8)
    steam_mat = make_mat("#f7efe6", roughness=0.9, alpha=0.26)

    # Sculpted schist cliff rock under the cantilevered cedar deck
    cliff_v = [
        (-0.54, -0.44, 0.0), (0.54, -0.44, 0.0), (0.52, 0.42, 0.16), (-0.52, 0.42, 0.16),
        (-0.48, -0.36, 0.25), (0.48, -0.36, 0.25), (0.46, 0.36, 0.25), (-0.46, 0.36, 0.25),
    ]
    k.add_mesh(cliff_v, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (3, 2, 1, 0)], rock_a, smooth=False)
    for rx, ry, rs in ((-0.44, 0.38, 0.09), (0.44, 0.36, 0.095), (-0.12, 0.40, 0.08), (0.18, 0.39, 0.075)):
        k.ellipsoid((rx, ry, 0.12), (rs * 1.2, rs * 0.9, rs * 0.7), rock_b, n=8, rings=4, smooth=False)

    # Cantilevered deck substructure + angled knee-braces + individual chamfered deck planks
    k.box((0.0, 0.0, 0.262), (1.12, 0.92, 0.044), cedar_dark, bevel=0.005)
    for bx in (-0.44, 0.0, 0.44):
        k.beam((bx, 0.26, 0.14), (bx, 0.44, 0.255), 0.022, cedar_dark, n=8)
    for i in range(12):
        px = -0.505 + i * 0.092
        k.box((px, 0.0, 0.296), (0.082, 0.90, 0.024), cedar_a if i % 2 == 0 else cedar_b, bevel=0.004)

    # Cedar Barrel Tub: inner liner + 40 cleanly positioned staves + PROUD NON-CLIPPING iron hoops!
    tub_y = -0.02
    # Inner dark cedar tub cavity wall & floor + submerged seating bench
    k.annulus((0.0, tub_y, 0.468), 0.308, 0.285, 0.32, cedar_dark, n=40)
    k.frustum((0.0, tub_y, 0.33), 0.290, 0.290, 0.03, cedar_dark, n=40)
    # 40 beveled outer staves at r = 0.326 (outer surface = 0.338)
    n_staves = 40
    for i in range(n_staves):
        a = i * math.tau / n_staves
        cx = 0.324 * math.cos(a)
        cy = tub_y + 0.324 * math.sin(a)
        k.box((cx, cy, 0.472), (0.048, 0.024, 0.325), [cedar_a, cedar_b, cedar_dark][i % 3], rot=(0.0, 0.0, a - math.pi * 0.5), bevel=0.003)
    # Chamfered smooth wooden coping rim around top of tub
    k.annulus((0.0, tub_y, 0.642), 0.348, 0.276, 0.026, cedar_rim, n=48)

    # TWO CLEAN PROUD IRON TENSION HOOPS (inner=0.339, outer=0.349 -> 100% OUTSIDE staves, ZERO Z-FIGHTING!)
    for hz in (0.375, 0.562):
        k.annulus((0.0, tub_y, hz), 0.350, 0.339, 0.022, iron, n=48)
        # Brass tightening turnbuckle lug on front-right
        k.box((0.352, tub_y - 0.02, hz), (0.018, 0.044, 0.024), brass, bevel=0.003)

    # Crystal-turquoise thermal water + gentle bubbles + twin soft headrests
    k.frustum((0.0, tub_y, 0.556), 0.286, 0.286, 0.016, water, n=44)
    for j in range(9):
        a = 0.4 + j * 0.65
        r = 0.12 + 0.09 * math.sin(j * 1.9)
        k.ellipsoid((r * math.cos(a), tub_y + r * math.sin(a), 0.566), (0.012, 0.012, 0.003), bubble, n=10, rings=3)
    for hx in (-0.115, 0.115):
        k.box((hx, tub_y - 0.295, 0.662), (0.145, 0.075, 0.036), linen, bevel=0.012)

    # Cliff-edge alpine timber & horizontal-rail balustrade (on +Y cliff edge)
    for px in (-0.48, 0.0, 0.48):
        k.box((px, 0.40, 0.525), (0.046, 0.046, 0.44), cedar_dark, bevel=0.005)
    k.box((0.0, 0.40, 0.742), (1.02, 0.056, 0.040), cedar_rim, bevel=0.006)
    for rz in (0.42, 0.52, 0.62):
        k.beam((-0.48, 0.40, rz), (0.48, 0.40, rz), 0.007, iron, n=8)

    # Entry timber stair (on -Y side, facing the guest entry!)
    for j in range(3):
        k.box((0.26, -0.375 - j * 0.052, 0.378 - j * 0.032), (0.24, 0.062, 0.028), cedar_b, bevel=0.004)

    # Warm Onsen wooden garden lantern glowing beside the tub
    lx, ly = -0.43, -0.33
    k.box((lx, ly, 0.39), (0.088, 0.088, 0.17), cedar_dark, bevel=0.006)
    k.box((lx, ly, 0.41), (0.074, 0.074, 0.095), lantern_glow)
    k.box((lx, ly, 0.482), (0.115, 0.115, 0.022), cedar_dark, bevel=0.004)

    # Two delicate rising translucent steam wisps above the hot water
    for j in range(2):
        sp = catmull_rom([
            (-0.07 + j * 0.13, tub_y + j * 0.05, 0.58),
            (-0.04 + j * 0.11, tub_y + 0.03 + j * 0.04, 0.68),
            (-0.08 + j * 0.15, tub_y - 0.02 + j * 0.03, 0.78),
            (-0.02 + j * 0.12, tub_y + 0.02 + j * 0.02, 0.86),
        ], samples_per_seg=4)
        rs = 0.018 * np.sin(np.linspace(0.15, 0.95, len(sp)) * math.pi)
        k.sweep_tube(sp, rs, steam_mat, n=8, smooth=True)
    return k


# =====================================================================
# 9. MOSQUE (Al Noor Mosque — All-Sides Arches, Tiered Dome, Crescent Finial & Minaret)
# =====================================================================
def build_mosque() -> NodeBuilder:
    k = NodeBuilder("Mosque")
    plinth = make_mat("#b5aa94", roughness=0.88)
    paver = make_mat("#c8beaa", roughness=0.86)
    wall = make_mat("#ece4cf", roughness=0.80)
    trim = make_mat("#d8cab0", roughness=0.82)
    dome_white = make_mat("#f4f6f2", roughness=0.45, metallic=0.08)
    dome_rib = make_mat("#d9dfd6", roughness=0.50)
    teal_cap = make_mat("#2d9ea8", roughness=0.32, metallic=0.18)
    glass = make_mat("#1f4558", roughness=0.14, metallic=0.28)
    gold = make_mat("#d9ad48", roughness=0.28, metallic=0.78)
    bronze = make_mat("#a48756", roughness=0.38, metallic=0.58)
    planter = make_mat("#9d927d", roughness=0.86)
    cypress = make_mat("#3a6342", roughness=0.84)

    # Courtyard stone terrace & geometric paving
    k.box((0.0, 0.0, 0.028), (0.98, 0.86, 0.056), plinth, bevel=0.008)
    for ix in range(5):
        for iy in range(2):
            k.box((-0.34 + ix * 0.14, -0.355 + iy * 0.044, 0.059), (0.125, 0.036, 0.008), paver, bevel=0.002)

    # Prayer hall main volume + stepped parapet cornice
    px_c = -0.07
    k.box((px_c, 0.02, 0.275), (0.60, 0.54, 0.44), wall, bevel=0.010)
    k.box((px_c, 0.02, 0.505), (0.635, 0.575, 0.032), trim, bevel=0.005)
    # Subtle corner pilasters
    for sx in (-1, 1):
        for sy in (-1, 1):
            k.box((px_c + sx * 0.295, 0.02 + sy * 0.265, 0.275), (0.040, 0.040, 0.45), trim, bevel=0.004)

    # Arched recessed glazing & voussoir trims on ALL FOUR FACADES (zero blank back walls!)
    for side in (-1, 1):
        wx = px_c + side * 0.301
        for wy in (-0.14, 0.02, 0.18):
            k.box((wx, wy, 0.275), (0.016, 0.074, 0.145), glass)
            k.ellipsoid((wx, wy, 0.348), (0.010, 0.037, 0.044), glass, n=14, rings=5)
            _arch_voussoirs(k, (wx + side * 0.002, wy, 0.0), 0.041, 0.348, 0.046, (side, 0), trim, depth=0.012, count=9)
    # Back facade (+Y) arched windows
    for wx in (px_c - 0.16, px_c, px_c + 0.16):
        k.box((wx, 0.291, 0.285), (0.074, 0.016, 0.135), glass)
        k.ellipsoid((wx, 0.291, 0.352), (0.037, 0.010, 0.042), glass, n=14, rings=5)
        _arch_voussoirs(k, (wx, 0.293, 0.0), 0.041, 0.352, 0.046, (0, 1), trim, depth=0.012, count=9)

    # Front Entrance Portico (-Y): Triple arched doors with delicate vertical bronze grilles!
    for wx in (px_c - 0.17, px_c, px_c + 0.17):
        k.box((wx, -0.252, 0.235), (0.094, 0.020, 0.235), glass)
        k.ellipsoid((wx, -0.252, 0.352), (0.047, 0.014, 0.052), glass, n=14, rings=5)
        _arch_voussoirs(k, (wx, -0.256, 0.0), 0.052, 0.352, 0.055, (0, -1), trim, depth=0.016, count=11)
        for dx in (-0.022, 0.0, 0.022):
            k.beam((wx + dx, -0.264, 0.12), (wx + dx, -0.264, 0.37), 0.003, bronze, n=6)

    # Tiered Clerestory Dome Drum + Ribbed Dome + Gilded Crescent Finial!
    k.frustum((px_c, 0.02, 0.545), 0.265, 0.258, 0.068, trim, n=32)
    for i in range(12):
        a = i * math.tau / 12
        k.box((px_c + 0.260 * math.cos(a), 0.02 + 0.260 * math.sin(a), 0.548), (0.014, 0.032, 0.032), glass, rot=(0.0, 0.0, a))
    k.ellipsoid((px_c, 0.02, 0.576), (0.255, 0.255, 0.245), dome_white, n=44, rings=16, dome=True)
    for i in range(12):
        a = i * math.tau / 12
        rpts = [(px_c + 0.258 * math.cos(el) * math.cos(a), 0.02 + 0.258 * math.cos(el) * math.sin(a), 0.576 + 0.248 * math.sin(el))
                for el in np.linspace(0.0, math.pi * 0.48, 12)]
        k.sweep_tube(rpts, 0.004, dome_rib, n=5, smooth=False)

    # Gilded Dome Spire & Crescent Moon Finial
    k.lathe((px_c, 0.02, 0.818), [(0.026, 0.0), (0.014, 0.022), (0.018, 0.042), (0.008, 0.060), (0.004, 0.092)], gold, n=14)
    # Sculpted crescent atop spire
    cres_pts = [(px_c + 0.028 * math.cos(a), 0.02, 0.916 + 0.028 * math.sin(a)) for a in np.linspace(-2.15, 0.65, 16)]
    cres_r = 0.0075 * np.sin(np.linspace(0.15, 0.92, 16) * math.pi)
    k.sweep_tube(cres_pts, cres_r, gold, n=8, smooth=True)

    # Sculpted Minaret with Stone Base, Shaft Rings, Balustraded Gallery & Teal Spire
    mx, my = 0.355, 0.14
    k.box((mx, my, 0.17), (0.17, 0.17, 0.24), trim, bevel=0.008)
    k.frustum((mx, my, 0.51), 0.072, 0.058, 0.48, wall, n=20)
    for rz in (0.35, 0.52, 0.69):
        k.annulus((mx, my, rz), 0.074, 0.056, 0.014, trim, n=24)
    # Cantilevered gallery corbel + railing balusters
    k.frustum((mx, my, 0.755), 0.062, 0.104, 0.046, trim, n=20)
    k.annulus((mx, my, 0.842), 0.100, 0.090, 0.012, trim, n=28)
    for i in range(20):
        a = i * math.tau / 20
        k.beam((mx + 0.095 * math.cos(a), my + 0.095 * math.sin(a), 0.778), (mx + 0.095 * math.cos(a), my + 0.095 * math.sin(a), 0.840), 0.0035, trim, n=6)
    # Upper lantern & turquoise tiled spire + gold finial
    k.frustum((mx, my, 0.865), 0.056, 0.054, 0.12, wall, n=18)
    k.frustum((mx, my, 0.995), 0.072, 0.003, 0.165, teal_cap, n=20)
    k.beam((mx, my, 1.07), (mx, my, 1.135), 0.0045, gold, n=8)
    k.ellipsoid((mx, my, 1.105), (0.010, 0.010, 0.010), gold, n=10, rings=5)

    # Two courtyard cypress planters framing the entrance
    for cx in (-0.42, 0.36):
        k.box((cx, -0.34, 0.088), (0.085, 0.085, 0.068), planter, bevel=0.005)
        k.frustum((cx, -0.34, 0.195), 0.036, 0.006, 0.175, cypress, n=10)
    return k


# =====================================================================
# 10. CITY BLOCK (Christchurch Riverside Block — Articulated on ALL 4 Sides!)
# =====================================================================
def build_city() -> NodeBuilder:
    k = NodeBuilder("City")
    asphalt = make_mat("#3b4245", roughness=0.92)
    sidewalk = make_mat("#c7c2b2", roughness=0.88)
    marking = make_mat("#f1eedf", roughness=0.75)
    brick = make_mat("#a46552", roughness=0.86)
    limestone = make_mat("#dfd4bc", roughness=0.82)
    plaster = make_mat("#e9e6dc", roughness=0.80)
    slate = make_mat("#4e595e", roughness=0.68)
    terracotta = make_mat("#9d5a46", roughness=0.76)
    zinc = make_mat("#7a8688", roughness=0.52, metallic=0.25)
    glass = make_mat("#26495c", roughness=0.14, metallic=0.30)
    glass_warm = make_mat("#385b6a", roughness=0.14, metallic=0.25, emissive="#f4cc84", emissive_strength=0.28)
    awnings = [make_mat("#96493c", roughness=0.74), make_mat("#4d7567", roughness=0.74), make_mat("#c29359", roughness=0.74)]
    park_grass = make_mat("#6b9154", roughness=0.88)
    tree_green = make_mat("#4c7548", roughness=0.84)
    bark = make_mat("#635241", roughness=0.88)
    lamp_post = make_mat("#354342", roughness=0.45, metallic=0.50)
    lamp_glow = make_mat("#ffebb0", roughness=0.25, emissive="#ffd478", emissive_strength=2.2)

    # Asphalt road base + raised pedestrian paving islands
    k.box((0.0, 0.0, 0.025), (1.06, 1.06, 0.050), asphalt, bevel=0.006)
    # Two cross-streets dividing the block into 4 crisp urban quadrants
    for qx in (-0.28, 0.28):
        for qy in (-0.28, 0.28):
            k.box((qx, qy, 0.056), (0.42, 0.42, 0.016), sidewalk, bevel=0.004)
    # Road lane dashes & zebra crosswalks
    for s in (-0.42, -0.26, 0.26, 0.42):
        k.box((s, 0.0, 0.052), (0.07, 0.012, 0.004), marking)
        k.box((0.0, s, 0.052), (0.012, 0.07, 0.004), marking)
    for cx in (-0.05, -0.025, 0.0, 0.025, 0.05):
        k.box((cx, -0.10, 0.052), (0.014, 0.055, 0.004), marking)
        k.box((cx, 0.10, 0.052), (0.014, 0.055, 0.004), marking)
    for cy in (-0.05, -0.025, 0.0, 0.025, 0.05):
        k.box((-0.10, cy, 0.052), (0.055, 0.014, 0.004), marking)
        k.box((0.10, cy, 0.052), (0.055, 0.014, 0.004), marking)

    # 10 Varied Architectural Buildings with Windows, Cornices & Shopfronts on ALL 4 FACADES!
    # Plus a landscaped pocket park in one corner (Christchurch Avon vibe!)
    buildings = [
        # (x, y, w, d, h, wall_mat, roof_type, roof_mat, awning_idx)
        (-0.37, -0.37, 0.18, 0.18, 0.36, limestone, "flat", slate, 0),
        (-0.18, -0.37, 0.15, 0.18, 0.24, brick, "gable", terracotta, 1),
        (-0.37, -0.18, 0.18, 0.15, 0.29, plaster, "flat", zinc, 2),
        (-0.18, -0.18, 0.15, 0.15, 0.44, limestone, "stepped", slate, 0),
        (0.18, -0.37, 0.16, 0.18, 0.31, plaster, "flat", slate, 1),
        (0.37, -0.37, 0.18, 0.18, 0.22, brick, "gable", slate, 2),
        (0.18, -0.18, 0.16, 0.15, 0.39, limestone, "stepped", zinc, 1),
        (-0.37, 0.19, 0.18, 0.16, 0.27, brick, "gable", terracotta, 2),
        (-0.18, 0.36, 0.16, 0.18, 0.47, plaster, "stepped", slate, 0),
        (-0.37, 0.37, 0.18, 0.16, 0.33, limestone, "flat", zinc, 1),
        (0.28, 0.28, 0.32, 0.32, 0.26, brick, "market", terracotta, 0),  # Riverside Market hall!
    ]
    z_base = 0.064
    for bi, (bx, by, bw, bd, bh, wmat, rtype, rmat, ai) in enumerate(buildings):
        k.box((bx, by, z_base + bh * 0.5), (bw, bd, bh), wmat, bevel=0.005)
        # Parapet cornice
        k.box((bx, by, z_base + bh + 0.008), (bw + 0.012, bd + 0.012, 0.018), rmat, bevel=0.003)
        if rtype == "gable":
            k.gable_roof((bx, by, z_base + bh + 0.015), bw + 0.014, bd + 0.014, 0.075, rmat, thickness=0.012)
        elif rtype == "market":
            # Twin sawtooth / pitched market roof bays with glass clerestory skylight
            for ox in (-bw * 0.24, bw * 0.24):
                k.gable_roof((bx + ox, by, z_base + bh + 0.015), bw * 0.48, bd + 0.014, 0.085, rmat, thickness=0.010)
            k.box((bx, by, z_base + bh + 0.045), (0.04, bd * 0.72, 0.03), glass_warm)
        elif rtype == "stepped":
            k.box((bx, by, z_base + bh + 0.042), (bw * 0.66, bd * 0.66, 0.056), wmat, bevel=0.004)
            k.box((bx, by, z_base + bh + 0.074), (bw * 0.68, bd * 0.68, 0.012), rmat)
        else:
            # Rooftop HVAC plant unit with slats
            k.box((bx + bw * 0.12, by + bd * 0.10, z_base + bh + 0.032), (bw * 0.34, bd * 0.34, 0.034), zinc, bevel=0.003)

        # Windows on ALL FOUR FACADES!
        floors = max(2, int(bh / 0.082))
        for fl in range(floors):
            wz = z_base + 0.052 + fl * 0.076
            if wz + 0.025 > z_base + bh:
                break
            win_m = glass_warm if (fl + bi) % 3 == 0 else glass
            # North/South facades
            nx_w = max(2, int(bw / 0.068))
            for wi in range(nx_w):
                wx = bx - bw * 0.32 + (0.64 * bw * wi / max(1, nx_w - 1))
                for sy in (-1, 1):
                    k.box((wx, by + sy * (bd * 0.5 + 0.003), wz), (0.032, 0.008, 0.040), win_m)
            # East/West facades
            ny_w = max(2, int(bd / 0.068))
            for wi in range(ny_w):
                wy = by - bd * 0.32 + (0.64 * bd * wi / max(1, ny_w - 1))
                for sx in (-1, 1):
                    k.box((bx + sx * (bw * 0.5 + 0.003), wy, wz), (0.008, 0.032, 0.040), win_m)
        # Colorful ground-floor shop awnings facing the central cross-street
        if by < 0:
            k.box((bx, by + bd * 0.5 + 0.018, z_base + 0.072), (bw * 0.84, 0.036, 0.014), awnings[ai], rot=(0.24, 0.0, 0.0))
        else:
            k.box((bx, by - bd * 0.5 - 0.018, z_base + 0.072), (bw * 0.84, 0.036, 0.014), awnings[ai], rot=(-0.24, 0.0, 0.0))

    # Pocket Park + Lush Street Trees + Glowing Vintage Streetlamps in NE-front corner (0.37, -0.18)
    k.box((0.37, -0.18, z_base + 0.006), (0.17, 0.14, 0.012), park_grass, bevel=0.003)
    for tx, ty in ((0.33, -0.16), (0.41, -0.20), (-0.11, 0.16), (0.11, 0.12)):
        k.frustum((tx, ty, z_base + 0.036), 0.009, 0.006, 0.072, bark, n=7)
        k.ellipsoid((tx, ty, z_base + 0.088), (0.036, 0.036, 0.040), tree_green, n=10, rings=5)
    for lx, ly in ((-0.10, -0.10), (0.10, -0.10), (-0.10, 0.10), (0.10, 0.10)):
        k.beam((lx, ly, z_base), (lx, ly, z_base + 0.115), 0.0045, lamp_post, n=7)
        k.ellipsoid((lx, ly, z_base + 0.122), (0.012, 0.012, 0.014), lamp_glow, n=10, rings=4)
    return k


# =====================================================================
# 11. HOOKER VALLEY (Aoraki / Mt Cook Alpine Valley & Swing Bridge Diorama)
# =====================================================================
def build_hooker_valley() -> NodeBuilder:
    k = NodeBuilder("HookerValley")
    rng = random.Random(270827)

    snow = make_mat("#f6f7f2", roughness=0.70)
    firn = make_mat("#d6e9ec", roughness=0.66)
    shadow_ice = make_mat("#acc9d0", roughness=0.65)
    slate = make_mat("#4e656c", roughness=0.88)
    schist = make_mat("#75837f", roughness=0.88)
    scree = make_mat("#a2a594", roughness=0.90)
    moss = make_mat("#6c8256", roughness=0.88)
    tussock = make_mat("#b5a76a", roughness=0.88)
    straw = make_mat("#cabd7f", roughness=0.88)
    water = make_mat("#3ab0b2", roughness=0.18, metallic=0.06)
    riffle = make_mat("#aee8dc", roughness=0.35)
    strata = [make_mat("#8d856d", roughness=0.92), make_mat("#a89574", roughness=0.92), make_mat("#625d54", roughness=0.94), make_mat("#4d4842", roughness=0.95)]
    timber = make_mat("#b77c48", roughness=0.78)
    portal_wood = make_mat("#6e5037", roughness=0.82)
    lintel = make_mat("#ab7f54", roughness=0.78)
    cable_mat = make_mat("#d2b890", roughness=0.45, metallic=0.40)
    wire_mat = make_mat("#495552", roughness=0.45, metallic=0.50)
    bark = make_mat("#7c573c", roughness=0.88)
    firs = [make_mat("#34574c", roughness=0.84), make_mat("#466957", roughness=0.84), make_mat("#628264", roughness=0.82)]

    river_z = 0.24

    def channel(y):
        return -0.22 + 0.44 * math.sin(1.35 * y + 0.15) + 0.16 * y

    def ground(x, y):
        peaks = [
            (-2.05, 1.03, 2.20), (-1.30, 1.66, 2.92), (-0.62, 1.56, 2.42),
            (0.24, 1.84, 3.52), (1.09, 1.62, 2.52), (1.91, 1.18, 1.96), (2.60, 0.83, 1.40),
        ]
        ridge = max(h - 1.12 * abs(x - px) - 1.42 * abs(y - py) - 0.37 * abs((x - px) * 0.74 + (y - py)) for px, py, h in peaks)
        ridge += 0.115 * math.sin(5.4 * x + 2.0 * y) + 0.09 * math.sin(8.0 * y - 3.0 * x) + 0.044 * math.cos(12.0 * x + 7.0 * y)
        bank = 0.47 + 0.07 * math.sin(1.8 * x + y) + 0.085 * math.cos(2.0 * y - 0.8 * x)
        channel_depth = 0.42 * math.exp(-((x - channel(y)) / 0.51) ** 4)
        return max(0.07, max(bank, ridge) - channel_depth)

    def radius(a):
        return 1.0 + 0.042 * math.sin(3 * a + 0.6) + 0.025 * math.sin(7 * a + 1.3) + 0.012 * math.cos(11 * a)

    sectors, rings = 128, 30
    verts = [(0.0, 0.0, ground(0.0, 0.0))]
    for j in range(1, rings + 1):
        for i in range(sectors):
            a = math.tau * (i + 0.28 * (j % 2)) / sectors
            d = j / rings * radius(a)
            x, y = 3.55 * d * math.cos(a), 2.42 * d * math.sin(a)
            verts.append((x, y, ground(x, y)))
    v_arr = np.asarray(verts, dtype=np.float64)
    all_tris = [(0, 1 + i, 1 + (i + 1) % sectors) for i in range(sectors)]
    for j in range(1, rings):
        for i in range(sectors):
            a = 1 + (j - 1) * sectors + i
            b = 1 + (j - 1) * sectors + (i + 1) % sectors
            if j % 2:
                all_tris.extend([(a, a + sectors, b), (b, a + sectors, b + sectors)])
            else:
                all_tris.extend([(a, a + sectors, b + sectors), (a, b + sectors, b)])

    pal = [slate, schist, scree, moss, tussock, straw, shadow_ice, firn, snow]
    by_m: Dict = {m: [] for m in pal}
    for tri in all_tris:
        p0, p1, p2 = v_arr[tri[0]], v_arr[tri[1]], v_arr[tri[2]]
        nrm = np.cross(p1 - p0, p2 - p0)
        nl = np.linalg.norm(nrm)
        nrm = nrm / nl if nl > 1e-12 else np.array([0.0, 0.0, 1.0])
        x, y, z = (p0 + p1 + p2) / 3.0
        exposure = 0.21 * math.sin(5 * x - 2 * y) + 0.16 * math.cos(6 * (x + y)) + 0.33 * (1.0 - nrm[2])
        score = z - exposure
        if score > 1.52:
            idx = 8 if nrm[0] < 0.25 else (7 if nrm[1] < 0.55 else 6)
        elif score > 1.13:
            idx = 7 if nrm[2] > 0.72 else (1 if nrm[0] < 0.3 else 0)
        elif z > 0.67:
            idx = 2 if nrm[2] > 0.65 else 1
        else:
            idx = 3 if math.sin(x * 2 + y * 3) + 0.32 * math.cos(x * 7) < 0.08 else 4
            if abs(x - channel(y)) < 0.48 or z < 0.30:
                idx = 2
            if rng.random() < 0.05:
                idx = 5
        by_m[pal[idx]].append(tri)
    for m, tris in by_m.items():
        if tris:
            k.add_mesh(v_arr, np.asarray(tris, dtype=np.int64), m, smooth=False)

    # Stratified geological cutaway skirt
    edge = verts[-sectors:]
    layers = [
        [(x, y, max(z, river_z)) for x, y, z in edge],
        [(x * 0.998, y * 0.998, 0.05 + 0.038 * math.sin(i * 0.34)) for i, (x, y, _) in enumerate(edge)],
        [(x * 0.985, y * 0.985, -0.09 + 0.038 * math.sin(i * 0.34)) for i, (x, y, _) in enumerate(edge)],
        [(x * 0.970, y * 0.970, -0.22 + 0.019 * math.sin(i * 0.34)) for i, (x, y, _) in enumerate(edge)],
        [(x * 0.946, y * 0.946, -0.32) for x, y, _ in edge],
    ]
    for b_idx in range(4):
        k.add_mesh(
            layers[b_idx] + layers[b_idx + 1],
            [(i, i + sectors, (i + 1) % sectors + sectors, (i + 1) % sectors) for i in range(sectors)],
            strata[b_idx],
            smooth=False,
        )
    k.add_mesh(layers[4] + [(0.0, 0.0, -0.32)], [(sectors, (i + 1) % sectors, i) for i in range(sectors)], strata[3], smooth=False)

    # Braided glacial river surface (clean triangulated fan)
    r_ring = [(x, y, river_z) for x, y, _ in edge]
    k.add_mesh(r_ring + [(0.0, 0.0, river_z)], [(sectors, i, (i + 1) % sectors) for i in range(sectors)], water, smooth=False)

    # Iconic Hooker Valley Timber Suspension Swing Bridge
    by = -0.92
    cx = channel(by)
    half = 1.04
    def deck(t):
        return 0.65 + 0.096 * t * t

    for i in range(32):
        t = -1.0 + (i + 0.5) * 2.0 / 32
        k.box((cx + t * half, by, deck(t)), (0.056, 0.27, 0.034), timber, bevel=0.005)
    for side in (-1, 1):
        y = by + side * 0.148
        cpts = [(cx + (-1.0 + i / 12.0) * half, y, 0.95 + 0.43 * (-1.0 + i / 12.0) ** 2) for i in range(25)]
        k.sweep_tube(cpts, 0.019, cable_mat, n=8, smooth=True)
        for i in range(0, 25, 2):
            t = -1.0 + i / 12.0
            k.beam((cx + t * half, y, deck(t)), cpts[i], 0.008, wire_mat, n=6)
        for i in range(22):
            t0 = -1.0 + 2.0 * i / 22
            t1 = t0 + 2.0 / 22
            x0, x1 = cx + t0 * half, cx + t1 * half
            z0, z1 = deck(t0) + 0.032, deck(t1) + 0.032
            k.beam((x0, y, z0), (x1, y, z1 + 0.115), 0.004, wire_mat, n=4)
            k.beam((x0, y, z0 + 0.115), (x1, y, z1), 0.004, wire_mat, n=4)
        for t in (-1, 1):
            x = cx + t * half
            k.beam((x, y, ground(x, y) - 0.06), (x, y, 1.42), 0.056, portal_wood, n=8)
            k.beam((x, y, 1.38), (x + t * 0.48, y, ground(x + t * 0.48, y) - 0.02), 0.015, wire_mat, n=6)
    for t in (-1, 1):
        k.box((cx + t * half, by, 1.41), (0.12, 0.44, 0.11), lintel, bevel=0.012)

    # Riverbank alpine conifers, tussocks, shingle bars & white current glints
    for _ in range(95):
        x, y = rng.uniform(-3.1, 3.1), rng.uniform(-2.0, 0.98)
        z = ground(x, y)
        if (x / 3.32) ** 2 + (y / 2.18) ** 2 > 0.94 or z < 0.31 or z > 0.86:
            continue
        if abs(y - by) < 0.32 and abs(x - cx) < 1.45:
            continue
        if (x > 1.05 or x < -0.90) and rng.random() < 0.66:
            h = rng.uniform(0.20, 0.50)
            k.frustum((x, y, z + h * 0.22), h * 0.065, h * 0.042, h * 0.48, bark, n=6, smooth=False)
            for tier, col in enumerate(firs):
                rad = h * (0.25 - tier * 0.048)
                base_z = z + h * (0.21 + tier * 0.19)
                rim = [
                    (
                        x + math.cos(j * math.tau / 10 + tier) * rad * (1.0 if j % 2 else 0.66),
                        y + math.sin(j * math.tau / 10 + tier) * rad * (1.0 if j % 2 else 0.66),
                        base_z + (0.03 * h if j % 2 else 0.10 * h),
                    )
                    for j in range(10)
                ]
                k.add_mesh(rim + [(x, y, base_z + h * (0.55 - tier * 0.045))], [(j, (j + 1) % 10, 10) for j in range(10)] + [tuple(reversed(range(10)))], col, smooth=False)
        else:
            for _ in range(3):
                dx, dy = rng.uniform(-0.05, 0.05), rng.uniform(-0.04, 0.04)
                k.beam((x + dx, y + dy, z), (x + 2 * dx, y + 2 * dy, z + rng.uniform(0.07, 0.14)), 0.014, straw, n=4, r2=0.002, smooth=False)

    for _ in range(48):
        y = rng.uniform(-2.05, 0.48)
        x = channel(y) + rng.choice((-1, 1)) * rng.uniform(0.24, 0.55)
        z = ground(x, y)
        if z < 0.34:
            s = rng.uniform(0.028, 0.088)
            k.ellipsoid((x, y, max(river_z - 0.012, z)), (1.45 * s, s, 0.62 * s), scree, n=6, rings=3, smooth=False)
    for _ in range(32):
        y = rng.uniform(-2.08, 0.30)
        x = channel(y) + rng.uniform(-0.26, 0.26)
        if ground(x, y) < river_z - 0.014:
            k.ellipsoid((x, y, river_z + 0.004), (0.022, 0.068, 0.003), riffle, n=6, rings=2, smooth=False)
    return k


# =====================================================================
# 12–14. BEECH TREE, PINE TREE, HEART PIN (All strictly grounded at Z=0!)
# =====================================================================
def build_beech() -> NodeBuilder:
    k = NodeBuilder("BeechTree")
    rng = random.Random(891)
    bark = make_mat("#655543", roughness=0.90)
    bark_b = make_mat("#75644e", roughness=0.88)
    foliage = [make_mat("#456b4d", roughness=0.84), make_mat("#567c57", roughness=0.82), make_mat("#3a5e44", roughness=0.86), make_mat("#698b5f", roughness=0.82)]

    # Grounded flared root collar + organic curved trunk
    tpts = catmull_rom([(0.0, 0.0, 0.0), (0.015, -0.008, 0.16), (0.028, 0.005, 0.36), (-0.012, 0.022, 0.60)], samples_per_seg=5)
    k.sweep_tube(tpts, np.linspace(0.056, 0.020, len(tpts)), bark, n=12, smooth=True)
    for ra in (0.2, 1.5, 2.8, 4.1, 5.3):
        k.beam((0.0, 0.0, 0.07), (0.095 * math.cos(ra), 0.095 * math.sin(ra), 0.005), 0.024, bark, n=7, r2=0.010)
    for j in range(14):
        a = j * 2.39996
        h = 0.32 + j * 0.022
        rad = 0.245 - 0.005 * j
        fork = (rad * 0.54 * math.cos(a), rad * 0.54 * math.sin(a), h + 0.095)
        k.beam((0.015, 0.0, h), fork, 0.018, bark, n=7, r2=0.011)
        for side in (-1, 1):
            b = a + side * 0.38
            end = (rad * math.cos(b), rad * math.sin(b), h + 0.175 + rng.uniform(-0.02, 0.05))
            k.beam(fork, end, 0.011, bark_b, n=6, r2=0.006)
            s = rng.uniform(0.095, 0.140)
            k.ellipsoid(end, (s * 1.08, s, s * 0.78), foliage[(j + (0 if side < 0 else 1)) % 4], n=12, rings=6, smooth=True)
    k.ellipsoid((0.0, 0.012, 0.795), (0.145, 0.132, 0.112), foliage[3], n=14, rings=6, smooth=True)
    return k


def build_pine() -> NodeBuilder:
    k = NodeBuilder("PineTree")
    rng = random.Random(447)
    bark = make_mat("#684d37", roughness=0.90)
    needles = [make_mat("#305b4d", roughness=0.84), make_mat("#416c55", roughness=0.82), make_mat("#537a5e", roughness=0.82), make_mat("#628865", roughness=0.80)]

    k.frustum((0.0, 0.0, 0.45), 0.048, 0.010, 0.90, bark, n=12)
    for tier in range(9):
        height = 0.19 + tier * 0.088
        radius = 0.30 * (1.0 - tier / 10.8)
        count = 11 - tier // 2
        for j in range(count):
            a = math.tau * j / count + tier * 2.31 + rng.uniform(-0.08, 0.08)
            length = radius * rng.uniform(0.84, 1.12)
            # Swept conifer bough spray
            pts = [
                (0.0, 0.0, height + 0.04),
                (length * 0.45 * math.cos(a), length * 0.45 * math.sin(a), height + 0.05 * (1 - tier * 0.06)),
                (length * 0.85 * math.cos(a), length * 0.85 * math.sin(a), height - 0.012),
                (length * math.cos(a), length * math.sin(a), height - 0.004),
            ]
            rads = [0.016, length * 0.22, length * 0.14, 0.006]
            k.sweep_tube(pts, rads, needles[(j + 2 * tier) % 4], n=7, smooth=False, elliptic=(1.0, 0.65))
    k.frustum((0.0, 0.0, 0.945), 0.050, 0.002, 0.145, needles[2], n=12)
    return k


def build_pin() -> NodeBuilder:
    k = NodeBuilder("Pin")
    red = make_mat("#c9412e", roughness=0.32, metallic=0.14)
    n = 72
    inner, outer = [], []
    for i in range(n):
        t = math.tau * i / n
        x = 0.0135 * 16.0 * (math.sin(t) ** 3)
        z = 0.65 + 0.0135 * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        inner.append((x, z))
        ang = math.atan2(z - 0.65, x)
        down = max(0.0, -math.sin(ang))
        rad = 0.35 + 0.30 * (down ** 5)
        outer.append((rad * math.cos(ang), 0.65 + rad * math.sin(ang)))
    # Chamfered ring extrusion across 4 Y layers so pin edges catch crisp light
    ys = (-0.065, -0.052, 0.052, 0.065)
    o_scale = (0.94, 1.0, 1.0, 0.94)
    i_scale = (1.06, 1.0, 1.0, 1.06)
    out_rings = [[(x * os, y, 0.65 + (z - 0.65) * os) for x, z in outer] for y, os in zip(ys, o_scale)]
    in_rings = [[(x * is_, y, 0.65 + (z - 0.65) * is_) for x, z in inner] for y, is_ in zip(ys, i_scale)]
    k.loft(out_rings, red, smooth=True, cap_start=False, cap_end=False)
    # Inner heart aperture walls (facing inward!)
    iv = np.vstack([np.asarray(r) for r in in_rings])
    ifaces = []
    for b in range(3):
        for i in range(n):
            ii = (i + 1) % n
            ifaces.append((b * n + i, b * n + ii, (b + 1) * n + ii, (b + 1) * n + i))
    k.add_mesh(iv, ifaces, red, smooth=True)
    # Front and back annulus faces connecting outer[0]/inner[0] and outer[3]/inner[3]
    k.add_mesh(out_rings[0] + in_rings[0], [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], red, smooth=False)
    k.add_mesh(out_rings[3] + in_rings[3], [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)], red, smooth=False)
    return k


LANDMARK_BUILDERS = [
    ("church_stone", build_church, "Stone lakeside chapel with altar window, clean schist masonry and bell tower."),
    ("observatory", build_observatory, "Slotted hemispherical dome, parted shutter doors, optical telescope and circular service walkway."),
    ("lone_tree", build_lone_tree, "Smooth leaning willow trunk, cascading foliage curtains and shallow shingle shoal."),
    ("hot_tub", build_hot_tub, "Beveled cedar hot tub with proud iron hoops, cantilevered cliff deck, lantern and rising steam."),
    ("mosque", build_mosque, "Prayer hall with arched glazing on all facades, ribbed dome with crescent finial and balustraded minaret."),
    ("city", build_city, "Articulated Christchurch city block with riverside market hall, shop awnings, street trees and crossings."),
    ("glowworm_cave", build_glowworm_cave, "Karst limestone grotto with glowing bioluminescent constellations, stalactites and cave tender."),
    ("ski_lift", build_ski_lift, "Alpine chairlift with top and bottom bullwheel stations, operator hut, loop cables and dual-side chairs on a sculpted snow ridge."),
    ("glacier_ice", build_glacier, "Sculpted Franz Josef icefall with sweeping crevasses, serac fins, ice cave and lateral moraine."),
    ("pine_tree", build_pine, "Layered alpine conifer."),
    ("beech_tree", build_beech, "Grounded southern beech tree with flared roots and layered canopy."),
    ("sheep", lambda: build_sheep(False), "South Island Merino ram with curled ridged horns, crimped fleece and split cloven hooves."),
    ("pin", build_pin, "Chamfered accent-red map pin with heart-shaped aperture."),
    ("hooker_valley", build_hooker_valley, "Alpine valley diorama with braided glacial river, Aoraki massif and suspended timber swing bridge."),
]


def build_all_landmarks() -> List[Dict]:
    results = []
    for stem, fn, notes in LANDMARK_BUILDERS:
        root = fn()
        tris, lo, hi = normalize_root(root, target_largest=1.0)
        assert abs(lo[2]) < 1e-5, f"{stem} not grounded at z=0: {lo}"
        budget = {"hooker_valley": 2_600_000, "sheep": 950_000, "pine_tree": 850_000, "beech_tree": 850_000}.get(stem, 1_250_000)
        info = export_glb(root, ASSET_DIR / f"{stem}.glb", WEB_ASSET_DIR / f"{stem}.json", size_limit=budget)
        info["notes"] = notes
        results.append(info)
        print(f"[landmark] {stem:16s} tris={info['triangles']:6d}  {info['bytes']/1024:6.1f} KB  z=[{lo[2]:.5f}, {hi[2]:.4f}]")

    # Also regenerate lightweight distant sheep LOD for roadside grazing flocks!
    distant_sheep = build_sheep(distant=True)
    normalize_root(distant_sheep, target_largest=1.0)
    d_info = export_glb(
        distant_sheep,
        PROJECT_ROOT / "map3d" / "tools" / "modeler" / "_tmp_sheep_lod.glb",
        PROJECT_ROOT / "atlas" / "distant" / "sheep.json",
        size_limit=200_000,
    )
    (PROJECT_ROOT / "map3d" / "tools" / "modeler" / "_tmp_sheep_lod.glb").unlink(missing_ok=True)
    print(f"[lod]      distant/sheep    tris={d_info['triangles']:6d}  {d_info['bytes']/1024:6.1f} KB")
    return results


if __name__ == "__main__":
    build_all_landmarks()
