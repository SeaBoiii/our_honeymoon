"""Self-contained procedural 3D modeling and glTF 2.0 (.glb) export toolkit.

Authoring coordinates follow Blender's Z-up convention (+X right, +Y forward, +Z up).
Export automatically converts to glTF Y-up (+X right, +Y up, -Z forward) and writes
both binary .glb and base64-wrapped JSON files for the Three.js web app.
"""
from __future__ import annotations

import base64
import json
import math
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ASSET_DIR = PROJECT_ROOT / "map3d" / "assets"
WEB_ASSET_DIR = PROJECT_ROOT / "map3d" / "web_assets"
VEHICLE_DIMS_PATH = PROJECT_ROOT / "atlas" / "vehicle-dimensions.json"

PALETTE = {
    "snow": "#F4F7F8",
    "rock": "#7D8A8F",
    "tussock": "#C9A35A",
    "pasture": "#7FA65A",
    "beech": "#3F6B3A",
    "water": "#3FB8C4",
    "fiord": "#1E5D73",
    "road": "#3A3F44",
    "red": "#C8432F",
    "glass": "#24495C",
    "cedar": "#9C6942",
    "stone": "#ACA08B",
    "ice": "#B4E7EE",
    "cream": "#E6DCC2",
    "glow": "#5BF4D8",
}


def srgb_to_linear(hex_color: str) -> Tuple[float, float, float]:
    h = PALETTE.get(hex_color, hex_color).lstrip("#")
    rgb = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(
        v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb
    )


@dataclass(frozen=True)
class MaterialSpec:
    name: str
    color: str
    roughness: float = 0.76
    metallic: float = 0.0
    alpha: float = 1.0
    emissive: Optional[str] = None
    emissive_strength: float = 0.0
    double_sided: bool = False


def make_mat(
    color: str,
    roughness: Optional[float] = None,
    metallic: Optional[float] = None,
    alpha: float = 1.0,
    emissive: Optional[str] = None,
    emissive_strength: float = 0.0,
    double_sided: bool = False,
    name: Optional[str] = None,
) -> MaterialSpec:
    default_rough = {
        "glass": 0.16,
        "ice": 0.24,
        "water": 0.20,
        "fiord": 0.26,
        "red": 0.36,
        "snow": 0.72,
    }.get(color, 0.78)
    default_metal = {"glass": 0.22, "red": 0.12}.get(color, 0.0)
    r = default_rough if roughness is None else roughness
    m = default_metal if metallic is None else metallic
    nm = name or f"M_{color}_{int(r*100)}_{int(m*100)}_{int(alpha*100)}_{int(emissive_strength*10)}"
    return MaterialSpec(
        name=nm,
        color=color,
        roughness=r,
        metallic=m,
        alpha=alpha,
        emissive=emissive,
        emissive_strength=emissive_strength,
        double_sided=double_sided,
    )


@dataclass
class MeshBatch:
    """Geometry container for a single material inside a node."""

    positions: List[np.ndarray] = field(default_factory=list)
    normals: List[np.ndarray] = field(default_factory=list)
    indices: List[np.ndarray] = field(default_factory=list)
    vert_count: int = 0

    def add_triangles(
        self,
        verts: np.ndarray,
        tris: np.ndarray,
        smooth: bool = False,
        ensure_outward_center: Optional[np.ndarray] = None,
    ) -> None:
        if len(verts) == 0 or len(tris) == 0:
            return
        v = np.asarray(verts, dtype=np.float64)
        t = np.asarray(tris, dtype=np.int64).reshape(-1, 3)

        # Filter degenerate triangles
        e1 = v[t[:, 1]] - v[t[:, 0]]
        e2 = v[t[:, 2]] - v[t[:, 0]]
        cr = np.cross(e1, e2)
        areas = np.linalg.norm(cr, axis=1)
        keep = areas > 1e-13
        if not np.any(keep):
            return
        t = t[keep]
        cr = cr[keep]
        areas = areas[keep]

        if ensure_outward_center is not None:
            # Flip winding if signed volume relative to center is negative
            c = np.asarray(ensure_outward_center, dtype=np.float64)
            vol = np.sum(np.einsum("ij,ij->i", v[t[:, 0]] - c, cr))
            if vol < 0:
                t = t[:, [0, 2, 1]]
                cr = -cr

        if smooth:
            # Angle/area-weighted smooth vertex normals
            fn = cr  # area-weighted normal
            vn = np.zeros_like(v)
            for k in range(3):
                np.add.at(vn, t[:, k], fn)
            lens = np.linalg.norm(vn, axis=1, keepdims=True)
            vn = np.where(lens > 1e-12, vn / np.maximum(lens, 1e-12), np.array([0.0, 0.0, 1.0]))
            self.positions.append(v.astype(np.float32))
            self.normals.append(vn.astype(np.float32))
            self.indices.append((t + self.vert_count).astype(np.uint32))
            self.vert_count += len(v)
        else:
            # Crisp per-face flat normals (split vertices per triangle)
            fn = cr / areas[:, None]
            flat_v = v[t].reshape(-1, 3)
            flat_n = np.repeat(fn, 3, axis=0)
            flat_t = np.arange(len(flat_v), dtype=np.uint32).reshape(-1, 3) + self.vert_count
            self.positions.append(flat_v.astype(np.float32))
            self.normals.append(flat_n.astype(np.float32))
            self.indices.append(flat_t)
            self.vert_count += len(flat_v)


def _quads_to_tris(faces: Sequence[Sequence[int]]) -> np.ndarray:
    tris = []
    for f in faces:
        n = len(f)
        if n == 3:
            tris.append((f[0], f[1], f[2]))
        elif n == 4:
            tris.append((f[0], f[1], f[2]))
            tris.append((f[0], f[2], f[3]))
        elif n > 4:
            for i in range(1, n - 1):
                tris.append((f[0], f[i], f[i + 1]))
    return np.asarray(tris, dtype=np.int64)


def _rot_matrix_z_to_dir(axis: np.ndarray) -> np.ndarray:
    a = np.asarray(axis, dtype=np.float64)
    n = np.linalg.norm(a)
    if n < 1e-12:
        return np.eye(3)
    z = a / n
    ref = np.array([0.0, 0.0, 1.0]) if abs(z[2]) < 0.92 else np.array([1.0, 0.0, 0.0])
    x = np.cross(ref, z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    return np.column_stack([x, y, z])


def euler_xyz_matrix(rx: float = 0.0, ry: float = 0.0, rz: float = 0.0) -> np.ndarray:
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    mx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    my = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    mz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return mz @ my @ mx


class NodeBuilder:
    """A scene-graph node (in Z-up coordinates) holding batched meshes and children."""

    def __init__(self, name: str, location: Tuple[float, float, float] = (0.0, 0.0, 0.0)):
        self.name = name
        self.location = np.asarray(location, dtype=np.float64)
        self.children: List[NodeBuilder] = []
        self.batches: Dict[MaterialSpec, MeshBatch] = {}

    def child(self, name: str, location: Tuple[float, float, float] = (0.0, 0.0, 0.0)) -> "NodeBuilder":
        c = NodeBuilder(name, location)
        self.children.append(c)
        return c

    def _mat(self, mat: MaterialSpec | str) -> MaterialSpec:
        return mat if isinstance(mat, MaterialSpec) else make_mat(mat)

    def _batch(self, mat: MaterialSpec | str) -> MeshBatch:
        m = self._mat(mat)
        if m not in self.batches:
            self.batches[m] = MeshBatch()
        return self.batches[m]

    def add_mesh(
        self,
        verts: Sequence[Sequence[float]] | np.ndarray,
        faces: Sequence[Sequence[int]] | np.ndarray,
        mat: MaterialSpec | str,
        smooth: bool = False,
        outward_center: Optional[Sequence[float]] = None,
    ) -> None:
        v = np.asarray(verts, dtype=np.float64)
        if isinstance(faces, np.ndarray) and faces.ndim == 2 and faces.shape[1] == 3:
            tris = faces
        else:
            tris = _quads_to_tris(faces)
        c = None if outward_center is None else np.asarray(outward_center, dtype=np.float64)
        self._batch(mat).add_triangles(v, tris, smooth=smooth, ensure_outward_center=c)

    def box(
        self,
        center: Sequence[float],
        size: Sequence[float],
        mat: MaterialSpec | str,
        rot: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        bevel: float = 0.0,
        smooth: bool = False,
    ) -> None:
        cx, cy, cz = center
        sx, sy, sz = size
        hx, hy, hz = sx / 2.0, sy / 2.0, sz / 2.0
        if bevel > 0.0:
            b = min(bevel, hx * 0.40, hy * 0.40, hz * 0.40)
            def ring(z, inset):
                x0, x1 = -hx + inset, hx - inset
                y0, y1 = -hy + inset, hy - inset
                c = b * (0.45 if inset > 0 else 1.0)
                return [
                    (x0 + c, y0, z), (x1 - c, y0, z),
                    (x1, y0 + c, z), (x1, y1 - c, z),
                    (x1 - c, y1, z), (x0 + c, y1, z),
                    (x0, y1 - c, z), (x0, y0 + c, z),
                ]
            r0 = ring(-hz, b)
            r1 = ring(-hz + b, 0.0)
            r2 = ring(hz - b, 0.0)
            r3 = ring(hz, b)
            verts = np.asarray(r0 + r1 + r2 + r3, dtype=np.float64)
            n = 8
            faces = [list(range(n - 1, -1, -1)), list(range(3 * n, 4 * n))]
            for k in range(3):
                for i in range(n):
                    j = (i + 1) % n
                    faces.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
        else:
            verts = np.array([
                [-hx, -hy, -hz], [hx, -hy, -hz], [hx, hy, -hz], [-hx, hy, -hz],
                [-hx, -hy, hz], [hx, -hy, hz], [hx, hy, hz], [-hx, hy, hz],
            ], dtype=np.float64)
            faces = [
                (3, 2, 1, 0), (4, 5, 6, 7),
                (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
            ]
        if rot != (0.0, 0.0, 0.0):
            verts = verts @ euler_xyz_matrix(*rot).T
        verts = verts + np.array([cx, cy, cz])
        self.add_mesh(verts, faces, mat, smooth=smooth, outward_center=(cx, cy, cz))

    def frustum(
        self,
        center: Sequence[float],
        r1: float,
        r2: float,
        depth: float,
        mat: MaterialSpec | str,
        n: int = 16,
        axis: Sequence[float] = (0.0, 0.0, 1.0),
        smooth: bool = True,
        cap_bottom: bool = True,
        cap_top: bool = True,
    ) -> None:
        ang = np.linspace(0.0, math.tau, n, endpoint=False)
        ca, sa = np.cos(ang), np.sin(ang)
        z0, z1 = -depth / 2.0, depth / 2.0
        bot = np.column_stack([r1 * ca, r1 * sa, np.full(n, z0)])
        top = np.column_stack([r2 * ca, r2 * sa, np.full(n, z1)])
        R = _rot_matrix_z_to_dir(np.asarray(axis, dtype=np.float64))
        c = np.asarray(center, dtype=np.float64)
        bot = bot @ R.T + c
        top = top @ R.T + c

        # Sides
        verts = np.vstack([bot, top])
        side_faces = [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
        self.add_mesh(verts, side_faces, mat, smooth=smooth)
        # Flat caps so cylinder ends have crisp normals!
        if cap_bottom and r1 > 1e-9:
            bc = np.array([0.0, 0.0, z0]) @ R.T + c
            bv = np.vstack([bot, bc[None, :]])
            bf = [(n, (i + 1) % n, i) for i in range(n)]
            self.add_mesh(bv, bf, mat, smooth=False)
        if cap_top and r2 > 1e-9:
            tc = np.array([0.0, 0.0, z1]) @ R.T + c
            tv = np.vstack([top, tc[None, :]])
            tf = [(n, i, (i + 1) % n) for i in range(n)]
            self.add_mesh(tv, tf, mat, smooth=False)

    def beam(
        self,
        a: Sequence[float],
        b: Sequence[float],
        radius: float,
        mat: MaterialSpec | str,
        n: int = 8,
        r2: Optional[float] = None,
        smooth: bool = True,
    ) -> None:
        va, vb = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
        d = vb - va
        length = float(np.linalg.norm(d))
        if length < 1e-9:
            return
        self.frustum((va + vb) * 0.5, radius, radius if r2 is None else r2, length, mat, n=n, axis=d, smooth=smooth)

    def ellipsoid(
        self,
        center: Sequence[float],
        radii: Sequence[float],
        mat: MaterialSpec | str,
        n: int = 16,
        rings: int = 8,
        dome: bool = False,
        smooth: bool = True,
        rot: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> None:
        rx, ry, rz = radii
        low = 0.0 if dome else -math.pi / 2.0
        ang = np.linspace(0.0, math.tau, n, endpoint=False)
        ca, sa = np.cos(ang), np.sin(ang)
        verts = []
        if dome:
            for i in range(n):
                verts.append((rx * ca[i], ry * sa[i], 0.0))
        else:
            verts.append((0.0, 0.0, -rz))
        for j in range(1, rings + 1):
            lat = low + (math.pi / 2.0 - low) * j / (rings + 1)
            cl, sl = math.cos(lat), math.sin(lat)
            for i in range(n):
                verts.append((rx * cl * ca[i], ry * cl * sa[i], rz * sl))
        top_idx = len(verts)
        verts.append((0.0, 0.0, rz))

        faces = []
        if dome:
            ring_count = rings + 1
            for j in range(ring_count - 1):
                for i in range(n):
                    ii = (i + 1) % n
                    faces.append((j * n + i, j * n + ii, (j + 1) * n + ii, (j + 1) * n + i))
            last = (ring_count - 1) * n
            for i in range(n):
                faces.append((last + i, last + (i + 1) % n, top_idx))
        else:
            for i in range(n):
                faces.append((0, 1 + (i + 1) % n, 1 + i))
            for j in range(rings - 1):
                b0 = 1 + j * n
                b1 = b0 + n
                for i in range(n):
                    ii = (i + 1) % n
                    faces.append((b0 + i, b0 + ii, b1 + ii, b1 + i))
            last = 1 + (rings - 1) * n
            for i in range(n):
                faces.append((last + i, last + (i + 1) % n, top_idx))

        v = np.asarray(verts, dtype=np.float64)
        R = euler_xyz_matrix(*rot) if rot != (0.0, 0.0, 0.0) else np.eye(3)
        c = np.asarray(center, dtype=np.float64)
        v = v @ R.T + c
        self.add_mesh(v, faces, mat, smooth=smooth)
        if dome:
            # Flat bottom cap
            cap_v = np.vstack([v[:n], c[None, :]])
            cap_f = [(n, (i + 1) % n, i) for i in range(n)]
            self.add_mesh(cap_v, cap_f, mat, smooth=False)

    def annulus(
        self,
        center: Sequence[float],
        outer: float,
        inner: float,
        depth: float,
        mat: MaterialSpec | str,
        n: int = 32,
        smooth: bool = True,
    ) -> None:
        cx, cy, cz = center
        ang = np.linspace(0.0, math.tau, n, endpoint=False)
        ca, sa = np.cos(ang), np.sin(ang)
        hz = depth / 2.0
        # 4 distinct bands so flat top/bottom and smooth outer/inner walls don't smear normals
        ob = np.column_stack([cx + outer * ca, cy + outer * sa, np.full(n, cz - hz)])
        ot = np.column_stack([cx + outer * ca, cy + outer * sa, np.full(n, cz + hz)])
        it = np.column_stack([cx + inner * ca, cy + inner * sa, np.full(n, cz + hz)])
        ib = np.column_stack([cx + inner * ca, cy + inner * sa, np.full(n, cz - hz)])
        # Outer wall
        self.add_mesh(np.vstack([ob, ot]), [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)], mat, smooth=smooth)
        # Inner wall (facing inward)
        self.add_mesh(np.vstack([it, ib]), [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)], mat, smooth=smooth)
        # Top & bottom rims (flat)
        self.add_mesh(np.vstack([ot, it]), [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)], mat, smooth=False)
        self.add_mesh(np.vstack([ib, ob]), [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)], mat, smooth=False)

    def lathe(
        self,
        center: Sequence[float],
        profile: Sequence[Tuple[float, float]],
        mat: MaterialSpec | str,
        n: int = 24,
        smooth: bool = True,
        axis: Sequence[float] = (0.0, 0.0, 1.0),
    ) -> None:
        """Revolve (radius, z_height) profile around axis."""
        ang = np.linspace(0.0, math.tau, n, endpoint=False)
        ca, sa = np.cos(ang), np.sin(ang)
        R = _rot_matrix_z_to_dir(np.asarray(axis, dtype=np.float64))
        c = np.asarray(center, dtype=np.float64)
        rings = []
        for r, z in profile:
            pts = np.column_stack([r * ca, r * sa, np.full(n, z)])
            rings.append(pts @ R.T + c)
        verts = np.vstack(rings)
        faces = []
        for j in range(len(rings) - 1):
            for i in range(n):
                ii = (i + 1) % n
                faces.append((j * n + i, j * n + ii, (j + 1) * n + ii, (j + 1) * n + i))
        self.add_mesh(verts, faces, mat, smooth=smooth)

    def sweep_tube(
        self,
        points: Sequence[Sequence[float]],
        radii: float | Sequence[float],
        mat: MaterialSpec | str,
        n: int = 10,
        smooth: bool = True,
        cap_start: bool = True,
        cap_end: bool = True,
        elliptic: Tuple[float, float] = (1.0, 1.0),
    ) -> None:
        """Parallel-transport swept tube along a 3D polyline with variable radius."""
        pts = np.asarray(points, dtype=np.float64)
        m = len(pts)
        if m < 2:
            return
        if isinstance(radii, (int, float)):
            rads = np.full(m, float(radii))
        else:
            rads = np.asarray(radii, dtype=np.float64)
        # Tangents
        tans = np.zeros_like(pts)
        tans[0] = pts[1] - pts[0]
        tans[-1] = pts[-1] - pts[-2]
        if m > 2:
            tans[1:-1] = pts[2:] - pts[:-2]
        tans /= np.maximum(np.linalg.norm(tans, axis=1, keepdims=True), 1e-12)

        # Parallel transport frame (Bishop frame) — twist-free!
        ref = np.array([0.0, 0.0, 1.0]) if abs(tans[0, 2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        u = np.cross(tans[0], ref)
        u /= np.linalg.norm(u)
        v = np.cross(tans[0], u)
        frames = [(u.copy(), v.copy())]
        for i in range(1, m):
            axis = np.cross(tans[i - 1], tans[i])
            sin_a = float(np.linalg.norm(axis))
            cos_a = float(np.clip(np.dot(tans[i - 1], tans[i]), -1.0, 1.0))
            if sin_a > 1e-9:
                k = axis / sin_a
                angle = math.atan2(sin_a, cos_a)
                # Rodrigues rotation of u around k
                ca, sa = math.cos(angle), math.sin(angle)
                u = u * ca + np.cross(k, u) * sa + k * np.dot(k, u) * (1.0 - ca)
            # Re-orthonormalize
            u = u - np.dot(u, tans[i]) * tans[i]
            u /= max(float(np.linalg.norm(u)), 1e-12)
            v = np.cross(tans[i], u)
            frames.append((u.copy(), v.copy()))

        ang = np.linspace(0.0, math.tau, n, endpoint=False)
        ca, sa = np.cos(ang) * elliptic[0], np.sin(ang) * elliptic[1]
        rings = []
        for i in range(m):
            ui, vi = frames[i]
            r = rads[i]
            ring = pts[i][None, :] + r * (ca[:, None] * ui[None, :] + sa[:, None] * vi[None, :])
            rings.append(ring)
        verts = np.vstack(rings)
        faces = []
        for j in range(m - 1):
            for i in range(n):
                ii = (i + 1) % n
                faces.append((j * n + i, j * n + ii, (j + 1) * n + ii, (j + 1) * n + i))
        self.add_mesh(verts, faces, mat, smooth=smooth)
        if cap_start and rads[0] > 1e-9:
            cv = np.vstack([rings[0], pts[0][None, :]])
            cf = [(n, (i + 1) % n, i) for i in range(n)]
            self.add_mesh(cv, cf, mat, smooth=False)
        if cap_end and rads[-1] > 1e-9:
            cv = np.vstack([rings[-1], pts[-1][None, :]])
            cf = [(n, i, (i + 1) % n) for i in range(n)]
            self.add_mesh(cv, cf, mat, smooth=False)

    def loft(
        self,
        rings: Sequence[Sequence[Sequence[float]]],
        mat: MaterialSpec | str,
        smooth: bool = True,
        cap_start: bool = True,
        cap_end: bool = True,
        band_mats: Optional[Sequence[MaterialSpec | str]] = None,
        station_mats: Optional[Sequence[Sequence[MaterialSpec | str]]] = None,
    ) -> None:
        """Loft closed rings of equal vertex count with automatic outward orientation."""
        arr = [np.asarray(r, dtype=np.float64) for r in rings]
        m = len(arr)
        n = len(arr[0])
        verts = np.vstack(arr)
        center = verts.mean(axis=0)
        # Check winding via signed volume of the closed loft
        sample_tris = []
        for j in range(m - 1):
            for i in range(n):
                ii = (i + 1) % n
                sample_tris.append((j * n + i, (j + 1) * n + i, (j + 1) * n + ii))
                sample_tris.append((j * n + i, (j + 1) * n + ii, j * n + ii))
        st = np.asarray(sample_tris, dtype=np.int64)
        cr = np.cross(verts[st[:, 1]] - verts[st[:, 0]], verts[st[:, 2]] - verts[st[:, 0]])
        vol = float(np.sum(np.einsum("ij,ij->i", verts[st[:, 0]] - center, cr)))
        flip = vol < 0

        if band_mats is None and station_mats is None:
            faces = []
            for j in range(m - 1):
                for i in range(n):
                    ii = (i + 1) % n
                    f = (j * n + i, j * n + ii, (j + 1) * n + ii, (j + 1) * n + i) if flip else (j * n + i, (j + 1) * n + i, (j + 1) * n + ii, j * n + ii)
                    faces.append(f)
            self.add_mesh(verts, faces, mat, smooth=smooth)
        else:
            # Group quads by material
            by_mat: Dict[MaterialSpec, List[Tuple[int, int, int, int]]] = {}
            for j in range(m - 1):
                for i in range(n):
                    ii = (i + 1) % n
                    fm = self._mat(station_mats[j][i] if station_mats is not None else band_mats[i])
                    f = (j * n + i, j * n + ii, (j + 1) * n + ii, (j + 1) * n + i) if flip else (j * n + i, (j + 1) * n + i, (j + 1) * n + ii, j * n + ii)
                    by_mat.setdefault(fm, []).append(f)
            for fm, flist in by_mat.items():
                self.add_mesh(verts, flist, fm, smooth=smooth)

        if cap_start:
            c0 = arr[0].mean(axis=0)
            cv = np.vstack([arr[0], c0[None, :]])
            cf = [(n, (i + 1) % n, i) if flip else (n, i, (i + 1) % n) for i in range(n)]
            self.add_mesh(cv, cf, mat, smooth=False)
        if cap_end:
            c1 = arr[-1].mean(axis=0)
            cv = np.vstack([arr[-1], c1[None, :]])
            cf = [(n, i, (i + 1) % n) if flip else (n, (i + 1) % n, i) for i in range(n)]
            self.add_mesh(cv, cf, mat, smooth=False)

    def extrude_poly(
        self,
        pts_2d: Sequence[Tuple[float, float]],
        z0: float,
        z1: float,
        mat: MaterialSpec | str,
        rot: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        offset: Sequence[float] = (0.0, 0.0, 0.0),
        smooth_sides: bool = False,
    ) -> None:
        """Extrude a simple 2D polygon in XY from z0 to z1 with guaranteed outward normals."""
        pts = np.asarray(pts_2d, dtype=np.float64)
        # Ensure CCW
        area = 0.5 * np.sum(pts[:, 0] * np.roll(pts[:, 1], -1) - np.roll(pts[:, 0], -1) * pts[:, 1])
        if area < 0:
            pts = pts[::-1].copy()
        n = len(pts)
        R = euler_xyz_matrix(*rot) if rot != (0.0, 0.0, 0.0) else np.eye(3)
        off = np.asarray(offset, dtype=np.float64)
        lo = np.column_stack([pts[:, 0], pts[:, 1], np.full(n, z0)]) @ R.T + off
        hi = np.column_stack([pts[:, 0], pts[:, 1], np.full(n, z1)]) @ R.T + off

        # Sides
        self.add_mesh(np.vstack([lo, hi]), [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)], mat, smooth=smooth_sides)
        # Ear-clipping triangulation for arbitrary non-convex polygons
        cap_tris = _triangulate_2d(pts)
        self.add_mesh(hi, cap_tris, mat, smooth=False)
        self.add_mesh(lo, cap_tris[:, [0, 2, 1]], mat, smooth=False)

    def gable_roof(
        self,
        center: Sequence[float],
        width: float,
        length: float,
        height: float,
        mat: MaterialSpec | str,
        thickness: float = 0.0,
    ) -> None:
        x, y, z = center
        w, l = width / 2.0, length / 2.0
        if thickness <= 0:
            verts = [
                (x - w, y - l, z), (x + w, y - l, z), (x + w, y + l, z), (x - w, y + l, z),
                (x, y - l, z + height), (x, y + l, z + height),
            ]
            faces = [(0, 1, 4), (3, 5, 2), (0, 4, 5, 3), (1, 2, 5, 4), (3, 2, 1, 0)]
            self.add_mesh(verts, faces, mat, smooth=False, outward_center=(x, y, z + height * 0.3))
        else:
            # Solid thick gabled roof slab with clean eaves
            t = thickness
            verts = [
                (x - w, y - l, z), (x, y - l, z + height), (x + w, y - l, z),
                (x + w, y - l, z + t), (x, y - l, z + height + t), (x - w, y - l, z + t),
                (x - w, y + l, z), (x, y + l, z + height), (x + w, y + l, z),
                (x + w, y + l, z + t), (x, y + l, z + height + t), (x - w, y + l, z + t),
            ]
            faces = [
                # front & back gable ends
                (0, 1, 4, 5), (1, 2, 3, 4),
                (7, 6, 11, 10), (8, 7, 10, 9),
                # top slopes
                (5, 4, 10, 11), (4, 3, 9, 10),
                # underside slopes
                (0, 6, 7, 1), (1, 7, 8, 2),
                # fascia eaves
                (0, 5, 11, 6), (2, 8, 9, 3),
            ]
            self.add_mesh(verts, faces, mat, smooth=False)

    def all_nodes(self) -> List["NodeBuilder"]:
        out = [self]
        for c in self.children:
            out.extend(c.all_nodes())
        return out

    def bounds(self, parent_offset: np.ndarray = np.zeros(3)) -> Tuple[np.ndarray, np.ndarray, int]:
        pos = parent_offset + self.location
        lo = np.array([np.inf, np.inf, np.inf])
        hi = np.array([-np.inf, -np.inf, -np.inf])
        tris = 0
        for batch in self.batches.values():
            for p in batch.positions:
                wp = p.astype(np.float64) + pos[None, :]
                lo = np.minimum(lo, wp.min(axis=0))
                hi = np.maximum(hi, wp.max(axis=0))
            for idx in batch.indices:
                tris += len(idx)
        for c in self.children:
            clo, chi, ctris = c.bounds(pos)
            lo = np.minimum(lo, clo)
            hi = np.maximum(hi, chi)
            tris += ctris
        return lo, hi, tris

    def transform_scale_translate(self, scale: np.ndarray, offset: np.ndarray, is_root: bool = True) -> None:
        """Scale all mesh coordinates and child locations; apply root offset so bottom-center is at (0,0,0)."""
        s = np.asarray(scale, dtype=np.float64)
        inv_s = 1.0 / np.maximum(np.abs(s), 1e-12)
        for batch in self.batches.values():
            for i in range(len(batch.positions)):
                p = batch.positions[i].astype(np.float64) * s[None, :]
                if is_root:
                    p = p + offset[None, :]
                batch.positions[i] = p.astype(np.float32)
                if not np.allclose(s, s[0]):
                    n = batch.normals[i].astype(np.float64) * inv_s[None, :]
                    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
                    batch.normals[i] = n.astype(np.float32)
        for c in self.children:
            c.location = c.location * s + (offset if is_root else 0.0)
            c.transform_scale_translate(s, np.zeros(3), is_root=False)


def _triangulate_2d(pts: np.ndarray) -> np.ndarray:
    """Ear-clipping triangulation of a simple CCW 2D polygon."""
    idx = list(range(len(pts)))
    tris = []

    def cross(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    def in_tri(p, a, b, c):
        c1 = cross(a, b, p)
        c2 = cross(b, c, p)
        c3 = cross(c, a, p)
        return (c1 >= -1e-12) and (c2 >= -1e-12) and (c3 >= -1e-12)

    guard = 0
    while len(idx) > 3 and guard < len(pts) * len(pts) + 10:
        guard += 1
        clipped = False
        m = len(idx)
        for k in range(m):
            i0, i1, i2 = idx[(k - 1) % m], idx[k], idx[(k + 1) % m]
            a, b, c = pts[i0], pts[i1], pts[i2]
            if cross(a, b, c) <= 1e-12:
                continue
            if any(in_tri(pts[j], a, b, c) for j in idx if j not in (i0, i1, i2)):
                continue
            tris.append((i0, i1, i2))
            idx.pop(k)
            clipped = True
            break
        if not clipped:
            break
    if len(idx) == 3:
        tris.append((idx[0], idx[1], idx[2]))
    elif len(idx) > 3:
        for k in range(1, len(idx) - 1):
            tris.append((idx[0], idx[k], idx[k + 1]))
    return np.asarray(tris, dtype=np.int64)


def catmull_rom(points: Sequence[Sequence[float]], samples_per_seg: int = 8) -> np.ndarray:
    """Smooth centripetal-ish Catmull-Rom curve through 3D control points."""
    p = np.asarray(points, dtype=np.float64)
    if len(p) < 2:
        return p
    ext = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(len(p) - 1):
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        ts = np.linspace(0.0, 1.0, samples_per_seg, endpoint=(i == len(p) - 2))
        for t in ts:
            t2, t3 = t * t, t * t * t
            pt = 0.5 * (
                (2 * p1)
                + (-p0 + p2) * t
                + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                + (-p0 + 3 * p1 - 3 * p2 + p3) * t3
            )
            out.append(pt)
    return np.asarray(out, dtype=np.float64)


def normalize_root(
    root: NodeBuilder,
    target_largest: Optional[float] = 1.0,
    target_dims: Optional[Tuple[float, float, float]] = None,
) -> Tuple[int, List[float], List[float]]:
    """Normalize root so bottom-center sits strictly at (0, 0, 0)."""
    lo, hi, tris = root.bounds()
    ext = hi - lo
    if target_dims is not None:
        scale = np.array([target_dims[i] / max(ext[i], 1e-9) for i in range(3)], dtype=np.float64)
    elif target_largest is not None:
        s = target_largest / max(float(np.max(ext)), 1e-9)
        scale = np.array([s, s, s], dtype=np.float64)
    else:
        scale = np.array([1.0, 1.0, 1.0], dtype=np.float64)
    offset = np.array([-(lo[0] + hi[0]) * 0.5 * scale[0], -(lo[1] + hi[1]) * 0.5 * scale[1], -lo[2] * scale[2]])
    root.transform_scale_translate(scale, offset, is_root=True)
    lo2, hi2, tris2 = root.bounds()
    return tris2, [round(float(x), 6) for x in lo2], [round(float(x), 6) for x in hi2]


def _zup_to_yup(v: np.ndarray) -> np.ndarray:
    """Convert Blender Z-up (x, y, z) to glTF Y-up (x, z, -y)."""
    out = np.empty_like(v)
    out[..., 0] = v[..., 0]
    out[..., 1] = v[..., 2]
    out[..., 2] = -v[..., 1]
    return out


def export_glb(
    root: NodeBuilder,
    glb_path: Path,
    web_json_path: Optional[Path] = None,
    size_limit: Optional[int] = None,
) -> Dict:
    """Serialize a NodeBuilder tree to a standard glTF 2.0 binary (.glb)."""
    materials_list: List[MaterialSpec] = []
    mat_index: Dict[MaterialSpec, int] = {}
    used_emissive_ext = False

    def get_mat_idx(m: MaterialSpec) -> int:
        nonlocal used_emissive_ext
        if m not in mat_index:
            mat_index[m] = len(materials_list)
            materials_list.append(m)
            if m.emissive and m.emissive_strength > 1.0:
                used_emissive_ext = True
        return mat_index[m]

    bin_chunks: List[bytes] = []
    bin_len = 0
    buffer_views: List[Dict] = []
    accessors: List[Dict] = []
    meshes_json: List[Dict] = []
    nodes_json: List[Dict] = []

    def append_buffer(data: bytes, target: Optional[int] = None) -> int:
        nonlocal bin_len
        pad = (4 - (bin_len % 4)) % 4
        if pad:
            bin_chunks.append(b"\x00" * pad)
            bin_len += pad
        bv_idx = len(buffer_views)
        bv = {"buffer": 0, "byteOffset": bin_len, "byteLength": len(data)}
        if target is not None:
            bv["target"] = target
        buffer_views.append(bv)
        bin_chunks.append(data)
        bin_len += len(data)
        return bv_idx

    def emit_node(node: NodeBuilder) -> int:
        node_idx = len(nodes_json)
        n_dict: Dict = {"name": node.name}
        nodes_json.append(n_dict)

        loc_yup = _zup_to_yup(node.location)
        if np.linalg.norm(loc_yup) > 1e-9:
            n_dict["translation"] = [float(loc_yup[0]), float(loc_yup[1]), float(loc_yup[2])]

        # Emit mesh primitives for this node
        if node.batches:
            primitives = []
            for mat, batch in node.batches.items():
                if batch.vert_count == 0:
                    continue
                pos_z = np.vstack(batch.positions)
                nrm_z = np.vstack(batch.normals)
                idx_all = np.vstack(batch.indices).reshape(-1)
                pos_y = _zup_to_yup(pos_z).astype(np.float32)
                nrm_y = _zup_to_yup(nrm_z).astype(np.float32)

                pos_bv = append_buffer(pos_y.tobytes(), 34962)
                pos_acc = len(accessors)
                accessors.append({
                    "bufferView": pos_bv,
                    "componentType": 5126,
                    "count": int(len(pos_y)),
                    "type": "VEC3",
                    "min": [float(x) for x in pos_y.min(axis=0)],
                    "max": [float(x) for x in pos_y.max(axis=0)],
                })

                nrm_bv = append_buffer(nrm_y.tobytes(), 34962)
                nrm_acc = len(accessors)
                accessors.append({
                    "bufferView": nrm_bv,
                    "componentType": 5126,
                    "count": int(len(nrm_y)),
                    "type": "VEC3",
                })

                if len(pos_y) <= 65535:
                    idx_arr = idx_all.astype(np.uint16)
                    comp_type = 5123
                else:
                    idx_arr = idx_all.astype(np.uint32)
                    comp_type = 5125
                idx_bv = append_buffer(idx_arr.tobytes(), 34963)
                idx_acc = len(accessors)
                accessors.append({
                    "bufferView": idx_bv,
                    "componentType": comp_type,
                    "count": int(len(idx_arr)),
                    "type": "SCALAR",
                })

                primitives.append({
                    "attributes": {"POSITION": pos_acc, "NORMAL": nrm_acc},
                    "indices": idx_acc,
                    "material": get_mat_idx(mat),
                })

            if primitives:
                mesh_idx = len(meshes_json)
                meshes_json.append({"name": node.name + "_Mesh", "primitives": primitives})
                n_dict["mesh"] = mesh_idx

        if node.children:
            n_dict["children"] = [emit_node(c) for c in node.children]
        return node_idx

    root_idx = emit_node(root)

    # Pad final binary chunk to 4 bytes
    pad = (4 - (bin_len % 4)) % 4
    if pad:
        bin_chunks.append(b"\x00" * pad)
        bin_len += pad
    bin_bytes = b"".join(bin_chunks)

    gltf_mats = []
    for m in materials_list:
        r, g, b = srgb_to_linear(m.color)
        md: Dict = {
            "name": m.name,
            "pbrMetallicRoughness": {
                "baseColorFactor": [r, g, b, float(m.alpha)],
                "metallicFactor": float(m.metallic),
                "roughnessFactor": float(m.roughness),
            },
            "doubleSided": bool(m.double_sided),
        }
        if m.alpha < 0.999:
            md["alphaMode"] = "BLEND"
        if m.emissive and m.emissive_strength > 0.0:
            er, eg, eb = srgb_to_linear(m.emissive)
            scale = min(1.0, m.emissive_strength)
            md["emissiveFactor"] = [er * scale, eg * scale, eb * scale]
            if m.emissive_strength > 1.0:
                md["extensions"] = {
                    "KHR_materials_emissive_strength": {"emissiveStrength": float(m.emissive_strength)}
                }
        gltf_mats.append(md)

    doc: Dict = {
        "asset": {"version": "2.0", "generator": "Honeymoon Atlas Modeler"},
        "scene": 0,
        "scenes": [{"name": "Scene", "nodes": [root_idx]}],
        "nodes": nodes_json,
        "meshes": meshes_json,
        "materials": gltf_mats,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": bin_len}],
    }
    if used_emissive_ext:
        doc["extensionsUsed"] = ["KHR_materials_emissive_strength"]

    json_bytes = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    jpad = (4 - (len(json_bytes) % 4)) % 4
    if jpad:
        json_bytes += b" " * jpad

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_bytes)
    header = struct.pack("<4sII", b"glTF", 2, total_len)
    jchunk = struct.pack("<I4s", len(json_bytes), b"JSON") + json_bytes
    bchunk = struct.pack("<I4s", len(bin_bytes), b"BIN\x00") + bin_bytes
    glb_bytes = header + jchunk + bchunk

    if size_limit and len(glb_bytes) >= size_limit:
        raise RuntimeError(f"{glb_path.name} is {len(glb_bytes)} bytes, exceeds limit {size_limit}")

    glb_path.parent.mkdir(parents=True, exist_ok=True)
    glb_path.write_bytes(glb_bytes)

    if web_json_path is not None:
        web_json_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "format": "glb-base64",
            "name": glb_path.stem,
            "data": base64.b64encode(glb_bytes).decode("ascii"),
        }
        web_json_path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")

    lo, hi, tris = root.bounds()
    return {
        "file": glb_path.name,
        "root": root.name,
        "triangles": tris,
        "bytes": len(glb_bytes),
        "bbox_min": [round(float(x), 6) for x in lo],
        "bbox_max": [round(float(x), 6) for x in hi],
    }
