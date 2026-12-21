# SPDX-License-Identifier: Apache-2.0
"""Build a character from assets/characters/<id>.json with MPFB.

Outputs:
  --blend PATH     the posed character in a collection named "char_<id>",
                   for location scenes to append (see lib.add_character)
  --portrait PATH  a head-and-shoulders render for dialog (paint it after)

Needs the MPFB extension and CC0 MakeHuman assets from tools/fetch_mpfb.sh,
so run Blender with BLENDER_USER_RESOURCES=cache/blender and without
--factory-startup (tools/character.sh does this).

Spec format: see design/characters.md.
"""

import argparse
import importlib
import json
import math
import os
import sys

import bpy
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402


def mpfb(module, name):
    """MPFB lives at an unpredictable package path; find it by suffix."""
    for mod in list(sys.modules):
        if mod.endswith(module):
            return getattr(importlib.import_module(mod), name)
    raise RuntimeError(f"MPFB not loaded ({module}); run tools/fetch_mpfb.sh "
                       "and use BLENDER_USER_RESOURCES=cache/blender")


HUMAN_DEFAULTS = {
    "phenotype": {"gender": 0.5, "age": 0.5, "muscle": 0.5, "weight": 0.5,
                  "proportions": 0.5, "height": 0.5, "cupsize": 0.5,
                  "firmness": 0.5,
                  "race": {"asian": 0.34, "caucasian": 0.33, "african": 0.33}},
    "rig": "default", "eyes": "low-poly.mhclo", "eyebrows": "eyebrow001.mhclo",
    "eyelashes": "eyelashes01.mhclo", "teeth": "teeth_base.mhclo",
    "tongue": "", "hair": "", "proxy": "", "targets": [], "clothes": [],
    "skin_mhmat": "", "skin_material_type": "MAKESKIN",
    "eyes_material_type": "MAKESKIN", "skin_material_settings": {},
    "eyes_material_settings": {}, "expressions": [],
}


def build(spec, char_id):
    HumanService = mpfb("mpfb.services.humanservice", "HumanService")
    AnimationService = mpfb("mpfb.services.animationservice", "AnimationService")
    AssetService = mpfb("mpfb.services.assetservice", "AssetService")

    info = json.loads(json.dumps(HUMAN_DEFAULTS))
    for key, value in spec["human"].items():
        if key == "phenotype":
            info["phenotype"].update(value)
        else:
            info[key] = value
    settings = HumanService.get_default_deserialization_settings()
    settings["subdiv_levels"] = spec.get("subdiv", 1)
    body = HumanService.deserialize_from_dict(info, settings)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")

    if spec.get("pose"):
        bvh = AssetService.find_asset_absolute_path(spec["pose"] + ".bvh",
                                                    asset_subdir="poses")
        if bvh is None:
            raise RuntimeError(f"pose not found: {spec['pose']}")
        AnimationService.import_bvh_file_as_pose(rig, bvh)
    for bone, degrees in spec.get("bones", {}).items():
        pb = rig.pose.bones[bone]
        pb.rotation_mode = "XYZ"
        extra = Euler([math.radians(d) for d in degrees], "XYZ")
        pb.rotation_euler = (Euler(pb.rotation_euler) .to_matrix()
                             @ extra.to_matrix()).to_euler("XYZ")
    bpy.context.view_layer.update()
    # "aim": point bones along directions in the body's own space (x to
    # the character's left, -y forward, z up), parents first, by the
    # smallest rotation from where the pose left them. For poses no BVH
    # has, such as crossed arms: {"upperarm01.L": [0.1, -0.5, -0.86]}.
    for bone, direction in spec.get("aim", {}).items():
        pb = rig.pose.bones[bone]
        m = pb.matrix.copy()
        turn = m.to_3x3().col[1].normalized().rotation_difference(
            Vector(direction).normalized())
        pb.matrix = (Matrix.Translation(m.translation) @ turn.to_matrix().to_4x4()
                     @ Matrix.Translation(-m.translation) @ m)
        bpy.context.view_layer.update()

    for key, tint in spec.get("tint", {}).items():
        tint_materials(key, tint)
    if spec.get("skin"):
        set_skin_inputs(body, spec["skin"])
    wet_eyes(info["eyes"], spec.get("eye_color", "brownlight"))
    if spec.get("face"):
        # ARKit face unit weights from the faceunits01 pack, e.g.
        # {"browInnerUp": 0.3, "mouthSmileLeft": 0.2}.
        FaceService = mpfb("mpfb.services.faceservice", "FaceService")
        if not FaceService.is_faceunits01_installed(force_recheck=True):
            raise RuntimeError("faceunits01 is not installed; run tools/fetch_mpfb.sh")
        FaceService.set_expression(body, spec["face"])
        FaceService.interpolate_targets(body)

    coll = bpy.data.collections.new(f"char_{char_id}")
    bpy.context.scene.collection.children.link(coll)
    for ob in list(bpy.data.objects):
        for c in ob.users_collection:
            c.objects.unlink(ob)
        coll.objects.link(ob)
    rig["chiba_character"] = char_id
    return body, rig


def set_skin_inputs(body, values):
    """Set inputs on MPFB's skin node group, e.g. Brightness, Contrast,
    colorMixIn (RGB), colorMixInStrength, Roughness, SSS strength."""
    mat = body.active_material
    group = next((n for n in mat.node_tree.nodes if n.type == "GROUP"), None)
    if group is None:
        raise RuntimeError("skin settings need an MPFB skin node group "
                           "(skin_material_type ENHANCED_SSS)")
    for name, value in values.items():
        sock = group.inputs.get(name)
        if sock is None:
            raise RuntimeError(f"skin group has no input {name!r}; it has "
                               f"{[i.name for i in group.inputs]}")
        sock.default_value = (*value, 1.0) if isinstance(value, list) else value


def wet_eyes(eyes_proxy, color):
    """Give the eyes a chosen iris texture and a glossy cornea.

    MPFB's default eye material is matte brown, which reads as solid black
    at portrait scale. A clear coat adds the wet highlight that makes eyes
    look alive; the iris texture is one of MPFB's eyes/materials/*_eye.png
    (blue, bluegreen, brown, brownlight, deepblue, green, grey, ice,
    lightblue)."""
    AssetService = mpfb("mpfb.services.assetservice", "AssetService")
    stem = os.path.splitext(eyes_proxy)[0]
    mat = bpy.data.materials.get(f"Human.{stem}")
    if mat is None or not mat.use_nodes:
        raise RuntimeError(f"no eye material for {eyes_proxy}")
    image = AssetService.find_asset_absolute_path(f"{color}_eye.png",
                                                  asset_subdir="eyes/materials")
    if image is None:
        raise RuntimeError(f"eye color not found: {color}")
    for node in mat.node_tree.nodes:
        if node.type == "TEX_IMAGE":
            node.image = bpy.data.images.load(image, check_existing=True)
        elif node.type == "BSDF_PRINCIPLED":
            node.inputs["Roughness"].default_value = 0.4
            node.inputs["Coat Weight"].default_value = 1.0
            node.inputs["Coat Roughness"].default_value = 0.03
            node.inputs["Coat IOR"].default_value = 1.38


def tint_materials(key, tint):
    """Multiply the base color of materials whose name contains key."""
    for mat in bpy.data.materials:
        if key not in mat.name or not mat.use_nodes:
            continue
        nt = mat.node_tree
        for node in nt.nodes:
            if node.type != "BSDF_PRINCIPLED":
                continue
            sock = node.inputs["Base Color"]
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs["B"].default_value = (*tint, 1.0)
            if sock.is_linked:
                src = sock.links[0].from_socket
                nt.links.remove(sock.links[0])
                nt.links.new(src, mix.inputs["A"])
            else:
                mix.inputs["A"].default_value = sock.default_value
            nt.links.new(mix.outputs["Result"], sock)


def head_frame(rig):
    """World positions of the head center and the direction the face points."""
    head = rig.pose.bones["head"]
    m = rig.matrix_world @ head.matrix
    center = rig.matrix_world @ ((head.head + head.tail) / 2)
    # MPFB characters face -Y in rest pose; follow the head's rotation.
    forward = (m.to_3x3() @ Vector((0, 0, 1)))
    forward.z = 0
    if forward.length < 0.1:
        forward = Vector((0, -1, 0))
    forward.normalize()
    if forward.dot(Vector((0, -1, 0))) < 0:
        forward = -forward
    return center, forward


def portrait(spec, rig, out, res):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Punchy"
    w, h = (int(v) for v in res.split("x"))
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.cycles.samples = 192
    scene.cycles.use_denoising = False
    scene.render.image_settings.color_depth = "16"
    scene.render.filepath = out

    p = spec.get("portrait", {})
    center, fwd = head_frame(rig)
    side = fwd.cross(Vector((0, 0, 1)))
    turn = p.get("turn", 0.35)                     # three-quarter view
    # Aim below the eyes so the face sits in the upper part of the frame.
    look = center + Vector((0, 0, -0.13))
    cam_pos = look + (fwd + side * turn).normalized() * p.get("distance", 1.0) \
        + Vector((0, 0, 0.06))
    lib.camera(tuple(cam_pos), tuple(look), lens=p.get("lens", 70))

    # A soft warm key from above and a little to one side, a fill from the
    # other that keeps the far cheek readable, and two colored rims for neon
    # edges. The key sits close to the lens axis so the whole face is lit,
    # whichever way the head turns; strong rims would flood clothes and hair.
    key = tuple(p.get("key", (1.0, 0.85, 0.7)))
    rim = tuple(p.get("rim", (0.3, 0.85, 1.0)))
    rim2 = tuple(p.get("rim2", (1.0, 0.2, 0.55)))
    fill = tuple(p.get("fill", (0.5, 0.3, 0.8)))
    kpos = center + (fwd - side * 0.9).normalized() * 1.3 + Vector((0, 0, 0.5))
    rpos = center + (-fwd + side * 0.7).normalized() * 0.9 + Vector((0, 0, 0.25))
    r2pos = center + (-fwd - side * 1.0).normalized() * 0.9 + Vector((0, 0, -0.05))
    fpos = center + (fwd + side * 1.0).normalized() * 1.4 + Vector((0, 0, -0.1))
    # A small, weak light just above the lens puts a highlight in the eyes.
    cpos = cam_pos + Vector((0, 0, 0.12)) - side * 0.1
    for name, pos, color, power, size in (("key", kpos, key, p.get("key_power", 24), 1.0),
                                          ("rim", rpos, rim, p.get("rim_power", 130), 0.3),
                                          ("rim2", r2pos, rim2, p.get("rim2_power", 50), 0.3),
                                          ("fill", fpos, fill, p.get("fill_power", 9), 1.2),
                                          ("catch", cpos, (1, 1, 1),
                                           p.get("catch", 1.5), 0.08)):
        light = lib.area_light(name, tuple(pos), size, color, power)
        light.rotation_euler = (center - pos).to_track_quat("-Z", "Y").to_euler()

    # Backdrop: a dark wall behind the head with a soft colored glow.
    back = center - fwd * 1.4
    bd = lib.box("backdrop", tuple(back), (4, 0.05, 4),
                 lib.mat_grimy("backdrop", tuple(p.get("bg", (0.05, 0.06, 0.09))),
                               (0.02, 0.02, 0.03), scale=3))
    bd.rotation_euler = (0, 0, math.atan2(fwd.y, fwd.x) - math.pi / 2)
    lib.point_light("bg_glow", tuple(back + fwd * 0.3 + side * 0.4 + Vector((0, 0, 0.2))),
                    rim, 12, 0.5)
    lib.world(color=(0.01, 0.01, 0.015))
    bpy.ops.render.render(write_still=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--blend")
    ap.add_argument("--portrait")
    ap.add_argument("--res", default="768x960")
    args = ap.parse_args(argv)
    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)
    char_id = os.path.splitext(os.path.basename(args.spec))[0]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    body, rig = build(spec, char_id)
    if args.blend:
        os.makedirs(os.path.dirname(os.path.abspath(args.blend)), exist_ok=True)
        bpy.ops.file.pack_all()  # self-contained, so scenes can append it
        bpy.context.preferences.filepaths.save_version = 0  # no .blend1
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend))
    if args.portrait:
        portrait(spec, rig, os.path.abspath(args.portrait), args.res)


main()
