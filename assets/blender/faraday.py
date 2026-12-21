# SPDX-License-Identifier: Apache-2.0
"""The Faraday: Juno's bar in the basement of the Starlight Capsule Inn.

Every surface is lined with copper mesh, so no signal gets in or out.
Warm amber light, in contrast with the neon upstairs. View from the
customer side: stools in the foreground, the bar, Juno behind it, bottle
shelves under the bar's neon sign, a static-only TV in the corner, and
the stairwell door back up to floor nine.

Run with tools/art.sh (blender -b --python this.py -- --out ...).
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402

args = lib.parse_args()
scene = lib.reset_scene()
lib.setup_render(scene, args)
random.seed(1907)

AMBER = (1.0, 0.62, 0.28)
NEON_RED = (1.0, 0.25, 0.12)
TV_CYAN = (0.55, 0.8, 1.0)


def mat_mesh(name, wire, back, scale=55.0):
    """Copper wire mesh over a dark wall: brick mortar lines are the wires."""
    import bpy
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    coord = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.inputs["Scale"].default_value = scale
    brick.inputs["Mortar Size"].default_value = 0.12
    brick.inputs["Brick Width"].default_value = 1.0
    brick.inputs["Row Height"].default_value = 1.0
    nt.links.new(coord.outputs["Object"], brick.inputs["Vector"])
    # Grime breaks up the regularity, like paint over the mesh.
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 4.0
    nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (*back, 1)
    mix.inputs["B"].default_value = (*wire, 1)
    nt.links.new(brick.outputs["Fac"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(brick.outputs["Fac"], bsdf.inputs["Metallic"])
    rough = nt.nodes.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.85
    rough.inputs["To Max"].default_value = 0.3
    nt.links.new(brick.outputs["Fac"], rough.inputs["Value"])
    nt.links.new(rough.outputs["Result"], bsdf.inputs["Roughness"])
    return mat


def mat_static(name, strength):
    """Fine noise emission for a TV with no signal."""
    import bpy
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    noise = nt.nodes.new("ShaderNodeTexWhiteNoise")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    scale = nt.nodes.new("ShaderNodeVectorMath")
    scale.operation = "SCALE"
    scale.inputs["Scale"].default_value = 90.0
    nt.links.new(coord.outputs["Object"], scale.inputs[0])
    nt.links.new(scale.outputs["Vector"], noise.inputs["Vector"])
    tint = nt.nodes.new("ShaderNodeMix")
    tint.data_type = "RGBA"
    tint.blend_type = "MULTIPLY"
    tint.inputs["Factor"].default_value = 1.0
    tint.inputs["B"].default_value = (*TV_CYAN, 1)
    nt.links.new(noise.outputs["Color"], tint.inputs["A"])
    nt.links.new(tint.outputs["Result"], em.inputs["Color"])
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


m_mesh = mat_mesh("copper_mesh", (0.72, 0.38, 0.2), (0.05, 0.035, 0.03))
m_mesh_ceiling = mat_mesh("copper_mesh_ceiling", (0.5, 0.28, 0.16), (0.03, 0.02, 0.02))
m_floor = lib.mat_grimy("floor", (0.13, 0.09, 0.07), (0.05, 0.035, 0.03),
                        rough=(0.2, 0.55), scale=6)
m_wood = lib.mat_stripes("wood", (0.22, 0.1, 0.05), (0.12, 0.05, 0.025), scale=6, rough=0.35)
m_copper = lib.mat_basic("copper", (0.75, 0.42, 0.25), rough=0.3, metal=1.0)
m_dark = lib.mat_basic("dark_metal", (0.05, 0.05, 0.055), rough=0.5, metal=0.6)
m_leather = lib.mat_basic("leather", (0.22, 0.05, 0.04), rough=0.45)
m_bulb = lib.mat_emit("bulb", (1.0, 0.7, 0.4), 40.0)
m_led = lib.mat_emit("led", AMBER, 8.0)
m_neon = lib.mat_emit("neon", NEON_RED, 16.0)
m_door = lib.mat_grimy("door", (0.16, 0.14, 0.12), (0.06, 0.05, 0.04))
m_board = lib.mat_basic("board", (0.04, 0.05, 0.045), rough=0.8)
m_chalk = lib.mat_basic("chalk", (0.85, 0.82, 0.75), rough=0.9)

W, D, H = 6.4, 5.0, 2.7
# ---------------------------------------------------------------- room
lib.box("floor", (0, D / 2 - 1, -0.05), (W, D + 2, 0.1), m_floor)
lib.box("ceiling", (0, D / 2 - 1, H + 0.05), (W, D + 2, 0.1), m_mesh_ceiling)
lib.box("back_wall", (0, D + 0.05, H / 2), (W, 0.1, H), m_mesh)
for side in (-1, 1):
    lib.box(f"side_{side}", (side * (W / 2 + 0.05), D / 2 - 1, H / 2), (0.1, D + 2, H), m_mesh)

# ---------------------------------------------------------------- bar
BAR_Y, BAR_X0, BAR_X1 = 2.9, -1.5, 2.3
bar_cx, bar_w = (BAR_X0 + BAR_X1) / 2, BAR_X1 - BAR_X0
lib.box("bar_body", (bar_cx, BAR_Y, 0.52), (bar_w, 0.55, 1.04), m_mesh)
lib.box("bar_top", (bar_cx, BAR_Y - 0.03, 1.07), (bar_w + 0.1, 0.68, 0.06), m_wood, bevel=0.01)
lib.box("bar_rail", (bar_cx, BAR_Y - 0.33, 0.22), (bar_w, 0.05, 0.05), m_copper, bevel=0.01)
# A few glasses on the bar
for gx in (-0.9, 0.95, 1.2):
    with lib.prop(f"glass_{gx}", move=0.04):
        lib.cylinder(f"glass_{gx}", (gx, BAR_Y - 0.15, 1.16), 0.035, 0.12,
                     lib.mat_basic(f"glass_{gx}", (0.8, 0.6, 0.3), rough=0.05, metal=0.2))
# Stools
for i, sx in enumerate((-0.8, 0.25, 1.3, 2.1)):
    with lib.prop(f"stool_{i}", move=0.08):
        lib.cylinder(f"stool_pole_{i}", (sx, BAR_Y - 0.75, 0.37), 0.03, 0.74, m_copper)
        lib.cylinder(f"stool_seat_{i}", (sx, BAR_Y - 0.75, 0.77), 0.19, 0.07, m_leather)
        lib.cylinder(f"stool_base_{i}", (sx, BAR_Y - 0.75, 0.02), 0.2, 0.03, m_dark)
# One stool much closer, for depth
lib.cylinder("near_pole", (-0.75, 1.45, 0.37), 0.03, 0.74, m_copper)
lib.cylinder("near_seat", (-0.75, 1.45, 0.77), 0.19, 0.07, m_leather)

# ---------------------------------------------------------------- shelves and neon
SH_X0, SH_X1 = -1.3, 2.1
for j, z in enumerate((1.3, 1.74)):
    lib.box(f"shelf_{j}", ((SH_X0 + SH_X1) / 2, D - 0.18, z), (SH_X1 - SH_X0, 0.3, 0.03), m_wood)
    lib.box(f"shelf_led_{j}", ((SH_X0 + SH_X1) / 2, D - 0.06, z - 0.03),
            (SH_X1 - SH_X0, 0.02, 0.015), m_led)
    x = SH_X0 + 0.12
    while x < SH_X1 - 0.1:
        tall = random.uniform(0.22, 0.34)
        col = random.choice([(0.25, 0.12, 0.03), (0.1, 0.2, 0.08), (0.5, 0.35, 0.1),
                             (0.2, 0.05, 0.05), (0.6, 0.6, 0.55)])
        bmat = lib.mat_basic(f"b_{j}_{x:.2f}", col, rough=0.08, metal=0.1,
                             emit=col, strength=0.4)
        body = tall * 0.72
        with lib.prop(f"bottle_{j}_{x:.2f}", move=0.025):
            lib.cylinder(f"bottle_{j}_{x:.2f}", (x, D - 0.2, z + body / 2 + 0.015),
                         random.uniform(0.03, 0.045), body, bmat)
            lib.cylinder(f"neck_{j}_{x:.2f}",
                         (x, D - 0.2, z + body + (tall - body) / 2 + 0.015),
                         0.013, tall - body, bmat)
        x += random.uniform(0.1, 0.16)
lib.area_light("shelf_glow", ((SH_X0 + SH_X1) / 2, D - 0.6, 1.7), (3.2, 1.0), AMBER, 25,
               rot=(math.radians(-90), 0, 0))
lib.text("neon_faraday", "THE FARADAY", ((SH_X0 + SH_X1) / 2, D - 0.02, 2.3), 0.26, m_neon,
         extrude=0.01)
lib.point_light("neon_glow", ((SH_X0 + SH_X1) / 2, D - 0.4, 2.25), NEON_RED, 25, 0.3)
lib.hotspot("shelf", ((SH_X0 + SH_X1) / 2, D - 0.2, 1.55), (SH_X1 - SH_X0, 0.3, 0.7))

# ---------------------------------------------------------------- pendant lamps
for i, px in enumerate((-0.7, 0.4, 1.5)):
    lib.cylinder(f"cord_{i}", (px, BAR_Y, 2.45), 0.006, 0.5, m_dark)
    lib.cone(f"shade_{i}", (px, BAR_Y, 2.15), 0.17, 0.03, 0.16, m_copper)
    lib.sphere(f"bulb_{i}", (px, BAR_Y, 2.07), (0.04, 0.04, 0.04), m_bulb)
    lib.point_light(f"lamp_{i}", (px, BAR_Y, 2.03), (1.0, 0.68, 0.38), 55, 0.06)

# ---------------------------------------------------------------- door and sign
DX = -2.45
lib.box("door_frame", (DX, D - 0.02, 1.03), (0.95, 0.06, 2.1), m_copper)
lib.box("door", (DX, D - 0.05, 1.0), (0.85, 0.05, 2.0), m_door, bevel=0.01)
lib.box("door_bar", (DX, D - 0.1, 0.95), (0.6, 0.04, 0.05), m_dark)
lib.box("up_sign", (DX, D - 0.06, 2.24), (0.4, 0.03, 0.14),
        lib.mat_emit("up_sign", (0.25, 1.0, 0.45), 4.0))
lib.text("up_text", "\u2191 9F", (DX, D - 0.08, 2.24), 0.09,
         lib.mat_basic("up_ink", (0, 0.05, 0.02), rough=0.5))
lib.hotspot("door", (DX, D - 0.05, 1.05), (0.95, 0.1, 2.15))

# House rules, chalked on a board on the back wall beside the door.
lib.box("board", (-1.62, D - 0.03, 1.75), (0.5, 0.03, 0.62), m_board)
for k, line in enumerate(["NO SIGNAL", "NO SUNNY", "NO", "EXCEPTIONS"]):
    lib.text(f"rule_{k}", line, (-1.62, D - 0.05, 1.96 - k * 0.13), 0.075, m_chalk)
lib.point_light("board_light", (-1.62, D - 0.6, 2.3), (1.0, 0.75, 0.5), 6, 0.2)
lib.hotspot("rules", (-1.62, D - 0.03, 1.75), (0.52, 0.06, 0.64))

# ---------------------------------------------------------------- TV
TVX, TVY, TVZ = 2.65, 3.9, 2.05
tv_face = (-0.7, -0.7)
tv_rot = (0, 0, lib.facing_rot(tv_face))
lib.box("tv_body", (TVX, TVY, TVZ), (0.62, 0.45, 0.48), m_dark, bevel=0.04, rot=tv_rot)
lib.box("tv_screen", (TVX - 0.17, TVY - 0.17, TVZ), (0.46, 0.02, 0.34),
        mat_static("tv_static", 2.2), rot=tv_rot)
lib.text("tv_text", "NO SIGNAL", (TVX - 0.19, TVY - 0.19, TVZ), 0.06,
         lib.mat_basic("tv_ink", (0.01, 0.02, 0.03), rough=0.5), rot=lib.text_rot(tv_face))
lib.box("tv_bracket", (TVX + 0.2, TVY + 0.2, TVZ + 0.3), (0.06, 0.06, 0.3), m_dark)
lib.point_light("tv_glow", (TVX - 0.5, TVY - 0.5, TVZ), TV_CYAN, 12, 0.3)
lib.hotspot("tv", (TVX, TVY, TVZ), (0.65, 0.5, 0.5))

# Bare mesh on the back wall, between the shelves and the TV.
lib.hotspot("mesh", (2.7, D - 0.02, 1.42), (0.9, 0.04, 0.55))

# ---------------------------------------------------------------- Juno
# Close behind the bar, her right forearm resting on it (assets/characters/juno.json).
lib.add_character("juno", (0.35, 3.45, 0.0), facing=(-0.1, -1.0), hotspot_min_z=1.1)
lib.area_light("juno_key", (-0.4, 2.3, 2.1), 0.5, (1.0, 0.75, 0.5), 18,
               rot=(math.radians(50), 0, math.radians(-30)))

lib.camera((0.15, 0.35, 1.45), (0.3, D, 1.35), lens=24)
lib.world(color=(0.01, 0.006, 0.004), haze=0.012, haze_color=(1.0, 0.8, 0.6))
lib.finish(scene, args)
