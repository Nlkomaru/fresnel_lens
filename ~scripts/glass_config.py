# SPDX-FileCopyrightText: Nikomaru
# SPDX-License-Identifier: Apache-2.0

"""YAML glass preset loader and optical dispersion / absorption helpers.

Kept free of `bpy` imports so presets and optical calculations can be validated
in plain Python outside Blender.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Fraunhofer reference wavelengths in micrometers (um).
LAMBDA_F_UM = 0.4861327  # Blue (Hydrogen F-line)
LAMBDA_D_UM = 0.5875618  # Yellow (Helium d-line)
LAMBDA_C_UM = 0.6562725  # Red (Hydrogen C-line)


@dataclass(frozen=True)
class SellmeierCoeffs:
    B: tuple[float, float, float]
    C: tuple[float, float, float]

    def refractive_index(self, wavelength_um: float) -> float:
        l2 = wavelength_um * wavelength_um
        n2_minus_1 = 0.0
        for b, c in zip(self.B, self.C):
            if b == 0.0:
                continue
            n2_minus_1 += (b * l2) / (l2 - c)
        return math.sqrt(1.0 + n2_minus_1)


@dataclass(frozen=True)
class CauchyCoeffs:
    A: float
    B: float
    C: float = 0.0

    def refractive_index(self, wavelength_um: float) -> float:
        l2 = wavelength_um * wavelength_um
        return self.A + self.B / l2 + self.C / (l2 * l2)


@dataclass(frozen=True)
class OpticalProperties:
    n_d: float
    abbe_d: float
    absorption_rgb_per_m: tuple[float, float, float] = (0.2, 0.1, 0.1)
    base_tint_rgb: tuple[float, float, float] = (1.0, 1.0, 1.0)
    sellmeier: SellmeierCoeffs | None = None
    cauchy: CauchyCoeffs | None = None

    def refractive_index(self, wavelength_um: float) -> float:
        if self.sellmeier is not None:
            return self.sellmeier.refractive_index(wavelength_um)
        if self.cauchy is not None:
            return self.cauchy.refractive_index(wavelength_um)
        # Fallback: 2-term Cauchy derived from n_d and abbe_d
        delta_n = (self.n_d - 1.0) / self.abbe_d
        inv_span = (1.0 / (LAMBDA_F_UM * LAMBDA_F_UM)) - (1.0 / (LAMBDA_C_UM * LAMBDA_C_UM))
        b = delta_n / inv_span
        a = self.n_d - b / (LAMBDA_D_UM * LAMBDA_D_UM)
        return a + b / (wavelength_um * wavelength_um)

    def rgb_ior(self) -> tuple[float, float, float]:
        """Return (n_R, n_G, n_B) evaluated at Fraunhofer C, d, and F lines."""
        return (
            self.refractive_index(LAMBDA_C_UM),
            self.refractive_index(LAMBDA_D_UM),
            self.refractive_index(LAMBDA_F_UM),
        )

    def computed_abbe_d(self) -> float:
        n_r, n_g, n_b = self.rgb_ior()
        return (n_g - 1.0) / (n_b - n_r)

    def fresnel_f0(self) -> float:
        ratio = (self.n_d - 1.0) / (self.n_d + 1.0)
        return ratio * ratio

    def transmittance_rgb(self, thickness_m: float) -> tuple[float, float, float]:
        """Beer-Lambert spectral transmittance for a given optical path length."""
        return tuple(math.exp(-alpha * thickness_m) for alpha in self.absorption_rgb_per_m)  # type: ignore[return-value]


@dataclass(frozen=True)
class QualityNoise:
    surface_roughness: float = 0.02
    waviness_amplitude: float = 0.001
    waviness_scale: float = 20.0
    striae_strength: float = 0.0
    bubble_density: float = 0.0
    edge_bevel_m: float = 0.001
    draft_angle_deg: float = 1.5


@dataclass(frozen=True)
class GlassPreset:
    id: str
    name: str
    category: str
    description: str
    optical: OpticalProperties
    quality_noise: QualityNoise = field(default_factory=QualityNoise)


def _parse_yaml_with_fallback(path: Path) -> dict[str, Any]:
    """Parse YAML using PyYAML if available; otherwise raise a clear error."""
    try:
        import yaml  # type: ignore[import-untyped]
    except ImportError as exc:
        raise RuntimeError(
            "PyYAML is required to load glass YAML presets. "
            "Install it in Blender's Python or run with `uv run --with pyyaml`."
        ) from exc
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a YAML mapping in {path}")
    return data


def _as_rgb_tuple(value: Any, default: tuple[float, float, float]) -> tuple[float, float, float]:
    if value is None:
        return default
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError(f"Expected 3-element RGB list, got {value!r}")
    return (float(value[0]), float(value[1]), float(value[2]))


def load_glass_preset(path: str | Path) -> GlassPreset:
    preset_path = Path(path)
    raw = _parse_yaml_with_fallback(preset_path)

    opt_raw = raw.get("optical")
    if not isinstance(opt_raw, dict):
        raise ValueError(f"Missing 'optical' section in {preset_path}")

    sellmeier = None
    if "sellmeier" in opt_raw and opt_raw["sellmeier"] is not None:
        s = opt_raw["sellmeier"]
        b = s["B"]
        c = s["C"]
        sellmeier = SellmeierCoeffs(
            B=(float(b[0]), float(b[1]), float(b[2])),
            C=(float(c[0]), float(c[1]), float(c[2])),
        )

    cauchy = None
    if "cauchy" in opt_raw and opt_raw["cauchy"] is not None:
        c = opt_raw["cauchy"]
        cauchy = CauchyCoeffs(
            A=float(c["A"]),
            B=float(c["B"]),
            C=float(c.get("C", 0.0)),
        )

    optical = OpticalProperties(
        n_d=float(opt_raw["n_d"]),
        abbe_d=float(opt_raw["abbe_d"]),
        absorption_rgb_per_m=_as_rgb_tuple(opt_raw.get("absorption_rgb_per_m"), (0.2, 0.1, 0.1)),
        base_tint_rgb=_as_rgb_tuple(opt_raw.get("base_tint_rgb"), (1.0, 1.0, 1.0)),
        sellmeier=sellmeier,
        cauchy=cauchy,
    )

    noise_raw = raw.get("quality_noise") or {}
    quality_noise = QualityNoise(
        surface_roughness=float(noise_raw.get("surface_roughness", 0.02)),
        waviness_amplitude=float(noise_raw.get("waviness_amplitude", 0.001)),
        waviness_scale=float(noise_raw.get("waviness_scale", 20.0)),
        striae_strength=float(noise_raw.get("striae_strength", 0.0)),
        bubble_density=float(noise_raw.get("bubble_density", 0.0)),
        edge_bevel_m=float(noise_raw.get("edge_bevel_m", 0.001)),
        draft_angle_deg=float(noise_raw.get("draft_angle_deg", 1.5)),
    )

    return GlassPreset(
        id=str(raw.get("id", preset_path.stem)),
        name=str(raw.get("name", preset_path.stem)),
        category=str(raw.get("category", "glass")),
        description=str(raw.get("description", "")).strip(),
        optical=optical,
        quality_noise=quality_noise,
    )
