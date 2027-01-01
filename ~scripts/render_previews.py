"""Pure-Python PNG preview renderer for Fresnel and eyeglass lenses.

Generates:
  1. <out-dir>/fresnel_lens.png       -- Shaded 3D Fresnel lens + 2D cross-section inset
  2. <out-dir>/chromatic_aberration.png -- RGB (C/d/F) dispersion raytrace comparison

Requires only numpy, pillow, and pyyaml (no Blender):
    uv run --with pyyaml --with numpy --with pillow python ~scripts/render_previews.py
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from fresnel_geometry import (
    EyeglassParams,
    FresnelParams,
    build_fresnel_profile,
    eyeglass_back_radius_from_diopter,
)
from glass_config import GlassPreset, load_glass_preset

GLASS_DIR = SCRIPT_DIR / "glasses"

# Palette
BG_DARK = (11, 15, 23)
PANEL_BG = (16, 22, 34)
PANEL_BORDER = (46, 58, 78)
TEXT_PRIMARY = (232, 238, 248)
TEXT_MUTED = (148, 163, 184)
ACCENT_CYAN = (96, 210, 230)
ACCENT_RED = (255, 92, 82)
ACCENT_GREEN = (108, 240, 132)
ACCENT_BLUE = (80, 168, 255)


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        ]
    )
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _load_mono_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    ):
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return _load_font(size)


def _normalize(v: np.ndarray, axis: int = -1) -> np.ndarray:
    norm = np.linalg.norm(v, axis=axis, keepdims=True)
    return v / np.maximum(norm, 1e-12)


def _refract_vec(d: np.ndarray, n: np.ndarray, eta: float) -> tuple[np.ndarray, np.ndarray]:
    """Vector Snell's law. `n` must oppose incident ray `d` (cos_i >= 0)."""
    cos_i = -np.sum(d * n, axis=-1, keepdims=True)
    sin2_t = eta * eta * (1.0 - cos_i * cos_i)
    valid = (sin2_t <= 1.0)[..., 0]
    cos_t = np.sqrt(np.maximum(1.0 - sin2_t, 0.0))
    t = eta * d + (eta * cos_i - cos_t) * n
    return _normalize(t), valid


def _fresnel_zone_data(params: FresnelParams) -> dict[str, np.ndarray | float]:
    rc = params.curvature_radius
    r_max = params.radius
    z_edge = math.sqrt(max(rc * rc - r_max * r_max, 0.0))
    h_max = rc - z_edge
    step_h = h_max / params.rings
    draft_tan = math.tan(math.radians(max(params.draft_angle_deg, 0.0)))

    r_bounds = []
    for i in range(params.rings + 1):
        target = (h_max - i * step_h) + z_edge
        r_bounds.append(math.sqrt(max(rc * rc - target * target, 0.0)))
    r_bounds[0] = 0.0
    r_bounds[-1] = r_max

    r_in = np.array(r_bounds[:-1], dtype=np.float64)
    r_out = np.array(r_bounds[1:], dtype=np.float64)
    z_out = np.sqrt(np.maximum(rc * rc - r_out * r_out, 0.0)) - z_edge
    draft_offset = np.minimum(step_h * draft_tan, (r_out - r_in) * 0.25)
    draft_offset[0] = 0.0
    r_top = r_in + draft_offset
    z_top_at_r_top = params.base_thickness + np.maximum(
        np.sqrt(np.maximum(rc * rc - r_top * r_top, 0.0)) - z_edge - z_out,
        0.0,
    )
    return {
        "rc": rc,
        "r_max": r_max,
        "z_edge": z_edge,
        "h_max": h_max,
        "step_h": step_h,
        "z_base": params.base_thickness,
        "z_max": params.base_thickness + step_h,
        "r_in": r_in,
        "r_out": r_out,
        "r_top": r_top,
        "z_out": z_out,
        "z_top_at_r_top": z_top_at_r_top,
    }


def _eval_fresnel_height_and_normal(
    r: np.ndarray,
    data: dict[str, np.ndarray | float],
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Evaluate surface height z(r), radial normal nr, axial normal nz, and riser mask."""
    rc = float(data["rc"])
    z_edge = float(data["z_edge"])
    z_base = float(data["z_base"])
    r_in: np.ndarray = data["r_in"]  # type: ignore[assignment]
    r_out: np.ndarray = data["r_out"]  # type: ignore[assignment]
    r_top: np.ndarray = data["r_top"]  # type: ignore[assignment]
    z_out: np.ndarray = data["z_out"]  # type: ignore[assignment]
    z_top_at_r_top: np.ndarray = data["z_top_at_r_top"]  # type: ignore[assignment]

    r_clipped = np.clip(r, 0.0, float(data["r_max"]))
    idx = np.searchsorted(r_out, r_clipped, side="right")
    idx = np.clip(idx, 0, len(r_out) - 1)

    ri = r_in[idx]
    rt = r_top[idx]
    ro = r_out[idx]
    zo = z_out[idx]
    zt = z_top_at_r_top[idx]

    is_riser = (idx > 0) & (r_clipped < rt)
    # Curved slope height
    z_sphere = np.sqrt(np.maximum(rc * rc - r_clipped * r_clipped, 0.0)) - z_edge
    z_slope = z_base + np.maximum(z_sphere - zo, 0.0)

    # Drafted riser linear ramp from (ri, z_base) to (rt, zt)
    riser_w = np.maximum(rt - ri, 1e-9)
    t_riser = np.clip((r_clipped - ri) / riser_w, 0.0, 1.0)
    z_riser = z_base + (zt - z_base) * t_riser

    z = np.where(is_riser, z_riser, z_slope)

    # Outward normals in (nr, nz) cylindrical coordinates
    z_rel_sphere = np.sqrt(np.maximum(rc * rc - r_clipped * r_clipped, 0.0))
    nr_slope = r_clipped / rc
    nz_slope = z_rel_sphere / rc

    # Riser faces inward toward axis (-r) and slightly up (+z)
    slope_dr = rt - ri
    slope_dz = np.maximum(zt - z_base, 1e-9)
    inv_len = 1.0 / np.sqrt(slope_dr * slope_dr + slope_dz * slope_dz)
    nr_riser = -slope_dz * inv_len
    nz_riser = slope_dr * inv_len

    nr = np.where(is_riser, nr_riser, nr_slope)
    nz = np.where(is_riser, nz_riser, nz_slope)
    return z, nr, nz, is_riser


def _studio_env(dirs: np.ndarray) -> np.ndarray:
    """Procedural softbox studio reflection environment (cool dome + crisp highlights)."""
    dx, dy, dz = dirs[..., 0], dirs[..., 1], dirs[..., 2]
    # Vertical gradient from deep slate floor to cool studio ceiling
    t = np.clip(dz * 0.5 + 0.5, 0.0, 1.0)
    col = np.stack(
        [
            0.03 + 0.14 * t,
            0.05 + 0.21 * t,
            0.08 + 0.28 * t,
        ],
        axis=-1,
    )
    # Key softbox (upper-right-front)
    key_dir = _normalize(np.array([0.55, -0.45, 0.70]))
    key_dot = np.maximum(np.sum(dirs * key_dir, axis=-1), 0.0)
    col += np.array([1.25, 1.22, 1.15]) * (key_dot**18)[..., None]
    col += np.array([0.55, 0.58, 0.62]) * (key_dot**4)[..., None]

    # Secondary crisp strip softbox (left rim)
    rim_dir = _normalize(np.array([-0.75, 0.25, 0.60]))
    rim_dot = np.maximum(np.sum(dirs * rim_dir, axis=-1), 0.0)
    col += np.array([0.55, 0.88, 1.00]) * (rim_dot**14)[..., None]

    # Overhead ring light band for crisp Fresnel zone separation
    band = np.exp(-((dz - 0.58) / 0.11) ** 2) * np.clip(dx * 0.4 + 0.65, 0.0, 1.0)
    col += np.array([0.28, 0.36, 0.42]) * band[..., None]
    # Subtle warm grazing kick from front-low
    low_dot = np.maximum(-dy * 0.6 + (1.0 - np.abs(dz)) * 0.4, 0.0)
    col += np.array([0.08, 0.14, 0.16]) * (low_dot**6)[..., None]
    return col


def _studio_floor(hit_xy: np.ndarray, light_r: np.ndarray | None = None) -> np.ndarray:
    """Subtle dark architectural studio floor with fine grid lines."""
    x, y = hit_xy[..., 0], hit_xy[..., 1]
    r = np.sqrt(x * x + y * y)
    vignette = np.exp(-(r / 1.45) ** 2)
    base = np.stack([0.04 + 0.06 * vignette, 0.06 + 0.08 * vignette, 0.09 + 0.11 * vignette], axis=-1)

    grid_spacing = 0.20
    gx = np.abs(((x / grid_spacing) + 0.5) % 1.0 - 0.5) * grid_spacing
    gy = np.abs(((y / grid_spacing) + 0.5) % 1.0 - 0.5) * grid_spacing
    line = (np.minimum(gx, gy) < 0.0045).astype(np.float64) * vignette
    base += line[..., None] * np.array([0.09, 0.14, 0.18])

    if light_r is not None:
        # Soft caustic glow concentrated beneath the lens
        glow = np.exp(-(light_r / 0.38) ** 2) * 0.32
        base += glow[..., None] * np.array([0.52, 0.88, 0.84])
    return base


def _render_fresnel_3d(
    width: int,
    height: int,
    params: FresnelParams,
    preset: GlassPreset,
) -> Image.Image:
    """Vectorized analytic raytrace of a single Fresnel lens in oblique 3D studio view."""
    data = _fresnel_zone_data(params)
    r_max = float(data["r_max"])
    z_max = float(data["z_max"])
    z_floor = -0.09

    # Camera: oblique 3/4 view showing both the bull's-eye top and stepped rim
    cam_pos = np.array([0.0, -1.28, 0.96], dtype=np.float64)
    target = np.array([0.0, -0.02, 0.055], dtype=np.float64)
    forward = _normalize(target - cam_pos)
    right = _normalize(np.cross(forward, np.array([0.0, 0.0, 1.0])))
    up = np.cross(right, forward)

    fov = 0.60  # vertical half-tan scale
    aspect = width / height
    xs = (np.linspace(0.0, 1.0, width) * 2.0 - 1.0) * aspect * fov
    ys = (1.0 - np.linspace(0.0, 1.0, height) * 2.0) * fov
    gx, gy = np.meshgrid(xs, ys)
    dirs = _normalize(
        forward[None, None, :]
        + gx[..., None] * right[None, None, :]
        + gy[..., None] * up[None, None, :]
    )

    # Background / floor hit
    t_floor = (z_floor - cam_pos[2]) / np.where(np.abs(dirs[..., 2]) > 1e-6, dirs[..., 2], -1e-6)
    hit_floor = (dirs[..., 2] < -1e-6) & (t_floor > 0.0)
    floor_xy = cam_pos[:2] + dirs[..., :2] * np.maximum(t_floor, 0.0)[..., None]
    floor_r = np.linalg.norm(floor_xy, axis=-1)
    bg_col = np.where(
        hit_floor[..., None],
        _studio_floor(floor_xy, floor_r),
        _studio_env(dirs) * 0.65,
    )
    # Soft contact shadow ring directly underneath the lens base
    shadow = np.exp(-((floor_r - r_max * 0.96) / 0.08) ** 2) * (floor_r < r_max * 1.15)
    under = (floor_r < r_max * 1.02).astype(np.float64)
    bg_col *= (1.0 - 0.35 * under - 0.22 * shadow)[..., None]

    # Ray-cylinder intersection for bounding volume (r <= r_max, 0 <= z <= z_max)
    ox, oy, oz = cam_pos
    dx, dy, dz = dirs[..., 0], dirs[..., 1], dirs[..., 2]
    a = dx * dx + dy * dy
    b = 2.0 * (ox * dx + oy * dy)
    c = ox * ox + oy * oy - r_max * r_max
    disc = b * b - 4.0 * a * c
    has_cyl = (a > 1e-10) & (disc >= 0.0)
    sqrt_disc = np.sqrt(np.maximum(disc, 0.0))
    t_cyl_0 = np.where(has_cyl, (-b - sqrt_disc) / (2.0 * np.maximum(a, 1e-10)), np.inf)
    t_cyl_1 = np.where(has_cyl, (-b + sqrt_disc) / (2.0 * np.maximum(a, 1e-10)), -np.inf)

    inv_dz = 1.0 / np.where(np.abs(dz) > 1e-8, dz, 1e-8)
    tz0 = (0.0 - oz) * inv_dz
    tz1 = (z_max - oz) * inv_dz
    tz_min = np.minimum(tz0, tz1)
    tz_max = np.maximum(tz0, tz1)

    t_enter = np.where(has_cyl, np.maximum(np.maximum(t_cyl_0, tz_min), 0.0), 0.0)
    t_exit = np.where(has_cyl, np.minimum(t_cyl_1, tz_max), 0.0)
    in_bbox = has_cyl & (t_exit > t_enter)

    # First check outer cylindrical rim hit at t_enter
    p_enter = cam_pos[None, None, :] + dirs * t_enter[..., None]
    r_enter = np.sqrt(p_enter[..., 0] ** 2 + p_enter[..., 1] ** 2)
    z_top_at_enter, _, _, _ = _eval_fresnel_height_and_normal(r_enter, data)
    hit_rim = (
        in_bbox
        & (np.abs(t_enter - np.where(has_cyl, t_cyl_0, 0.0)) < 1e-4)
        & (p_enter[..., 2] <= z_top_at_enter)
        & (p_enter[..., 2] >= 0.0)
    )

    # March ONLY over active pixels inside the bounding cylinder
    steps = 72
    t_hit = np.full((height, width), np.inf, dtype=np.float64)
    hit_top = np.zeros((height, width), dtype=bool)
    active = in_bbox & (~hit_rim)
    act_idx = np.flatnonzero(active)
    if act_idx.size > 0:
        dx_a = dx.ravel()[act_idx]
        dy_a = dy.ravel()[act_idx]
        dz_a = dz.ravel()[act_idx]
        te_a = t_enter.ravel()[act_idx]
        tx_a = t_exit.ravel()[act_idx]
        hit_a = np.zeros(act_idx.size, dtype=bool)
        t_hit_a = np.full(act_idx.size, np.inf, dtype=np.float64)

        ts_prev = te_a.copy()
        f_prev = np.ones(act_idx.size, dtype=np.float64)
        for k in range(1, steps + 1):
            t_cur = te_a + (tx_a - te_a) * (k / steps)
            px = ox + dx_a * t_cur
            py = oy + dy_a * t_cur
            pz = oz + dz_a * t_cur
            pr = np.sqrt(px * px + py * py)
            zs, _, _, _ = _eval_fresnel_height_and_normal(pr, data)
            f_cur = pz - zs
            crossed = (~hit_a) & (f_cur <= 0.0) & (f_prev >= 0.0)
            if np.any(crossed):
                c_pos = np.flatnonzero(crossed)
                lo = ts_prev[c_pos].copy()
                hi = t_cur[c_pos].copy()
                dxc, dyc, dzc = dx_a[c_pos], dy_a[c_pos], dz_a[c_pos]
                for _ in range(7):
                    mid = 0.5 * (lo + hi)
                    mx = ox + dxc * mid
                    my = oy + dyc * mid
                    mz = oz + dzc * mid
                    mr = np.sqrt(mx * mx + my * my)
                    mzs, _, _, _ = _eval_fresnel_height_and_normal(mr, data)
                    below = mz <= mzs
                    hi = np.where(below, mid, hi)
                    lo = np.where(below, lo, mid)
                t_hit_a[c_pos] = 0.5 * (lo + hi)
                hit_a[c_pos] = True
                if np.all(hit_a):
                    break
            ts_prev = t_cur
            f_prev = f_cur

        t_hit.ravel()[act_idx] = t_hit_a
        hit_top.ravel()[act_idx] = hit_a

    hit_any = hit_rim | hit_top
    t_final = np.where(hit_rim, t_enter, np.where(hit_top, t_hit, 0.0))
    hp = cam_pos[None, None, :] + dirs * t_final[..., None]
    hr = np.maximum(np.sqrt(hp[..., 0] ** 2 + hp[..., 1] ** 2), 1e-8)
    ux = hp[..., 0] / hr
    uy = hp[..., 1] / hr

    _, nr, nz, is_riser = _eval_fresnel_height_and_normal(hr, data)
    n_top = np.stack([nr * ux, nr * uy, nz], axis=-1)
    n_rim = np.stack([ux, uy, np.zeros_like(ux)], axis=-1)
    normal = _normalize(np.where(hit_rim[..., None], n_rim, n_top))

    # Ensure normal opposes incident ray
    cos_i_raw = np.sum(dirs * normal, axis=-1, keepdims=True)
    normal = np.where(cos_i_raw > 0.0, -normal, normal)
    cos_i = np.clip(-np.sum(dirs * normal, axis=-1), 0.0, 1.0)

    # Schlick Fresnel reflection
    f0 = preset.optical.fresnel_f0()
    fresnel = f0 + (1.0 - f0) * (1.0 - cos_i) ** 5
    refl_dir = _normalize(dirs - 2.0 * np.sum(dirs * normal, axis=-1, keepdims=True) * normal)
    refl_col = _studio_env(refl_dir)

    # Transmission through slab onto studio floor with Beer-Lambert soda-lime tint
    eta = 1.0 / preset.optical.n_d
    refr_dir, _ = _refract_vec(dirs, normal, eta)
    # Approximate internal optical path to z = 0
    inv_refr_z = 1.0 / np.where(np.abs(refr_dir[..., 2]) > 1e-4, refr_dir[..., 2], -1e-4)
    path_in = np.clip((0.0 - hp[..., 2]) * inv_refr_z, 0.02, 1.2)
    p_bot = hp + refr_dir * path_in[..., None]
    # Exit bottom flat face (normal = (0, 0, -1))
    bot_normal = np.broadcast_to(np.array([0.0, 0.0, -1.0]), refr_dir.shape)
    exit_dir, exit_ok = _refract_vec(refr_dir, -bot_normal, preset.optical.n_d)
    inv_exit_z = 1.0 / np.where(np.abs(exit_dir[..., 2]) > 1e-4, exit_dir[..., 2], -1e-4)
    t_to_floor = np.clip((z_floor - 0.0) * inv_exit_z, 0.0, 5.0)
    fxy = p_bot[..., :2] + exit_dir[..., :2] * t_to_floor[..., None]
    trans_bg = _studio_floor(fxy, np.linalg.norm(fxy, axis=-1))

    # Beer-Lambert transmittance scaled subtly so thick glass edge glows blue-green
    ar, ag, ab = preset.optical.absorption_rgb_per_m
    tint = np.array(preset.optical.base_tint_rgb, dtype=np.float64)
    att = np.exp(-np.stack([ar, ag, ab], axis=-1)[None, None, :] * (path_in[..., None] * 1.45))
    # Extra internal edge glow on risers & outer rim (classic lighthouse glass look)
    edge_glow = np.where(hit_rim | is_riser, 0.36, 0.08)[..., None] * np.array([0.22, 0.72, 0.74])
    trans_col = trans_bg * tint[None, None, :] * att + edge_glow
    # Dim TIR zones slightly into internal blue-green reflection
    trans_col = np.where(exit_ok[..., None], trans_col, _studio_env(-refr_dir) * att * 0.85)

    # Combine reflection + transmission
    glass_col = refl_col * (fresnel[..., None] * 0.92 + 0.08) + trans_col * (1.0 - fresnel[..., None])

    # Crisp specular sparkle from key light on the concentric rings
    key_dir = _normalize(np.array([0.55, -0.45, 0.70]))
    half_v = _normalize(key_dir[None, None, :] - dirs)
    spec = np.maximum(np.sum(normal * half_v, axis=-1), 0.0) ** 90
    glass_col += spec[..., None] * np.array([1.2, 1.2, 1.15])

    # Subtle ring-crest highlight where a riser meets a slope
    if np.any(hit_top):
        ring_radii: np.ndarray = data["r_out"]  # type: ignore[assignment]
        min_d = np.min(np.abs(hr[..., None] - ring_radii[None, None, :]), axis=-1)
        crest = np.exp(-(min_d / 0.0045) ** 2) * hit_top
        glass_col += crest[..., None] * np.array([0.35, 0.56, 0.62])

    col = np.where(hit_any[..., None], glass_col, bg_col)
    # Filmic-ish tone mapping + sRGB gamma
    col = col / (1.0 + col * 0.42)
    col = np.clip(col, 0.0, 1.0) ** (1.0 / 2.2)
    arr = (col * 255.0 + 0.5).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB")


def _draw_fresnel_cross_section(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    params: FresnelParams,
    preset: GlassPreset,
) -> None:
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, radius=14, fill=PANEL_BG, outline=PANEL_BORDER, width=2)

    title_font = _load_font(20, bold=True)
    body_font = _load_font(15)
    mono_font = _load_mono_font(14)

    draw.text((x0 + 22, y0 + 18), "2D Cross-Section Profile", fill=TEXT_PRIMARY, font=title_font)
    draw.text((x0 + 22, y0 + 46), "build_fresnel_profile(params)", fill=TEXT_MUTED, font=mono_font)

    # Profile plot region
    px0, py0, px1, py1 = x0 + 24, y0 + 95, x1 - 24, y0 + 365
    draw.rounded_rectangle((px0, py0, px1, py1), radius=10, fill=(10, 14, 22), outline=(36, 46, 64))

    half_prof = build_fresnel_profile(params)
    # Mirror profile around r = 0 for a full symmetric cross-section
    left_pts = [(-r, z) for r, z in reversed(half_prof[:-1])]
    full_pts = half_prof[:-1] + left_pts

    r_max = params.radius
    z_max = max(z for _, z in half_prof)
    pad_x = 28
    plot_w = (px1 - px0) - 2 * pad_x
    scale_x = plot_w / (2.0 * r_max)
    # Exaggerate Z slightly for clarity if very thin
    scale_y = min(scale_x * 1.45, ((py1 - py0) - 96) / max(z_max, 1e-6))
    cx = (px0 + px1) * 0.5
    base_y = py1 - 54

    # Optical axis dashed line
    for yy in range(py0 + 20, py1 - 18, 12):
        draw.line((cx, yy, cx, min(yy + 6, py1 - 18)), fill=(58, 74, 98), width=1)

    poly = [(cx + r * scale_x, base_y - z * scale_y) for r, z in full_pts]
    draw.polygon(poly, fill=(52, 128, 134), outline=(145, 232, 235))
    draw.line(poly + [poly[0]], fill=(165, 240, 242), width=2)

    # Highlight base thickness plane
    z_base_y = base_y - params.base_thickness * scale_y
    draw.line((px0 + 18, z_base_y, px1 - 18, z_base_y), fill=(96, 145, 160), width=1)

    # Dimension arrows / labels
    draw.line((cx - r_max * scale_x, base_y + 20, cx + r_max * scale_x, base_y + 20), fill=TEXT_MUTED, width=1)
    draw.text((cx - 46, base_y + 25), f"D = {2 * r_max:.2f} m", fill=TEXT_PRIMARY, font=mono_font)
    draw.text((px0 + 12, py0 + 10), f"{params.rings} concentric zones (bull's-eye + prisms)", fill=ACCENT_CYAN, font=body_font)

    # Optical metadata block
    n_r, n_g, n_b = preset.optical.rgb_ior()
    f0 = preset.optical.fresnel_f0()
    tr, tg, tb = preset.optical.transmittance_rgb(0.05)

    meta_y = py1 + 26
    draw.text((x0 + 24, meta_y), "Glass Preset", fill=ACCENT_CYAN, font=_load_font(16, bold=True))
    meta_y += 28
    rows = [
        ("Preset ID", preset.id),
        ("Name", preset.name),
        ("n_d / V_d", f"{preset.optical.n_d:.4f} / {preset.optical.abbe_d:.1f}"),
        ("n_R, n_G, n_B", f"{n_r:.4f}, {n_g:.4f}, {n_b:.4f}"),
        ("Fresnel F0", f"{f0:.4f} ({f0 * 100:.2f}%)"),
        ("T @ 5 cm (RGB)", f"({tr:.2f}, {tg:.2f}, {tb:.2f})"),
        ("R_c / base_t", f"{params.curvature_radius:.2f} m / {params.base_thickness:.3f} m"),
        ("Draft angle", f"{params.draft_angle_deg:.1f} deg"),
    ]
    for label, val in rows:
        draw.text((x0 + 24, meta_y), label, fill=TEXT_MUTED, font=body_font)
        draw.text((x0 + 158, meta_y), val, fill=TEXT_PRIMARY, font=mono_font)
        meta_y += 30


def render_fresnel_preview(out_path: Path) -> None:
    preset = load_glass_preset(GLASS_DIR / "soda_lime_lighthouse.yaml")
    params = FresnelParams(
        radius=0.5,
        curvature_radius=0.78,
        rings=7,
        base_thickness=0.055,
        segments=64,
        radial_subdivisions=4,
        draft_angle_deg=2.0,
    )

    canvas = Image.new("RGB", (1400, 820), BG_DARK)
    draw = ImageDraw.Draw(canvas)

    # Header
    draw.text((34, 24), "Single Fresnel Lens Preview", fill=TEXT_PRIMARY, font=_load_font(30, bold=True))
    draw.text(
        (34, 64),
        "Soda-Lime Lighthouse Glass  |  Analytical 3D Raytrace + Stepped Dioptric Cross-Section",
        fill=TEXT_MUTED,
        font=_load_font(16),
    )

    # Render 3D panel at 1.5x and downsample for crisp anti-aliasing
    rw, rh = 890, 680
    render_hi = _render_fresnel_3d(int(rw * 1.5), int(rh * 1.5), params, preset)
    render_img = render_hi.resize((rw, rh), Image.Resampling.LANCZOS)
    draw.rounded_rectangle((32, 106, 36 + rw, 110 + rh), radius=14, fill=PANEL_BG, outline=PANEL_BORDER, width=2)
    canvas.paste(render_img, (34, 108))

    # Right cross-section + specs panel
    _draw_fresnel_cross_section(draw, (944, 106, 1368, 790), params, preset)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    print(f"Wrote {out_path}")


def _sample_test_chart(xy: np.ndarray, period: float, line_w: float, ring_step: float) -> np.ndarray:
    """Crisp high-contrast white-on-dark resolution grid + concentric target rings."""
    x, y = xy[..., 0], xy[..., 1]
    gx = np.abs(((x / period) + 0.5) % 1.0 - 0.5) * period
    gy = np.abs(((y / period) + 0.5) % 1.0 - 0.5) * period
    grid = (np.minimum(gx, gy) < line_w).astype(np.float64)

    # Slightly thicker central crosshairs
    axis_cross = (np.minimum(np.abs(x), np.abs(y)) < line_w * 1.6).astype(np.float64)

    # Concentric target circles
    r = np.sqrt(x * x + y * y)
    gr = np.abs(((r / ring_step) + 0.5) % 1.0 - 0.5) * ring_step
    circles = ((gr < line_w * 1.1) & (r > ring_step * 0.4)).astype(np.float64)

    val = np.maximum(grid * 0.90, np.maximum(axis_cross * 0.95, circles * 0.95))
    # Anti-aliased soft edge feel from dark background
    return np.clip(val + 0.03, 0.0, 1.0)


def _trace_fresnel_dispersion(
    size: int,
    params: FresnelParams,
    preset: GlassPreset,
) -> Image.Image:
    """Trace R (656.3 nm), G (587.6 nm), B (486.1 nm) rays through a single Fresnel lens."""
    data = _fresnel_zone_data(params)
    r_max = float(data["r_max"])
    z_chart = -0.34  # Behind lens back plane z = 0

    span = r_max * 1.08
    coords = np.linspace(-span, span, size)
    gx, gy = np.meshgrid(coords, -coords)
    gr = np.sqrt(gx * gx + gy * gy)
    inside = gr <= r_max

    ux = np.where(gr > 1e-9, gx / np.maximum(gr, 1e-9), 0.0)
    uy = np.where(gr > 1e-9, gy / np.maximum(gr, 1e-9), 0.0)

    z_surf, nr, nz, is_riser = _eval_fresnel_height_and_normal(gr, data)
    n_front = _normalize(np.stack([nr * ux, nr * uy, nz], axis=-1))
    n_back = np.broadcast_to(np.array([0.0, 0.0, -1.0]), n_front.shape)
    d_in = np.broadcast_to(np.array([0.0, 0.0, -1.0]), n_front.shape)

    n_rgb = preset.optical.rgb_ior()
    channels: list[np.ndarray] = []
    for ior in n_rgb:
        # Refract air -> glass at front Fresnel surface
        d_glass, ok1 = _refract_vec(d_in, n_front, 1.0 / ior)
        # Propagate inside glass to flat bottom z = 0
        inv_z1 = 1.0 / np.where(np.abs(d_glass[..., 2]) > 1e-5, d_glass[..., 2], -1e-5)
        t_in = np.maximum(-z_surf * inv_z1, 0.0)
        p_bot_xy = np.stack([gx, gy], axis=-1) + d_glass[..., :2] * t_in[..., None]
        # Refract glass -> air at back flat plane
        d_out, ok2 = _refract_vec(d_glass, -n_back, ior)
        inv_z2 = 1.0 / np.where(np.abs(d_out[..., 2]) > 1e-5, d_out[..., 2], -1e-5)
        t_out = np.maximum(z_chart * inv_z2, 0.0)
        hit_xy = p_bot_xy + d_out[..., :2] * t_out[..., None]

        sampled = _sample_test_chart(hit_xy, period=0.072, line_w=0.0052, ring_step=0.115)
        # Keep non-TIR rays inside lens; outside shows unrefracted background chart
        ok = ok1 & ok2 & (~is_riser)
        bg_xy = np.stack([gx, gy], axis=-1)
        bg_chart = _sample_test_chart(bg_xy, period=0.072, line_w=0.0052, ring_step=0.115) * 0.42
        ch = np.where(inside, np.where(ok, sampled, 0.06), bg_chart)
        channels.append(ch)

    rgb = np.stack(channels, axis=-1)
    # Subtle concentric ring step outlines so the Fresnel zones are unmistakable
    ring_radii: np.ndarray = data["r_out"]  # type: ignore[assignment]
    min_d = np.min(np.abs(gr[..., None] - ring_radii[None, None, :]), axis=-1)
    ring_line = np.exp(-(min_d / 0.0032) ** 2) * (gr <= r_max * 1.005)
    rgb = np.clip(rgb + ring_line[..., None] * np.array([0.16, 0.22, 0.28]), 0.0, 1.0)

    # Outer bezel ring
    rim = np.exp(-((gr - r_max) / 0.005) ** 2)
    rgb = np.clip(rgb + rim[..., None] * np.array([0.35, 0.48, 0.62]), 0.0, 1.0)

    rgb = (np.clip(rgb, 0.0, 1.0) ** (1.0 / 2.2) * 255.0 + 0.5).astype(np.uint8)
    return Image.fromarray(rgb, mode="RGB")


def _intersect_sphere_surface(
    origins: np.ndarray,
    dirs: np.ndarray,
    z_vertex: float,
    radius: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exact intersection of rays with a spherical optical surface centered on the Z axis.

    Matches `EyeglassParams` sign convention:
      - radius > 0: center at z_vertex - radius (curves toward -Z)
      - radius < 0: center at z_vertex - radius (curves toward +Z)
    Returns (hit_point, outward_or_opposing_normal, hit_mask).
    """
    if math.isinf(radius):
        inv_dz = 1.0 / np.where(np.abs(dirs[..., 2]) > 1e-8, dirs[..., 2], -1e-8)
        t = (z_vertex - origins[..., 2]) * inv_dz
        pts = origins + dirs * t[..., None]
        n = np.broadcast_to(np.array([0.0, 0.0, 1.0]), dirs.shape).copy()
        return pts, n, t >= 0.0

    cz = z_vertex - radius
    oc = origins.copy()
    oc[..., 2] -= cz
    b = 2.0 * np.sum(oc * dirs, axis=-1)
    c = np.sum(oc * oc, axis=-1) - radius * radius
    disc = b * b - 4.0 * c
    ok = disc >= 0.0
    sqrt_d = np.sqrt(np.maximum(disc, 0.0))
    t1 = (-b - sqrt_d) * 0.5
    t2 = (-b + sqrt_d) * 0.5
    # Pick the intersection closest to z_vertex
    p1z = origins[..., 2] + dirs[..., 2] * t1
    p2z = origins[..., 2] + dirs[..., 2] * t2
    use_t1 = np.abs(p1z - z_vertex) <= np.abs(p2z - z_vertex)
    t = np.where(use_t1, t1, t2)
    pts = origins + dirs * t[..., None]
    n = pts.copy()
    n[..., 2] -= cz
    n = _normalize(n)
    # Orient normal to oppose incident ray
    flip = np.sum(n * dirs, axis=-1, keepdims=True) > 0.0
    n = np.where(flip, -n, n)
    return pts, n, ok


def _trace_eyeglass_dispersion(
    size: int,
    params: EyeglassParams,
    preset: GlassPreset,
) -> tuple[Image.Image, Image.Image]:
    """Exact R/G/B spherical-surface raytrace through an eyeglass lens + zoomed edge crop."""
    r_max = params.radius
    z_front_0 = params.center_thickness
    z_back_0 = 0.0
    z_chart = -0.38

    span = r_max * 1.10
    coords = np.linspace(-span, span, size)
    gx, gy = np.meshgrid(coords, -coords)
    gr = np.sqrt(gx * gx + gy * gy)
    inside = gr <= r_max

    origins = np.stack([gx, gy, np.full_like(gx, z_front_0 + 0.02)], axis=-1)
    d_in = np.broadcast_to(np.array([0.0, 0.0, -1.0]), origins.shape)

    p_front, n_front, ok_f = _intersect_sphere_surface(origins, d_in, z_front_0, params.front_radius)

    n_rgb = preset.optical.rgb_ior()
    channels: list[np.ndarray] = []
    bg_xy = np.stack([gx, gy], axis=-1)
    bg_chart = _sample_test_chart(bg_xy, period=0.022, line_w=0.0011, ring_step=0.036) * 0.25

    for ior in n_rgb:
        d_glass, ok1 = _refract_vec(d_in, n_front, 1.0 / ior)
        p_back, n_back, ok2 = _intersect_sphere_surface(p_front, d_glass, z_back_0, params.back_radius)
        d_out, ok3 = _refract_vec(d_glass, n_back, ior)
        inv_dz = 1.0 / np.where(np.abs(d_out[..., 2]) > 1e-6, d_out[..., 2], -1e-6)
        t_chart = (z_chart - p_back[..., 2]) * inv_dz
        hit_xy = p_back[..., :2] + d_out[..., :2] * np.maximum(t_chart, 0.0)[..., None]
        sampled = _sample_test_chart(hit_xy, period=0.022, line_w=0.0011, ring_step=0.036)
        ok = ok_f & ok1 & ok2 & ok3
        channels.append(np.where(inside, np.where(ok, sampled, 0.05), bg_chart))

    rgb = np.stack(channels, axis=-1)
    rim = np.exp(-((gr - r_max) / 0.00055) ** 2)
    rgb = np.clip(rgb + rim[..., None] * np.array([0.38, 0.50, 0.65]), 0.0, 1.0)
    img = Image.fromarray((np.clip(rgb, 0.0, 1.0) ** (1.0 / 2.2) * 255.0 + 0.5).astype(np.uint8))

    # Zoomed inset crop on the outer right edge (strongest lateral chromatic aberration)
    c_size = int(size * 0.24)
    cx = int(size * 0.77)
    cy = size // 2
    crop = img.crop((cx - c_size // 2, cy - c_size // 2, cx + c_size // 2, cy + c_size // 2))
    return img, crop


def _draw_dispersion_ray_diagram(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    params: FresnelParams,
    preset: GlassPreset,
) -> None:
    """Actual 2D cross-section R/G/B Snell ray trace through the stepped Fresnel lens."""
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, radius=14, fill=PANEL_BG, outline=PANEL_BORDER, width=2)
    draw.text(
        (x0 + 20, y0 + 12),
        f"RGB Dispersion Ray Trace ({preset.id}: n_R/G/B from YAML)",
        fill=TEXT_PRIMARY,
        font=_load_font(17, bold=True),
    )

    data = _fresnel_zone_data(params)
    profile = build_fresnel_profile(params)
    left_pts = [(-r, z) for r, z in reversed(profile[:-1])]
    full_pts = profile[:-1] + left_pts

    # Map lens coordinates (x=z, y=r) horizontally: light travels left -> right
    plot_x0, plot_y0, plot_x1, plot_y1 = x0 + 28, y0 + 44, x1 - 28, y1 - 18
    draw.rounded_rectangle((plot_x0, plot_y0, plot_x1, plot_y1), radius=8, fill=(10, 14, 22), outline=(36, 46, 64))

    lens_x = plot_x0 + 150
    mid_y = (plot_y0 + plot_y1) * 0.5
    scale_r = ((plot_y1 - plot_y0) - 26) / (2.0 * params.radius)
    scale_z = scale_r * 1.15

    # Draw optical axis
    draw.line((plot_x0 + 12, mid_y, plot_x1 - 12, mid_y), fill=(48, 62, 82), width=1)

    # Draw Fresnel lens cross-section sideways (front faces left toward incoming rays)
    poly = [(lens_x - z * scale_z, mid_y - r * scale_r) for r, z in full_pts]
    draw.polygon(poly, fill=(40, 68, 96), outline=(145, 200, 235))
    draw.line(poly + [poly[0]], fill=(165, 215, 248), width=2)

    n_rgb = preset.optical.rgb_ior()
    colors = [ACCENT_RED, ACCENT_GREEN, ACCENT_BLUE]
    # Trace collimated rays hitting the outer slopes of several zones
    ray_rs = [-0.44, -0.32, 0.32, 0.44]
    max_x = plot_x1 - 16
    for r0 in ray_rs:
        r_arr = np.array([abs(r0)], dtype=np.float64)
        z_s, nr_s, nz_s, _ = _eval_fresnel_height_and_normal(r_arr, data)
        sign = 1.0 if r0 >= 0 else -1.0
        # Incoming ray moves along +z (here from left to right -> -z in lens frame)
        n_front = np.array([[sign * nr_s[0], nz_s[0]]], dtype=np.float64)
        n_front = _normalize(n_front)[0]
        d_in = np.array([0.0, -1.0], dtype=np.float64)
        for ior, col in zip(n_rgb, colors):
            cos_i = -float(np.dot(d_in, n_front))
            eta1 = 1.0 / ior
            sin2_t = eta1 * eta1 * (1.0 - cos_i * cos_i)
            if sin2_t > 1.0:
                continue
            d_g = _normalize(eta1 * d_in + (eta1 * cos_i - math.sqrt(1.0 - sin2_t)) * n_front)
            t_g = -float(z_s[0]) / d_g[1]
            r_exit = r0 + d_g[0] * t_g

            n_back = np.array([0.0, 1.0], dtype=np.float64)
            cos_i2 = -float(np.dot(d_g, n_back))
            sin2_t2 = ior * ior * (1.0 - cos_i2 * cos_i2)
            if sin2_t2 > 1.0:
                continue
            d_out = _normalize(ior * d_g + (ior * cos_i2 - math.sqrt(1.0 - sin2_t2)) * n_back)

            # Screen coords: x = lens_x - z * scale_z, y = mid_y - r * scale_r
            p_start = (plot_x0 + 18, mid_y - r0 * scale_r)
            p_front = (lens_x - float(z_s[0]) * scale_z, mid_y - r0 * scale_r)
            p_back = (lens_x, mid_y - r_exit * scale_r)
            # Extend rightward until plot_x1
            dx_scr = -d_out[1] * scale_z
            dy_scr = -d_out[0] * scale_r
            t_end = (max_x - p_back[0]) / max(dx_scr, 1e-6)
            p_end = (max_x, p_back[1] + dy_scr * t_end)
            # Clamp p_end vertically within plot frame
            if p_end[1] < plot_y0 + 6 or p_end[1] > plot_y1 - 6:
                bound_y = plot_y0 + 6 if p_end[1] < plot_y0 + 6 else plot_y1 - 6
                t_b = (bound_y - p_back[1]) / dy_scr
                p_end = (p_back[0] + dx_scr * t_b, bound_y)

            draw.line((p_start, p_front), fill=(215, 224, 238), width=1)
            draw.line((p_front, p_back), fill=col, width=2)
            draw.line((p_back, p_end), fill=col, width=2)


def _draw_dispersion_table(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    presets: list[GlassPreset],
) -> None:
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, radius=14, fill=PANEL_BG, outline=PANEL_BORDER, width=2)
    draw.text((x0 + 20, y0 + 12), "YAML Optical Dispersion Summary (C / d / F lines)", fill=TEXT_PRIMARY, font=_load_font(17, bold=True))

    mono = _load_mono_font(14)
    mono_b = _load_font(14, bold=True)
    cols = (x0 + 20, x0 + 240, x0 + 325, x0 + 410, x0 + 495, x0 + 580, x0 + 670)
    hy = y0 + 50
    headers = ("Preset ID", "n_R(656)", "n_G(588)", "n_B(486)", "n_B-n_R", "V_d")
    for cx, h in zip(cols, headers):
        draw.text((cx, hy), h, fill=ACCENT_CYAN, font=mono_b)
    draw.line((x0 + 18, hy + 24, x1 - 18, hy + 24), fill=PANEL_BORDER, width=1)

    ry = hy + 36
    for p in presets:
        nr, ng, nb = p.optical.rgb_ior()
        vals = (p.id, f"{nr:.4f}", f"{ng:.4f}", f"{nb:.4f}", f"{nb - nr:.4f}", f"{p.optical.computed_abbe_d():.1f}")
        for cx, v in zip(cols, vals):
            color = TEXT_PRIMARY if cx == cols[0] else (ACCENT_RED if p.optical.abbe_d < 35 and cx == cols[5] else TEXT_MUTED)
            draw.text((cx, ry), v, fill=color, font=mono)
        ry += 28


def render_chromatic_aberration_preview(out_path: Path) -> None:
    fresnel_preset = load_glass_preset(GLASS_DIR / "n_sf11.yaml")
    cr39_preset = load_glass_preset(GLASS_DIR / "eyeglass_cr39.yaml")
    mr174_preset = load_glass_preset(GLASS_DIR / "eyeglass_mr174.yaml")
    soda_preset = load_glass_preset(GLASS_DIR / "soda_lime_lighthouse.yaml")

    fresnel_params = FresnelParams(
        radius=0.5,
        curvature_radius=0.72,
        rings=6,
        base_thickness=0.04,
        segments=64,
        radial_subdivisions=4,
        draft_angle_deg=2.0,
    )

    power_d = -6.0
    rf = 0.16
    cr39_params = EyeglassParams(
        radius=0.035,
        front_radius=rf,
        back_radius=eyeglass_back_radius_from_diopter(power_d, cr39_preset.optical.n_d, rf),
        center_thickness=0.0020,
    )
    mr174_params = EyeglassParams(
        radius=0.035,
        front_radius=rf,
        back_radius=eyeglass_back_radius_from_diopter(power_d, mr174_preset.optical.n_d, rf),
        center_thickness=0.0020,
    )

    canvas = Image.new("RGB", (1600, 940), BG_DARK)
    draw = ImageDraw.Draw(canvas)

    # Header
    draw.text(
        (32, 20),
        "Chromatic Aberration (RGB Dispersion Raytrace)",
        fill=TEXT_PRIMARY,
        font=_load_font(29, bold=True),
    )
    draw.text(
        (32, 58),
        "Real Snell raytracing at Fraunhofer R (656.3 nm), G (587.6 nm), B (486.1 nm) using YAML preset (n_R, n_G, n_B)",
        fill=TEXT_MUTED,
        font=_load_font(15),
    )

    # Left panel: Fresnel lens chromatic aberration
    draw.rounded_rectangle((30, 96, 594, 684), radius=14, fill=PANEL_BG, outline=PANEL_BORDER, width=2)
    draw.text((48, 110), "Fresnel Lens - N-SF11 Dense Flint", fill=TEXT_PRIMARY, font=_load_font(19, bold=True))
    draw.text(
        (48, 136),
        f"n_d = {fresnel_preset.optical.n_d:.4f}  |  V_d = {fresnel_preset.optical.abbe_d:.2f} (strong prism fringing)",
        fill=ACCENT_CYAN,
        font=_load_font(14),
    )
    fresnel_img = _trace_fresnel_dispersion(500, fresnel_params, fresnel_preset)
    canvas.paste(fresnel_img, (62, 166))
    draw.rectangle((62, 166, 562, 666), outline=(58, 72, 96), width=1)

    # Right panel: Eyeglass comparison (CR-39 vs MR-174)
    draw.rounded_rectangle((616, 96, 1570, 684), radius=14, fill=PANEL_BG, outline=PANEL_BORDER, width=2)
    draw.text(
        (638, 110),
        f"Eyeglass Lens Comparison (Identical Power: {power_d:+.1f} D Negative Meniscus)",
        fill=TEXT_PRIMARY,
        font=_load_font(19, bold=True),
    )
    draw.text(
        (638, 136),
        "White-on-dark test grid behind lens  |  3x outer-edge crop below highlights lateral color fringing",
        fill=TEXT_MUTED,
        font=_load_font(14),
    )

    eye_cr39, crop_cr39 = _trace_eyeglass_dispersion(356, cr39_params, cr39_preset)
    eye_mr174, crop_mr174 = _trace_eyeglass_dispersion(356, mr174_params, mr174_preset)

    cards = [
        (648, eye_cr39, crop_cr39, cr39_preset, "Low dispersion (CR-39)", ACCENT_GREEN),
        (1118, eye_mr174, crop_mr174, mr174_preset, "High dispersion (MR-174)", ACCENT_RED),
    ]
    for cx, img, crop, preset, subtitle, badge_col in cards:
        canvas.paste(img, (cx, 168))
        draw.rectangle((cx, 168, cx + 356, 168 + 356), outline=(58, 72, 96), width=1)
        # Zoomed crop preview next to label
        crop_big = crop.resize((132, 132), Image.Resampling.NEAREST)
        canvas.paste(crop_big, (cx + 224, 536))
        draw.rectangle((cx + 224, 536, cx + 356, 668), outline=badge_col, width=2)
        draw.text((cx, 540), f"{preset.name.split('(')[0].strip()}", fill=TEXT_PRIMARY, font=_load_font(16, bold=True))
        draw.text((cx, 566), subtitle, fill=badge_col, font=_load_font(14, bold=True))
        draw.text(
            (cx, 592),
            f"n_d = {preset.optical.n_d:.3f}  |  V_d = {preset.optical.abbe_d:.1f}",
            fill=TEXT_MUTED,
            font=_load_mono_font(13),
        )
        draw.text((cx, 616), "3x outer edge ->", fill=TEXT_MUTED, font=_load_mono_font(13))

    # Bottom strip: Dispersion ray trace + YAML optical table
    _draw_dispersion_ray_diagram(draw, (30, 702, 810, 916), fresnel_params, fresnel_preset)
    _draw_dispersion_table(
        draw,
        (832, 702, 1570, 916),
        [soda_preset, fresnel_preset, cr39_preset, mr174_preset],
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    print(f"Wrote {out_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Render pure-Python PNG lens previews.")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=SCRIPT_DIR / "out",
        help="Output directory for generated PNGs (default: ~scripts/out).",
    )
    args = parser.parse_args()
    out_dir = args.out_dir.resolve()
    render_fresnel_preview(out_dir / "fresnel_lens.png")
    render_chromatic_aberration_preview(out_dir / "chromatic_aberration.png")


if __name__ == "__main__":
    main()
