# SPDX-License-Identifier: Apache-2.0
"""Dr. Imai's clinic, behind a laundromat.

A tiny surgery in green-white light: a dentist's chair under a surgical
lamp, a wall of shelves with implant boxes in neat rows, a records
terminal on a rolling cart, a curtain on a ceiling track, and a
doorway back into the laundromat, where washers turn in the dark.
Dr. Imai stands beside the chair.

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
random.seed(4242)

CLINIC = (0.85, 1.0, 0.92)

m_floor = lib.mat_grimy("tile", (0.55, 0.6, 0.57), (0.3, 0.33, 0.31), rough=(0.1, 0.35), scale=9)
m_wall = lib.mat_grimy("wall", (0.62, 0.7, 0.66), (0.4, 0.45, 0.42), scale=7)
m_ceiling = lib.mat_basic("ceiling", (0.7, 0.75, 0.72), rough=0.8)
m_chair = lib.mat_basic("chair", (0.15, 0.45, 0.42), rough=0.35)
m_steel = lib.mat_basic("steel", (0.75, 0.77, 0.8), rough=0.2, metal=1.0)
m_shelf = lib.mat_basic("shelf", (0.85, 0.86, 0.84), rough=0.5)
m_dark = lib.mat_basic("dark", (0.03, 0.03, 0.035), rough=0.4)
m_curtain = lib.mat_stripes("curtain", (0.6, 0.75, 0.7), (0.5, 0.65, 0.6), scale=12, rough=0.9)

W, D, H = 5.0, 4.6, 2.6
lib.box("floor", (0, D / 2, -0.05), (W, D + 1, 0.1), m_floor)
lib.box("ceiling", (0, D / 2, H + 0.05), (W, D + 1, 0.1), m_ceiling)
lib.box("back_wall", (0, D + 0.05, H / 2), (W, 0.1, H), m_wall)
lib.box("side_1", (W / 2 + 0.05, D / 2, H / 2), (0.1, D + 1, H), m_wall)
# The left wall, with the doorway into the laundromat near the back corner
# (any nearer and it falls out of the camera's view).
DY, DW, DH = 4.05, 0.85, 2.1
LX = -W / 2 - 0.05
front_end, back_start = DY - DW / 2, DY + DW / 2
lib.box("side_-1_front", (LX, (front_end - 0.5) / 2, H / 2), (0.1, front_end + 0.5, H), m_wall)
lib.box("side_-1_back", (LX, (back_start + D + 0.5) / 2, H / 2),
        (0.1, D + 0.5 - back_start, H), m_wall)
lib.box("side_-1_lintel", (LX, DY, (DH + H) / 2), (0.1, DW, H - DH), m_wall)
lib.area_light("ceiling_light", (0, 2.2, H - 0.05), (2.0, 1.0), CLINIC, 70)
lib.box("ceiling_fixture", (0, 2.2, H - 0.02), (2.0, 1.0, 0.03), lib.mat_emit("fixture", CLINIC, 4.0))

# ---------------------------------------------------------------- the chair and lamp
CX, CY = 0.3, 2.8
lib.box("chair_seat", (CX, CY, 0.6), (0.6, 0.7, 0.12), m_chair, bevel=0.04)
lib.box("chair_back", (CX, CY + 0.45, 0.95), (0.6, 0.12, 0.8), m_chair, bevel=0.04,
        rot=(math.radians(-25), 0, 0))
lib.box("chair_foot", (CX, CY - 0.55, 0.45), (0.5, 0.6, 0.1), m_chair, bevel=0.03,
        rot=(math.radians(20), 0, 0))
lib.cylinder("chair_post", (CX, CY, 0.28), 0.08, 0.5, m_steel)
lib.cylinder("chair_base", (CX, CY, 0.03), 0.35, 0.05, m_steel)
lib.cylinder("lamp_arm", (CX + 0.4, CY + 0.2, 2.25), 0.02, 0.7, m_steel, rot=(0, math.radians(60), 0))
lib.cylinder("lamp_head", (CX + 0.1, CY + 0.1, 2.0), 0.22, 0.1, m_steel)
lib.cylinder("lamp_glow", (CX + 0.1, CY + 0.1, 1.94), 0.18, 0.01, lib.mat_emit("lamp_glow", (1.0, 1.0, 0.95), 15.0))
lib.point_light("lamp_light", (CX + 0.1, CY + 0.1, 1.85), (1.0, 1.0, 0.95), 60, 0.15)
lib.hotspot("chair", (CX, CY, 0.8), (0.8, 1.6, 1.2))

# ---------------------------------------------------------------- implant shelves (back wall)
for j, z in enumerate((1.0, 1.4, 1.8)):
    lib.box(f"shelf_{j}", (-1.3, D - 0.15, z), (2.0, 0.28, 0.03), m_shelf)
    x = -2.2
    while x < -0.4:
        col = random.choice([(0.85, 0.85, 0.9), (0.3, 0.6, 0.9), (0.9, 0.3, 0.3), (0.95, 0.8, 0.2)])
        with lib.prop(f"implant_{j}_{x:.2f}", move=0.008, turn=3.0):
            lib.box(f"implant_{j}_{x:.2f}", (x, D - 0.17, z + 0.07), (0.14, 0.18, 0.12),
                    lib.mat_basic(f"implant_{j}_{x:.2f}", col, rough=0.4))
        x += 0.18
lib.hotspot("implants", (-1.3, D - 0.15, 1.45), (2.0, 0.3, 1.1))

# ---------------------------------------------------------------- terminal, curtain, door
TX, TY = 1.6, 2.0
with lib.prop("cart", move=0.04, turn=7.0):
    lib.box("cart", (TX, TY, 0.45), (0.6, 0.45, 0.9), m_steel)
    lib.box("terminal", (TX, TY + 0.1, 1.15), (0.45, 0.04, 0.32), m_dark)
    lib.box("terminal_screen", (TX, TY + 0.08, 1.15), (0.4, 0.01, 0.27), lib.mat_emit(
        "terminal_screen", (0.5, 1.0, 0.7), 2.5))
lib.hotspot("terminal", (TX, TY, 0.85), (0.65, 0.5, 0.9))
lib.cylinder("curtain_track", (1.9, 3.2, H - 0.1), 0.015, 2.4, m_steel, rot=(math.radians(90), 0, 0))
lib.box("curtain", (1.9, 3.9, 1.3), (0.03, 1.2, 2.2), m_curtain)
# The doorway into the laundromat, washers turning in the dark beyond.
for dy in (-1, 1):
    lib.box(f"door_jamb_{dy}", (-W / 2 + 0.02, DY + dy * (DW / 2 + 0.02), DH / 2), (0.04, 0.04, DH),
            m_steel)
lib.box("door_head", (-W / 2 + 0.02, DY, DH + 0.02), (0.04, DW + 0.08, 0.04), m_steel)
m_laundry = lib.mat_basic("laundry", (0.12, 0.13, 0.15), rough=0.7)
lib.box("laundry_floor", (-4.3, 4.0, -0.05), (3.4, 4.0, 0.1), m_laundry)
lib.box("laundry_ceiling", (-4.3, 4.0, H + 0.05), (3.4, 4.0, 0.1), m_laundry)
lib.box("laundry_back", (-4.3, 6.0, H / 2), (3.4, 0.1, H), m_laundry)
lib.box("laundry_side", (-6.0, 4.0, H / 2), (0.1, 4.0, H), m_laundry)
for k in range(4):
    wx = -2.95 - k * 0.65
    with lib.prop(f"washer_{k}", move=0.01, turn=1.5):
        lib.box(f"washer_{k}", (wx, 5.6, 0.45), (0.6, 0.65, 0.9), m_shelf)
        lib.cylinder(f"washer_door_{k}", (wx, 5.27, 0.5), 0.2, 0.02,
                     lib.mat_emit(f"washer_{k}", (0.5, 0.7, 1.0), 1.5),
                     rot=(math.radians(90), 0, 0))
lib.point_light("laundry_glow", (-3.4, 4.6, 1.2), (0.5, 0.7, 1.0), 20, 0.3)
lib.hotspot("door", (-W / 2 + 0.03, DY, DH / 2 + 0.02), (0.1, DW + 0.1, DH + 0.06))

# ---------------------------------------------------------------- Dr. Imai
lib.add_character("imai", (CX - 0.75, CY + 0.2, 0.0), facing=(0.35, -1.0))
lib.area_light("imai_key", (CX - 1.4, CY - 1.2, 2.2), 0.5, CLINIC, 16,
               rot=(math.radians(45), 0, math.radians(-30)))

lib.camera((0.2, -0.2, 1.55), (0.0, D, 1.35), lens=24)
lib.world(color=(0.015, 0.02, 0.018), haze=0.004, haze_color=(0.85, 1.0, 0.9))
lib.finish(scene, args)
