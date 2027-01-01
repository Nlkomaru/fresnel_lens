# SPDX-FileCopyrightText: Nikomaru
# SPDX-License-Identifier: GPL-3.0-or-later

"""Cycles studio scene for the Fresnel lens preview.

Renders the same mesh and glass material that `generate_fresnel_lens.py` exports,
plus the preset's bubbles, which are left out of the exported mesh to keep it light.
"""

from __future__ import annotations

import math
import random
import tempfile
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from PIL import Image

from fresnel_geometry import FresnelParams, build_revolution_mesh
from generate_fresnel_lens import add_lens_object
from glass_config import GlassPreset

SAMPLES = 64
LENS_YAW = math.radians(-33.0)


def _add_bubbles(lens, params: FresnelParams, preset: GlassPreset) -> None:
    """Add air bubbles as inward-facing spheres inside the lens base."""
    rng = random.Random(7)
    # The lens already carries the absorption volume; a second one would count it twice.
    material = lens.data.materials[0].copy()
    nodes = material.node_tree
    output = next(n for n in nodes.nodes if n.type == "OUTPUT_MATERIAL")
    for link in output.inputs["Volume"].links:
        nodes.links.remove(link)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1.0)
    template = bpy.context.object
    template.data.flip_normals()
    template.data.shade_smooth()
    template.data.materials.append(material)
    for _ in range(round(preset.quality_noise.bubble_density * 500)):
        r = 0.94 * params.radius * math.sqrt(rng.random())
        angle = rng.uniform(0.0, math.tau)
        z = params.base_thickness * rng.uniform(0.15, 0.85)
        size = 0.0012 + 0.0035 * rng.random() ** 3
        bubble = bpy.data.objects.new("Bubble", template.data)
        bubble.matrix_world = (
            lens.matrix_world
            @ Matrix.Translation((r * math.cos(angle), r * math.sin(angle), z))
            @ Matrix.Scale(size, 4)
        )
        bpy.context.collection.objects.link(bubble)
    bpy.data.objects.remove(template)


def _aim(obj, location: tuple[float, float, float], target: tuple[float, float, float]) -> None:
    obj.location = location
    obj.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(obj)


def _add_area_light(location: tuple[float, float, float], energy: float, size: tuple[float, float]) -> None:
    light = bpy.data.lights.new("Softbox", "AREA")
    light.shape = "RECTANGLE"
    light.energy = energy
    light.size, light.size_y = size
    _aim(bpy.data.objects.new("Softbox", light), location, (0.0, 0.0, 0.5))


def _add_floor() -> None:
    bpy.ops.mesh.primitive_plane_add(size=60.0)
    material = bpy.data.materials.new("Floor")
    material.use_nodes = True
    tree = material.node_tree
    grid = tree.nodes.new("ShaderNodeTexBrick")
    grid.offset = 0.0
    for name, value in {"Scale": 1.0, "Mortar Size": 0.004, "Brick Width": 0.25, "Row Height": 0.25}.items():
        grid.inputs[name].default_value = value
    grid.inputs["Color1"].default_value = grid.inputs["Color2"].default_value = (0.06, 0.06, 0.065, 1.0)
    grid.inputs["Mortar"].default_value = (0.35, 0.35, 0.36, 1.0)
    coords = tree.nodes.new("ShaderNodeTexCoord")
    bsdf = tree.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.6
    tree.links.new(coords.outputs["Object"], grid.inputs["Vector"])
    tree.links.new(grid.outputs["Color"], bsdf.inputs["Base Color"])
    bpy.context.object.data.materials.append(material)


def _add_backdrop() -> None:
    """Emissive wall with a soft spot of light behind the lens."""
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 6.0, 0.0), rotation=(math.pi / 2, 0.0, 0.0))
    wall = bpy.context.object
    wall.scale = (30.0, 30.0, 1.0)
    material = bpy.data.materials.new("Backdrop")
    material.use_nodes = True
    tree = material.node_tree
    tree.nodes.clear()
    coords = tree.nodes.new("ShaderNodeTexCoord")
    mapping = tree.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (7.5, 7.5, 1.0)
    gradient = tree.nodes.new("ShaderNodeTexGradient")
    gradient.gradient_type = "QUADRATIC_SPHERE"
    strength = tree.nodes.new("ShaderNodeMath")
    strength.operation = "MULTIPLY_ADD"
    strength.inputs[1].default_value = 0.75
    strength.inputs[2].default_value = 0.02
    emission = tree.nodes.new("ShaderNodeEmission")
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(coords.outputs["Object"], mapping.inputs["Vector"])
    tree.links.new(mapping.outputs["Vector"], gradient.inputs["Vector"])
    tree.links.new(gradient.outputs["Fac"], strength.inputs[0])
    tree.links.new(strength.outputs["Value"], emission.inputs["Strength"])
    tree.links.new(emission.outputs["Emission"], output.inputs["Surface"])
    wall.data.materials.append(material)


def render_lens(params: FresnelParams, preset: GlassPreset, width: int, height: int) -> Image.Image:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    verts, faces = build_revolution_mesh(params)
    lens = add_lens_object(bpy, "FresnelLens", verts, faces, preset, preset.quality_noise.edge_bevel_m)
    lens.matrix_world = (
        Matrix.Translation((0.0, 0.0, params.radius))
        @ Matrix.Rotation(LENS_YAW, 4, "Z")
        @ Matrix.Rotation(math.pi / 2, 4, "X")
    )
    _add_bubbles(lens, params, preset)
    _add_floor()
    _add_backdrop()
    _add_area_light((-1.6, 2.4, 2.6), 130.0, (0.5, 0.5))
    _add_area_light((-2.6, -1.4, 1.8), 50.0, (0.5, 1.6))
    _add_area_light((2.6, -0.8, 1.6), 30.0, (0.3, 1.6))

    camera = bpy.data.cameras.new("Camera")
    camera.lens = 52.0
    camera_obj = bpy.data.objects.new("Camera", camera)
    _aim(camera_obj, (0.0, -2.45, 0.92), (0.0, 0.0, 0.42))

    scene = bpy.context.scene
    scene.camera = camera_obj
    scene.render.engine = "CYCLES"
    scene.cycles.samples = SAMPLES
    scene.cycles.use_denoising = True
    # Light crosses many glass surfaces before it reaches the floor.
    scene.cycles.max_bounces = 20
    scene.cycles.transmission_bounces = 20
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    with tempfile.TemporaryDirectory() as tmp:
        scene.render.filepath = str(Path(tmp) / "lens.png")
        bpy.ops.render.render(write_still=True)
        return Image.open(scene.render.filepath).convert("RGB")
