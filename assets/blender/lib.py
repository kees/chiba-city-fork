# SPDX-License-Identifier: Apache-2.0
"""Helpers shared by the scripted Blender scenes.

Scene scripts build everything from code with procedural materials, so a
location can be regenerated, tweaked, or re-rendered at another
resolution without a hand-edited .blend file.
"""

import argparse
import json
import math
import os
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
MARKERS = []
CHARACTERS = {}    # id -> (collection, rig)
BUILD_DIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                          "..", "..", "build"))


def hotspot(hid, center, size):
    """An invisible box whose screen-space bounds become a click region."""
    ob = box(f"hotspot_{hid}", center, size)
    ob.hide_render = True
    ob.display_type = "WIRE"
    HOTSPOTS.append((hid, lambda: [ob.matrix_world @ Vector(c) for c in ob.bound_box]))
    return ob


def marker(mid, loc):
    """A named point whose screen position the game can use for overlays."""
    MARKERS.append((mid, Vector(loc)))


def _mesh_points(objects):
    """World-space bounding-box corners of posed meshes."""
    deps = bpy.context.evaluated_depsgraph_get()
    pts = []
    for ob in objects:
        if ob.type != "MESH" or ob.hide_render:
            continue
        ev = ob.evaluated_get(deps)
        pts += [ev.matrix_world @ Vector(c) for c in ev.bound_box]
    return pts


def add_character(char_id, loc, facing=(0, -1), hotspot_id=None, hotspot_min_z=None):
    """Append a character built by tools/character.sh, standing at loc and
    facing the given direction. It renders as its own layer, so the game
    can show or hide it. Its hotspot follows its posed body, clipped below
    hotspot_min_z when furniture (a bar counter) hides the lower body."""
    path = os.path.join(BUILD_DIR, "characters", f"{char_id}.blend")
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.collections = [f"char_{char_id}"]
    coll = dst.collections[0]
    bpy.context.scene.collection.children.link(coll)
    rig = next(o for o in coll.objects if o.type == "ARMATURE")
    rig.location = loc
    rig.rotation_euler = (0, 0, math.atan2(facing[1], facing[0]) + math.pi / 2)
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
    return rig


def _screen_rect(scene, points):
    cam = scene.camera
    pts = [world_to_camera_view(scene, cam, p) for p in points]
    xs = [min(max(p.x, 0.0), 1.0) for p in pts]
    ys = [min(max(1.0 - p.y, 0.0), 1.0) for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _layer_pixels(scene, char_id, margin=0.04):
    """Pixel-aligned crop (x0, y0, x1, y1), top-left origin, for a layer."""
    w, h = scene.render.resolution_x, scene.render.resolution_y
    coll, _ = CHARACTERS[char_id]
    body = [o for o in coll.objects if not o.is_shadow_catcher]
    x0, y0, x1, y1 = _screen_rect(scene, _mesh_points(body))
    x0, y0 = max(x0 - margin, 0), max(y0 - margin, 0)
    x1, y1 = min(x1 + margin, 1), min(y1 + margin * 0.3, 1)   # room for shadow
    return (math.floor(x0 * w), math.floor(y0 * h), math.ceil(x1 * w), math.ceil(y1 * h))


def export_hotspots(scene, path):
    bpy.context.view_layer.update()  # objects made via bpy.data need this
    w, h = scene.render.resolution_x, scene.render.resolution_y
    out = {"hotspots": {}, "markers": {}, "layers": {}}
    for hid, points in HOTSPOTS:
        x0, y0, x1, y1 = _screen_rect(scene, points())
        out["hotspots"][hid] = [round(x0, 4), round(y0, 4),
                                round(x1 - x0, 4), round(y1 - y0, 4)]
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

TEXTURE_KEYWORDS = [
    (("asphalt", "road"), "asphalt_02", 0.35),
    (("carpet",), "dirty_carpet", 0.8),
    (("marble",), "marble_01", 0.5),
    (("tile",), "floor_tiles_02", 0.8),
    (("wood", "plank", "podium", "cart"), "dark_wooden_planks", 0.7),
    (("concrete", "deck", "pillar", "beam", "curb"), "concrete", 0.4),
    (("corrugated", "door", "shutter", "roller"), "corrugated_iron", 0.6),
    (("metal", "steel", "cabinet", "desk", "cart", "rack", "frame", "fixture"),
     "metal_plate", 0.8),
    (("wall", "plaster", "ceiling", "floor", "room", "back", "side"), "grey_plaster", 0.5),
]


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


def apply_textures(tex_dir):
    """Replace the surface of every textured-looking material with a
    photographed CC0 set, box-projected in object space, tinted by the
    material's original color so each scene keeps its palette."""
    for mat in bpy.data.materials:
        name = mat.name.lower()
        if name.startswith("human.") or not mat.use_nodes:
            continue
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None or bsdf.inputs["Emission Strength"].default_value > 0.0:
            continue
        pick = next(((tid, scale) for keys, tid, scale in TEXTURE_KEYWORDS
                     if any(k in name for k in keys)), None)
        if pick is None or not os.path.isdir(os.path.join(tex_dir, pick[0])):
            continue
        tid, scale = pick
        # Wet or polished surfaces keep their gloss: the photographed
        # roughness map is scaled down for them.
        rsock = bsdf.inputs["Roughness"]
        glossy = "wet" in name or "marble" in name or (
            not rsock.is_linked and rsock.default_value < 0.3)
        tint = _tint_of(nt, bsdf.inputs["Base Color"])
        lum = max(0.05, 0.2126 * tint[0] + 0.7152 * tint[1] + 0.0722 * tint[2])
        hue = tuple(min(1.0, c / lum * 0.5) for c in tint)
        coord = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (scale, scale, scale)
        nt.links.new(coord.outputs["Object"], mapping.inputs["Vector"])

        def image(kind, color):
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = bpy.data.images.load(os.path.join(tex_dir, tid, f"{kind}.jpg"),
                                             check_existing=True)
            tex.image.colorspace_settings.name = "sRGB" if color else "Non-Color"
            tex.projection = "BOX"
            tex.projection_blend = 0.25
            nt.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
            return tex
        diff = image("diff", True)
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 0.85
        mix.inputs["B"].default_value = (*hue, 1.0)
        nt.links.new(diff.outputs["Color"], mix.inputs["A"])
        for link in list(bsdf.inputs["Base Color"].links):
            nt.links.remove(link)
        nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
        rough = image("rough", False)
        for link in list(bsdf.inputs["Roughness"].links):
            nt.links.remove(link)
        if glossy:
            mul = nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            mul.inputs[1].default_value = 0.3
            nt.links.new(rough.outputs["Color"], mul.inputs[0])
            nt.links.new(mul.outputs["Value"], bsdf.inputs["Roughness"])
        else:
            nt.links.new(rough.outputs["Color"], bsdf.inputs["Roughness"])
        nor = image("nor", False)
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.8
        nt.links.new(nor.outputs["Color"], nmap.inputs["Color"])
        for link in list(bsdf.inputs["Normal"].links):
            nt.links.remove(link)
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])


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
        bpy.ops.render.render(write_still=True)
