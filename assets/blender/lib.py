# SPDX-License-Identifier: Apache-2.0
"""Helpers shared by the scripted Blender scenes.

Scene scripts build everything from code with procedural materials, so a
location can be regenerated, tweaked, or re-rendered at another
resolution without a hand-edited .blend file.
"""

import argparse
import json
import math
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="rendered PNG path")
    ap.add_argument("--hotspots", help="hotspot JSON output path")
    ap.add_argument("--res", default="2560x1440")
    ap.add_argument("--samples", type=int, default=256)
    ap.add_argument("--save-blend", help="also save the generated .blend here")
    return ap.parse_args(argv)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Punchy"
    return scene


def setup_render(scene, args):
    w, h = (int(v) for v in args.res.split("x"))
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.resolution_percentage = 100
    scene.cycles.samples = args.samples
    # Debian's Blender lacks OpenImageDenoise; the paint pass hides noise.
    scene.cycles.use_denoising = False
    scene.cycles.sample_clamp_indirect = 4.0
    scene.cycles.max_bounces = 6
    scene.cycles.volume_bounces = 1
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_depth = "16"
    scene.render.filepath = args.out


# ---------------------------------------------------------------- materials

def _bsdf(mat):
    mat.use_nodes = True
    return mat.node_tree.nodes["Principled BSDF"]


def mat_basic(name, color, rough=0.5, metal=0.0, emit=None, strength=0.0):
    mat = bpy.data.materials.new(name)
    b = _bsdf(mat)
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    return mat


def mat_grimy(name, color, dirt, rough=(0.55, 0.8), scale=14.0, detail=4.0,
              band=(0.3, 0.85)):
    """Base color mixed toward a dirt color by noise; roughness follows."""
    mat = bpy.data.materials.new(name)
    b = _bsdf(mat)
    nt = mat.node_tree
    coord = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = detail
    nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = band[0]
    ramp.color_ramp.elements[1].position = band[1]
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (*dirt, 1)
    mix.inputs["B"].default_value = (*color, 1)
    nt.links.new(ramp.outputs["Color"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.inputs["To Min"].default_value = rough[1]
    rmap.inputs["To Max"].default_value = rough[0]
    nt.links.new(ramp.outputs["Color"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], b.inputs["Roughness"])
    return mat


def mat_emit(name, color, strength):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def mat_stripes(name, a, b, scale=12.0, rough=0.9):
    """Two-tone wave stripes, for carpet runners and hazard tape."""
    mat = bpy.data.materials.new(name)
    bs = _bsdf(mat)
    nt = mat.node_tree
    coord = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.inputs["Scale"].default_value = scale
    wave.inputs["Distortion"].default_value = 1.5
    nt.links.new(coord.outputs["Object"], wave.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (*a, 1)
    mix.inputs["B"].default_value = (*b, 1)
    nt.links.new(wave.outputs["Fac"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = rough
    return mat


# ---------------------------------------------------------------- geometry

def box(name, loc, size, mat=None, bevel=0.0, segments=3, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    ob = bpy.context.object
    ob.name = name
    ob.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        mod = ob.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = segments
        mod.limit_method = "NONE"
    if mat:
        ob.data.materials.append(mat)
    return ob


def cylinder(name, loc, radius, depth, mat=None, rot=(0, 0, 0), verts=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius,
                                        depth=depth, location=loc, rotation=rot)
    ob = bpy.context.object
    ob.name = name
    if mat:
        ob.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return ob


def sphere(name, loc, scale, mat=None):
    bpy.ops.mesh.primitive_uv_sphere_add(location=loc, segments=32, ring_count=16)
    ob = bpy.context.object
    ob.name = name
    ob.scale = scale
    if mat:
        ob.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return ob


def cone(name, loc, r1, r2, depth, mat=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=r1, radius2=r2,
                                    depth=depth, location=loc, rotation=rot)
    ob = bpy.context.object
    ob.name = name
    if mat:
        ob.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return ob


def facing_rot(facing):
    """Z rotation that turns a box's local +Y toward the facing vector."""
    return math.atan2(facing[1], facing[0]) - math.pi / 2


def text_rot(facing):
    """Rotation for a text object readable from the facing direction."""
    return (math.radians(90), 0, math.atan2(facing[1], facing[0]) + math.pi / 2)


def text(name, body, loc, size, mat, rot=(math.radians(90), 0, 0),
         align="CENTER", extrude=0.0, font=None):
    bpy.ops.object.text_add(location=loc, rotation=rot)
    ob = bpy.context.object
    ob.name = name
    ob.data.body = body
    ob.data.size = size
    ob.data.align_x = align
    ob.data.align_y = "CENTER"
    ob.data.extrude = extrude
    if font:
        ob.data.font = bpy.data.fonts.load(font)
    ob.data.materials.append(mat)
    return ob


def area_light(name, loc, size, color, power, rot=(0, 0, 0), shape="RECTANGLE"):
    data = bpy.data.lights.new(name, "AREA")
    data.shape = shape
    if isinstance(size, tuple):
        data.size, data.size_y = size
    else:
        data.size = size
    data.color = color
    data.energy = power
    ob = bpy.data.objects.new(name, data)
    ob.location = loc
    ob.rotation_euler = rot
    bpy.context.collection.objects.link(ob)
    return ob


def point_light(name, loc, color, power, radius=0.05):
    data = bpy.data.lights.new(name, "POINT")
    data.color = color
    data.energy = power
    data.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, data)
    ob.location = loc
    bpy.context.collection.objects.link(ob)
    return ob


def camera(loc, look_at, lens=24.0):
    data = bpy.data.cameras.new("Camera")
    data.lens = lens
    ob = bpy.data.objects.new("Camera", data)
    ob.location = loc
    bpy.context.collection.objects.link(ob)
    direction = Vector(look_at) - Vector(loc)
    ob.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = ob
    return ob


def world(color=(0.01, 0.012, 0.02), strength=1.0, haze=0.0, haze_color=(1, 1, 1)):
    w = bpy.data.worlds.new("World")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes["Background"].inputs["Color"].default_value = (*color, 1)
    nt.nodes["Background"].inputs["Strength"].default_value = strength
    if haze:
        vol = nt.nodes.new("ShaderNodeVolumeScatter")
        vol.inputs["Density"].default_value = haze
        vol.inputs["Color"].default_value = (*haze_color, 1)
        nt.links.new(vol.outputs["Volume"], nt.nodes["World Output"].inputs["Volume"])
    return w


# ---------------------------------------------------------------- hotspots

HOTSPOTS = []
MARKERS = []


def hotspot(hid, center, size):
    """An invisible box whose screen-space bounds become a click region."""
    ob = box(f"hotspot_{hid}", center, size)
    ob.hide_render = True
    ob.display_type = "WIRE"
    HOTSPOTS.append((hid, ob))
    return ob


def marker(mid, loc):
    """A named point whose screen position the game can use for overlays."""
    MARKERS.append((mid, Vector(loc)))


def export_hotspots(scene, path):
    bpy.context.view_layer.update()  # objects made via bpy.data need this
    cam = scene.camera
    out = {"hotspots": {}, "markers": {}}
    for hid, ob in HOTSPOTS:
        pts = [world_to_camera_view(scene, cam, ob.matrix_world @ Vector(c))
               for c in ob.bound_box]
        xs = [min(max(p.x, 0.0), 1.0) for p in pts]
        ys = [min(max(1.0 - p.y, 0.0), 1.0) for p in pts]
        out["hotspots"][hid] = [round(min(xs), 4), round(min(ys), 4),
                                round(max(xs) - min(xs), 4),
                                round(max(ys) - min(ys), 4)]
    for mid, loc in MARKERS:
        p = world_to_camera_view(scene, cam, loc)
        out["markers"][mid] = [round(p.x, 4), round(1.0 - p.y, 4)]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
        f.write("\n")


def finish(scene, args):
    if args.hotspots:
        export_hotspots(scene, args.hotspots)
    if args.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=args.save_blend)
    bpy.ops.render.render(write_still=True)
