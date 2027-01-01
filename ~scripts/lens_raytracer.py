"""Numpy ray tracer for the Fresnel lens preview.

Traces the exact surfaces described by `fresnel_geometry` (spherical ring slopes,
drafted risers, rim, flat back) with Snell refraction, total internal reflection
and Beer-Lambert absorption, once per R/G/B wavelength. Waviness, striae and
bubbles follow the preset's `quality_noise`. The floor lighting
(shadow and caustics) comes from photons traced through the same surfaces.

World space is Z-up with the floor at z = 0. Lens space has the optical axis on
+Z, the flat back at z = 0 and the stepped face towards +Z.
"""

from __future__ import annotations

import math
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from glass_config import GlassPreset

MAX_BOUNCES = 12
EPS = 1e-6
YAW = math.radians(33.0)
SUPERSAMPLE = 2
ROWS_PER_TASK = 4  # small batches keep the ray arrays in CPU cache

# Lights: (direction, right half-size, up half-size, RGB radiance)
SOFTBOXES = (
    ((-0.80, 0.25, 0.50), 0.22, 0.60, (3.0, 3.1, 3.2)),
    ((0.85, -0.10, 0.45), 0.14, 0.65, (2.4, 2.3, 2.1)),
    ((0.10, -0.60, 0.95), 0.60, 0.22, (1.8, 1.8, 1.8)),
)
SUN_DIR = np.array([0.34, -0.62, -0.72])  # travel direction: from behind the lens to the camera

CAUSTIC_HALF = 2.0
CAUSTIC_RES = 500


def _unit(v: np.ndarray) -> np.ndarray:
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def _dot(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.einsum("...i,...i->...", a, b)


def _smoothstep(lo: float, hi: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


class LensTracer:
    def __init__(self, zones: dict, preset: GlassPreset) -> None:
        self.zones = zones
        self.preset = preset
        self.r_max = float(zones["r_max"])
        # Rows are the lens axes in world space, so world = local @ rot + center.
        axis = np.array([-math.sin(YAW), -math.cos(YAW), 0.0])
        side = np.array([math.cos(YAW), -math.sin(YAW), 0.0])
        self.rot = np.stack([side, np.cross(axis, side), axis])
        self.center = np.array([0.0, 0.0, self.r_max])
        self._init_imperfections()
        self.caustics = self._trace_caustics()

    # --- geometry -------------------------------------------------------

    def _init_imperfections(self) -> None:
        """Fix the random waves and bubbles so every render is identical."""
        rng = np.random.default_rng(7)
        noise = self.preset.quality_noise
        # Broad surface waves plus fine, one-directional streaks for striae.
        # Peak slopes are tuned by eye; the presets only give relative strength.
        waves = _unit(rng.normal(size=(6, 3))) * rng.uniform(0.6, 1.6, (6, 1)) * noise.waviness_scale
        streaks = np.array([1.0, 0.25, 0.4]) * rng.uniform(40.0, 90.0, (3, 1))
        self.wave_k = 2.0 * math.pi * np.concatenate([waves, streaks])
        self.wave_phase = rng.uniform(0.0, 2.0 * math.pi, 9)
        slope = np.repeat([2.5 * noise.waviness_amplitude, 0.02 * noise.striae_strength], [6, 3])
        self.wave_slope = _unit(self.wave_k) * slope[:, None]

        count = round(noise.bubble_density * 500)
        self.bubble_r = 0.0012 + 0.0035 * rng.random(count) ** 3
        r = 0.94 * self.r_max * np.sqrt(rng.random(count))
        angle = rng.uniform(0.0, 2.0 * math.pi, count)
        z = float(self.zones["z_base"]) * rng.uniform(0.15, 0.85, count)
        self.bubble_c = np.column_stack([r * np.cos(angle), r * np.sin(angle), z])

    def _perturb(self, p: np.ndarray, n: np.ndarray) -> np.ndarray:
        return _unit(n + np.cos(p @ self.wave_k.T + self.wave_phase) @ self.wave_slope)

    def _intersect(self, o: np.ndarray, d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Closest hit as (distance, outward normal) in lens space; inf on a miss."""
        zn = self.zones
        z_base = float(zn["z_base"])
        rc = float(zn["rc"])
        best = np.full(len(o), np.inf)
        normal = np.zeros_like(o)

        def accept(t: np.ndarray, ok: np.ndarray, make_normal) -> None:
            idx = np.flatnonzero(ok & (t > EPS) & (t < best))
            if idx.size:
                best[idx] = t[idx]
                normal[idx] = make_normal(o[idx] + d[idx] * t[idx, None])

        ox, oy, oz = o.T
        dx, dy, dz = d.T
        a_xy = dx * dx + dy * dy
        b_xy = ox * dx + oy * dy
        c_xy = ox * ox + oy * oy

        with np.errstate(divide="ignore", invalid="ignore"):
            # Flat back
            t = -oz / dz
            r2 = c_xy + t * (2.0 * b_xy + t * a_xy)
            accept(t, r2 <= self.r_max**2, lambda p: np.array([0.0, 0.0, -1.0]))

            # Outer rim
            root = np.sqrt(b_xy * b_xy - a_xy * (c_xy - self.r_max**2))
            for t in ((-b_xy - root) / a_xy, (-b_xy + root) / a_xy):
                z = oz + t * dz
                accept(t, (z >= 0.0) & (z <= z_base), lambda p: p * [1, 1, 0] / self.r_max)

            for i in range(len(zn["r_out"])):
                # Spherical slope
                r_lo, r_hi = float(zn["r_top"][i]), float(zn["r_out"][i])
                cz = z_base - float(zn["z_edge"]) - float(zn["z_out"][i])
                b = b_xy + (oz - cz) * dz
                root = np.sqrt(b * b - (c_xy + (oz - cz) ** 2 - rc * rc))
                for t in (-b - root, -b + root):
                    r2 = c_xy + t * (2.0 * b_xy + t * a_xy)
                    ok = (r2 >= r_lo**2 - 1e-12) & (r2 <= r_hi**2 + 1e-12) & (oz + t * dz > cz)
                    accept(t, ok, lambda p, cz=cz: (p - [0.0, 0.0, cz]) / rc)

                # Drafted riser: cone r = r_in + k * (z - z_base), facing the axis
                if i == 0:
                    continue
                r_in, z_top = float(zn["r_in"][i]), float(zn["z_top_at_r_top"][i])
                k = (r_lo - r_in) / (z_top - z_base)
                r0 = r_in + k * (oz - z_base)
                a = a_xy - k * k * dz * dz
                b = b_xy - k * r0 * dz
                root = np.sqrt(b * b - a * (c_xy - r0 * r0))

                def riser_normal(p: np.ndarray, k: float = k) -> np.ndarray:
                    radial = p[:, :2] / np.linalg.norm(p[:, :2], axis=1, keepdims=True)
                    n = np.column_stack([-radial, np.full(len(p), k)])
                    return n / math.sqrt(1.0 + k * k)

                for t in ((-b - root) / a, (-b + root) / a):
                    z = oz + t * dz
                    accept(t, (z >= z_base) & (z <= z_top), riser_normal)

            # Bubbles: the glass-side normal points into the bubble. Rays from outside
            # the lens always reach its surface first, so only inner origins matter.
            near = np.flatnonzero((oz > -EPS) & (oz < float(zn["z_max"])))
            if len(self.bubble_r) and near.size:
                on, dn = o[near], d[near]
                b = dn @ self.bubble_c.T - _dot(on, dn)[:, None]
                c = (
                    _dot(on, on)[:, None]
                    - 2.0 * (on @ self.bubble_c.T)
                    + _dot(self.bubble_c, self.bubble_c)
                    - self.bubble_r**2
                )
                disc = b * b - c
                row, col = np.nonzero(disc > 0.0)
                root = np.sqrt(disc[row, col])
                for t in (b[row, col] - root, b[row, col] + root):
                    # A ray rarely meets two bubbles; visit far ones first so the nearest wins.
                    order = np.argsort(-t)
                    order = order[(t[order] > EPS) & (t[order] < best[near[row[order]]])]
                    idx = near[row[order]]
                    best[idx] = t[order]
                    p = o[idx] + d[idx] * t[order, None]
                    normal[idx] = _unit(self.bubble_c[col[order]] - p)
        return best, normal

    def _trace(
        self, o: np.ndarray, d: np.ndarray, ior: float, absorption: float, shade=None
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Follow the refracted (or totally reflected) path until it leaves the lens.

        `shade(origins, dirs)` adds the light mirrored off outer surfaces.
        Returns final origins, directions, throughput and collected radiance.
        """
        o, d = o.copy(), d.copy()
        weight = np.ones(len(o))
        radiance = np.zeros(len(o))
        # Skip rays that miss the sphere around the lens.
        closest = o - _dot(o, d)[:, None] * d
        active = np.flatnonzero(_dot(closest, closest) < (self.r_max * 1.1) ** 2)
        for _ in range(MAX_BOUNCES):
            t, n = self._intersect(o[active], d[active])
            hit = np.isfinite(t)
            active, t, n = active[hit], t[hit], n[hit]
            if not active.size:
                break
            di = d[active]
            p = o[active] + di * t[:, None]
            inside = _dot(di, n) > 0.0
            wavy = self._perturb(p, n)
            # Keep the smooth normal where the waves would flip a grazing ray.
            keep = (_dot(di, wavy) > 0.0) == inside
            n = np.where(keep[:, None], wavy, n)
            n = np.where(inside[:, None], -n, n)
            weight[active] *= np.where(inside, np.exp(-absorption * t), 1.0)

            eta = np.where(inside, ior, 1.0 / ior)
            cos_i = -_dot(di, n)
            k = 1.0 - eta * eta * (1.0 - cos_i * cos_i)
            tir = k <= 0.0
            cos_t = np.sqrt(np.maximum(k, 0.0))
            # Unpolarised Fresnel reflectance
            rs = (eta * cos_i - cos_t) / (eta * cos_i + cos_t)
            rp = (cos_i - eta * cos_t) / (cos_i + eta * cos_t)
            refl = np.where(tir, 1.0, 0.5 * (rs * rs + rp * rp))

            mirrored = di + 2.0 * cos_i[:, None] * n
            refracted = eta[:, None] * di + (eta * cos_i - cos_t)[:, None] * n
            if shade is not None:
                out = np.flatnonzero(~inside)
                radiance[active[out]] += (
                    weight[active[out]] * refl[out] * shade(p[out], mirrored[out])
                )
            weight[active] *= np.where(tir, 1.0, 1.0 - refl)
            o[active] = p
            d[active] = _unit(np.where(tir[:, None], mirrored, refracted))
        return o, d, weight, radiance

    # --- lighting -------------------------------------------------------

    def _to_local(self, o: np.ndarray, d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        return (o - self.center) @ self.rot.T, d @ self.rot.T

    def _to_world(self, o: np.ndarray, d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        return o @ self.rot + self.center, d @ self.rot

    def _trace_caustics(self) -> np.ndarray:
        """Relative sunlight reaching the floor, as an (y, x, RGB) map."""
        # Stratified floor targets, traced back to above the lens along the sun direction.
        side = CAUSTIC_RES * 4
        rng = np.random.default_rng(0)
        cell = 2.0 * CAUSTIC_HALF / side
        iy, ix = np.divmod(np.arange(side * side), side)
        xy = (np.stack([ix, iy], axis=1) + rng.random((side * side, 2))) * cell - CAUSTIC_HALF
        sun = _unit(SUN_DIR)
        start = np.column_stack([xy, np.zeros(len(xy))]) - sun * (2.5 * self.r_max / -sun[2])
        # Only photons passing near the lens need tracing.
        rel = self.center - start
        near = np.linalg.norm(rel - (rel @ sun)[:, None] * sun, axis=1) < self.r_max * 1.05
        lit = np.bincount(
            self._floor_cell(xy[~near])[0], minlength=CAUSTIC_RES * CAUSTIC_RES
        ).astype(np.float64)
        o, d = self._to_local(start[near], np.broadcast_to(sun, (int(near.sum()), 3)))

        def channel(c: int) -> np.ndarray:
            po, pd, w, _ = self._trace(
                o, d, self.preset.optical.rgb_ior()[c], self.preset.optical.absorption_rgb_per_m[c]
            )
            po, pd = self._to_world(po, pd)
            down = pd[:, 2] < -1e-3
            hit = po[down, :2] - pd[down, :2] * (po[down, 2] / pd[down, 2])[:, None]
            cells, ok = self._floor_cell(hit)
            grid = lit + np.bincount(cells[ok], w[down][ok], CAUSTIC_RES * CAUSTIC_RES)
            grid = grid.reshape(CAUSTIC_RES, CAUSTIC_RES) / 16.0
            # Small separable blur: sun disc size and photon noise
            kernel = np.array([1.0, 4.0, 6.0, 4.0, 1.0]) / 16.0
            for axis in (0, 1):
                grid = np.apply_along_axis(np.convolve, axis, grid, kernel, mode="same")
            return grid

        with ThreadPoolExecutor() as pool:
            return np.stack(list(pool.map(channel, range(3))), axis=-1)

    @staticmethod
    def _floor_cell(xy: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        ij = np.floor((xy + CAUSTIC_HALF) / (2.0 * CAUSTIC_HALF) * CAUSTIC_RES)
        ok = np.all((ij >= 0) & (ij < CAUSTIC_RES), axis=1)
        ij = np.clip(ij, 0, CAUSTIC_RES - 1).astype(np.int64)
        return ij[:, 1] * CAUSTIC_RES + ij[:, 0], ok

    def _environment(self, o: np.ndarray, d: np.ndarray, c: int) -> np.ndarray:
        """Radiance of channel `c` from the studio (floor, backdrop, softboxes)."""
        dz = d[:, 2]
        # Spot glow on the backdrop behind the lens; the rest of the studio stays dark.
        glow = np.exp(-((d[:, 0] / 0.26) ** 2) - ((dz + 0.02) / 0.20) ** 2) * (d[:, 1] > 0.0)
        backdrop = (0.014, 0.015, 0.017)[c] + (0.50, 0.50, 0.48)[c] * glow
        col = backdrop.copy()
        for direction, half_u, half_v, rgb in SOFTBOXES:
            w = _unit(np.array(direction))
            u = _unit(np.cross([0.0, 0.0, 1.0], w))
            v = np.cross(w, u)
            facing = d @ w
            safe = np.maximum(facing, 1e-6)
            mask = (1.0 - _smoothstep(half_u * 0.85, half_u, np.abs(d @ u) / safe)) * (
                1.0 - _smoothstep(half_v * 0.9, half_v, np.abs(d @ v) / safe)
            )
            col += rgb[c] * mask * (facing > 0.0)

        idx = np.flatnonzero((dz < -1e-4) & (o[:, 2] > -1e-6))
        if idx.size:
            t = -o[idx, 2] / dz[idx]
            p = o[idx, :2] + d[idx, :2] * t[:, None]
            dist = np.linalg.norm(p, axis=1)
            tile = np.abs((p / 0.25 + 0.5) % 1.0 - 0.5) * 0.25
            line = 1.0 - _smoothstep(0.002, 0.005, tile.min(axis=1))
            albedo = (0.030, 0.031, 0.034)[c] + (0.16, 0.165, 0.17)[c] * line
            sun = self._sample_caustics(p, c)
            floor = albedo * (0.25 + 1.6 * sun)
            fade = np.exp(-((dist / 2.2) ** 2))
            col[idx] = floor * fade + backdrop[idx] * (1.0 - fade)
        return col

    def _sample_caustics(self, p: np.ndarray, c: int) -> np.ndarray:
        g = (p + CAUSTIC_HALF) / (2.0 * CAUSTIC_HALF) * CAUSTIC_RES - 0.5
        inside = np.all((g >= 2) & (g < CAUSTIC_RES - 3), axis=1)
        g = np.clip(g, 2, CAUSTIC_RES - 3)
        i = g.astype(np.int64)
        fx, fy = (g - i).T
        x, y = i.T
        m = self.caustics[..., c]
        value = (m[y, x] * (1 - fx) + m[y, x + 1] * fx) * (1 - fy) + (
            m[y + 1, x] * (1 - fx) + m[y + 1, x + 1] * fx
        ) * fy
        return np.where(inside, value, 1.0)

    # --- camera ---------------------------------------------------------

    def _shade_rays(self, o: np.ndarray, d: np.ndarray) -> np.ndarray:
        lo, ld = self._to_local(o, d)
        rgb = np.empty((len(o), 3))
        for c, ior in enumerate(self.preset.optical.rgb_ior()):

            def shade(p: np.ndarray, r: np.ndarray, c: int = c) -> np.ndarray:
                return self._environment(*self._to_world(p, r), c)

            po, pd, w, radiance = self._trace(
                lo, ld, ior, self.preset.optical.absorption_rgb_per_m[c], shade
            )
            w = np.where(w < 1.0, w * self.preset.optical.base_tint_rgb[c], w)
            rgb[:, c] = radiance + w * self._environment(*self._to_world(po, pd), c)
        return rgb

    def render(self, width: int, height: int) -> np.ndarray:
        """Render an anti-aliased (height, width, 3) uint8 image."""
        s = SUPERSAMPLE
        cam = np.array([0.0, -2.45, 0.92])
        forward = _unit(np.array([0.0, 0.0, 0.42]) - cam)
        right = _unit(np.cross(forward, [0.0, 0.0, 1.0]))
        up = np.cross(right, forward)
        half = 0.265
        xs = ((np.arange(width * s) + 0.5) / (width * s) * 2.0 - 1.0) * half * width / height

        def rows(y0: int) -> np.ndarray:
            y1 = min(y0 + ROWS_PER_TASK, height)
            ys = (1.0 - (np.arange(y0 * s, y1 * s) + 0.5) / (height * s) * 2.0) * half
            gx, gy = np.meshgrid(xs, ys)
            d = _unit(forward + gx.reshape(-1, 1) * right + gy.reshape(-1, 1) * up)
            col = self._shade_rays(np.broadcast_to(cam, d.shape), d)
            # Tone map before averaging so bright highlights still get smooth edges.
            col = 1.0 - np.exp(-1.5 * col)
            return col.reshape(y1 - y0, s, width, s, 3).mean(axis=(1, 3))

        with ThreadPoolExecutor(max_workers=min(os.cpu_count() or 1, 8)) as pool:
            image = np.concatenate(list(pool.map(rows, range(0, height, ROWS_PER_TASK))))
        return (image ** (1.0 / 2.2) * 255.0 + 0.5).astype(np.uint8)
