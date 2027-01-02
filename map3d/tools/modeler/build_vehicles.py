"""Sculpted five-vehicle fleet in exact representative metre dimensions (+Y forward, +Z up).

Preserves required animated child node names:
- Car: Wheel_LF, Wheel_RF, Wheel_LR, Wheel_RR (spin about local X)
- Helicopter: Rotor (spin about local Z -> three.js Y), TailRotor (spin about local X -> three.js X)

Run with:
    python map3d/tools/modeler/build_vehicles.py
"""
from __future__ import annotations

import json
import math
from typing import Dict, List, Tuple

import numpy as np

from glb_kit import (
    ASSET_DIR,
    VEHICLE_DIMS_PATH,
    WEB_ASSET_DIR,
    NodeBuilder,
    catmull_rom,
    export_glb,
    make_mat,
    normalize_root,
)


def _curve_interp(xs: List[float], ys: List[float], x: float) -> float:
    return float(np.interp(x, xs, ys))


def _make_suv_wheel(parent: NodeBuilder, name: str, loc: Tuple[float, float, float], side: int) -> None:
    w = parent.child(name, loc)
    tyre = make_mat("#242628", roughness=0.88)
    rim_dark = make_mat("#2b3033", roughness=0.45, metallic=0.45)
    disc = make_mat("#7a8284", roughness=0.32, metallic=0.72)
    caliper = make_mat("#9d3a2f", roughness=0.42, metallic=0.35)
    alloy = make_mat("#cdd3d4", roughness=0.22, metallic=0.78)

    # Rounded rubber radial tyre profile revolved around X axis
    profile = [
        (-0.118, 0.252), (-0.116, 0.330), (-0.102, 0.372), (-0.074, 0.393),
        (-0.036, 0.398), (0.036, 0.398), (0.074, 0.393), (0.102, 0.372),
        (0.118, 0.332), (0.120, 0.260), (0.104, 0.248), (-0.118, 0.252),
    ]
    n = 44
    ang = np.linspace(0.0, math.tau, n, endpoint=False)
    ca, sa = np.cos(ang), np.sin(ang)
    rings = [
        np.column_stack([np.full(n, side * px), rad * ca, rad * sa])
        for px, rad in profile
    ]
    w.loft(rings, tyre, smooth=True, cap_start=False, cap_end=False)

    # Recessed rim barrel, metallic brake rotor, caliper & center cap
    w.frustum((side * 0.068, 0.0, 0.0), 0.262, 0.262, 0.052, rim_dark, n=32, axis=(1, 0, 0))
    w.frustum((side * 0.098, 0.0, 0.0), 0.195, 0.195, 0.016, disc, n=28, axis=(1, 0, 0))
    w.box((side * 0.106, -0.125, 0.055), (0.024, 0.055, 0.115), caliper, bevel=0.005)
    w.frustum((side * 0.122, 0.0, 0.0), 0.068, 0.062, 0.024, alloy, n=24, axis=(1, 0, 0))

    # Machined 7-twin-spoke alloy rim!
    for j in range(7):
        a = j * math.tau / 7.0
        for da in (-0.11, 0.11):
            a0 = a + da * 0.55
            a1 = a + da * 1.45
            p0 = (side * 0.118, 0.056 * math.cos(a0), 0.056 * math.sin(a0))
            p1 = (side * 0.114, 0.252 * math.cos(a1), 0.252 * math.sin(a1))
            w.beam(p0, p1, 0.017, alloy, n=8, r2=0.013)
    # 5 lug nuts
    for j in range(5):
        a = j * math.tau / 5.0
        w.frustum((side * 0.136, 0.040 * math.cos(a), 0.040 * math.sin(a)), 0.011, 0.011, 0.008, rim_dark, n=6, axis=(1, 0, 0))


# =====================================================================
# 1. CAR (Silver Touring SUV — 4.82 m x 2.14 m x 1.70 m)
# =====================================================================
def build_car() -> NodeBuilder:
    k = NodeBuilder("Car")
    paint = make_mat("#8c918e", roughness=0.26, metallic=0.58)
    paint_dark = make_mat("#6a706d", roughness=0.34, metallic=0.45)
    trim = make_mat("#262b2d", roughness=0.68, metallic=0.08)
    glass = make_mat("#283942", roughness=0.10, metallic=0.32, alpha=0.82)
    alloy = make_mat("#cfd6d6", roughness=0.22, metallic=0.76)
    led_white = make_mat("#eef5f2", roughness=0.16, emissive="#e8f3ee", emissive_strength=1.2)
    tail_red = make_mat("#b82c22", roughness=0.22, emissive="#cf3024", emissive_strength=0.85)
    plate_white = make_mat("#f1f2ec", roughness=0.55)
    seat = make_mat("#3b4141", roughness=0.85)

    axle = (-1.34, 1.32)
    wheel_z = 0.398
    arch = 0.454

    # Smooth lofted lower SUV body with sculpted wheel arches & flush nose/tail wrap
    stations = [-2.36, -2.27, -2.06, -1.72, -0.84, 0.0, 0.84, 1.52, 2.06, 2.28, 2.38]
    widths = [0.74, 0.87, 0.94, 0.96, 0.948, 0.946, 0.954, 0.962, 0.925, 0.875, 0.78]
    tops = [0.95, 1.07, 1.12, 1.145, 1.12, 1.10, 1.09, 1.065, 1.02, 0.985, 0.93]

    ys_set = set(stations)
    for cy in axle:
        for j in range(25):
            ys_set.add(cy + arch * math.cos(j * math.pi / 24.0))
        ys_set.update((cy - arch - 0.025, cy + arch + 0.025))
    ys = sorted(ys_set)

    rings = []
    for y in ys:
        w = _curve_interp(stations, widths, y)
        top = _curve_interp(stations, tops, y)
        dy = min(abs(y - a) for a in axle)
        base = wheel_z + math.sqrt(max(0.0, arch * arch - dy * dy)) if dy <= arch + 1e-9 else 0.31
        section = [
            (0.0, 0.29), (0.76, 0.29), (0.81, base), (0.985, base + 0.010), (1.005, base + 0.065),
            (0.988, base + (top - base) * 0.44), (1.00, top - 0.085), (0.965, top - 0.030),
            (0.85, top), (0.56, top + 0.020), (0.0, top + 0.028),
        ]
        full = section + [(-x, z) for x, z in section[-2:0:-1]]
        rings.append([(x * w, y, z) for x, z in full])
    band_mats = [trim, trim, trim, trim, paint, paint, paint, paint, paint, paint, paint, paint, paint, paint, paint, paint, trim, trim, trim, trim]
    k.loft(rings, paint, smooth=True, band_mats=band_mats)

    # Flush Wrap-around Greenhouse + Panoramic Glass Roof!
    glazing = [
        (-2.16, 0.80, 1.055, 0.745, 1.20),
        (-2.01, 0.848, 1.08, 0.742, 1.48),
        (-1.70, 0.868, 1.10, 0.735, 1.595),
        (-1.38, 0.875, 1.10, 0.738, 1.630),
        (-0.50, 0.872, 1.092, 0.742, 1.645),
        (0.26, 0.866, 1.082, 0.732, 1.630),
        (0.52, 0.864, 1.078, 0.725, 1.585),
        (0.88, 0.860, 1.072, 0.760, 1.380),
        (1.24, 0.848, 1.058, 0.815, 1.115),
    ]
    g_rings = []
    for y, w, bottom, upper, top in glazing:
        half = [
            (0.0, bottom), (w, bottom), (w * 0.998, bottom + 0.03),
            (upper + 0.020, top - 0.052), (upper, top - 0.018),
            (0.91 * upper, top), (0.64 * upper, top + 0.016), (0.0, top + 0.020),
        ]
        full = half + [(-x, z) for x, z in half[-2:0:-1]]
        g_rings.append([(x, y, z) for x, z in full])
    st_mats = []
    for j in range(len(g_rings) - 1):
        row = [trim, trim, glass, trim, paint, paint, paint, paint, paint, paint, trim, glass, trim, trim]
        if j in (0, 6, 7):
            for idx in range(4, 10):
                row[idx] = glass
        elif j in (2, 3, 4):
            # Subtle dark panoramic glass roof panel in the center of the roof
            for idx in (5, 6, 7, 8):
                row[idx] = glass
        st_mats.append(row)
    k.loft(g_rings, glass, smooth=True, station_mats=st_mats)

    # Flush side window sills, pillars, handles, mirrors, wheel arch lips & roof rails + crossbars
    for side in (-1, 1):
        def spath(pts, r, mat):
            k.sweep_tube([(side * x, y, z) for x, y, z in pts], r, mat, n=8, smooth=True)

        spath([(0.845, -2.05, 1.115), (0.870, -1.70, 1.115), (0.880, -0.42, 1.108), (0.858, 1.20, 1.082)], 0.012, alloy)
        # Flush A/B/C/D pillars integrated smoothly with the glasshouse
        for y0, dy_p, r_p, mat_p, top_z in [
            (-1.74, 0.14, 0.044, paint, 1.58),
            (-0.88, -0.08, 0.036, trim, 1.60),
            (0.06, -0.04, 0.034, trim, 1.60),
            (1.04, -0.50, 0.032, paint, 1.56),
        ]:
            spath([(0.855, y0, 1.095), (0.742, y0 + dy_p, top_z)], r_p, mat_p)
        # Flush chrome door handles
        for y in (-0.94, 0.18):
            k.ellipsoid((side * 0.946, y, 0.955), (0.022, 0.105, 0.024), alloy, n=14, rings=5)
        # Rocker trim bar
        spath([(0.946, -0.82, 0.372), (0.952, 0.04, 0.366), (0.948, 0.80, 0.376)], 0.022, alloy)
        # Clean raised roof rails
        for y in (-1.42, 0.38):
            k.box((side * 0.64, y, 1.655), (0.052, 0.125, 0.050), trim, bevel=0.008)
        spath([(0.64, -1.62, 1.625), (0.64, -1.42, 1.692), (0.64, -0.52, 1.705), (0.64, 0.38, 1.690), (0.64, 0.60, 1.605)], 0.022, alloy)
        # Sculpted wing mirrors (within 2.14 m overall width!)
        spath([(0.845, 0.76, 1.175), (0.960, 0.74, 1.225)], 0.026, trim)
        k.ellipsoid((side * 0.975, 0.735, 1.255), (0.092, 0.108, 0.068), paint, n=18, rings=8)
        k.ellipsoid((side * 0.978, 0.660, 1.255), (0.078, 0.020, 0.050), glass, n=14, rings=5)
        # Clean wheel-arch protective lips
        for cy in axle:
            path = [(0.954, cy + arch * math.cos(t * math.pi / 32), wheel_z + arch * math.sin(t * math.pi / 32)) for t in range(33)]
            spath(path, 0.024, trim)
        # Interior front & rear seat silhouettes visible through tinted glass
        for sy in (-0.66, 0.32):
            k.ellipsoid((side * 0.39, sy, 1.20), (0.18, 0.085, 0.18), seat, n=12, rings=5)
            k.ellipsoid((side * 0.39, sy - 0.015, 1.40), (0.11, 0.055, 0.078), seat, n=10, rings=4)

    # Twin alpine roof crossbars
    for y in (-1.18, 0.18):
        k.box((0.0, y, 1.708), (1.30, 0.065, 0.022), trim, bevel=0.005)

    # CLEAN FLUSH FRONT FASCIA (curved smoothly around nose, zero jutting corners!)
    k.box((0.0, 2.380, 0.825), (1.18, 0.045, 0.240), trim, bevel=0.012)
    for z in (0.745, 0.795, 0.845, 0.895):
        k.box((0.0, 2.398, z), (1.10, 0.018, 0.016), paint_dark)
    # Brushed chrome grille surround + center emblem
    k.box((0.0, 2.396, 0.945), (1.22, 0.024, 0.020), alloy, bevel=0.004)
    k.box((0.0, 2.396, 0.702), (1.14, 0.024, 0.018), alloy, bevel=0.004)
    # Lower air intake & silver skid plate
    k.box((0.0, 2.384, 0.480), (1.24, 0.048, 0.195), trim, bevel=0.012)
    k.box((0.0, 2.394, 0.362), (1.16, 0.050, 0.060), alloy, bevel=0.010)
    # Crisp flush headlamps & fog lamps tucked cleanly inside fender width (< 0.78!)
    for side in (-1, 1):
        # Swept-back headlamp housing
        k.box((side * 0.655, 2.350, 0.895), (0.24, 0.11, 0.12), trim, rot=(0.0, 0.0, -side * 0.22), bevel=0.012)
        k.box((side * 0.660, 2.366, 0.925), (0.23, 0.09, 0.036), led_white, rot=(0.0, 0.0, -side * 0.22), bevel=0.006)
        k.box((side * 0.660, 2.362, 0.870), (0.18, 0.09, 0.042), alloy, rot=(0.0, 0.0, -side * 0.22), bevel=0.006)
        # Lower fog recess
        k.box((side * 0.680, 2.365, 0.510), (0.15, 0.06, 0.075), trim, rot=(0.0, 0.0, -side * 0.18), bevel=0.008)
        k.box((side * 0.684, 2.386, 0.510), (0.09, 0.03, 0.036), led_white, rot=(0.0, 0.0, -side * 0.18))
    # Front & rear NZ license plates
    k.box((0.0, 2.406, 0.595), (0.36, 0.014, 0.105), plate_white, bevel=0.003)
    k.box((0.0, -2.370, 0.700), (0.36, 0.014, 0.105), plate_white, bevel=0.003)

    # Windshield wipers
    for sx in (-1, 1):
        k.sweep_tube([(sx * 0.16, 1.16, 1.128), (sx * 0.42, 1.115, 1.164), (sx * 0.68, 1.065, 1.184)], 0.008, trim, n=6)

    # Rear roof spoiler, full-width wraparound LED taillight bar, diffuser & twin exhausts
    k.box((0.0, -2.04, 1.545), (1.46, 0.22, 0.062), paint, bevel=0.012)
    k.box((0.0, -2.352, 0.960), (1.46, 0.042, 0.068), tail_red, bevel=0.010)
    for sx in (-1, 1):
        k.box((sx * 0.74, -2.28, 0.960), (0.10, 0.18, 0.068), tail_red, bevel=0.010)
        k.frustum((sx * 0.58, -2.35, 0.385), 0.042, 0.042, 0.08, alloy, n=14, axis=(0, 1, 0))
    k.box((0.0, -2.325, 0.42), (1.62, 0.10, 0.17), trim, bevel=0.012)
    k.box((0.0, -2.355, 0.365), (1.02, 0.05, 0.06), alloy, bevel=0.008)

    # Four Independent Animated Wheels
    for cy in axle:
        for side in (-1, 1):
            nm = "Wheel_" + ("L" if side < 0 else "R") + ("F" if cy > 0 else "R")
            _make_suv_wheel(k, nm, (side * 0.880, cy, wheel_z), side)
    return k


# =====================================================================
# 2. COACH (Alpine Touring Coach — 12.60 m x 2.90 m x 3.55 m)
# =====================================================================
def build_coach() -> NodeBuilder:
    k = NodeBuilder("Coach")
    body = make_mat("#f2f4f0", roughness=0.38, metallic=0.10)
    roof_col = make_mat("#e4e8e4", roughness=0.45)
    teal = make_mat("#1e8c96", roughness=0.36, metallic=0.16)
    gold = make_mat("#d4a24c", roughness=0.36, metallic=0.25)
    glass = make_mat("#1c3645", roughness=0.10, metallic=0.35)
    trim = make_mat("#2a3136", roughness=0.65)
    alloy = make_mat("#c7cfd1", roughness=0.26, metallic=0.72)
    tyre = make_mat("#222528", roughness=0.88)
    headlamp = make_mat("#f4f8e8", roughness=0.16, emissive="#f4f2d2", emissive_strength=1.2)
    taillamp = make_mat("#c43326", roughness=0.22, emissive="#cc3022", emissive_strength=0.9)
    dest_amber = make_mat("#ffcf6e", roughness=0.25, emissive="#ffbe4a", emissive_strength=1.8)

    # Aerodynamic lofted high-deck coach body (12.6 m long along Y, 2.9 m wide along X)
    # Cross section stations from rear (-6.3) to gently raked nose (+6.3)
    stations = [
        (-6.28, 1.28, 0.44, 3.22),
        (-6.15, 1.34, 0.42, 3.34),
        (-5.60, 1.35, 0.40, 3.38),
        (5.20, 1.35, 0.40, 3.38),
        (5.90, 1.33, 0.42, 3.32),
        (6.22, 1.25, 0.46, 3.06),
        (6.30, 1.16, 0.56, 2.28),
    ]
    rings = []
    for y, hw, z0, z1 in stations:
        half = [
            (0.0, z0), (hw * 0.94, z0), (hw, z0 + 0.14),
            (hw, z0 + 0.95), (hw, z1 - 0.34), (hw * 0.96, z1 - 0.10),
            (hw * 0.84, z1), (0.0, z1 + 0.04),
        ]
        full = half + [(-x, z) for x, z in half[-2:0:-1]]
        rings.append([(x, y, z) for x, z in full])
    k.loft(rings, body, smooth=True)

    # Wrap-around flush dark window band + pillars on both sides
    for side in (-1, 1):
        # Continuous dark glazed window strip with crisp vertical window pillars
        k.box((side * 1.352, -0.05, 2.30), (0.032, 11.1, 1.08), glass, bevel=0.008)
        for py in np.linspace(-5.4, 5.2, 10):
            k.box((side * 1.362, py, 2.30), (0.024, 0.12, 1.10), trim)
        # Signature Alpine Teal & Gold Livery Swoop
        k.box((side * 1.356, 0.0, 1.44), (0.028, 11.7, 0.34), teal, bevel=0.005)
        k.box((side * 1.358, 0.0, 1.19), (0.026, 11.5, 0.10), gold)
        # Lower luggage locker seams
        for ly in (-2.0, -0.4, 1.2, 2.8):
            k.box((side * 1.352, ly, 0.82), (0.024, 1.42, 0.66), roof_col, bevel=0.008)
        # Swept coach wing mirrors on twin stalks (total width ~2.90 m!)
        k.beam((side * 1.24, 5.95, 2.60), (side * 1.40, 6.24, 2.66), 0.032, trim, n=8)
        k.box((side * 1.40, 6.26, 2.42), (0.10, 0.16, 0.40), trim, bevel=0.015)

    # Panoramic Front Windscreen + Illuminated Destination Sign + Rear Window
    k.box((0.0, 6.21, 2.12), (2.38, 0.14, 1.42), glass, rot=(0.13, 0.0, 0.0), bevel=0.02)
    k.box((0.0, 6.08, 2.96), (1.66, 0.08, 0.22), trim, rot=(0.14, 0.0, 0.0))
    k.box((0.0, 6.12, 2.96), (1.36, 0.04, 0.13), dest_amber, rot=(0.14, 0.0, 0.0))
    k.box((0.0, -6.27, 2.38), (2.28, 0.06, 0.92), glass, bevel=0.01)
    # Front passenger entry door on left side (-X in NZ left-hand drive curb)
    k.box((-1.354, 5.15, 1.50), (0.035, 1.04, 2.08), glass, bevel=0.008)

    # Front bumper, grille, headlamps & rear taillights
    k.box((0.0, 6.28, 0.80), (2.44, 0.14, 0.40), trim, bevel=0.03)
    for sx in (-1, 1):
        k.box((sx * 0.92, 6.31, 0.90), (0.42, 0.08, 0.20), headlamp, bevel=0.015)
        k.box((sx * 0.98, -6.29, 0.94), (0.36, 0.06, 0.26), taillamp, bevel=0.012)
        k.box((sx * 1.04, 6.02, 3.20), (0.14, 0.06, 0.08), dest_amber)

    # Aerodynamic Rooftop HVAC Fairing Pod (total height 3.55 m!)
    k.box((0.0, -0.35, 3.45), (1.76, 4.40, 0.20), roof_col, bevel=0.06)
    k.box((0.0, -0.35, 3.53), (1.36, 3.50, 0.04), trim, bevel=0.015)

    # 6 Detailed Coach Wheels (front steer + dual rear bogie)
    for ay in (-4.15, -2.75, 3.95):
        for side in (-1, 1):
            wx = side * 1.22
            k.frustum((wx, ay, 0.52), 0.52, 0.52, 0.34, tyre, n=28, axis=(1, 0, 0))
            k.frustum((wx + side * 0.175, ay, 0.52), 0.33, 0.30, 0.05, alloy, n=24, axis=(1, 0, 0))
            k.frustum((wx + side * 0.195, ay, 0.52), 0.13, 0.11, 0.04, trim, n=16, axis=(1, 0, 0))
            # Sculpted wheel arch trim over each wheel
            arc = [(side * 1.36, ay + 0.62 * math.cos(a), 0.52 + 0.58 * math.sin(a)) for a in np.linspace(0.0, math.pi, 16)]
            k.sweep_tube(arc, 0.045, trim, n=6)
    return k


# =====================================================================
# 3. HELICOPTER (Alpine Glacier Tour Heli — Rotor Z-spin, TailRotor X-spin)
# =====================================================================
def build_helicopter() -> NodeBuilder:
    k = NodeBuilder("Helicopter")
    white = make_mat("#f3f6f7", roughness=0.30, metallic=0.12)
    red = make_mat("#cc3728", roughness=0.32, metallic=0.16)
    dark = make_mat("#262d32", roughness=0.45, metallic=0.42)
    steel = make_mat("#7a868c", roughness=0.32, metallic=0.68)
    glass = make_mat("#1b3a4d", roughness=0.08, metallic=0.38)
    yellow_tip = make_mat("#ebb438", roughness=0.36)
    chrome = make_mat("#ced6d8", roughness=0.20, metallic=0.82)

    # Smooth streamlined teardrop fuselage + tapered tailboom (natural 12.9 m x 10.7 m x 3.45 m!)
    # stations: (y, half_width, z_bottom, z_top)
    stations = [
        (-6.20, 0.07, 1.82, 2.02),
        (-5.40, 0.11, 1.76, 2.08),
        (-3.95, 0.18, 1.65, 2.10),
        (-2.45, 0.30, 1.40, 2.18),
        (-1.55, 0.52, 1.00, 2.34),
        (-0.88, 0.86, 0.74, 2.48),
        (-0.38, 1.02, 0.64, 2.55),
        (0.55, 1.12, 0.62, 2.58),
        (1.42, 1.08, 0.64, 2.50),
        (2.15, 0.92, 0.72, 2.30),
        (2.74, 0.66, 0.86, 2.00),
        (3.10, 0.34, 1.02, 1.70),
        (3.26, 0.07, 1.22, 1.46),
    ]
    sides = 36
    rings = []
    for y, w, lo, hi in stations:
        zc = 0.5 * (lo + hi)
        rz = 0.5 * (hi - lo)
        rings.append([(w * math.cos(i * math.tau / sides), y, zc + rz * math.sin(i * math.tau / sides)) for i in range(sides)])

    st_mats = []
    for j in range(len(stations) - 1):
        row = []
        for i in range(sides):
            a = (i + 0.5) * math.tau / sides
            sh = math.sin(a)
            ca = abs(math.cos(a))
            if j < 4:
                m = red if sh < -0.05 or j == 0 else white
            elif sh < -0.60:
                m = dark
            elif sh < -0.20:
                m = red
            elif j >= 6 and (sh > -0.18 and (sh < 0.82 or j >= 9)):
                if j >= 9 and ca < 0.08:
                    m = white
                elif j == 7 and ca > 0.94:
                    m = white
                else:
                    m = glass
            else:
                m = white
            row.append(m)
        st_mats.append(row)
    k.loft(rings, white, smooth=True, station_mats=st_mats)

    # Top Turbine Engine Cowling, Air Intakes & Stainless Exhaust Tailpipe
    k.ellipsoid((0.0, -0.72, 2.48), (0.56, 1.15, 0.34), white, n=22, rings=8)
    k.box((0.0, 0.06, 2.64), (0.40, 0.68, 0.18), dark, bevel=0.04)
    for sx in (-1, 1):
        k.frustum((sx * 0.32, -1.60, 2.56), 0.135, 0.125, 0.44, steel, n=18, axis=(0, 1, 0.14))
        k.frustum((sx * 0.32, -1.84, 2.53), 0.102, 0.102, 0.02, dark, n=14, axis=(0, 1, 0.14))
        k.box((sx * 1.09, 0.40, 1.38), (0.045, 0.22, 0.05), chrome, bevel=0.008)

    # Swept Vertical Tailfin + Horizontal Stabilizer + Ventral Fin
    fin_2d = [(-6.40, 1.62), (-4.95, 1.84), (-5.62, 3.36), (-6.12, 3.36)]
    k.extrude_poly(fin_2d, -0.065, 0.065, red, rot=(math.pi * 0.5, 0.0, math.pi * 0.5))
    guard_2d = [(-6.18, 1.78), (-5.35, 1.82), (-6.04, 1.10), (-6.28, 1.16)]
    k.extrude_poly(guard_2d, -0.040, 0.040, red, rot=(math.pi * 0.5, 0.0, math.pi * 0.5))
    k.box((0.0, -4.65, 1.96), (2.05, 0.50, 0.09), red, bevel=0.02)
    for sx in (-1, 1):
        k.box((sx * 1.02, -4.65, 1.98), (0.06, 0.56, 0.40), white, bevel=0.01)

    # Alpine Landing Skids with Curved Cross-Tubes, Boarding Steps & Glacier Snow Bear-Paws!
    for sx in (-1, 1):
        skid_pts = catmull_rom([
            (sx * 1.18, -1.55, 0.14), (sx * 1.18, 0.30, 0.14),
            (sx * 1.18, 2.30, 0.14), (sx * 1.18, 2.82, 0.40),
        ], samples_per_seg=6)
        k.sweep_tube(skid_pts, 0.074, dark, n=12, smooth=True)
        k.beam((sx * 0.68, 1.48, 0.84), (sx * 1.16, 1.25, 0.16), 0.058, steel, n=10)
        k.beam((sx * 0.64, -0.64, 0.90), (sx * 1.16, -0.85, 0.16), 0.058, steel, n=10)
        k.box((sx * 1.18, -1.20, 0.095), (0.52, 0.62, 0.060), dark, bevel=0.015)
        k.box((sx * 1.28, 0.48, 0.52), (0.16, 1.05, 0.040), chrome, bevel=0.008)

    # Main Rotor Mast & Swashplate Housing (top of rotor cap at 3.45 m!)
    k.frustum((0.0, 0.40, 2.88), 0.135, 0.105, 0.66, dark, n=16)
    k.annulus((0.0, 0.40, 3.02), 0.25, 0.12, 0.07, chrome, n=20)

    # DIRECT CHILD: Rotor (local Z spin axis -> three.js Y! Diameter 10.70 m -> isotropic 1:1!)
    rotor = k.child("Rotor", (0.0, 0.40, 3.24))
    rotor.frustum((0.0, 0.0, 0.05), 0.26, 0.20, 0.18, steel, n=18)
    rotor.ellipsoid((0.0, 0.0, 0.14), (0.21, 0.21, 0.09), white, n=18, rings=6, dome=True)
    for i in range(4):
        # 0/90/180/270 deg puts rotor tips at exact X = ±5.35 m (10.70 m diameter) -> 100% circular when spinning!
        a = i * math.tau / 4.0
        ca, sa = math.cos(a), math.sin(a)
        rotor.beam((0.0, 0.0, 0.02), (0.52 * ca, 0.52 * sa, 0.02), 0.058, steel, n=10)
        def add_blade_seg(r0, r1, mat):
            c_dir = np.array([ca, sa, 0.0])
            chord = np.array([-sa, ca, 0.0])
            prof = [(-0.16, 0.0), (-0.06, 0.032), (0.14, 0.014), (0.18, -0.006), (-0.08, -0.016)]
            r_rings = [
                [c_dir * rr + chord * cx + np.array([0.0, 0.0, 0.03 + cz]) for cx, cz in prof]
                for rr in (r0, r1)
            ]
            rotor.loft(r_rings, mat, smooth=False)

        add_blade_seg(0.36, 4.95, dark)
        add_blade_seg(4.95, 5.35, yellow_tip)

    # DIRECT CHILD: TailRotor (local X spin axis -> three.js X!)
    tail = k.child("TailRotor", (0.28, -5.85, 2.70))
    tail.frustum((0.0, 0.0, 0.0), 0.11, 0.09, 0.20, steel, n=14, axis=(1, 0, 0))
    for ang in (0.0, math.pi * 0.5):
        tail.box((0.045, 0.0, 0.0), (0.036, 1.56, 0.14), dark, rot=(ang, 0.0, 0.0), bevel=0.008)
        for sign in (-1, 1):
            tail.box((0.045, sign * 0.72 * math.cos(ang), sign * 0.72 * math.sin(ang)), (0.038, 0.20, 0.145), yellow_tip, rot=(ang, 0.0, 0.0))
    return k


# =====================================================================
# 4. BOAT (Two-Deck Fiordland Cruise Vessel — 24.0 m x 8.6 m x 8.3 m)
# =====================================================================
def build_boat() -> NodeBuilder:
    k = NodeBuilder("Boat")
    hull_blue = make_mat("#1b536b", roughness=0.30, metallic=0.14)
    boot_stripe = make_mat("#edf3f2", roughness=0.36)
    rub_strake = make_mat("#262d30", roughness=0.72)
    teak = make_mat("#b58555", roughness=0.76)
    white = make_mat("#f3f5f2", roughness=0.38, metallic=0.08)
    glass = make_mat("#1a384a", roughness=0.09, metallic=0.36)
    rail_dark = make_mat("#2c3438", roughness=0.40, metallic=0.55)
    cedar = make_mat("#a46d42", roughness=0.78)
    orange_safe = make_mat("#dc4c2e", roughness=0.42)
    chrome = make_mat("#d0d7d9", roughness=0.22, metallic=0.78)
    nav_red = make_mat("#e8382c", roughness=0.25, emissive="#ff3828", emissive_strength=2.2)
    nav_green = make_mat("#28c864", roughness=0.25, emissive="#2ae06a", emissive_strength=2.2)
    nav_white = make_mat("#fff6d4", roughness=0.20, emissive="#fff0b8", emissive_strength=2.5)

    # Flared cruise hull with swept bow sheerline
    outline = [
        (-3.2, -11.5), (3.2, -11.5), (3.85, -10.8), (4.15, -7.8), (4.22, -2.5),
        (4.22, 2.5), (3.95, 5.8), (3.35, 8.2), (2.45, 10.0), (1.35, 11.4),
        (0.0, 12.2), (-1.35, 11.4), (-2.45, 10.0), (-3.35, 8.2), (-3.95, 5.8),
        (-4.22, 2.5), (-4.22, -2.5), (-4.15, -7.8), (-3.85, -10.8),
    ]
    hull_levels = [
        (0.42, 0.86, 0.0, hull_blue),
        (0.76, 0.94, 0.65, hull_blue),
        (0.95, 0.98, 1.55, hull_blue),
        (1.00, 1.00, 2.15, boot_stripe),
        (1.01, 1.00, 2.42, rub_strake),
        (1.00, 1.00, 2.58, white),
    ]
    h_rings = [
        [(x * w, y * l, z + 0.42 * (max(0.0, (y - 4.0) / 8.2) ** 2)) for x, y in outline]
        for w, l, z, _ in hull_levels
    ]
    st_mats = [[hull_levels[j][3]] * len(outline) for j in range(len(hull_levels) - 1)]
    k.loft(h_rings, hull_blue, smooth=True, cap_end=False, station_mats=st_mats)
    # Teak main deck surface cleanly closing the hull top
    deck_pts = [(x * 0.97, y * 0.98) for x, y in outline]
    k.extrude_poly(deck_pts, 2.42, 2.56, teak)

    # Bow bulwark, anchor winch & side fenders
    for side in (-1, 1):
        for fy, fx in ((-9.2, 4.18), (-5.0, 4.26), (-0.5, 4.28), (4.0, 4.16), (7.6, 3.55)):
            k.ellipsoid((side * fx, fy, 2.02), (0.24, 0.38, 0.68), rub_strake, n=10, rings=5)

    # Main Deck Sightseeing Saloon (raked front, panoramic flush tinted glazing!)
    k.box((0.0, -1.2, 3.85), (6.6, 14.8, 2.65), white, bevel=0.14)
    # Upper Promenade Deck overhang & sleek swept roof fascia
    k.box((0.0, -1.8, 5.26), (7.4, 16.4, 0.34), white, bevel=0.08)
    k.box((0.0, -1.8, 5.44), (7.0, 15.8, 0.06), teak)
    # Panoramic saloon windows along both sides & bow
    for side in (-1, 1):
        for wy in (-6.8, -3.9, -1.0, 1.9, 4.5):
            k.box((side * 3.31, wy, 4.02), (0.10, 2.45, 1.38), glass, bevel=0.02)
        # Orange-and-white lifebuoy ring on each saloon flank
        for i in range(16):
            a0 = i * math.tau / 16
            a1 = (i + 1) * math.tau / 16
            k.beam(
                (side * 3.40, -7.8 + 0.50 * math.cos(a0), 4.05 + 0.50 * math.sin(a0)),
                (side * 3.40, -7.8 + 0.50 * math.cos(a1), 4.05 + 0.50 * math.sin(a1)),
                0.13,
                white if i % 4 == 0 else orange_safe,
                n=8,
            )
    k.box((0.0, 6.22, 4.08), (5.5, 0.14, 1.32), glass, rot=(0.14, 0.0, 0.0), bevel=0.02)

    # Swept Radar Arch height matches 8.3 m — also keep wheelhouse compact (z max 7.20)
    k.box((0.0, 2.35, 6.26), (5.2, 6.2, 1.85), white, bevel=0.14)
    k.box((0.0, 2.35, 7.22), (5.5, 6.5, 0.18), white, bevel=0.06)
    k.box((0.0, 5.42, 6.36), (4.6, 0.20, 1.12), glass, rot=(-0.18, 0.0, 0.0), bevel=0.02)
    for side in (-1, 1):
        k.box((side * 2.61, 2.65, 6.36), (0.10, 4.6, 1.10), glass, bevel=0.02)
        k.ellipsoid((side * 2.74, 4.8, 6.95), (0.14, 0.18, 0.14), nav_red if side < 0 else nav_green, n=10, rings=5)

    # Clean Open Upper Observation Deck: Non-clipping Cedar Benches + Life Rafts + Perimeter Railings!
    # Life rafts mounted neatly outboard on cradles beside the wheelhouse
    for side in (-1, 1):
        k.frustum((side * 3.12, -0.5, 5.82), 0.42, 0.42, 1.45, orange_safe, n=14, axis=(0, 1, 0))
        k.frustum((side * 3.12, -0.5, 5.82), 0.44, 0.44, 0.12, white, n=14, axis=(0, 1, 0))
    # 3 rows of clean cedar sightseeing benches aft of the wheelhouse (well clear of rafts!)
    for by in (-3.2, -5.4, -7.6):
        for side in (-1, 1):
            k.box((side * 1.68, by, 5.92), (2.15, 0.65, 0.22), cedar, bevel=0.04)
            k.box((side * 1.68, by - 0.28, 6.32), (2.15, 0.16, 0.65), cedar, bevel=0.03)
            for lx in (-0.85, 0.85):
                k.beam((side * 1.68 + lx, by, 5.45), (side * 1.68 + lx, by, 5.90), 0.06, rail_dark, n=6)

    # Upper deck perimeter safety railings (double rails + stanchions)
    for side in (-1, 1):
        for py in (-9.7, -6.8, -3.9, -1.0, 2.0, 5.0, 6.1):
            k.beam((side * 3.56, py, 5.44), (side * 3.56, py, 6.62), 0.07, rail_dark, n=8)
        for rz in (6.05, 6.60):
            k.beam((side * 3.56, -9.7, rz), (side * 3.56, 6.1, rz), 0.065, rail_dark, n=8)
    for rz in (6.05, 6.60):
        k.beam((-3.56, -9.7, rz), (3.56, -9.7, rz), 0.065, rail_dark, n=8)
    # Forward bow pulpit railing
    bow_rail = [(-3.6, 5.8, 3.45), (-2.6, 9.6, 3.72), (0.0, 11.9, 3.92), (2.6, 9.6, 3.72), (3.6, 5.8, 3.45)]
    k.sweep_tube(bow_rail, 0.065, chrome, n=8, smooth=True)
    for bx, by, bz in bow_rail:
        k.beam((bx, by, bz - 0.90), (bx, by, bz), 0.055, chrome, n=6)

    # Swept Radar Arch, Marine Radar Scanner & Masthead Light (total height ~8.3 m!)
    arch_pts = [(-2.35, 1.35, 7.20), (-1.75, 0.72, 7.75), (0.0, 0.50, 7.90), (1.75, 0.72, 7.75), (2.35, 1.35, 7.20)]
    k.sweep_tube(arch_pts, 0.12, white, n=10, smooth=True)
    k.box((0.0, 0.50, 8.05), (1.55, 0.30, 0.18), white, bevel=0.04)
    k.beam((0.0, 0.50, 8.12), (0.0, 0.42, 8.38), 0.06, chrome, n=8, r2=0.03)
    k.ellipsoid((0.0, 0.42, 8.42), (0.12, 0.12, 0.14), nav_white, n=10, rings=5)
    return k


# =====================================================================
# 5. PLANE (Wide-Body Twin-Jet Long-Haul Airliner — 64 m x 60 m x 17 m)
# =====================================================================
def build_plane() -> NodeBuilder:
    k = NodeBuilder("Plane")
    white = make_mat("#f3f6f7", roughness=0.28, metallic=0.14)
    belly = make_mat("#d2d9dc", roughness=0.34, metallic=0.22)
    teal = make_mat("#1c8a98", roughness=0.30, metallic=0.22)
    gold = make_mat("#d4a44a", roughness=0.28, metallic=0.45)
    wing_top = make_mat("#e6ecee", roughness=0.32, metallic=0.18)
    metal = make_mat("#b5bec2", roughness=0.22, metallic=0.78)
    dark_in = make_mat("#1f262b", roughness=0.55, metallic=0.45)
    glass = make_mat("#152c3b", roughness=0.08, metallic=0.40)

    # Smooth wide-body cylindrical fuselage with sculpted nose radome & upswept tailcone!
    # (y, rx, rz, z_center)
    f_stations = [
        (-31.5, 0.35, 0.35, 6.25),
        (-28.5, 1.15, 1.28, 5.95),
        (-24.0, 2.05, 2.25, 5.55),
        (-18.5, 2.82, 2.95, 5.20),
        (-13.5, 3.08, 3.16, 5.10),
        (16.5, 3.08, 3.16, 5.10),
        (21.5, 2.92, 3.00, 5.05),
        (25.5, 2.48, 2.52, 4.82),
        (28.5, 1.75, 1.72, 4.46),
        (30.4, 0.92, 0.92, 4.18),
        (31.4, 0.18, 0.18, 4.02),
    ]
    sides = 36
    f_rings = [
        [(rx * math.cos(i * math.tau / sides), y, zc + rz * math.sin(i * math.tau / sides)) for i in range(sides)]
        for y, rx, rz, zc in f_stations
    ]
    st_mats = []
    for j in range(len(f_stations) - 1):
        row = []
        for i in range(sides):
            a = (i + 0.5) * math.tau / sides
            sh = math.sin(a)
            if j == 7 and 0.12 < sh < 0.62 and abs(math.cos(a)) < 0.78:
                m = glass  # flush wrap-around 6-pane cockpit windshield!
            elif sh < -0.35:
                m = belly
            elif -0.35 <= sh < -0.18 and 1 <= j <= 8:
                m = gold if sh > -0.25 else teal  # subtle cheatline along fuselage
            else:
                m = white
            row.append(m)
        st_mats.append(row)
    k.loft(f_rings, white, smooth=True, station_mats=st_mats)

    # Wing-root belly fairing
    k.ellipsoid((0.0, -1.5, 2.65), (3.4, 11.5, 1.45), belly, n=22, rings=8)

    # Twin rows of flush cabin windows along both flanks
    for side in (-1, 1):
        for wy in np.linspace(-16.0, 20.5, 34):
            if abs(wy - 2.0) < 0.8 or abs(wy + 10.0) < 0.8:
                continue  # door gaps
            k.box((side * 3.06, wy, 5.72), (0.12, 0.42, 0.56), glass, bevel=0.04)

    # SOLID THICK SWEPT AIRFOIL MAIN WINGS + BLENDED UPTURNED WINGLETS!
    for side in (-1, 1):
        # 5 airfoil span stations from root -> inner -> mid -> tip -> upturned blended winglet!
        wing_stations = [
            # (x, y_lead, chord, z, thick)
            (side * 2.6, 7.6, 12.8, 3.65, 1.35),
            (side * 10.2, 2.6, 8.8, 4.10, 0.92),
            (side * 19.5, -3.5, 5.4, 4.85, 0.54),
            (side * 28.4, -9.4, 2.4, 5.65, 0.24),
            (side * 29.8, -10.8, 1.4, 8.20, 0.14),  # sculpted upturned winglet!
        ]
        # Clean symmetric NACA-like airfoil ring (12 points)
        airfoil = [
            (0.0, 0.0), (0.08, 0.36), (0.25, 0.52), (0.50, 0.42), (0.78, 0.22), (1.0, 0.02),
            (1.0, -0.02), (0.78, -0.14), (0.50, -0.24), (0.25, -0.28), (0.08, -0.22),
        ]
        w_rings = []
        for idx_s, (wx, yl, ch, wz, th) in enumerate(wing_stations):
            ring = []
            for fx, fz in airfoil:
                if idx_s == 4:
                    # Winglet tilts vertically
                    ring.append((wx - side * fz * th, yl - fx * ch, wz))
                else:
                    ring.append((wx, yl - fx * ch, wz + fz * th))
            w_rings.append(ring)
        w_mats = [[teal if j == 3 else wing_top] * len(airfoil) for j in range(len(wing_stations) - 1)]
        k.loft(w_rings, wing_top, smooth=True, station_mats=w_mats)

        # High-Bypass Turbofan Engine Nacelle + Aerodynamic Pylon + Metallic Intake Lip + Fan Cone!
        ex, ey, ez = side * 10.6, 2.8, 2.15
        # Contoured pylon linking engine to wing underside
        k.box((ex, ey - 1.2, ez + 1.35), (0.72, 4.8, 2.1), belly, rot=(-0.18, 0.0, 0.0), bevel=0.14)
        # Outer smooth nacelle cowl
        nac_prof = [
            (1.52, -3.0), (1.76, -1.6), (1.92, 0.0), (1.94, 1.5), (1.84, 2.7), (1.64, 3.05),
        ]
        k.lathe((ex, ey, ez), nac_prof, white, n=26, axis=(0, 1, 0))
        # Metallic leading intake lip ring
        k.lathe((ex, ey, ez), [(1.64, 3.05), (1.76, 3.16), (1.56, 3.22), (1.42, 2.85)], metal, n=26, axis=(0, 1, 0))
        # Recessed dark fan cavity & central titanium spinner cone
        k.frustum((ex, ey + 2.35, ez), 1.44, 1.44, 0.40, dark_in, n=24, axis=(0, 1, 0))
        k.frustum((ex, ey + 2.68, ez), 0.48, 0.04, 0.72, metal, n=18, axis=(0, 1, 0))
        # Rear exhaust core cone
        k.frustum((ex, ey - 3.35, ez), 0.78, 1.22, 1.25, dark_in, n=20, axis=(0, 1, 0))
        k.frustum((ex, ey - 4.10, ez), 0.22, 0.68, 0.90, metal, n=16, axis=(0, 1, 0))

        # SOLID THICK SWEPT HORIZONTAL STABILIZERS (FIXED: NO SINGLE-SIDED ZERO-THICKNESS QUADS!)
        h_stations = [
            (side * 1.4, -22.2, 5.6, 6.10, 0.56),
            (side * 6.8, -25.4, 3.6, 6.45, 0.34),
            (side * 11.4, -28.0, 1.8, 6.85, 0.16),
        ]
        h_rings = [
            [(hx, hl - fx * ch, hz + fz * th) for fx, fz in airfoil]
            for hx, hl, ch, hz, th in h_stations
        ]
        k.loft(h_rings, teal, smooth=True)

    # SOLID THICK SWEPT VERTICAL TAILFIN!
    v_airfoil = [
        (0.0, 0.0), (0.10, 0.44), (0.30, 0.52), (0.65, 0.34), (1.0, 0.04),
        (1.0, -0.04), (0.65, -0.34), (0.30, -0.52), (0.10, -0.44),
    ]
    v_stations = [
        (7.2, -19.2, 10.2, 0.92),
        (12.2, -24.0, 6.4, 0.58),
        (16.8, -27.8, 3.2, 0.28),
    ]
    v_rings = [
        [(fz * th, yl - fx * ch, vz) for fx, fz in v_airfoil]
        for vz, yl, ch, th in v_stations
    ]
    k.loft(v_rings, teal, smooth=True)

    # Subtle retracted-look main/nose gear bogie pods (keeps ground contact cleanly at Z=0!)
    k.frustum((0.0, 23.0, 0.55), 0.55, 0.55, 0.72, dark_in, n=16, axis=(1, 0, 0))
    k.beam((0.0, 23.0, 0.55), (0.0, 23.0, 2.8), 0.24, metal, n=10)
    for side in (-1, 1):
        for gy in (-2.4, -0.6):
            k.frustum((side * 5.2, gy, 0.65), 0.65, 0.65, 1.05, dark_in, n=16, axis=(1, 0, 0))
        k.beam((side * 5.2, -1.5, 0.65), (side * 5.2, -1.5, 3.6), 0.32, metal, n=10)
    return k


VEHICLE_BUILDERS = [
    ("car", "car", build_car, "Silver touring SUV with flush fascia, sculpted wheel arches, twin-spoke alloy wheels and roof crossbars; +Y forward."),
    ("coach", "coach", build_coach, "Aerodynamic alpine touring coach with panoramic glazing, teal/gold livery and six wheels; +Y forward."),
    ("helicopter", "heli", build_helicopter, "Glacier tour helicopter with panoramic canopy, alpine snow bear-paws, Rotor (local Z) and TailRotor (local X); +Y forward."),
    ("boat", "boat", build_boat, "Two-deck Fiordland cruise vessel with flared prow, radar arch, panoramic bridge and aft benches; +Y forward."),
    ("plane", "plane", build_plane, "Wide-body twin-jet airliner with solid swept airfoil wings, winglets, turbofans and thick tailplanes; +Y forward."),
]


def build_all_vehicles() -> List[Dict]:
    dims = json.loads(VEHICLE_DIMS_PATH.read_text(encoding="utf-8"))["vehicles"]
    results = []
    for stem, mode_key, fn, notes in VEHICLE_BUILDERS:
        spec = dims[mode_key]
        root = fn()
        # Exact representative metre dimensions (width=X, length=Y, height=Z)
        tris, lo, hi = normalize_root(
            root,
            target_largest=None,
            target_dims=(spec["width"], spec["length"], spec["height"]),
        )
        assert abs(lo[2]) < 1e-4, f"{stem} ground contact error: {lo}"
        budget = 2_000_000 if stem == "car" else 1_250_000
        info = export_glb(root, ASSET_DIR / f"{stem}.glb", WEB_ASSET_DIR / f"{stem}.json", size_limit=budget)
        info["notes"] = notes
        results.append(info)
        print(
            f"[vehicle]  {stem:16s} tris={info['triangles']:6d}  {info['bytes']/1024:6.1f} KB  "
            f"dims=({hi[0]-lo[0]:.2f}m x {hi[1]-lo[1]:.2f}m x {hi[2]-lo[2]:.2f}m)"
        )
    return results


if __name__ == "__main__":
    build_all_vehicles()
