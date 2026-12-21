# SPDX-License-Identifier: Apache-2.0
"""Render a character's dialog portrait from its built .blend.

    blender -b --python assets/blender/portrait.py -- \\
        --blend build/characters/ID.blend --spec assets/characters/ID.json \\
        --out build/characters/ID.portrait.png

A head-and-shoulders render for the dialog panel (tools/paint.py paints
it after). Kept apart from character.py, which builds the .blend, so
retuning the portrait camera or lights re-renders portraits only, never
the characters or the locations that place them. Run it like
tools/character.sh runs the build (BLENDER_USER_RESOURCES=cache/blender,
no --factory-startup), so both sessions start alike.
"""

import argparse
import json
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402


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
    # Collarbones up, so the face, and the eyes, fill the frame: an 85 mm
    # lens at 0.85 m frames about 0.36 m, aimed a little below the head's
    # center (from mid-chest up, at 70 mm and 1 m, the eyes were small).
    look = center + Vector((0, 0, -0.05))
    cam_pos = look + (fwd + side * turn).normalized() * p.get("distance", 0.85) \
        + Vector((0, 0, 0.04))
    lib.camera(tuple(cam_pos), tuple(look), lens=p.get("lens", 85))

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
    ap.add_argument("--blend", required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--res", default="768x960")
    args = ap.parse_args(argv)
    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(args.blend))
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    portrait(spec, rig, os.path.abspath(args.out), args.res)


main()
