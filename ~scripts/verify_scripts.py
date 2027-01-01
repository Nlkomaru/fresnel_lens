# SPDX-FileCopyrightText: Nikomaru
# SPDX-License-Identifier: Apache-2.0

"""Standalone verification for glass YAML presets and Fresnel mesh geometry.

Runs without Blender:
    uv run --with pyyaml python ~scripts/verify_scripts.py
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from fresnel_geometry import (
    EyeglassParams,
    FresnelParams,
    build_eyeglass_mesh,
    build_eyeglass_profile,
    build_fresnel_profile,
    build_revolution_mesh,
)
from glass_config import load_glass_preset


def verify_presets() -> None:
    preset_dir = SCRIPT_DIR / "glasses"
    paths = sorted(preset_dir.glob("*.yaml"))
    assert paths, f"No YAML presets found in {preset_dir}"

    print(f"{'ID':24s} {'n_d':>7s} {'V_d(def)':>9s} {'V_d(calc)':>10s} {'F0':>7s} {'T@5cm(RGB)':>22s}")
    for path in paths:
        preset = load_glass_preset(path)
        n_r, n_g, n_b = preset.optical.rgb_ior()
        assert n_r < n_g < n_b, f"Normal dispersion violated for {preset.id}: {(n_r, n_g, n_b)}"
        v_calc = preset.optical.computed_abbe_d()
        f0 = preset.optical.fresnel_f0()
        tr, tg, tb = preset.optical.transmittance_rgb(0.05)
        print(
            f"{preset.id:24s} {preset.optical.n_d:7.4f} {preset.optical.abbe_d:9.2f} "
            f"{v_calc:10.2f} {f0:7.4f} ({tr:5.3f}, {tg:5.3f}, {tb:5.3f})"
        )


def _check_watertight_positive_volume(
    label: str,
    verts: list[tuple[float, float, float]],
    faces: list[tuple[int, ...]],
) -> tuple[int, float]:
    # Every undirected edge must belong to exactly 2 faces (closed watertight manifold).
    edge_counts: Counter[tuple[int, int]] = Counter()
    for face in faces:
        n = len(face)
        for i in range(n):
            a, b = face[i], face[(i + 1) % n]
            edge_counts[(min(a, b), max(a, b))] += 1

    bad_edges = [e for e, cnt in edge_counts.items() if cnt != 2]
    assert not bad_edges, f"{label} is not watertight: {len(bad_edges)} non-manifold/open edges"

    # Compute signed volume to verify outward normals (positive volume for CCW outward).
    volume6 = 0.0
    for face in faces:
        v0 = verts[face[0]]
        for i in range(1, len(face) - 1):
            v1 = verts[face[i]]
            v2 = verts[face[i + 1]]
            cross = (
                v1[1] * v2[2] - v1[2] * v2[1],
                v1[2] * v2[0] - v1[0] * v2[2],
                v1[0] * v2[1] - v1[1] * v2[0],
            )
            volume6 += v0[0] * cross[0] + v0[1] * cross[1] + v0[2] * cross[2]
    volume = volume6 / 6.0
    assert volume > 0.0, f"{label}: expected positive signed volume (outward normals), got {volume}"
    return len(edge_counts), volume


def verify_mesh() -> None:
    params = FresnelParams(
        radius=0.5,
        curvature_radius=0.75,
        rings=6,
        base_thickness=0.04,
        segments=48,
        radial_subdivisions=4,
        draft_angle_deg=2.0,
    )
    profile = build_fresnel_profile(params)
    verts, faces = build_revolution_mesh(params)
    edges, volume = _check_watertight_positive_volume("Fresnel mesh", verts, faces)
    print(
        f"\nFresnel mesh OK: profile_pts={len(profile)}, verts={len(verts)}, faces={len(faces)}, "
        f"watertight_edges={edges}, volume={volume:.5f} m^3"
    )


def verify_eyeglass_meshes() -> None:
    cases = [
        ("negative_meniscus", EyeglassParams(radius=0.035, front_radius=0.14, back_radius=0.06, center_thickness=0.0022)),
        ("positive_meniscus", EyeglassParams(radius=0.035, front_radius=0.06, back_radius=0.14, center_thickness=0.0085)),
        ("biconvex", EyeglassParams(radius=0.035, front_radius=0.08, back_radius=-0.08, center_thickness=0.018)),
        ("biconcave", EyeglassParams(radius=0.035, front_radius=-0.08, back_radius=0.08, center_thickness=0.002)),
    ]
    for name, params in cases:
        profile = build_eyeglass_profile(params)
        verts, faces = build_eyeglass_mesh(params)
        edges, volume = _check_watertight_positive_volume(f"Eyeglass ({name})", verts, faces)
        print(
            f"Eyeglass {name:18s} OK: profile_pts={len(profile)}, verts={len(verts)}, "
            f"faces={len(faces)}, watertight_edges={edges}, volume={volume * 1e6:.3f} cm^3"
        )


if __name__ == "__main__":
    verify_presets()
    verify_mesh()
    verify_eyeglass_meshes()
