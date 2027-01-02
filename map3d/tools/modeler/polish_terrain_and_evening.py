"""In-place terrain biome recoloring (zero geometry/road-contact changes!) and
clean rebuilt evening dioramas (atlas/wanaka-evening.glb & atlas/onsen-evening.glb),
plus manifest.json update.

Run with:
    python map3d/tools/modeler/polish_terrain_and_evening.py
"""
from __future__ import annotations

import base64
import json
import math
import random
import struct
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

from glb_kit import (
    ASSET_DIR,
    PROJECT_ROOT,
    WEB_ASSET_DIR,
    NodeBuilder,
    catmull_rom,
    export_glb,
    make_mat,
    srgb_to_linear,
)
from build_landmarks import build_hot_tub, build_lone_tree

HEIGHT_EXAG = 5.0
HEIGHT_SCALE = HEIGHT_EXAG / 10000.0

DIVIDE_LL = [
    (172.72, -41.05), (172.25, -41.85), (171.85, -42.45),
    (171.55, -42.95), (170.72, -43.30), (170.142, -43.595),
    (169.63, -43.98), (169.05, -44.30), (168.53, -44.70),
    (168.05, -45.15), (167.55, -45.65), (167.15, -46.00),
]
# Blender XY projection: x = (lon-170.5)*8.008, y_north = (lat+44)*11.132
DIVIDE_XY = sorted([((lo - 170.5) * 8.008, (la + 44.0) * 11.132) for lo, la in DIVIDE_LL], key=lambda p: p[1])
DIV_YS = np.array([p[1] for p in DIVIDE_XY], dtype=np.float64)
DIV_XS = np.array([p[0] for p in DIVIDE_XY], dtype=np.float64)


def _fbm_2d(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Fast deterministic multi-octave smooth organic noise in [-1, 1]."""
    n1 = np.sin(x * 0.42 + y * 0.31) * np.cos(x * 0.27 - y * 0.48)
    n2 = np.sin(x * 1.13 - y * 0.92 + 1.7) * np.cos(x * 0.87 + y * 1.24 - 0.8)
    n3 = np.sin(x * 2.75 + y * 2.15 + 0.5) * np.cos(x * 2.31 - y * 2.95 + 2.1)
    return 0.55 * n1 + 0.30 * n2 + 0.15 * n3


def _smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def compute_terrain_colors(
    pos_yup: np.ndarray,
    tris: np.ndarray,
    claude_style: bool = False,
) -> np.ndarray:
    """Compute natural rain-shadow & alpine-zoned linear RGBA vertex colors (0..1)."""
    # glTF Y-up -> Blender Z-up coordinates: x = east, y_n = -z_gltf, elev_z = y_gltf
    x = pos_yup[:, 0].astype(np.float64)
    y_n = -pos_yup[:, 2].astype(np.float64)
    z = pos_yup[:, 1].astype(np.float64)
    h = np.maximum(z / HEIGHT_SCALE, 0.0)

    # Real-world terrain slope per vertex (removing 5x vertical exaggeration)
    v0 = pos_yup[tris[:, 0]].astype(np.float64)
    v1 = pos_yup[tris[:, 1]].astype(np.float64)
    v2 = pos_yup[tris[:, 2]].astype(np.float64)
    fn = np.cross(v1 - v0, v2 - v0)
    # In Y-up, vertical axis is Y (index 1)
    steep = np.hypot(fn[:, 0], fn[:, 2]) / np.maximum(np.abs(fn[:, 1]), 1e-9)
    slope = np.zeros(len(pos_yup), dtype=np.float64)
    for k in range(3):
        np.maximum.at(slope, tris[:, k], steep / HEIGHT_EXAG)

    noise = _fbm_2d(x, y_n)
    fine_noise = _fbm_2d(x * 3.1 + 7.4, y_n * 3.1 - 4.2)

    # SMOOTH OROGRAPHIC RAIN-SHADOW WEIGHT (0 = dry east, 1 = lush wet west/Fiordland)
    # Replaces the hard razor-straight boolean (x < divide_x) with a natural ~28 km transition
    # organically perturbed by elevation and multi-octave spatial noise!
    div_x = np.interp(y_n, DIV_YS, DIV_XS)
    signed_west = (div_x - x) + 0.95 * noise + 0.32 * fine_noise
    west = _smoothstep(-1.45, 1.55, signed_west)
    # Fiordland & Catlins/Stewart Island moisture richness in the deep south-west
    fiord_wet = _smoothstep(-16.0, -24.0, y_n) * _smoothstep(-4.0, -14.0, x)
    west = np.clip(np.maximum(west, 0.65 * fiord_wet), 0.0, 1.0)

    def lin(hex_c: str) -> np.ndarray:
        return np.array(srgb_to_linear(hex_c), dtype=np.float64)

    if claude_style:
        c_pasture = lin("#87aa63")
        c_meadow = lin("#a5b86e")
        c_tussock = lin("#cfb371")
        c_ochre = lin("#b2955e")
        c_forest = lin("#3a6946")
        c_beech = lin("#4e7a52")
        c_rock = lin("#7f878c")
        c_crag = lin("#5d666b")
        c_snow = lin("#f2f6f7")
        c_coast = lin("#b8b38d")
    else:
        c_pasture = lin("#7b9f68")
        c_meadow = lin("#8fa66a")
        c_tussock = lin("#c7ae6e")
        c_ochre = lin("#a9915d")
        c_forest = lin("#326249")
        c_beech = lin("#467554")
        c_rock = lin("#7b888e")
        c_crag = lin("#5c686f")
        c_snow = lin("#f0f5f2")
        c_coast = lin("#b6ae8a")

    rgb = np.tile(c_pasture, (len(pos_yup), 1))

    def glaze(col: np.ndarray, weight: np.ndarray) -> None:
        w = np.clip(weight, 0.0, 1.0)[:, None]
        rgb[:] = rgb * (1.0 - w) + col[None, :] * w

    # Subtle coastal beach/estuary margin right at sea level
    glaze(c_coast, _smoothstep(18.0, 2.0, h) * (1.0 - 0.55 * west) * _smoothstep(0.35, 0.05, slope))

    # Rolling foothill meadow variation
    glaze(c_meadow, (1.0 - west) * _smoothstep(60.0, 280.0, h) * (0.55 + 0.35 * noise))

    # Golden Mackenzie & Central Otago high-country tussock
    tussock_w = (1.0 - west * 0.88) * _smoothstep(220.0 + 70.0 * noise, 620.0 + 80.0 * noise, h)
    glaze(c_tussock, tussock_w)
    glaze(c_ochre, tussock_w * _smoothstep(580.0, 980.0, h) * (0.45 + 0.30 * fine_noise))

    # Lush West Coast & Fiordland temperate rainforest / southern beech
    forest_band = west * _smoothstep(1180.0 + 90.0 * noise, 820.0 + 70.0 * noise, h)
    glaze(c_beech, forest_band * (0.68 + 0.22 * noise))
    glaze(c_forest, forest_band * _smoothstep(780.0, 260.0, h) * (0.65 + 0.25 * fine_noise))

    # Exposed alpine greywacke/schist rock & steep crags
    rock_alt = _smoothstep(860.0 + 90.0 * noise, 1340.0 + 80.0 * noise, h)
    rock_steep = _smoothstep(0.42, 1.05, slope) * _smoothstep(480.0, 820.0, h)
    glaze(c_rock, np.maximum(rock_alt, rock_steep))
    glaze(c_crag, _smoothstep(0.85, 1.65, slope) * _smoothstep(700.0, 1150.0, h) * 0.72)

    # Late-winter alpine snowline & high peaks (organic noise-feathered snowline, steep crags stay rocky!)
    snowline = np.where((slope >= 0.14) & (slope < 0.72), 1070.0, 1230.0) + 85.0 * noise + 35.0 * fine_noise
    snow_w = _smoothstep(snowline - 60.0, snowline + 180.0, h) * _smoothstep(1.55, 1.15, slope)
    # High glaciers/summits (> 1950 m) hold snow even on steeper faces
    snow_w = np.maximum(snow_w, _smoothstep(1850.0, 2180.0, h) * _smoothstep(2.1, 1.5, slope))
    glaze(c_snow, snow_w)

    # Subtle micro-tonal variation across vertices for tactile relief
    rgb = np.clip(rgb * (1.0 + 0.035 * fine_noise[:, None]), 0.0, 1.0)
    rgba = np.column_stack([rgb, np.ones(len(pos_yup), dtype=np.float64)])
    return rgba


def recolor_terrain_glb(glb_path: Path, web_json_path: Path, claude_style: bool = False) -> None:
    """Update COLOR_0 buffers in-place without touching a single vertex position or triangle!"""
    raw = bytearray(glb_path.read_bytes())
    jlen = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + jlen].decode("utf-8"))
    bin_off = 28 + jlen

    def read_acc(idx: int) -> np.ndarray:
        acc = doc["accessors"][idx]
        bv = doc["bufferViews"][acc["bufferView"]]
        off = bin_off + bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}[acc["componentType"]]
        comps = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[acc["type"]]
        arr = np.frombuffer(raw, dtype=dt, count=acc["count"] * comps, offset=off)
        return arr.reshape(acc["count"], comps) if comps > 1 else arr

    updated = 0
    for node in doc["nodes"]:
        if "mesh" not in node:
            continue
        nm = node.get("name", "")
        if "Lake" in nm or "Water" in nm:
            continue
        prim = doc["meshes"][node["mesh"]]["primitives"][0]
        if "COLOR_0" not in prim["attributes"]:
            continue
        pos = read_acc(prim["attributes"]["POSITION"])
        tris = read_acc(prim["indices"]).reshape(-1, 3)

        if "NorthIslandHint" in nm:
            col = np.array(srgb_to_linear("#7b9d68" if not claude_style else "#88a964") + (1.0,), dtype=np.float64)
            rgba = np.tile(col, (len(pos), 1))
        else:
            rgba = compute_terrain_colors(pos, tris, claude_style=claude_style)

        col_acc = doc["accessors"][prim["attributes"]["COLOR_0"]]
        col_bv = doc["bufferViews"][col_acc["bufferView"]]
        col_off = bin_off + col_bv.get("byteOffset", 0) + col_acc.get("byteOffset", 0)
        if col_acc["componentType"] == 5123:  # uint16 normalized
            packed = np.round(np.clip(rgba, 0.0, 1.0) * 65535.0).astype("<u2").tobytes()
        elif col_acc["componentType"] == 5121:  # uint8 normalized
            packed = np.round(np.clip(rgba, 0.0, 1.0) * 255.0).astype(np.uint8).tobytes()
        else:  # float32
            packed = rgba.astype("<f4").tobytes()
        assert len(packed) == col_bv["byteLength"], f"Buffer length mismatch on {nm}"
        raw[col_off : col_off + len(packed)] = packed
        updated += 1

    glb_path.write_bytes(bytes(raw))
    payload = {
        "format": "glb-base64",
        "name": "terrain_south_island",
        "data": base64.b64encode(bytes(raw)).decode("ascii"),
    }
    web_json_path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    print(f"[terrain] Recolored {updated} land meshes in {glb_path.name} ({len(raw)/1024:.1f} KB)")


# =====================================================================
# CLEAN EVENING DIORAMAS (atlas/wanaka-evening.glb & atlas/onsen-evening.glb)
# Built with ZERO destructive decimation, smooth willow, zero Z-fighting onsen!
# =====================================================================
def _add_alpine_tree(k: NodeBuilder, x: float, y: float, z: float, h: float, rng: random.Random, mats: List) -> None:
    bark = mats[0]
    k.frustum((x, y, z + h * 0.22), h * 0.075, h * 0.04, h * 0.44, bark, n=6, smooth=False)
    for tier in range(3):
        rad = h * (0.34 - tier * 0.07)
        bz = z + h * (0.24 + tier * 0.22)
        top = bz + h * (0.46 - tier * 0.05)
        n = 7
        ang0 = rng.random() * math.tau
        rim = [(x + rad * math.cos(ang0 + j * math.tau / n), y + rad * math.sin(ang0 + j * math.tau / n), bz) for j in range(n)]
        k.add_mesh(rim + [(x, y, top)], [(j, (j + 1) % n, n) for j in range(n)] + [tuple(reversed(range(n)))], mats[1 + (tier % 2)], smooth=False)


def _embed_model(target: NodeBuilder, model: NodeBuilder, length: float, xy: Tuple[float, float], bottom_z: float, rot_z: float) -> None:
    """Embed a NodeBuilder into an evening diorama at specified size, location, and Z rotation."""
    lo, hi, _ = model.bounds()
    ext = hi - lo
    s = length / max(float(np.max(ext)), 1e-9)
    cx, cy = 0.5 * (lo[0] + hi[0]), 0.5 * (lo[1] + hi[1])
    cr, sr = math.cos(rot_z), math.sin(rot_z)
    R = np.array([[cr, -sr, 0.0], [sr, cr, 0.0], [0.0, 0.0, 1.0]])

    def copy_node(src: NodeBuilder, parent_pos: np.ndarray) -> None:
        pos = parent_pos + src.location
        for mat, batch in src.batches.items():
            if batch.vert_count == 0:
                continue
            b = target._batch(mat)
            base_v = b.vert_count
            # src batch.indices already encode offsets relative to the start of src's batch;
            # stack all vertices once and offset indices by base_v exactly once!
            pos_all = np.vstack(batch.positions).astype(np.float64)
            nrm_all = np.vstack(batch.normals).astype(np.float64)
            idx_all = np.vstack(batch.indices).astype(np.uint32)
            wp = (pos_all + pos[None, :]) - np.array([cx, cy, lo[2]])
            wp = (wp * s) @ R.T + np.array([xy[0], xy[1], bottom_z])
            wn = nrm_all @ R.T
            b.positions.append(wp.astype(np.float32))
            b.normals.append(wn.astype(np.float32))
            b.indices.append((idx_all + base_v).astype(np.uint32))
            b.vert_count += len(wp)
        for c in src.children:
            copy_node(c, pos)

    copy_node(model, np.zeros(3))


def build_evening_diorama(place: str) -> NodeBuilder:
    k = NodeBuilder(f"{place.capitalize()}Evening")
    rng = random.Random(2027 if place == "wanaka" else 2028)
    W, D = 4.7, 2.85

    # Rich evening alpenglow palette
    lake_m = make_mat("#5e879b" if place == "wanaka" else "#41969c", roughness=0.18, metallic=0.08)
    ripple_m = make_mat("#e6c3b5" if place == "wanaka" else "#bde2dc", roughness=0.28)
    snow_m = make_mat("#f5d7d4", roughness=0.68)  # warm sunset alpenglow snow!
    snow_sh = make_mat("#d6c2cf", roughness=0.72)
    granite_m = make_mat("#7f7588", roughness=0.88)
    stone_m = make_mat("#696272", roughness=0.90)
    beach_m = make_mat("#bca78a", roughness=0.88)
    forest_a = make_mat("#39554d", roughness=0.86)
    forest_b = make_mat("#4e6d5b", roughness=0.84)
    bark_m = make_mat("#5b4a3d", roughness=0.90)
    strata_a = make_mat("#8f826c", roughness=0.92)
    strata_b = make_mat("#6a6258", roughness=0.94)
    strata_c = make_mat("#524d47", roughness=0.95)

    peaks = {
        "wanaka": [(-3.7, 1.15, 1.05), (-2.65, 1.62, 1.68), (-1.85, 1.92, 1.48), (-0.42, 2.05, 1.38), (0.85, 2.15, 1.92), (2.25, 1.82, 1.60), (3.50, 1.42, 1.18)],
        "onsen": [(-3.5, 1.15, 1.55), (-2.6, 1.78, 1.98), (-1.55, 1.95, 1.45), (0.25, 2.12, 1.68), (1.65, 1.94, 1.84), (3.10, 1.55, 1.48)],
    }[place]

    def elev(x: float, y: float) -> float:
        relief = 0.22 * math.sin(x * 1.1 + y * 1.3) * math.cos(x * 0.8 - y * 1.5) + 0.11 * math.sin(x * 3.1 - y * 2.4)
        p_h = max(h - math.hypot((x - a) * 0.90, (y - b) * 1.34) * 1.16 for a, b, h in peaks)
        mtn = p_h + 0.24 * relief + 0.08 * math.sin(x * 7.5 + y * 3.0)
        if place == "wanaka":
            shore = (-2.36 - y) * 0.65 + 0.05 * relief
            return max(mtn, -0.18, shore)
        # Onsen: Shotover River gorge curving cleanly beneath the cantilevered deck ledge on the left!
        river = abs(x - (0.62 + 0.60 * math.sin(y * 1.24))) - 0.44
        ledge = 0.96 if x < 0.0 else 0.72
        return max(mtn, min(ledge, river * 0.94) - 0.08 + 0.06 * relief)

    segments, rings = 112, 34
    verts = [(0.0, 0.0, max(0.015, elev(0.0, 0.0)))]
    for ring in range(1, rings + 1):
        r = ring / rings
        for j in range(segments):
            a = math.tau * (j + (ring % 2) * 0.35) / segments
            x, y = W * r * math.cos(a), D * r * math.sin(a)
            verts.append((x, y, max(0.015, elev(x, y))))
    v_arr = np.asarray(verts, dtype=np.float64)

    def ix(r_i, j_i):
        return 1 + (r_i - 1) * segments + (j_i % segments)

    all_tris = [(0, ix(1, j), ix(1, j + 1)) for j in range(segments)]
    for r_i in range(1, rings):
        for j in range(segments):
            a, b, c, d = ix(r_i, j), ix(r_i + 1, j), ix(r_i + 1, j + 1), ix(r_i, j + 1)
            all_tris.extend([(a, b, c), (a, c, d)])

    by_m: Dict = {}
    for tri in all_tris:
        p0, p1, p2 = v_arr[tri[0]], v_arr[tri[1]], v_arr[tri[2]]
        nrm = np.cross(p1 - p0, p2 - p0)
        nl = np.linalg.norm(nrm)
        nrm = nrm / nl if nl > 1e-12 else np.array([0.0, 0.0, 1.0])
        x, y, z = (p0 + p1 + p2) / 3.0
        if z < 0.020:
            m = lake_m
        elif z > 1.04 + 0.14 * math.sin(x * 3.8 + y * 2.8) + 0.16 * abs(math.cos(x * 2.8 - y)):
            m = snow_m if nrm[0] < 0.2 else snow_sh
        elif z > 0.88:
            m = granite_m if z > 1.02 else stone_m
        elif place == "wanaka":
            m = beach_m if y < -0.95 else (forest_a if abs(x) > 2.0 and z < 0.82 else granite_m)
        else:
            m = forest_b if z > 0.65 else forest_a
        by_m.setdefault(m, []).append(tri)
    for m, tris in by_m.items():
        k.add_mesh(v_arr, np.asarray(tris, dtype=np.int64), m, smooth=False)

    # Clean stratified oval diorama cutaway rim
    prev = [verts[ix(rings, j)] for j in range(segments)]
    for z_l, sc, smat in [(-0.14, 1.0, strata_a), (-0.26, 0.99, strata_b), (-0.42, 0.96, strata_c)]:
        curr = [(W * math.cos(math.tau * j / segments) * sc, D * math.sin(math.tau * j / segments) * sc, z_l + 0.015 * math.sin(7 * math.tau * j / segments)) for j in range(segments)]
        k.add_mesh(prev + curr, [(j, j + segments, (j + 1) % segments + segments, (j + 1) % segments) for j in range(segments)], smat, smooth=False)
        prev = curr
    k.add_mesh(prev + [(0.0, 0.0, -0.42)], [(segments, (j + 1) % segments, j) for j in range(segments)], strata_c, smooth=False)

    # Crisp UN-DECIMATED alpine trees along the slopes! (ZERO floating shredded triangles!)
    tree_mats = [bark_m, forest_a, forest_b]
    placed = []
    for _ in range(900):
        x, y = rng.uniform(-W * 0.94, W * 0.94), rng.uniform(-D * 0.92, D * 0.92)
        if (x / W) ** 2 + (y / D) ** 2 > 0.91:
            continue
        z = elev(x, y)
        if z < 0.07 or z > 0.98:
            continue
        if place == "wanaka" and abs(x) < 2.25:
            continue
        if place == "onsen" and (math.hypot(x + 1.85, y + 0.95) < 1.85 or (abs(x) < 2.0 and y < 0.2)):
            continue
        if any(math.hypot(x - px, y - py) < 0.21 for px, py in placed):
            continue
        placed.append((x, y))
        _add_alpine_tree(k, x, y, z - 0.04, rng.uniform(0.24, 0.44), rng, tree_mats)
        if len(placed) >= 120:
            break

    # Shimmering sunset ripples on the lake / Shotover River
    for _ in range(110):
        x, y = rng.uniform(-W * 0.88, W * 0.88), rng.uniform(-D * 0.86, D * 0.86)
        if (x / W) ** 2 + (y / D) ** 2 > 0.88 or elev(x, y) > -0.02:
            continue
        s = rng.uniform(0.08, 0.24)
        k.ellipsoid((x, y, 0.024), (s, 0.016, 0.003), ripple_m, n=6, rings=2, smooth=False)

    # Embed our newly sculpted hero landmark!
    if place == "wanaka":
        willow = build_lone_tree()
        # Submerge the shallow plinth cleanly beneath the evening lake surface so the flared willow roots emerge right from the water!
        _embed_model(k, willow, 2.55, (-0.58, -0.82), -0.14, -0.55)
    else:
        tub = build_hot_tub()
        xy = (-1.82, -0.92)
        h = elev(*xy)
        _embed_model(k, tub, 2.38, xy, h - 0.56, -0.46)

    return k


def update_manifest() -> None:
    """Refresh map3d/assets/manifest.json with exact measured stats for all 20 GLBs."""
    old = {e["file"]: e["notes"] for e in json.loads((ASSET_DIR / "manifest.json").read_text(encoding="utf-8"))}
    order = [
        ("terrain_south_island.glb", "Terrain"),
        ("car.glb", "Car"),
        ("coach.glb", "Coach"),
        ("helicopter.glb", "Helicopter"),
        ("boat.glb", "Boat"),
        ("plane.glb", "Plane"),
        ("church_stone.glb", "StoneChurch"),
        ("observatory.glb", "Observatory"),
        ("lone_tree.glb", "LoneTree"),
        ("hot_tub.glb", "HotTub"),
        ("mosque.glb", "Mosque"),
        ("city.glb", "City"),
        ("glowworm_cave.glb", "Cave"),
        ("ski_lift.glb", "SkiLift"),
        ("glacier_ice.glb", "GlacierIce"),
        ("pine_tree.glb", "PineTree"),
        ("beech_tree.glb", "BeechTree"),
        ("sheep.glb", "Sheep"),
        ("pin.glb", "Pin"),
        ("hooker_valley.glb", "HookerValley"),
    ]
    entries = []
    for fname, root_name in order:
        blob = (ASSET_DIR / fname).read_bytes()
        jlen = struct.unpack_from("<I", blob, 12)[0]
        doc = json.loads(blob[20 : 20 + jlen].decode("utf-8"))
        bin_off = 28 + jlen

        def world_bounds():
            lo = np.array([np.inf, np.inf, np.inf])
            hi = np.array([-np.inf, -np.inf, -np.inf])
            tris = 0

            def visit(ni, parent_t):
                nonlocal lo, hi, tris
                nd = doc["nodes"][ni]
                t = parent_t + np.array(nd.get("translation", [0.0, 0.0, 0.0]), dtype=np.float64)
                if "mesh" in nd:
                    for prim in doc["meshes"][nd["mesh"]]["primitives"]:
                        p_acc = doc["accessors"][prim["attributes"]["POSITION"]]
                        p_bv = doc["bufferViews"][p_acc["bufferView"]]
                        off = bin_off + p_bv.get("byteOffset", 0) + p_acc.get("byteOffset", 0)
                        pts = np.frombuffer(blob, dtype=np.float32, count=p_acc["count"] * 3, offset=off).reshape(-1, 3).astype(np.float64) + t[None, :]
                        # Convert glTF Y-up back to Blender Z-up for manifest convention: (x, -z, y)
                        bz = np.column_stack([pts[:, 0], -pts[:, 2], pts[:, 1]])
                        lo = np.minimum(lo, bz.min(axis=0))
                        hi = np.maximum(hi, bz.max(axis=0))
                        if "indices" in prim:
                            tris += doc["accessors"][prim["indices"]]["count"] // 3
                        else:
                            tris += p_acc["count"] // 3
                for c in nd.get("children", []):
                    visit(c, t)

            for r in doc["scenes"][doc.get("scene", 0)]["nodes"]:
                visit(r, np.zeros(3))
            return tris, [round(float(x), 6) for x in lo], [round(float(x), 6) for x in hi]

        tris, lo, hi = world_bounds()
        entries.append({
            "file": fname,
            "root": root_name,
            "triangles": tris,
            "bbox_min": lo,
            "bbox_max": hi,
            "notes": old.get(fname, ""),
        })
    (ASSET_DIR / "manifest.json").write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8")
    print(f"[manifest] Updated {len(entries)} entries in map3d/assets/manifest.json")


if __name__ == "__main__":
    recolor_terrain_glb(
        ASSET_DIR / "terrain_south_island.glb",
        WEB_ASSET_DIR / "terrain_south_island.json",
        claude_style=False,
    )
    recolor_terrain_glb(
        PROJECT_ROOT / "map3d-claude" / "assets" / "terrain.glb",
        PROJECT_ROOT / "map3d-claude" / "web_assets" / "terrain_south_island.json",
        claude_style=True,
    )
    for place in ("wanaka", "onsen"):
        diorama = build_evening_diorama(place)
        info = export_glb(diorama, PROJECT_ROOT / "atlas" / f"{place}-evening.glb", size_limit=2_200_000)
        print(f"[evening]  {place}-evening.glb  tris={info['triangles']:6d}  {info['bytes']/1024:6.1f} KB")
    update_manifest()
