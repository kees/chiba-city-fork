# SPDX-License-Identifier: Apache-2.0
"""The Mizuchi Repossession Depot: Kuroda's office.

A small, very tidy office with a glass wall onto the storage floor, where
repossessed capsules are stacked three high, each glowing faint blue
because somebody is sleeping off a debt inside. Kuroda stands behind
his desk of perfectly squared paper stacks. A claims terminal on a side
table, a tea kettle, a filing cabinet, and a wall of identical Employee
of the Month plaques.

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
random.seed(917)

BLUE = (0.35, 0.65, 1.0)
TUBE = (0.9, 0.95, 1.0)

m_floor = lib.mat_grimy("office_floor", (0.16, 0.15, 0.14), (0.08, 0.075, 0.07), scale=6)
m_wall = lib.mat_grimy("office_wall", (0.42, 0.43, 0.42), (0.25, 0.25, 0.25), scale=7)
m_ceiling = lib.mat_basic("ceiling", (0.3, 0.3, 0.3), rough=0.8)
m_desk = lib.mat_basic("desk", (0.32, 0.33, 0.34), rough=0.4, metal=0.5)
m_paper = lib.mat_basic("paper", (0.92, 0.9, 0.84), rough=0.8)
m_dark = lib.mat_basic("dark", (0.03, 0.03, 0.035), rough=0.5)
m_frame = lib.mat_basic("frame", (0.55, 0.45, 0.2), rough=0.3, metal=0.8)
m_capsule = lib.mat_basic("capsule", (0.8, 0.82, 0.85), rough=0.3)
m_glass = lib.mat_basic("window_frame", (0.2, 0.2, 0.22), rough=0.3, metal=0.6)

W, D, H = 5.6, 4.6, 2.7
# ---------------------------------------------------------------- office
lib.box("floor", (0, D / 2, -0.05), (W, D + 1, 0.1), m_floor)
lib.box("ceiling", (0, D / 2, H + 0.05), (W, D + 1, 0.1), m_ceiling)
lib.box("left_wall", (-W / 2 - 0.05, D / 2, H / 2), (0.1, D + 1, H), m_wall)
lib.box("right_wall", (W / 2 + 0.05, D / 2, H / 2), (0.1, D + 1, H), m_wall)
# The back wall is mostly window onto the storage floor.
lib.box("back_low", (0, D + 0.05, 0.45), (W, 0.1, 0.9), m_wall)
lib.box("back_high", (0, D + 0.05, 2.55), (W, 0.1, 0.3), m_wall)
for x in (-2.0, -0.7, 0.6, 1.9):
    lib.box(f"mullion_{x}", (x, D + 0.05, 1.65), (0.06, 0.08, 1.5), m_glass)
lib.box("sill", (0, D, 0.92), (W, 0.2, 0.04), m_glass)
lib.area_light("tube", (0, 2.0, H - 0.05), (2.4, 0.3), TUBE, 60)
lib.box("tube_fixture", (0, 2.0, H - 0.02), (2.4, 0.3, 0.04), lib.mat_emit("tube_fixture", TUBE, 6.0))

# ---------------------------------------------------------------- storage floor
for row in range(3):
    for col in range(6):
        for level in range(3):
            x = -4.0 + col * 1.6
            y = D + 2.5 + row * 2.4
            z = 0.55 + level * 1.15
            lit = random.random() < 0.55
            # Stacked by forklift, so never quite in line.
            with lib.prop(f"cap_{row}_{col}_{level}", move=0.05, turn=2.0):
                lib.box(f"cap_{row}_{col}_{level}", (x, y, z), (1.4, 2.0, 1.05), m_capsule,
                        bevel=0.08)
                lib.cylinder(f"hatch_{row}_{col}_{level}", (x, y - 1.01, z), 0.32, 0.02,
                             lib.mat_emit(f"hatch_{row}_{col}_{level}", BLUE, 2.5)
                             if lit else m_dark, rot=(math.radians(90), 0, 0))
lib.area_light("storage_light", (0, D + 5.0, 4.5), (10, 6), BLUE, 120)
lib.box("storage_floor", (0, D + 6, -0.06), (14, 10, 0.1), m_floor)
lib.box("storage_back", (0, D + 11, 3), (14, 0.1, 6), lib.mat_basic(
    "storage_back", (0.04, 0.05, 0.07), rough=0.8))
lib.hotspot("storage", (0, D + 0.1, 1.65), (W - 0.5, 0.1, 1.4))

# ---------------------------------------------------------------- desk and paper
DY = 2.6
lib.box("desk", (0.2, DY, 0.72), (2.0, 0.9, 0.06), m_desk)
for dx in (-0.75, 1.15):
    lib.box(f"desk_leg_{dx}", (dx, DY, 0.36), (0.06, 0.8, 0.72), m_desk)
lib.box("desk_modesty", (0.2, DY - 0.42, 0.42), (1.9, 0.03, 0.55), m_desk)
for k, (px, n) in enumerate(((-0.45, 14), (-0.05, 22), (0.75, 9))):
    for j in range(n):
        with lib.prop(f"paper_{k}_{j}", move=0.008, turn=3.0):
            lib.box(f"paper_{k}_{j}", (px, DY + 0.05, 0.76 + j * 0.008), (0.3, 0.4, 0.006),
                    m_paper)
lib.box("nameplate", (0.2, DY - 0.38, 0.79), (0.45, 0.04, 0.1), m_frame)
lib.text("nameplate_text", "KURODA", (0.2, DY - 0.405, 0.79), 0.06, m_dark)
lib.hotspot("desk", (0.2, DY, 0.85), (2.0, 0.9, 0.3))

# ---------------------------------------------------------------- side wall details
# Employee of the Month plaques on the left wall above the cabinet, where
# the camera sees it: twelve hooks, eleven plaques, all the same face.
for k in range(12):
    px = 3.86 + (k % 4) * 0.21
    pz = 2.3 - (k // 4) * 0.34
    lib.box(f"plaque_hook_{k}", (-W / 2 + 0.01, px, pz + 0.16), (0.02, 0.02, 0.02), m_glass)
    if k == 11:
        continue
    with lib.prop(f"plaque_{k}", move=0.0, tilt=2.5, hang="X"):
        lib.box(f"plaque_{k}", (-W / 2 + 0.02, px, pz), (0.03, 0.18, 0.26), m_frame)
        lib.box(f"plaque_photo_{k}", (-W / 2 + 0.04, px, pz + 0.03), (0.01, 0.11, 0.13),
                lib.mat_basic(f"plaque_photo_{k}", (0.35, 0.33, 0.32), rough=0.6))
lib.hotspot("plaques", (-W / 2 + 0.03, 4.175, 1.96), (0.06, 0.82, 0.96))
# Claims terminal and kettle on a side table, right of the desk and well
# inside the frame (it sat at the camera's lower right edge, one corner
# showing), turned toward the camera, its screen lit enough to spill
# teal on the table and wall: the jack-in point should read as one.
TX, TY = 1.65, 3.35
TEAL = (0.2, 0.95, 0.85)
TURN = math.radians(-30)
lib.box("side_table", (TX, TY, 0.4), (0.8, 0.6, 0.8), m_desk)
lib.box("terminal", (TX, TY + 0.1, 1.06), (0.56, 0.06, 0.42), m_dark,
        rot=(math.radians(-10), 0, TURN))
lib.box("terminal_screen", (TX - 0.018, TY + 0.07, 1.06), (0.5, 0.01, 0.36),
        lib.mat_emit("terminal_screen", TEAL, 1.8), rot=(math.radians(-10), 0, TURN))
lib.point_light("terminal_spill", (TX - 0.25, TY - 0.45, 1.1), TEAL, 15, 0.2)
lib.cylinder("kettle", (TX + 0.27, TY - 0.15, 0.9), 0.08, 0.18, lib.mat_basic(
    "kettle", (0.7, 0.7, 0.72), rough=0.2, metal=1.0))
# The hotspot hugs the terminal, clear of the door, and starts above the
# desk's top edge in front of it.
lib.hotspot("terminal", (TX - 0.02, TY + 0.06, 1.17), (0.6, 0.3, 0.34))
lib.box("cabinet", (-2.2, 3.6, 0.65), (0.6, 0.6, 1.3), m_desk)
# Four drawers on its front, toward the camera, each with a pull and a
# card holder, between a plinth and the top.
for k in range(4):
    dz = 0.06 + 0.3 * k + 0.15
    lib.box(f"cabinet_drawer_{k}", (-2.2, 3.29, dz), (0.54, 0.02, 0.28), m_desk, bevel=0.005)
    lib.box(f"cabinet_pull_{k}", (-2.2, 3.27, dz - 0.03), (0.16, 0.025, 0.03), m_frame)
    lib.box(f"cabinet_card_{k}", (-2.2, 3.278, dz + 0.07), (0.1, 0.005, 0.05), m_paper)
lib.hotspot("cabinet", (-2.2, 3.6, 0.65), (0.65, 0.65, 1.35))
# The door out, on the right wall under a lit sign, brought forward from
# the back corner (back edge at 4.0 m) so it reads clear of the side
# table; its front edge runs a little past the frame.
DOY = 4.0 - 0.49
lib.box("door_frame", (W / 2 - 0.01, DOY, 1.05), (0.04, 0.98, 2.1), m_glass)
lib.box("door", (W / 2 - 0.03, DOY, 1.0), (0.04, 0.86, 2.0), lib.mat_basic(
    "door", (0.3, 0.31, 0.32), rough=0.5, metal=0.3))
lib.box("door_handle", (W / 2 - 0.07, DOY - 0.32, 1.0), (0.04, 0.03, 0.16), m_frame)
lib.box("exit_sign", (W / 2 - 0.03, DOY, 2.3), (0.03, 0.4, 0.14),
        lib.mat_emit("exit_sign", (0.25, 1.0, 0.45), 4.0))
lib.text("exit_text", "EXIT", (W / 2 - 0.05, DOY, 2.3), 0.09,
         lib.mat_basic("exit_ink", (0, 0.05, 0.02), rough=0.5), rot=lib.text_rot((-1, 0)))
lib.hotspot("door", (W / 2 - 0.03, DOY, 1.05), (0.06, 0.98, 2.1))

# ---------------------------------------------------------------- Kuroda
lib.add_character("kuroda", (0.25, DY + 0.65, 0.0), facing=(0.0, -1.0), hotspot_min_z=0.8)
lib.area_light("kuroda_key", (-0.6, DY - 1.2, 2.3), 0.5, (1.0, 0.95, 0.9), 18,
               rot=(math.radians(45), 0, math.radians(-30)))

lib.camera((0.1, -0.3, 1.55), (0.2, D, 1.45), lens=24)
lib.world(color=(0.01, 0.012, 0.016), haze=0.006, haze_color=(0.8, 0.9, 1.0))
lib.finish(scene, args)
