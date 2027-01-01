"""Blender (bpy) script to generate a Fresnel lens mesh and swappable glass material.

Example usage:
    blender --background --python ~scripts/generate_fresnel_lens.py -- \
        --glass ~scripts/glasses/soda_lime_lighthouse.yaml \
        --output out/fresnel_lens.glb \
        --radius 0.5 --rings 6 --segments 64
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from fresnel_geometry import (
    EyeglassParams,
    FresnelParams,
    build_eyeglass_mesh,
    build_revolution_mesh,
    curvature_radius_from_focal_length,
    eyeglass_back_radius_from_diopter,
)
from glass_config import GlassPreset, load_glass_preset


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []

    parser = argparse.ArgumentParser(description="Generate a parametric Fresnel lens with bpy.")
    parser.add_argument(
        "--lens-type",
        choices=("fresnel", "eyeglass"),
        default="fresnel",
        help="Lens geometry type to generate (default: fresnel).",
    )
    parser.add_argument(
        "--glass",
        type=Path,
        default=SCRIPT_DIR / "glasses" / "soda_lime_lighthouse.yaml",
        help="Path to glass YAML preset.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("fresnel_lens.glb"),
        help="Output file path (.glb, .gltf, .fbx, or .blend).",
    )
    parser.add_argument("--radius", type=float, default=0.5, help="Lens outer radius in meters.")
    parser.add_argument(
        "--curvature-radius",
        type=float,
        default=None,
        help="Sphere curvature radius in meters. Overrides --focal-length if set.",
    )
    parser.add_argument(
        "--focal-length",
        type=float,
        default=1.4,
        help="Target focal length in meters (used with glass n_d if --curvature-radius is omitted).",
    )
    parser.add_argument("--rings", type=int, default=6, help="Number of concentric Fresnel zones.")
    parser.add_argument(
        "--base-thickness",
        type=float,
        default=0.04,
        help="Flat backing thickness in meters.",
    )
    parser.add_argument("--segments", type=int, default=64, help="Circumferential segments.")
    parser.add_argument(
        "--radial-subdivisions",
        type=int,
        default=4,
        help="Subdivisions across each ring slope.",
    )
    parser.add_argument(
        "--draft-angle",
        type=float,
        default=None,
        help="Override riser wall draft angle in degrees (defaults to glass preset).",
    )
    parser.add_argument(
        "--bevel-width",
        type=float,
        default=None,
        help="Override prism edge bevel width in meters (defaults to glass preset).",
    )
    parser.add_argument(
        "--power-diopter",
        type=float,
        default=-4.0,
        help="Target optical power in diopters for eyeglass lens (default: -4.0).",
    )
    parser.add_argument(
        "--front-radius",
        type=float,
        default=0.12,
        help="Front signed curvature radius in meters for eyeglass lens.",
    )
    parser.add_argument(
        "--back-radius",
        type=float,
        default=None,
        help="Back signed curvature radius in meters for eyeglass lens (overrides --power-diopter).",
    )
    parser.add_argument(
        "--center-thickness",
        type=float,
        default=0.0025,
        help="Center thickness in meters for eyeglass lens.",
    )
    return parser.parse_args(argv)


def _set_socket(node, names: tuple[str, ...], value) -> None:
    for name in names:
        if name in node.inputs:
            node.inputs[name].default_value = value
            return


def build_glass_material(bpy, preset: GlassPreset):
    mat = bpy.data.materials.new(name=f"Glass_{preset.id}")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (200, 0)

    r, g, b = preset.optical.base_tint_rgb
    _set_socket(bsdf, ("Base Color",), (r, g, b, 1.0))
    _set_socket(bsdf, ("Roughness",), preset.quality_noise.surface_roughness)
    _set_socket(bsdf, ("IOR",), preset.optical.n_d)
    _set_socket(bsdf, ("Transmission Weight", "Transmission"), 1.0)

    # Approximate Blender 4.x+ Dispersion Abbe Number if socket exists
    _set_socket(bsdf, ("Dispersion Abbe Number",), preset.optical.abbe_d)
    _set_socket(bsdf, ("Dispersion",), 1.0 / max(preset.optical.abbe_d, 1.0))

    # Procedural surface waviness bump from quality_noise
    if preset.quality_noise.waviness_amplitude > 0.0:
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        tex_coord.location = (-500, -220)

        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.location = (-280, -220)
        noise.inputs["Scale"].default_value = preset.quality_noise.waviness_scale
        noise.inputs["Detail"].default_value = 3.0 + preset.quality_noise.striae_strength * 4.0

        bump = nt.nodes.new("ShaderNodeBump")
        bump.location = (-40, -220)
        bump.inputs["Strength"].default_value = min(
            preset.quality_noise.waviness_amplitude * 25.0, 0.5
        )
        bump.inputs["Distance"].default_value = preset.quality_noise.waviness_amplitude

        nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    # Volume absorption for thickness-dependent Beer-Lambert coloration
    ar, ag, ab = preset.optical.absorption_rgb_per_m
    vol_density = max(ar, ag, ab)
    if vol_density > 0.0:
        vol_abs = nt.nodes.new("ShaderNodeVolumeAbsorption")
        vol_abs.location = (200, -320)
        # Convert absorption coefficients to an approximate unit-path transmission tint
        tr, tg, tb = preset.optical.transmittance_rgb(0.15)
        vol_abs.inputs["Color"].default_value = (tr, tg, tb, 1.0)
        vol_abs.inputs["Density"].default_value = vol_density
        nt.links.new(vol_abs.outputs["Volume"], out.inputs["Volume"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Store optical metadata on the material for downstream exporters
    n_r, n_g, n_b = preset.optical.rgb_ior()
    mat["glass_preset_id"] = preset.id
    mat["optical_n_d"] = preset.optical.n_d
    mat["optical_abbe_d"] = preset.optical.abbe_d
    mat["optical_ior_rgb"] = [n_r, n_g, n_b]
    mat["optical_absorption_rgb_per_m"] = [ar, ag, ab]
    mat["quality_striae_strength"] = preset.quality_noise.striae_strength
    mat["quality_bubble_density"] = preset.quality_noise.bubble_density

    return mat


def main() -> None:
    import bpy  # type: ignore[import-not-found]

    args = parse_args()
    preset = load_glass_preset(args.glass)

    bevel_width = (
        args.bevel_width if args.bevel_width is not None else preset.quality_noise.edge_bevel_m
    )

    if args.lens_type == "eyeglass":
        eyeglass_radius = args.radius if args.radius != 0.5 else 0.035
        rb = (
            args.back_radius
            if args.back_radius is not None
            else eyeglass_back_radius_from_diopter(
                args.power_diopter, preset.optical.n_d, args.front_radius
            )
        )
        eyeglass_params = EyeglassParams(
            radius=eyeglass_radius,
            front_radius=args.front_radius,
            back_radius=rb,
            center_thickness=args.center_thickness,
            segments=args.segments,
            radial_subdivisions=max(args.radial_subdivisions, 16),
        )
        verts, faces = build_eyeglass_mesh(eyeglass_params)
        mesh_name = "EyeglassLensMesh"
        obj_name = f"EyeglassLens_{preset.id}"
        geom_info = f"rf={args.front_radius:.4f}m, rb={rb:.4f}m"
    else:
        rc = args.curvature_radius
        if rc is None:
            rc = curvature_radius_from_focal_length(args.focal_length, preset.optical.n_d)
            # Ensure sphere curvature radius is strictly larger than lens outer radius
            rc = max(rc, args.radius * 1.15)

        draft_angle = (
            args.draft_angle if args.draft_angle is not None else preset.quality_noise.draft_angle_deg
        )
        params = FresnelParams(
            radius=args.radius,
            curvature_radius=rc,
            rings=args.rings,
            base_thickness=args.base_thickness,
            segments=args.segments,
            radial_subdivisions=args.radial_subdivisions,
            draft_angle_deg=draft_angle,
        )
        verts, faces = build_revolution_mesh(params)
        mesh_name = "FresnelLensMesh"
        obj_name = f"FresnelLens_{preset.id}"
        geom_info = f"rc={rc:.4f}m"

    # Reset scene to a clean state
    bpy.ops.wm.read_factory_settings(use_empty=True)

    mesh = bpy.data.meshes.new(mesh_name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    obj = bpy.data.objects.new(obj_name, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Smooth shading across curved rings while keeping crisp edges via sharp angle or bevel
    for poly in mesh.polygons:
        poly.use_smooth = True

    if bevel_width > 0.0:
        bevel = obj.modifiers.new(name="EdgeBevel", type="BEVEL")
        bevel.width = bevel_width
        bevel.segments = 2
        bevel.limit_method = "ANGLE"
        bevel.angle_limit = 0.523599  # 30 deg
        bpy.ops.object.modifier_apply(modifier=bevel.name)

    mat = build_glass_material(bpy, preset)
    obj.data.materials.append(mat)

    out_path = args.output.resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    suffix = out_path.suffix.lower()

    if suffix in {".glb", ".gltf"}:
        fmt = "GLB" if suffix == ".glb" else "GLTF_SEPARATE"
        bpy.ops.export_scene.gltf(filepath=str(out_path), export_format=fmt, use_selection=True)
    elif suffix == ".fbx":
        bpy.ops.export_scene.fbx(filepath=str(out_path), use_selection=True)
    elif suffix == ".blend":
        bpy.ops.wm.save_as_mainfile(filepath=str(out_path))
    else:
        raise ValueError(f"Unsupported output extension: {suffix}")

    n_r, n_g, n_b = preset.optical.rgb_ior()
    print(
        f"Generated {out_path} | type={args.lens_type} | glass={preset.id} (n_d={preset.optical.n_d:.4f}, "
        f"V_d={preset.optical.abbe_d:.2f}, ior_rgb=({n_r:.4f}, {n_g:.4f}, {n_b:.4f})) | "
        f"verts={len(verts)}, faces={len(faces)}, {geom_info}"
    )


if __name__ == "__main__":
    main()
