# SPDX-License-Identifier: Apache-2.0
"""Build a character from assets/characters/<id>.json with MPFB.

Output:
  --blend PATH     the posed character in a collection named "char_<id>",
                   for location scenes to append (see lib.add_character)

The dialog portrait is rendered from that .blend by portrait.py.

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
    nt = mat.node_tree
    tex = bsdf = None
    for node in nt.nodes:
        if node.type == "TEX_IMAGE":
            node.image = bpy.data.images.load(image, check_existing=True)
            tex = node
        elif node.type == "BSDF_PRINCIPLED":
            node.inputs["Roughness"].default_value = 0.4
            node.inputs["Coat Weight"].default_value = 1.0
            node.inputs["Coat Roughness"].default_value = 0.03
            node.inputs["Coat IOR"].default_value = 1.38
            bsdf = node
    if tex is not None and bsdf is not None:
        shrink_iris(nt, tex)
        whiten_sclera(nt, tex, bsdf)


# Where every MPFB eye texture centers its two irises (measured: all nine
# colors agree within 0.01), and how much smaller to draw them.
IRIS_CENTERS = ((0.707, 0.702), (0.294, 0.297))
IRIS_SHRINK = 1.45


def shrink_iris(nt, tex):
    """MPFB's iris covers nearly all of the eye opening at portrait scale,
    so almost no white shows and the eyes read as dark blots. Sample the
    texture farther out around each iris's center, which draws the iris
    smaller (1 / IRIS_SHRINK) with more white around it."""
    link = next((l for l in nt.links if l.to_socket == tex.inputs["Vector"]), None)
    if link is not None:
        uv = link.from_socket
        nt.links.remove(link)
    else:
        uv = nt.nodes.new("ShaderNodeTexCoord").outputs["UV"]
    # The two eyes lie on either side of the line u + v = 1.
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(uv, sep.inputs["Vector"])
    total = nt.nodes.new("ShaderNodeMath")
    total.operation = "ADD"
    nt.links.new(sep.outputs["X"], total.inputs[0])
    nt.links.new(sep.outputs["Y"], total.inputs[1])
    upper = nt.nodes.new("ShaderNodeMath")
    upper.operation = "GREATER_THAN"
    nt.links.new(total.outputs["Value"], upper.inputs[0])
    upper.inputs[1].default_value = 1.0
    center = nt.nodes.new("ShaderNodeMix")
    center.data_type = "VECTOR"
    center.inputs["A"].default_value = (*IRIS_CENTERS[1], 0.0)
    center.inputs["B"].default_value = (*IRIS_CENTERS[0], 0.0)
    nt.links.new(upper.outputs["Value"], center.inputs["Factor"])
    off = nt.nodes.new("ShaderNodeVectorMath")
    off.operation = "SUBTRACT"
    nt.links.new(uv, off.inputs[0])
    nt.links.new(center.outputs["Result"], off.inputs[1])
    grow = nt.nodes.new("ShaderNodeVectorMath")
    grow.operation = "SCALE"
    nt.links.new(off.outputs["Vector"], grow.inputs[0])
    grow.inputs["Scale"].default_value = IRIS_SHRINK
    back = nt.nodes.new("ShaderNodeVectorMath")
    back.operation = "ADD"
    nt.links.new(grow.outputs["Vector"], back.inputs[0])
    nt.links.new(center.outputs["Result"], back.inputs[1])
    nt.links.new(back.outputs["Vector"], tex.inputs["Vector"])


def whiten_sclera(nt, tex, bsdf):
    """MPFB's eye textures paint the white of the eye a pinkish grey at
    about 60% brightness; under the lids and the brow it reads darker than
    the skin, and the eyes look like dark blots. Mix the texture toward a
    soft white where it is light (the sclera), leaving the darker iris and
    pupil as they are."""
    luma = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(tex.outputs["Color"], luma.inputs["Color"])
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.clamp = True
    ramp.inputs["From Min"].default_value = 0.42
    ramp.inputs["From Max"].default_value = 0.56
    nt.links.new(luma.outputs["Val"], ramp.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["B"].default_value = (0.93, 0.92, 0.9, 1.0)
    nt.links.new(ramp.outputs["Result"], mix.inputs["Factor"])
    nt.links.new(tex.outputs["Color"], mix.inputs["A"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])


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


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--blend", required=True)
    args = ap.parse_args(argv)
    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)
    char_id = os.path.splitext(os.path.basename(args.spec))[0]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    build(spec, char_id)
    os.makedirs(os.path.dirname(os.path.abspath(args.blend)), exist_ok=True)
    bpy.ops.file.pack_all()  # self-contained, so scenes can append it
    bpy.context.preferences.filepaths.save_version = 0  # no .blend1
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend))


main()
