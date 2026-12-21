# SPDX-License-Identifier: Apache-2.0
"""Encore, a karaoke box bar where the copy's money mules meet.

A small basement lobby: a curved bar counter under pink neon with Mama
Sakurai behind it, a corridor of private rooms to the right whose glass
doors glow in different colors, a big lyric screen on the left wall, a
song catalog binder on a stand, a padded door marked VIP at the end, and
the stairs up to the street in the back left corner.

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
random.seed(1188)

PINK = (1.0, 0.2, 0.6)
ROOM_COLORS = [(0.3, 0.5, 1.0), (1.0, 0.3, 0.5), (0.4, 1.0, 0.6), (1.0, 0.7, 0.2)]

m_floor = lib.mat_grimy("floor", (0.08, 0.04, 0.07), (0.04, 0.02, 0.035), rough=(0.15, 0.4),
                        scale=5)
m_wall = lib.mat_stripes("wall", (0.12, 0.06, 0.12), (0.08, 0.04, 0.09), scale=14, rough=0.7)
m_ceiling = lib.mat_basic("ceiling", (0.03, 0.02, 0.03), rough=0.8)
m_bar = lib.mat_basic("bar", (0.06, 0.03, 0.05), rough=0.3, metal=0.4)
m_top = lib.mat_basic("bar_top", (0.85, 0.8, 0.82), rough=0.15)
m_chrome = lib.mat_basic("chrome", (0.8, 0.8, 0.85), rough=0.15, metal=1.0)
m_pad = lib.mat_stripes("vip_pad", (0.4, 0.05, 0.1), (0.3, 0.03, 0.08), scale=10, rough=0.6)
m_dark = lib.mat_basic("dark", (0.02, 0.02, 0.025), rough=0.5)
m_binder = lib.mat_basic("binder", (0.7, 0.55, 0.1), rough=0.4)

W, D, H = 6.4, 6.4, 2.8
lib.box("floor", (0, D / 2, -0.05), (W, D + 2, 0.1), m_floor)
lib.box("ceiling", (0, D / 2, H + 0.05), (W, D + 2, 0.1), m_ceiling)
# The back wall, built around the stairwell opening at its left end.
SX, SW, SH = -2.55, 0.9, 2.2
lib.box("back_wall_l", ((-W / 2 + SX - SW / 2) / 2, D + 0.05, H / 2),
        (SX - SW / 2 + W / 2, 0.1, H), m_wall)
lib.box("back_wall_r", ((SX + SW / 2 + W / 2) / 2, D + 0.05, H / 2),
        (W / 2 - SX - SW / 2, 0.1, H), m_wall)
lib.box("back_wall_head", (SX, D + 0.05, (SH + H) / 2), (SW, 0.1, H - SH), m_wall)
lib.box("left_wall", (-W / 2 - 0.05, D / 2, H / 2), (0.1, D + 2, H), m_wall)
lib.box("right_wall", (W / 2 + 0.05, D / 2, H / 2), (0.1, D + 2, H), m_wall)
# Mirror ball and a ring of small ceiling spots.
lib.sphere("mirror_ball", (-0.4, 3.2, H - 0.35), (0.18, 0.18, 0.18), m_chrome)
for i in range(8):
    a = i * math.tau / 8
    lib.point_light(f"spot_{i}", (-0.4 + math.cos(a) * 1.6, 3.2 + math.sin(a) * 1.6, H - 0.1),
                    ROOM_COLORS[i % 4], 12, 0.1)

# ---------------------------------------------------------------- bar (center back)
BY = 4.4
lib.box("bar", (-0.3, BY, 0.55), (2.6, 0.6, 1.1), m_bar, bevel=0.03)
lib.box("bar_top", (-0.3, BY - 0.05, 1.12), (2.75, 0.75, 0.05), m_top)
lib.box("bar_strip", (-0.3, BY - 0.31, 0.1), (2.6, 0.02, 0.04), lib.mat_emit("bar_strip", PINK, 8.0))
for k in range(3):
    with lib.prop(f"stool_{k}", move=0.07):
        lib.cylinder(f"stool_{k}", (-1.2 + k * 0.9, BY - 0.8, 0.38), 0.03, 0.76, m_chrome)
        lib.cylinder(f"stool_seat_{k}", (-1.2 + k * 0.9, BY - 0.8, 0.78), 0.18, 0.06,
                     lib.mat_basic(f"stool_seat_{k}", (0.6, 0.05, 0.2), rough=0.4))
# Shelves of whisky bottles kept for regulars, each with a name tag.
for j, z in enumerate((1.45, 1.85)):
    lib.box(f"keep_shelf_{j}", (-0.3, D - 0.15, z), (2.6, 0.25, 0.03), m_top)
    x = -1.5
    while x < 0.9:
        col = random.choice([(0.4, 0.2, 0.05), (0.15, 0.25, 0.1), (0.5, 0.35, 0.1)])
        with lib.prop(f"keep_{j}_{x:.2f}", move=0.02, turn=20.0):
            lib.cylinder(f"keep_{j}_{x:.2f}", (x, D - 0.15, z + 0.15), 0.04, 0.26,
                         lib.mat_basic(f"keep_{j}_{x:.2f}", col, rough=0.1, emit=col,
                                       strength=0.3))
            lib.box(f"keep_tag_{j}_{x:.2f}", (x, D - 0.2, z + 0.12), (0.06, 0.005, 0.04),
                    m_top)
        x += random.uniform(0.13, 0.2)
neon = lib.text("neon_encore", "Encore", (-0.3, D - 0.03, 2.4), 0.42,
                lib.mat_emit("neon_encore", PINK, 14.0), extrude=0.01)
lib.point_light("neon_glow", (-0.3, D - 0.6, 2.3), PINK, 40, 0.4)
lib.area_light("bar_light", (-0.3, BY - 0.2, H - 0.1), (2.4, 0.6), (1.0, 0.85, 0.9), 40)
lib.hotspot("bottles", (-0.3, D - 0.15, 1.75), (2.6, 0.3, 0.8))

# ---------------------------------------------------------------- private rooms (right)
# Room 01 is nearest, beside the camera; 02 and 03 are in view.
for k, ry in enumerate((3.2, 4.55, 5.65)):
    col = ROOM_COLORS[k]
    lib.box(f"room_door_{k}", (W / 2 - 0.02, ry, 1.05), (0.06, 0.9, 2.1), m_dark)
    lib.box(f"room_glass_{k}", (W / 2 - 0.06, ry, 1.2), (0.02, 0.6, 1.4),
            lib.mat_emit(f"room_glass_{k}", col, 2.2))
    lib.text(f"room_no_{k}", f"{k + 1:02d}", (W / 2 - 0.08, ry, 2.15), 0.12, m_top,
             rot=lib.text_rot((-1, 0)))
    lib.point_light(f"room_spill_{k}", (W / 2 - 0.5, ry, 1.2), col, 25, 0.3)
lib.hotspot("rooms", (W / 2 - 0.05, 5.1, 1.11), (0.1, 2.0, 2.22))
# The VIP door at the end of the corridor, padded and buttoned.
lib.box("vip_door", (2.2, D - 0.03, 1.05), (1.0, 0.08, 2.1), m_pad, bevel=0.03)
lib.box("vip_sign", (2.2, D - 0.08, 2.35), (0.5, 0.03, 0.16), lib.mat_emit("vip_sign", (1.0, 0.75, 0.3), 5.0))
lib.text("vip_text", "VIP", (2.2, D - 0.1, 2.35), 0.1, m_dark)
lib.hotspot("vip", (2.2, D - 0.03, 1.05), (1.0, 0.1, 2.1))

# ---------------------------------------------------------------- lyric screen and catalog (left)
LY, LZ = 5.2, 1.7
lib.box("lyric_screen", (-W / 2 + 0.03, LY, LZ), (0.04, 1.5, 1.0),
        lib.mat_emit("lyric_screen", (0.15, 0.1, 0.35), 1.2))
for k, line in enumerate(("LAST FERRY", "\u266a the harbor keeps your name", "\u266a I keep the change")):
    lib.text(f"lyric_{k}", line, (-W / 2 + 0.06, LY, LZ + 0.3 - k * 0.24),
             0.12 if k == 0 else 0.085, lib.mat_emit(f"lyric_ink_{k}", (1.0, 0.9, 1.0), 4.0), rot=lib.text_rot((1, 0)))
lib.point_light("screen_glow", (-W / 2 + 0.6, LY, LZ), (0.5, 0.4, 1.0), 15, 0.4)
lib.hotspot("screen", (-W / 2 + 0.03, LY, LZ), (0.06, 1.5, 1.0))
with lib.prop("catalog", move=0.05, turn=10.0):
    lib.cylinder("catalog_stand", (-2.1, 3.5, 0.5), 0.03, 1.0, m_chrome)
    lib.box("catalog", (-2.1, 3.5, 1.05), (0.4, 0.3, 0.08), m_binder,
            rot=(math.radians(-25), 0, math.radians(20)))
lib.hotspot("catalog", (-2.1, 3.5, 0.9), (0.5, 0.4, 0.5))

# ---------------------------------------------------------------- stairs up (back left)
# Steps climb away through the opening to a landing, lit cold from above.
m_step = lib.mat_basic("step", (0.1, 0.08, 0.1), rough=0.6)
m_nosing = lib.mat_emit("step_nosing", (1.0, 0.85, 0.9), 2.0)
SEND = D + 3.6
for s in (-1, 1):
    lib.box(f"stair_wall_{s}", (SX + s * (SW / 2 + 0.05), (D + SEND) / 2, 1.8),
            (0.1, SEND - D, 3.6), m_wall)
lib.box("stair_end", (SX, SEND + 0.05, 1.8), (SW + 0.2, 0.1, 3.6), m_wall)
lib.box("stair_ceiling", (SX, (D + 1.0 + SEND) / 2, 3.65), (SW + 0.2, SEND - D - 1.0, 0.1),
        m_ceiling)
for i in range(11):
    y0 = D + 0.35 + i * 0.27
    rise = (i + 1) * 0.18
    lib.box(f"step_{i}", (SX, (y0 + SEND) / 2, rise / 2), (SW, SEND - y0, rise), m_step)
    lib.box(f"nosing_{i}", (SX, y0 + 0.01, rise - 0.01), (SW, 0.02, 0.02), m_nosing)
lib.point_light("stair_light", (SX, D + 2.2, 3.2), (0.8, 0.9, 1.0), 70, 0.3)
lib.box("stair_sign", (SX, D - 0.02, 2.45), (0.5, 0.03, 0.16),
        lib.mat_emit("stair_sign", (0.25, 1.0, 0.45), 2.5))
lib.text("stair_text", "EXIT", (SX, D - 0.04, 2.45), 0.1, m_dark)
lib.point_light("stair_sign_glow", (SX, D - 0.3, 2.4), (0.25, 1.0, 0.45), 4, 0.2)
lib.hotspot("exit", (SX, D + 0.05, 1.27), (SW + 0.05, 0.1, 2.55))

# ---------------------------------------------------------------- Sakurai
lib.add_character("sakurai", (-0.2, BY + 0.55, 0.0), facing=(0.1, -1.0), hotspot_min_z=1.15)
lib.area_light("sakurai_key", (-0.9, BY - 0.9, 2.2), 0.5, (1.0, 0.85, 0.9), 22,
               rot=(math.radians(40), 0, math.radians(-25)))

lib.camera((0.1, -0.2, 1.5), (0.2, D, 1.45), lens=24)
lib.world(color=(0.01, 0.005, 0.012), haze=0.012, haze_color=(1.0, 0.7, 0.9))
lib.finish(scene, args)
