# SPDX-License-Identifier: Apache-2.0
"""Makuhari Digital Harbor: a data center lobby at night.

A cold glass lobby with nobody in it. Ahead, a glass wall onto the server
hall, a row of racks blinking blue and green. A reception desk staffed by
a SUNNY panel on a stand, a turnstile between glass security barriers
(one to the desk, one back to the hall's glass wall), and past them a
squat security robot on patrol, a maintenance console by the hall door,
and a staff door on the left wall. A fire exit on the right wall. The
copy physically runs here.

Run with tools/art.sh (blender -b --python this.py -- --out ...).
"""

import math
import os
import random
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402
from parts import sunny_logo  # noqa: E402

args = lib.parse_args()
scene = lib.reset_scene()
lib.setup_render(scene, args)
random.seed(1212)

COLD = (0.75, 0.88, 1.0)
LEDS = [(0.2, 0.6, 1.0), (0.3, 1.0, 0.5), (0.2, 0.9, 1.0)]

m_floor = lib.mat_grimy("lobby_floor", (0.6, 0.62, 0.65), (0.45, 0.46, 0.48), rough=(0.05, 0.2),
                        scale=2)
m_wall = lib.mat_basic("lobby_wall", (0.75, 0.77, 0.8), rough=0.6)
m_ceiling = lib.mat_basic("ceiling", (0.85, 0.86, 0.88), rough=0.8)
m_frame = lib.mat_basic("frame", (0.2, 0.21, 0.23), rough=0.3, metal=0.8)
m_rack = lib.mat_basic("rack", (0.04, 0.045, 0.05), rough=0.4, metal=0.5)
m_desk = lib.mat_basic("desk", (0.92, 0.92, 0.94), rough=0.25)
m_robot = lib.mat_basic("robot", (0.85, 0.86, 0.9), rough=0.2, metal=0.3)
m_dark = lib.mat_basic("dark", (0.02, 0.02, 0.025), rough=0.4)
m_steel = lib.mat_basic("steel", (0.7, 0.72, 0.75), rough=0.2, metal=1.0)


def mat_glass(name, tint):
    """Clear glass: see-through (shadow rays pass, so it casts no black
    shadow), with a Fresnel reflection. The name keeps "glass", which the
    textured look skips."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    clear = nt.nodes.new("ShaderNodeBsdfTransparent")
    clear.inputs["Color"].default_value = (*tint, 1)
    shine = nt.nodes.new("ShaderNodeBsdfGlossy")
    shine.inputs["Roughness"].default_value = 0.03
    fresnel = nt.nodes.new("ShaderNodeFresnel")
    fresnel.inputs["IOR"].default_value = 1.5
    # Half the reflection a thick pane would give, so what stands behind a
    # barrier seen at a glancing angle (the robot) still shows through.
    soften = nt.nodes.new("ShaderNodeMath")
    soften.operation = "MULTIPLY"
    soften.inputs[1].default_value = 0.5
    nt.links.new(fresnel.outputs["Fac"], soften.inputs[0])
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(soften.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(clear.outputs["BSDF"], mix.inputs[1])
    nt.links.new(shine.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


m_glass = mat_glass("barrier_glass", (0.86, 0.94, 0.95))
SEE_THROUGH = set()    # objects light passes through: the LEDs may show behind them

W, D, H = 8.0, 6.5, 3.2
lib.box("floor", (0, D / 2, -0.05), (W, D + 2, 0.1), m_floor)
lib.box("ceiling", (0, D / 2, H + 0.05), (W, D + 2, 0.1), m_ceiling)
for side in (-1, 1):
    lib.box(f"side_{side}", (side * (W / 2 + 0.05), D / 2, H / 2), (0.1, D + 2, H), m_wall)
for i, y in enumerate((1.5, 3.5, 5.5)):
    lib.area_light(f"panel_{i}", (0, y, H - 0.05), (5.0, 0.6), COLD, 70)
    lib.box(f"panel_fixture_{i}", (0, y, H - 0.02), (5.0, 0.6, 0.03),
            lib.mat_emit(f"panel_fixture_{i}", COLD, 5.0))

# ---------------------------------------------------------------- glass wall and hall
# The frame is opaque: no "glass" in these names, which tools would take
# as see-through (assets/blender/fx.py hides lights behind opaque things).
lib.box("window_base", (0, D + 0.05, 0.1), (W, 0.12, 0.2), m_frame)
lib.box("window_top", (0, D + 0.05, H - 0.1), (W, 0.12, 0.2), m_frame)
for x in (-3.0, -1.0, 1.0, 3.0):
    lib.box(f"window_mullion_{x}", (x, D + 0.05, H / 2), (0.06, 0.1, H), m_frame)
# One row of racks standing side by side, the whole width of the window,
# so every rack in view is a front rack. Their LEDs go on last, once
# everything that could hide them is built.
RACK_Y = D + 1.5             # center; the faces are half a meter nearer
RACK_W, RACK_PITCH = 0.6, 0.65
RACK_COLS = range(-8, 9)
for col in RACK_COLS:
    lib.box(f"rack_0_{col}", (col * RACK_PITCH, RACK_Y, 1.1), (RACK_W, 1.0, 2.2), m_rack)
lib.area_light("hall_light", (0, D + 4, 3.5), (9, 6), (0.3, 0.6, 1.0), 60)
lib.box("hall_floor", (0, D + 5, -0.06), (12, 9, 0.1), m_dark)
lib.box("hall_back", (0, D + 9, 2), (12, 0.1, 4), m_dark)
lib.hotspot("racks", (0, D + 0.05, 1.5), (W - 1, 0.1, 2.6))
# A door into the hall, with the maintenance console beside it.
lib.box("hall_door", (2.9, D, 1.1), (1.0, 0.08, 2.2), m_frame)
lib.box("console", (2.0, D - 0.3, 0.6), (0.6, 0.4, 1.2), m_desk)
lib.box("console_screen", (2.0, D - 0.5, 1.15), (0.5, 0.02, 0.3),
        lib.mat_emit("console_screen", (0.3, 1.0, 0.6), 3.0))
lib.hotspot("console", (2.0, D - 0.3, 0.8), (0.7, 0.5, 1.3))

# ---------------------------------------------------------------- reception (left)
RX, RY = -2.3, 3.2
lib.box("reception", (RX, RY, 0.55), (1.8, 0.7, 1.1), m_desk, bevel=0.04)
SZ = 1.54    # the screen's center height
# SUNNY's screen: its logo, the sun of its portrait, on dark glass.
lib.box("sunny_panel", (RX, RY + 0.2, SZ), (0.7, 0.04, 0.5),
        lib.mat_stripes("sunny_glass", (0.02, 0.025, 0.035), (0.05, 0.04, 0.02), scale=40))
sunny_logo.build("sunny_logo", (RX, RY + 0.17, SZ), (0, -1), 0.2,
                 lib.mat_emit("sunny_sun", (1.0, 0.72, 0.25), 3.0),
                 lib.mat_emit("sunny_rays", (1.0, 0.6, 0.18), 4.0), m_dark)
# The screen sits in a bezel on a monitor stand: a dark foot on the white
# desk top and a neck up behind the screen, in the gap below it.
lib.box("sunny_bezel", (RX, RY + 0.23, SZ), (0.76, 0.03, 0.56), m_frame)
lib.box("sunny_neck", (RX, RY + 0.27, (1.1 + SZ) / 2), (0.12, 0.05, SZ - 1.1), m_frame)
lib.box("sunny_foot", (RX, RY + 0.2, 1.11), (0.4, 0.26, 0.02), m_frame, bevel=0.008)
# On the part of the desk front the camera sees (its left end is out of
# frame), so the whole label reads.
lib.text("sunny_label", "RECEPTION BY SUNNY", (RX + 0.35, RY - 0.36, 0.85), 0.07, m_dark)
lib.hotspot("reception", (RX, RY, 0.92), (1.9, 0.8, 1.84))

# ---------------------------------------------------------------- turnstile and robot
for dx in (-0.45, 0.45):
    lib.box(f"turnstile_{dx}", (0.4 + dx, 3.0, 0.5), (0.18, 0.9, 1.0), m_frame)
lib.box("turnstile_glass", (0.4, 3.0, 0.75), (0.7, 0.02, 0.6), lib.mat_basic(
    "turnstile_glass", (0.6, 0.75, 0.85), rough=0.05))
lib.box("turnstile_light", (0.4 + 0.45, 2.55, 1.02), (0.1, 0.02, 0.04),
        lib.mat_emit("turnstile_light", (1.0, 0.15, 0.15), 6.0))
lib.hotspot("turnstile", (0.4, 3.0, 0.6), (1.2, 1.0, 1.2))


def barrier(name, a, b, height=1.1):
    """A glass security barrier from floor point a to b: a pane on a steel
    base channel, a steel top rail, and a post at each end."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    rot = (0, 0, math.atan2(dy, dx))
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    pane = lib.box(f"{name}_glass", (*mid, height / 2), (length, 0.015, height - 0.08),
                   m_glass, rot=rot)
    SEE_THROUGH.add(pane)
    lib.box(f"{name}_base", (*mid, 0.03), (length, 0.06, 0.06), m_frame, rot=rot)
    lib.box(f"{name}_rail", (*mid, height), (length + 0.05, 0.05, 0.04), m_steel, rot=rot)
    for i, p in enumerate((a, b)):
        lib.box(f"{name}_post_{i}", (p[0], p[1], height / 2), (0.05, 0.05, height), m_steel,
                rot=rot)


# The turnstile is the only way in: glass from the desk to its left
# cabinet, and from its right cabinet back to the hall's glass wall,
# right of the hall door (the robot, console, and hall door are inside).
# The desk's far end meets the left wall with one more pane, out of frame.
barrier("barrier_left", (RX + 0.9, 3.0), (0.4 - 0.54, 3.0))
barrier("barrier_right", (0.4 + 0.54, 3.0), (3.85, D - 0.01))
barrier("barrier_far", (-W / 2, RY), (RX - 0.9, RY))
# Left of the turnstile as the camera sees it, behind the glass: at
# (1.6, 4.6) it stood between the camera and the maintenance console.
BX, BY = -0.7, 4.9
lib.cylinder("robot_body", (BX, BY, 0.55), 0.35, 1.0, m_robot)
lib.sphere("robot_head", (BX, BY, 1.15), (0.3, 0.3, 0.22), m_robot)
lib.box("robot_eye", (BX, BY - 0.29, 1.17), (0.3, 0.02, 0.05),
        lib.mat_emit("robot_eye", (0.2, 0.8, 1.0), 6.0))
lib.hotspot("robot", (BX, BY, 0.7), (0.8, 0.8, 1.5))

# ---------------------------------------------------------------- the way out (right wall)
EY = 5.4
lib.box("exit_frame", (W / 2 - 0.03, EY, 1.1), (0.06, 1.1, 2.2), m_frame)
lib.box("exit_door", (W / 2 - 0.065, EY, 1.05), (0.02, 0.95, 2.05), m_desk)
lib.box("exit_bar", (W / 2 - 0.11, EY, 1.0), (0.04, 0.7, 0.05), m_frame)
lib.box("exit_sign", (W / 2 - 0.06, EY, 2.45), (0.03, 0.5, 0.18),
        lib.mat_emit("exit_sign", (0.2, 1.0, 0.45), 4.0))
lib.text("exit_text", "EXIT", (W / 2 - 0.08, EY, 2.45), 0.12, m_dark, rot=lib.text_rot((-1, 0)))
lib.hotspot("exit", (W / 2 - 0.03, EY, 1.25), (0.1, 1.15, 2.5))

# ---------------------------------------------------------------- staff door (left wall)
# Past the turnstile, behind SUNNY's screen: the camera sees only the
# stretch of the left wall by the glass, mostly above the screen.
SX, SY = -W / 2, 5.95
lib.box("staff_frame", (SX + 0.03, SY, 1.1), (0.06, 0.95, 2.2), m_frame)
lib.box("staff_door", (SX + 0.065, SY, 1.05), (0.02, 0.82, 2.05), m_wall)
lib.box("staff_handle", (SX + 0.1, SY - 0.3, 1.0), (0.04, 0.04, 0.25), m_steel)
lib.box("staff_sign", (SX + 0.02, SY, 2.42), (0.02, 0.6, 0.16), m_desk)
lib.text("staff_text", "STAFF ONLY", (SX + 0.035, SY, 2.42), 0.08, m_dark,
         rot=lib.text_rot((1, 0)))
lib.box("staff_reader", (SX + 0.02, SY - 0.6, 1.25), (0.03, 0.09, 0.14), m_dark)
lib.box("staff_reader_led", (SX + 0.04, SY - 0.6, 1.3), (0.01, 0.02, 0.02),
        lib.mat_emit("staff_reader_led", (1.0, 0.15, 0.15), 6.0))
# Only the top of the door shows over SUNNY's screen; the hotspot covers
# that part, so the reception desk below stays its own.
lib.hotspot("staff_door", (SX + 0.05, SY, 2.27), (0.1, 0.95, 0.5))

lib.camera((-0.3, -0.4, 1.55), (0.3, D + 2, 1.4), lens=24)
lib.world(color=(0.02, 0.025, 0.03), haze=0.004, haze_color=(0.8, 0.9, 1.0))


# ---------------------------------------------------------------- rack LEDs
def in_clear_view(p, pad):
    """Whether the camera sees world point p, and the square of half-width
    pad around it on the rack face, past nothing but clear glass: a light
    the game blinks must not sit behind a mullion, the console, or a rail,
    even in part."""
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    cam = scene.camera
    origin0 = cam.matrix_world.translation.copy()
    for ox in (-pad, 0.0, pad):
        for oz in (-pad, 0.0, pad):
            q = Vector(p) + Vector((ox, 0.0, oz))
            v = world_to_camera_view(scene, cam, q)
            if v.z <= 0 or not (0.01 <= v.x <= 0.99 and 0.01 <= v.y <= 0.99):
                return False
            origin = origin0
            for _ in range(8):
                d = q - origin
                hit, loc, _n, _i, ob, _m = scene.ray_cast(deps, origin, d.normalized(),
                                                          distance=d.length - 0.005)
                if not hit:
                    break
                ob = ob.original
                if not (ob.hide_render or ob in SEE_THROUGH):
                    return False
                origin = loc + d.normalized() * 0.002
            else:
                return False
    return True


# Twelve slots up each rack's face, inside its outline. "led_0_*" is the
# blinking "leds" effect (assets/fx/datacenter.json).
for col in RACK_COLS:
    x = col * RACK_PITCH
    face = RACK_Y - 0.5
    for k in range(12):
        if random.random() >= 0.7:
            continue
        p = (x + random.uniform(-0.18, 0.18), face - 0.01, 0.28 + k * 0.15)
        if not in_clear_view((p[0], face - 0.012, p[2]), 0.05):
            continue
        lib.box(f"led_0_{col}_{k}", p, (0.03, 0.01, 0.02),
                lib.mat_emit(f"led_0_{col}_{k}", random.choice(LEDS), 12.0))

lib.finish(scene, args)
