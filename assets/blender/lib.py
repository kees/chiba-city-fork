# SPDX-License-Identifier: Apache-2.0
"""Helpers shared by the scripted Blender scenes.

Scene scripts build everything from code with procedural materials, so a
location can be regenerated, tweaked, or re-rendered at another
resolution without a hand-edited .blend file.
"""

import argparse
import contextlib
import fnmatch
import hashlib
import json
import math
import os
import random
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="rendered PNG path")
    ap.add_argument("--hotspots", help="hotspot JSON output path")
    ap.add_argument("--res", default="2560x1440")
    ap.add_argument("--samples", type=int, default=256)
    ap.add_argument("--save-blend", help="also save the generated .blend here")
    ap.add_argument("--no-render", action="store_true",
                    help="only export hotspot regions (fast iteration)")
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

HOTSPOTS = []      # (id, function returning world-space points)
HOTSPOT_THROUGH = {}  # id -> corners of the opening it is seen through
MARKERS = []
CHARACTERS = {}    # layer id -> (collection, rig, or a crowd's list of rigs)
BUILD_DIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                          "..", "..", "build"))


MIN_HOTSPOT = 0.012    # fraction of the frame; smaller cannot be clicked


def hotspot(hid, center, size):
    """An invisible box whose screen-space bounds become a click region."""
    ob = box(f"hotspot_{hid}", center, size)
    ob.hide_render = True
    ob.display_type = "WIRE"

    def points(n=9):
        # A grid through the whole box, so the part in view can be found
        # when the box runs out of frame or past the camera.
        lo = Vector([min(c[i] for c in ob.bound_box) for i in range(3)])
        hi = Vector([max(c[i] for c in ob.bound_box) for i in range(3)])
        steps = [k / (n - 1) for k in range(n)]
        return [ob.matrix_world @ Vector((lo.x + (hi.x - lo.x) * a, lo.y + (hi.y - lo.y) * b,
                                          lo.z + (hi.z - lo.z) * c))
                for a in steps for b in steps for c in steps]
    HOTSPOTS.append((hid, points))
    return ob


def marker(mid, loc):
    """A named point whose screen position the game can use for overlays."""
    MARKERS.append((mid, Vector(loc)))


def _mesh_points(objects):
    """World-space points of posed meshes: a sample of their deformed
    vertices. (Bounding-box corners overshoot badly once a body is turned
    or leaned: the tilted box projects far wider than the person in it.)"""
    deps = bpy.context.evaluated_depsgraph_get()
    pts = []
    for ob in objects:
        if ob.type != "MESH" or ob.hide_render:
            continue
        ev = ob.evaluated_get(deps)
        verts = ev.data.vertices
        step = max(1, len(verts) // 4000)
        mw = ev.matrix_world
        pts += [mw @ verts[i].co for i in range(0, len(verts), step)]
    return pts


def add_character(char_id, loc, facing=(0, -1), hotspot_id=None, hotspot_min_z=None,
                  lean=None, hotspot_through=None):
    """Append a character built by tools/character.sh, standing at loc and
    facing the given direction. It renders as its own layer, so the game
    can show or hide it. Its hotspot follows its posed body, clipped below
    hotspot_min_z when furniture (a bar counter) hides the lower body, and
    to the opening hotspot_through (its corners, world points) when the
    character is seen only through it (a window).
    lean=(degrees, (x, y)) tips the whole body about its feet toward that
    direction, for a shoulder against a wall: stand the feet about
    1.45 * sin(degrees) plus half the shoulder width out from the wall."""
    coll, rig = _append_character(char_id, bpy.context.scene.collection)
    rig.location = loc
    rig.rotation_euler = (0, 0, math.atan2(facing[1], facing[0]) + math.pi / 2)
    if lean:
        degrees, toward = lean
        d = Vector((toward[0], toward[1], 0)).normalized()
        tilt = Matrix.Rotation(math.radians(degrees), 4, Vector((0, 0, 1)).cross(d))
        bpy.context.view_layer.update()
        rig.matrix_world = (Matrix.Translation(Vector(loc)) @ tilt
                            @ Matrix.Translation(-Vector(loc)) @ rig.matrix_world)
    # Catches the character's shadow on the floor in its layer render.
    bpy.ops.mesh.primitive_plane_add(size=3.0, location=(loc[0], loc[1], 0.002))
    catcher = bpy.context.object
    catcher.name = f"{char_id}_shadow_catcher"
    catcher.is_shadow_catcher = True
    for c in catcher.users_collection:
        c.objects.unlink(catcher)
    coll.objects.link(catcher)
    CHARACTERS[char_id] = (coll, rig)
    def points():
        pts = _mesh_points([o for o in coll.objects if not o.is_shadow_catcher])
        if hotspot_min_z is not None:
            for p in pts:
                p.z = max(p.z, hotspot_min_z)
        return pts
    HOTSPOTS.append((hotspot_id or char_id, points))
    if hotspot_through:
        HOTSPOT_THROUGH[hotspot_id or char_id] = [Vector(p) for p in hotspot_through]
    return rig


def _append_character(char_id, parent):
    """Append a character's collection from build/characters/ under
    parent. Appending the same character again makes an independent copy
    (its names gain numeric suffixes). Returns (collection, rig)."""
    path = os.path.join(BUILD_DIR, "characters", f"{char_id}.blend")
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.collections = [f"char_{char_id}"]
    coll = dst.collections[0]
    parent.children.link(coll)
    rig = next(o for o in coll.objects if o.type == "ARMATURE")
    return coll, rig


# How far a seated body's hip joints rest above the seat.
HIP_OVER_SEAT = 0.09


def add_crowd(layer_id, placements, seated=False):
    """Extras rendered together as one layer, layer_id, which the game
    shows or hides as a whole (a floor of agents that empties at once).
    Each placement is (char_id, (x, y, z), facing); a character can be
    placed any number of times, each an independent copy. With seated, z
    is the seat's height, and each body drops until its hip joints rest
    HIP_OVER_SEAT above it, whatever its build. A crowd has no hotspot
    and no shadow catchers: it belongs behind furniture, which hides the
    floor around it."""
    crowd = bpy.data.collections.new(f"crowd_{layer_id}")
    bpy.context.scene.collection.children.link(crowd)
    rigs = []
    for char_id, loc, facing in placements:
        _, rig = _append_character(char_id, crowd)
        rig.location = loc
        rig.rotation_euler = (0, 0, math.atan2(facing[1], facing[0]) + math.pi / 2)
        if seated:
            bpy.context.view_layer.update()
            hip = rig.matrix_world @ rig.pose.bones["upperleg01.L"].head
            rig.location.z += loc[2] + HIP_OVER_SEAT - hip.z
        rigs.append(rig)
    CHARACTERS[layer_id] = (crowd, rigs)
    return rigs


def _screen_rect(scene, points, visible=False):
    """Screen bounds (x0, y0, x1, y1) of points, top-left origin. With
    visible, only points in front of the camera and inside the frame count
    (None when there are none); otherwise points are clamped to the frame."""
    cam = scene.camera
    pts = [world_to_camera_view(scene, cam, p) for p in points]
    if visible:
        pts = [p for p in pts if p.z > 0 and 0 <= p.x <= 1 and 0 <= p.y <= 1]
        if not pts:
            return None
    xs = [min(max(p.x, 0.0), 1.0) for p in pts]
    ys = [min(max(1.0 - p.y, 0.0), 1.0) for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _layer_pixels(scene, char_id, margin=0.04):
    """Pixel-aligned crop (x0, y0, x1, y1), top-left origin, for a layer:
    one character, or a crowd's bodies in their child collections."""
    w, h = scene.render.resolution_x, scene.render.resolution_y
    coll, _ = CHARACTERS[char_id]
    body = [o for o in coll.all_objects if not o.is_shadow_catcher]
    x0, y0, x1, y1 = _screen_rect(scene, _mesh_points(body))
    x0, y0 = max(x0 - margin, 0), max(y0 - margin, 0)
    x1, y1 = min(x1 + margin, 1), min(y1 + margin * 0.3, 1)   # room for shadow
    return (math.floor(x0 * w), math.floor(y0 * h), math.ceil(x1 * w), math.ceil(y1 * h))


def export_hotspots(scene, path):
    bpy.context.view_layer.update()  # objects made via bpy.data need this
    w, h = scene.render.resolution_x, scene.render.resolution_y
    out = {"hotspots": {}, "markers": {}, "layers": {}}
    hidden = []
    for hid, points in HOTSPOTS:
        rect = _screen_rect(scene, points(), visible=True)
        if rect is not None and hid in HOTSPOT_THROUGH:
            # Seen only through an opening: keep the part inside it.
            o = _screen_rect(scene, HOTSPOT_THROUGH[hid], visible=True)
            rect = None if o is None else (max(rect[0], o[0]), max(rect[1], o[1]),
                                           min(rect[2], o[2]), min(rect[3], o[3]))
            if rect is not None and (rect[2] <= rect[0] or rect[3] <= rect[1]):
                rect = None
        # The same minimum tools/simulate.py holds clickable hotspots to.
        if rect is None or min(rect[2] - rect[0], rect[3] - rect[1]) < MIN_HOTSPOT:
            hidden.append(hid)
            continue
        x0, y0, x1, y1 = rect
        out["hotspots"][hid] = [round(x0, 4), round(y0, 4),
                                round(x1 - x0, 4), round(y1 - y0, 4)]
    if hidden:
        raise RuntimeError(f"hotspots out of the camera's view: {', '.join(hidden)}")
    for mid, loc in MARKERS:
        p = world_to_camera_view(scene, scene.camera, loc)
        out["markers"][mid] = [round(p.x, 4), round(1.0 - p.y, 4)]
    for cid in CHARACTERS:
        x0, y0, x1, y1 = _layer_pixels(scene, cid)
        out["layers"][cid] = [round(x0 / w, 5), round(y0 / h, 5),
                              round((x1 - x0) / w, 5), round((y1 - y0) / h, 5)]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
        f.write("\n")


def _render_layers(scene, args):
    """Render the clean background, then each character alone with the
    environment as a lit holdout. Layer files: <out stem>.<id>.png, with a
    .json sidecar giving the crop in pixels and the full frame size."""
    vl = bpy.context.view_layer
    char_colls = {c.name for c, _ in CHARACTERS.values()}
    env = bpy.data.collections.new("env")
    scene.collection.children.link(env)
    for ob in list(scene.collection.objects):
        scene.collection.objects.unlink(ob)
        env.objects.link(ob)
    lcs = {lc.name: lc for lc in vl.layer_collection.children}

    for name in char_colls:
        lcs[name].exclude = True
    bpy.ops.render.render(write_still=True)

    # Haze would fill the whole transparent layer, so drop it for layers.
    world_out = scene.world.node_tree.nodes["World Output"]
    for link in list(world_out.inputs["Volume"].links):
        scene.world.node_tree.links.remove(link)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    lcs["env"].holdout = True
    stem = os.path.splitext(args.out)[0]
    w, h = scene.render.resolution_x, scene.render.resolution_y
    for cid, (coll, _) in CHARACTERS.items():
        for name in char_colls:
            lcs[name].exclude = name != coll.name
        x0, y0, x1, y1 = _layer_pixels(scene, cid)
        scene.render.use_border = True
        scene.render.use_crop_to_border = True
        scene.render.border_min_x, scene.render.border_max_x = x0 / w, x1 / w
        scene.render.border_min_y, scene.render.border_max_y = 1 - y1 / h, 1 - y0 / h
        scene.render.filepath = f"{stem}.{cid}.png"
        bpy.ops.render.render(write_still=True)
        with open(f"{stem}.{cid}.json", "w", encoding="utf-8") as f:
            json.dump({"frame": [w, h], "crop": [x0, y0, x1, y1]}, f)
            f.write("\n")


# ---------------------------------------------------------------- render looks
# Alternative looks for the gallery (tools/gallery.sh), chosen by
# environment variables so normal builds are untouched:
#   CHIBA_TEXTURES=dir   photographed CC0 textures (tools/fetch_textures.py)
#                        on materials, by keyword in the material name
#   CHIBA_COMPOSITE=1    one image with the characters in it, no layers

# What every material becomes in the textured look. Patterns match
# "scene:material" (fnmatch), first match wins, so a scene can override a
# name other scenes share. A spec either names a Poly Haven set
# (tools/fetch_textures.py fetches every set named here) or asks for a
# procedural finish:
#   set     photographed CC0 set, mapped at its real-world size
#   desat   how far to gray the photo before tinting it with the
#           material's own color (for sets with a strong color)
#   bump    height (or normal) strength, default 1
#   mode    "full" replaces color, roughness, and relief; "finish" keeps
#           the color and takes only roughness and relief (chrome, copper)
#   scale   multiplier on the true scale
#   micro   procedural surface for what no photo set covers: "matte"
#           (painted or plastic), "gloss" (lacquer, ceramic), "paper"
#   skip    leave alone: ink, text, glass, screens, photos, liquids
SURFACES = [
    # Scene-specific meanings of shared names.
    ("auction:wall", {"set": "white_plaster_02"}),
    ("auction:chair", {"set": "poly_wool_herringbone", "desat": 1.0, "scale": 2.0}),
    ("auction:plinth", {"micro": "matte"}),
    ("clinic:wall", {"set": "white_plaster_02"}),
    ("clinic:tile", {"set": "floor_tiles_08", "desat": 0.8}),
    ("clinic:chair", {"set": "leather_white"}),
    # Corporate interiors: clean painted drywall, which no photo set has.
    ("callcenter:wall", {"micro": "matte"}),
    ("datacenter:lobby_wall", {"micro": "matte"}),
    ("callcenter:chair", {"set": "jersey_melange", "desat": 1.0, "scale": 2.0}),
    ("callcenter:chair_frame", {"micro": "gloss"}),
    ("kcf:wall", {"micro": "matte"}),
    ("kcf:floor", {"set": "rubber_tiles", "desat": 1.0}),
    ("pachinko:wall", {"set": "beige_wall_002", "desat": 1.0}),
    ("karaoke:wall", {"set": "decrepit_wallpaper", "desat": 0.8}),
    ("karaoke:floor", {"set": "wood_floor", "desat": 0.3}),
    ("karaoke:bar_top", {"set": "wood_table_001", "desat": 0.3}),
    ("karaoke:bar", {"set": "wooden_panels", "desat": 0.3}),
    ("faraday:floor", {"set": "worn_tile_floor", "desat": 0.6}),
    ("faraday:wood", {"set": "wood_table", "desat": 0.3}),
    ("faraday:door", {"set": "rusty_painted_metal", "desat": 0.5}),
    ("depot:desk", {"set": "wood_table_001", "desat": 0.3}),
    ("harbor:c_*", {"set": "rusty_corrugated_iron", "desat": 0.7, "scale": 0.5}),
    ("harbor:paint", {"skip": True}),
    # Things that are not surfaces: ink, glass, screens, photos, liquids.
    ("*:*ink*", {"skip": True}),
    ("*:*text*", {"skip": True}),
    ("*:*glass*", {"skip": True}),
    ("*:*window_0*", {"skip": True}),
    ("*:pod_window*", {"skip": True}),
    ("*:*photo*", {"skip": True}),
    ("*:broth", {"skip": True}),
    ("*:chalk", {"skip": True}),
    ("*:st_off", {"skip": True}),
    ("*:fluor_dead", {"skip": True}),
    ("*:plate_*", {"skip": True}),
    # Floors and grounds.
    ("*:carpet", {"set": "dirty_carpet"}),
    ("*:marble", {"set": "marble_01"}),
    ("*:tile", {"set": "floor_tiles_02"}),
    ("*:wet_asphalt", {"set": "asphalt_02"}),
    ("*:wet_concrete", {"set": "hangar_concrete_floor", "desat": 1.0}),
    ("*:concrete", {"set": "concrete_wall_008", "desat": 0.8}),
    ("*:office_floor", {"set": "garage_floor", "desat": 0.6}),
    ("*:lobby_floor", {"set": "terrazzo_tiles", "desat": 0.7}),
    ("*:booth_floor", {"set": "rubber_tiles", "desat": 1.0}),
    ("*:floor", {"set": "concrete_floor_worn_001", "desat": 0.8}),
    # Walls and ceilings.
    ("*:copper_mesh*", {"set": "rusty_metal_grid", "mode": "finish", "scale": 3.0}),
    ("*:ceiling", {"set": "ceiling_interior", "desat": 1.0}),
    ("*:far_wall", {"set": "concrete_wall_008", "desat": 0.8}),
    ("*:warehouse_wall", {"set": "concrete_wall_006", "desat": 0.8}),
    ("*:storage_back", {"set": "plastered_wall_05", "desat": 1.0}),
    ("*:office_wall", {"set": "plastered_wall_04", "desat": 1.0}),
    ("*:lobby_wall", {"set": "white_plaster_02"}),
    ("*:wall_dark", {"set": "plastered_wall_04", "desat": 1.0}),
    ("*:wall", {"set": "beige_wall_001", "desat": 1.0}),
    ("*:board", {"set": "painted_concrete_02", "desat": 1.0}),
    # Metal.
    ("*:roller_door", {"set": "worn_shutter", "desat": 0.5}),
    ("*:door", {"set": "blue_metal_plate", "desat": 1.0}),
    ("*:chrome", {"set": "metal_plate_02", "mode": "finish", "bump": 0.2}),
    ("*:copper", {"set": "metal_plate_02", "mode": "finish", "bump": 0.3}),
    ("*:kettle", {"set": "metal_plate_02", "mode": "finish", "bump": 0.2}),
    ("*:tray", {"set": "metal_plate_02", "mode": "finish", "bump": 0.3}),
    ("*:steel", {"set": "metal_plate_02", "desat": 1.0}),
    ("*:cabin", {"set": "rusty_painted_metal", "desat": 0.4}),
    ("*:forklift", {"set": "rusty_painted_metal", "desat": 0.7}),
    ("*:*metal*", {"set": "blue_metal_plate", "desat": 1.0}),
    ("*:*frame*", {"set": "blue_metal_plate", "desat": 1.0}),
    ("*:rack", {"set": "blue_metal_plate", "desat": 1.0}),
    ("*:trim", {"set": "blue_metal_plate", "desat": 1.0}),
    ("*:shelf", {"set": "blue_metal_plate", "desat": 1.0}),
    ("*:kiosk", {"set": "blue_metal_plate", "desat": 1.0}),
    ("*:vend", {"set": "blue_metal_plate", "desat": 1.0}),
    ("*:gate_arm", {"set": "blue_metal_plate", "desat": 1.0}),
    # Wood.
    ("*:podium_wood", {"set": "wood_table_001", "desat": 0.3}),
    ("*:cart_wood_dark", {"set": "worn_planks", "desat": 0.5}),
    ("*:cart_wood", {"set": "wood_table_worn", "desat": 0.4}),
    # Fabric and leather.
    ("*:curtain", {"set": "crepe_georgette", "desat": 1.0}),
    ("*:noren", {"set": "cotton_jersey", "desat": 1.0, "scale": 2.0}),
    ("*:divider", {"set": "jersey_melange", "desat": 1.0}),
    ("*:binder", {"set": "book_pattern", "desat": 0.8}),
    ("*:leather", {"set": "fabric_leather_01", "desat": 0.6}),
    ("*:stool_seat*", {"set": "leather_red_03", "desat": 1.0}),
    ("*:seat", {"set": "leather_red_03", "desat": 1.0}),
    ("*:stool", {"set": "fabric_leather_01", "desat": 1.0}),
    ("*:vip_pad", {"set": "fabric_leather_02", "desat": 1.0}),
    ("*:bench", {"set": "fabric_leather_02", "desat": 1.0}),
    # No photographed set: plastic, lacquer, ceramic, paper.
    ("*:cabinet", {"micro": "gloss"}),
    ("*:bowl", {"micro": "gloss"}),
    ("*:can_*", {"micro": "gloss"}),
    ("*:dog", {"micro": "gloss"}),
    ("*:robot", {"micro": "gloss"}),
    ("*:pod", {"micro": "gloss"}),
    ("*:paper", {"micro": "paper"}),
    ("*:forms_*", {"micro": "paper"}),
    ("*:tag", {"micro": "paper"}),
    ("*:poster", {"micro": "paper"}),
    ("*:sign_board", {"micro": "paper"}),
    ("*:*", {"micro": "matte"}),
]


def scene_name():
    """The location script being run (the first --python argument)."""
    argv = sys.argv
    for i, a in enumerate(argv[:-1]):
        if a == "--python":
            return os.path.splitext(os.path.basename(argv[i + 1]))[0]
    return ""


def surface_for(scene, material):
    key = f"{scene}:{material.lower()}"
    return next((spec for pat, spec in SURFACES if fnmatch.fnmatchcase(key, pat)), {})


def _tint_of(nt, sock):
    """A representative color for a Base Color input: its value, or the
    average of the color inputs feeding it."""
    if not sock.is_linked:
        return tuple(sock.default_value)[:3]
    node = sock.links[0].from_node
    cols = [tuple(i.default_value)[:3] for i in node.inputs
            if i.type == "RGBA" and not i.is_linked]
    if not cols:
        return (0.5, 0.5, 0.5)
    return tuple(sum(c[k] for c in cols) / len(cols) for k in range(3))


def _object_mapping(nt, scale):
    """Object-space coordinates at `scale` repeats per meter, offset by a
    per-object random amount so copies of one material do not share a
    pattern."""
    coord = nt.nodes.new("ShaderNodeTexCoord")
    info = nt.nodes.new("ShaderNodeObjectInfo")
    offset = nt.nodes.new("ShaderNodeVectorMath")
    offset.operation = "SCALE"
    nt.links.new(info.outputs["Random"], offset.inputs["Scale"])
    offset.inputs[0].default_value = (13.7, 7.3, 3.1)
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(coord.outputs["Object"], mapping.inputs["Vector"])
    nt.links.new(offset.outputs["Vector"], mapping.inputs["Location"])
    return mapping


def _relink(nt, sock, out):
    for link in list(sock.links):
        nt.links.remove(link)
    nt.links.new(out, sock)


def _base_source(nt, sock):
    """What feeds a socket now: (linked output or None, default value)."""
    return (sock.links[0].from_socket if sock.is_linked else None,
            tuple(sock.default_value))


MICRO = {   # bump scale (per m), bump strength, roughness swing, value swing
    "matte": (220.0, 0.08, 0.12, 0.08),
    "gloss": (160.0, 0.035, 0.06, 0.04),
    "paper": (70.0, 0.18, 0.10, 0.10),
}


def _micro(nt, bsdf, kind):
    """A procedural surface for what no photo set covers: fine relief,
    smudged roughness, and a slight unevenness of value."""
    scale, strength, rswing, vswing = MICRO[kind]
    mapping = _object_mapping(nt, 1.0)
    fine = nt.nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = scale
    fine.inputs["Detail"].default_value = 6.0
    nt.links.new(mapping.outputs["Vector"], fine.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(fine.outputs["Fac"], bump.inputs["Height"])
    _relink(nt, bsdf.inputs["Normal"], bump.outputs["Normal"])
    smudge = nt.nodes.new("ShaderNodeTexNoise")
    smudge.inputs["Scale"].default_value = 3.5
    smudge.inputs["Detail"].default_value = 3.0
    nt.links.new(mapping.outputs["Vector"], smudge.inputs["Vector"])
    rsock = bsdf.inputs["Roughness"]
    if not rsock.is_linked:
        r0 = rsock.default_value
        rmap = nt.nodes.new("ShaderNodeMapRange")
        rmap.inputs["To Min"].default_value = max(0.02, r0 - rswing)
        rmap.inputs["To Max"].default_value = min(1.0, r0 + rswing)
        nt.links.new(smudge.outputs["Fac"], rmap.inputs["Value"])
        _relink(nt, rsock, rmap.outputs["Result"])
    src, value = _base_source(nt, bsdf.inputs["Base Color"])
    vmap = nt.nodes.new("ShaderNodeMapRange")
    vmap.inputs["To Min"].default_value = 1.0 - vswing
    vmap.inputs["To Max"].default_value = 1.0 + vswing * 0.5
    nt.links.new(smudge.outputs["Fac"], vmap.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    if src:
        nt.links.new(src, mix.inputs["A"])
    else:
        mix.inputs["A"].default_value = value
    nt.links.new(vmap.outputs["Result"], mix.inputs["B"])
    _relink(nt, bsdf.inputs["Base Color"], mix.outputs["Result"])


def _photo(nt, bsdf, folder, spec, name):
    """A photographed set, box-projected in object space at true scale,
    grayed by `desat` and tinted so the material keeps its value and hue."""
    info = json.load(open(os.path.join(folder, "info.json")))
    dims = info.get("dimensions_mm") or [2000, 2000]
    scale = 1000.0 / max(1.0, float(dims[0])) * spec.get("scale", 1.0)
    mapping = _object_mapping(nt, scale)

    def image(kind, color):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(os.path.join(folder, f"{kind}.jpg"),
                                         check_existing=True)
        tex.image.colorspace_settings.name = "sRGB" if color else "Non-Color"
        tex.projection = "BOX"
        tex.projection_blend = 0.25
        nt.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
        return tex

    rsock = bsdf.inputs["Roughness"]
    r0 = 0.6 if rsock.is_linked else rsock.default_value
    if spec.get("mode", "full") == "full":
        tint = _tint_of(nt, bsdf.inputs["Base Color"])
        mean = max(0.02, info.get("mean", 0.3))
        gain = tuple(min(6.0, c / mean) for c in tint)
        diff = image("diff", True)
        hs = nt.nodes.new("ShaderNodeHueSaturation")
        hs.inputs["Saturation"].default_value = 1.0 - spec.get("desat", 0.0)
        nt.links.new(diff.outputs["Color"], hs.inputs["Color"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs["B"].default_value = (*gain, 1.0)
        nt.links.new(hs.outputs["Color"], mix.inputs["A"])
        _relink(nt, bsdf.inputs["Base Color"], mix.outputs["Result"])
    # Roughness from the photo, scaled toward the material's own gloss:
    # wet and polished surfaces stay glossy, matte ones keep the photo's.
    rough = image("rough", False)
    k = 0.3 if "wet" in name else (r0 / 0.55 if r0 < 0.45 else 1.0)
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.use_clamp = True
    mul.inputs[1].default_value = k
    nt.links.new(rough.outputs["Color"], mul.inputs[0])
    _relink(nt, rsock, mul.outputs["Value"])
    # Relief from the height map through a Bump node, which is right for
    # box projection (tangent-space normal maps assume UVs); the normal
    # map stands in when a set has no height map.
    strength = spec.get("bump", 1.0)
    if os.path.exists(os.path.join(folder, "disp.jpg")):
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = min(1.0, 0.6 * strength)
        bump.inputs["Distance"].default_value = 0.01
        nt.links.new(image("disp", False).outputs["Color"], bump.inputs["Height"])
        _relink(nt, bsdf.inputs["Normal"], bump.outputs["Normal"])
    else:
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.8 * strength
        nt.links.new(image("nor", False).outputs["Color"], nmap.inputs["Color"])
        _relink(nt, bsdf.inputs["Normal"], nmap.outputs["Normal"])


def apply_textures(tex_dir):
    """Give every material its SURFACES treatment: a photographed CC0
    set or a procedural finish, so no surface renders perfectly flat."""
    scene = scene_name()
    people = {s.material for coll, _ in CHARACTERS.values()
              for o in coll.all_objects for s in o.material_slots if s.material}
    for mat in list(bpy.data.materials):
        if (mat in people or mat.name.lower().startswith("human.") or not mat.use_nodes
                or not mat.users):
            continue
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None or bsdf.inputs["Emission Strength"].default_value > 0.0:
            continue
        spec = surface_for(scene, mat.name)
        if spec.get("skip"):
            continue
        if "set" in spec:
            folder = os.path.join(tex_dir, spec["set"])
            if os.path.exists(os.path.join(folder, "info.json")):
                _photo(nt, bsdf, folder, spec, mat.name.lower())
                continue
            print(f"textures: {spec['set']} missing, {mat.name} gets a matte finish")
        _micro(nt, bsdf, spec.get("micro", "matte"))


# ---------------------------------------------------------------- variation

def _rng(seed):
    return random.Random(int(hashlib.sha256(seed.encode()).hexdigest()[:12], 16))


@contextlib.contextmanager
def prop(seed, move=0.03, turn=5.0, tilt=0.0, lift=0.0, hang=None):
    """Place a movable object a little off true: every object created
    inside the block moves together as one rigid piece, turned up to
    `turn` degrees about its base, shifted up to `move` m sideways, and
    tipped up to `tilt` degrees. A hanging thing (a tag, a framed photo)
    gives `hang`, the axis it faces along ("X" or "Y"), and swings up to
    `tilt` degrees in its own plane about its top edge instead.
    Deterministic per `seed`, so renders repeat. For chairs, stools,
    bowls, papers, stacked crates, and hung frames; fixed fittings
    (racks, pods, counters) stay square."""
    before = set(bpy.data.objects)
    yield
    made = [o for o in bpy.data.objects if o not in before and o.type != "CAMERA"]
    if not made:
        return
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in made for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    pivot = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z if hang else lo.z))
    r = _rng(seed)
    if hang:
        rot = Matrix.Rotation(math.radians(r.uniform(-tilt, tilt)), 4, hang)
    else:
        rot = (Matrix.Rotation(math.radians(r.uniform(-turn, turn)), 4, "Z")
               @ Matrix.Rotation(math.radians(r.uniform(-tilt, tilt)), 4, "X")
               @ Matrix.Rotation(math.radians(r.uniform(-tilt, tilt)), 4, "Y"))
    shift = Vector((r.uniform(-move, move), r.uniform(-move, move), r.uniform(0, lift)))
    xf = Matrix.Translation(pivot + shift) @ rot @ Matrix.Translation(-pivot)
    for o in made:
        if o.parent is None or o.parent not in made:
            o.matrix_world = xf @ o.matrix_world


def finish(scene, args):
    if args.hotspots:
        export_hotspots(scene, args.hotspots)
    if args.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=args.save_blend)
    if args.no_render:
        return
    if os.environ.get("CHIBA_TEXTURES"):
        apply_textures(os.environ["CHIBA_TEXTURES"])
    if CHARACTERS and not os.environ.get("CHIBA_COMPOSITE"):
        _render_layers(scene, args)
    else:
        # Shadow catchers serve the layered renders; in one composite
        # image they would show as dark squares under each character.
        # (Lights report is_shadow_catcher too, hence the type check.)
        for ob in bpy.data.objects:
            if ob.type == "MESH" and ob.is_shadow_catcher:
                ob.hide_render = True
        bpy.ops.render.render(write_still=True)
