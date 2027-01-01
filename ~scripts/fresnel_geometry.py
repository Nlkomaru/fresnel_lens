# SPDX-FileCopyrightText: Nikomaru
# SPDX-License-Identifier: Apache-2.0

"""Pure-Python Fresnel lens profile and watertight revolution mesh builder.

Models a spherical cap sliced horizontally into concentric dioptric rings
(bull's-eye center + stepped Fresnel prism rings) collapsed onto a flat base,
matching the style of `Fresnel_lens2.glb` and lighthouse Fresnel optics.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class FresnelParams:
    radius: float = 0.5
    curvature_radius: float = 0.75
    rings: int = 6
    base_thickness: float = 0.04
    segments: int = 64
    radial_subdivisions: int = 4
    draft_angle_deg: float = 2.0


@dataclass(frozen=True)
class EyeglassParams:
    """Spherical eyeglass lens parameters using signed curvature radii.

    Sign convention (front surface faces +Z, back surface faces -Z):
      - front_radius > 0: convex front (curves down at edge)
      - front_radius < 0: concave front (curves up at edge)
      - back_radius > 0: concave back (curves down at edge; meniscus with front > 0)
      - back_radius < 0: convex back (curves up at edge; biconvex with front > 0)
      - math.inf: flat (plano) surface
    """

    radius: float = 0.035
    front_radius: float = 0.12
    back_radius: float = 0.08
    center_thickness: float = 0.003
    segments: int = 64
    radial_subdivisions: int = 16


def curvature_radius_from_focal_length(focal_length: float, n_d: float) -> float:
    """Thin plano-convex lens approximation: R_c = f * (n_d - 1)."""
    if n_d <= 1.0:
        raise ValueError(f"Refractive index must be > 1.0, got {n_d}")
    return focal_length * (n_d - 1.0)


def eyeglass_back_radius_from_diopter(
    power_diopter: float,
    n_d: float,
    front_radius: float = 0.12,
) -> float:
    """Compute back curvature radius from thin-lens power P = (n - 1) * (1/Rf - 1/Rb)."""
    if n_d <= 1.0:
        raise ValueError(f"Refractive index must be > 1.0, got {n_d}")
    inv_rf = 0.0 if math.isinf(front_radius) else 1.0 / front_radius
    inv_rb = inv_rf - power_diopter / (n_d - 1.0)
    if abs(inv_rb) < 1e-9:
        return math.inf
    return 1.0 / inv_rb


def _signed_sag(r: float, curvature_radius: float) -> float:
    if math.isinf(curvature_radius):
        return 0.0
    abs_r = abs(curvature_radius)
    return math.copysign(abs_r - math.sqrt(max(abs_r * abs_r - r * r, 0.0)), curvature_radius)


def _sphere_z(r: float, rc: float, r_edge: float) -> float:
    return math.sqrt(max(rc * rc - r * r, 0.0)) - math.sqrt(max(rc * rc - r_edge * r_edge, 0.0))


def _radius_for_sphere_z(z: float, rc: float, r_edge: float) -> float:
    z_edge = math.sqrt(max(rc * rc - r_edge * r_edge, 0.0))
    target = z + z_edge
    return math.sqrt(max(rc * rc - target * target, 0.0))


def build_fresnel_profile(params: FresnelParams) -> list[tuple[float, float]]:
    """Build a closed 2D (r, z) cross-section profile from top-center to bottom-center.

    The profile traverses:
      1. Top center (0, z_top) -> center bull's-eye slope -> base
      2. Each concentric Fresnel ring: drafted vertical step -> sloped curve -> base
      3. Outer rim vertical wall down to z = 0
      4. Flat bottom back to (0, 0)
    """
    if params.radius <= 0.0:
        raise ValueError("radius must be > 0")
    if params.curvature_radius <= params.radius:
        raise ValueError(
            f"curvature_radius ({params.curvature_radius}) must be > radius ({params.radius})"
        )
    if params.rings < 1:
        raise ValueError("rings must be >= 1")
    if params.base_thickness < 0.0:
        raise ValueError("base_thickness must be >= 0")
    if params.radial_subdivisions < 1:
        raise ValueError("radial_subdivisions must be >= 1")

    rc = params.curvature_radius
    r_max = params.radius
    z_base = params.base_thickness
    h_max = _sphere_z(0.0, rc, r_max)
    step_h = h_max / params.rings
    draft_tan = math.tan(math.radians(max(params.draft_angle_deg, 0.0)))

    # Horizontal slice levels from top (h_max) down to 0
    slice_heights = [h_max - i * step_h for i in range(params.rings + 1)]
    slice_radii = [_radius_for_sphere_z(z, rc, r_max) for z in slice_heights]
    slice_radii[0] = 0.0
    slice_radii[-1] = r_max

    profile: list[tuple[float, float]] = []

    for ring_idx in range(params.rings):
        r_in = slice_radii[ring_idx]
        r_out = slice_radii[ring_idx + 1]
        z_out_sphere = _sphere_z(r_out, rc, r_max)

        # For outer rings (ring_idx > 0), add the vertical/drafted riser wall.
        if ring_idx > 0:
            draft_offset = min(step_h * draft_tan, (r_out - r_in) * 0.25)
            r_top = r_in + draft_offset
        else:
            r_top = r_in

        steps = params.radial_subdivisions
        for s in range(steps + 1):
            t = s / steps
            r = r_top + (r_out - r_top) * t
            # Clamp slope height onto the base plane
            z = z_base + max(_sphere_z(r, rc, r_max) - z_out_sphere, 0.0)
            if ring_idx == 0 and s == 0:
                profile.append((0.0, z))
            elif s == 0:
                profile.append((r, z))
            elif s == steps:
                profile.append((r_out, z_base))
            else:
                profile.append((r, z))

    # Outer rim down to bottom plane (z = 0) and back to center
    profile.append((r_max, 0.0))
    profile.append((0.0, 0.0))
    return profile


def _revolve_profile(
    profile: list[tuple[float, float]],
    segments: int,
) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
    """Revolve a closed top-to-bottom (r, z) profile around +Z with outward CCW winding."""
    if segments < 3:
        raise ValueError("segments must be >= 3")

    verts: list[tuple[float, float, float]] = []
    ring_indices: list[list[int]] = []

    for r, z in profile:
        if r == 0.0:
            idx = len(verts)
            verts.append((0.0, 0.0, z))
            ring_indices.append([idx])
        else:
            ring: list[int] = []
            for s in range(segments):
                angle = (2.0 * math.pi * s) / segments
                ring.append(len(verts))
                verts.append((r * math.cos(angle), r * math.sin(angle), z))
            ring_indices.append(ring)

    faces: list[tuple[int, ...]] = []
    for i in range(len(ring_indices) - 1):
        a = ring_indices[i]
        b = ring_indices[i + 1]
        if len(a) == 1 and len(b) == segments:
            # Top fan around +Z axis (outward normal points +Z)
            c = a[0]
            for s in range(segments):
                sn = (s + 1) % segments
                faces.append((c, b[s], b[sn]))
        elif len(a) == segments and len(b) == 1:
            # Bottom fan around -Z axis (outward normal points -Z)
            c = b[0]
            for s in range(segments):
                sn = (s + 1) % segments
                faces.append((c, a[sn], a[s]))
        elif len(a) == segments and len(b) == segments:
            for s in range(segments):
                sn = (s + 1) % segments
                faces.append((a[s], b[s], b[sn], a[sn]))

    return verts, faces


def build_revolution_mesh(
    params: FresnelParams,
) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
    """Revolve the Fresnel cross-section around the +Z axis into a closed mesh.

    Returns (vertices, faces) with outward-facing winding (CCW viewed from outside).
    """
    return _revolve_profile(build_fresnel_profile(params), params.segments)


def build_eyeglass_profile(params: EyeglassParams) -> list[tuple[float, float]]:
    """Build a closed 2D (r, z) cross-section profile for a spherical eyeglass lens.

    Traverses from front-center outward to the rim, down the outer edge, and back
    along the rear surface to back-center, shifted so min(z) == 0.
    """
    if params.radius <= 0.0:
        raise ValueError("radius must be > 0")
    if params.center_thickness <= 0.0:
        raise ValueError("center_thickness must be > 0")
    if params.radial_subdivisions < 1:
        raise ValueError("radial_subdivisions must be >= 1")
    for label, rc in (("front_radius", params.front_radius), ("back_radius", params.back_radius)):
        if rc == 0.0:
            raise ValueError(f"{label} must be non-zero (use math.inf for a flat surface)")
        if not math.isinf(rc) and abs(rc) <= params.radius:
            raise ValueError(
                f"|{label}| ({abs(rc)}) must be > radius ({params.radius})"
            )

    steps = params.radial_subdivisions
    front_pts: list[tuple[float, float]] = []
    back_pts: list[tuple[float, float]] = []
    for s in range(steps + 1):
        r = params.radius * (s / steps)
        zf = params.center_thickness - _signed_sag(r, params.front_radius)
        zb = -_signed_sag(r, params.back_radius)
        if zf <= zb:
            raise ValueError(
                f"Eyeglass surfaces intersect at r={r:.4f}m (front={zf:.4f}, back={zb:.4f})"
            )
        front_pts.append((r, zf))
        back_pts.append((r, zb))

    z_min = min(z for _, z in back_pts)
    profile = [(r, z - z_min) for r, z in front_pts]
    profile.extend((r, z - z_min) for r, z in reversed(back_pts))
    return profile


def build_eyeglass_mesh(
    params: EyeglassParams,
) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
    """Revolve the eyeglass cross-section around +Z into a closed watertight mesh."""
    return _revolve_profile(build_eyeglass_profile(params), params.segments)
