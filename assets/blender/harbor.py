# SPDX-License-Identifier: Apache-2.0
"""Harbor Customs, warehouse 6, at night.

A customs yard under orange sodium lights. Stacked shipping containers
on the left; warehouse 6's big roller door ahead, its number painted
huge; the night inspector's portable office on the right, lit from
inside, with Inspector Fuse standing in it at the window; a forklift
parked side-on; a SUNNY kiosk in the yard; wet concrete. Rain is added
in the game.

Run with tools/art.sh (blender -b --python this.py -- --out ...).
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402
from parts import sunny_logo  # noqa: E402

args = lib.parse_args()
scene = lib.reset_scene()
lib.setup_render(scene, args)
random.seed(606)

SODIUM = (1.0, 0.6, 0.25)
CONTAINERS = [(0.55, 0.12, 0.08), (0.1, 0.25, 0.45), (0.15, 0.35, 0.2), (0.6, 0.45, 0.1),
              (0.35, 0.35, 0.38)]

m_ground = lib.mat_grimy("wet_concrete", (0.09, 0.09, 0.095), (0.035, 0.035, 0.04),
                         rough=(0.05, 0.4), scale=3)
m_wall = lib.mat_grimy("warehouse_wall", (0.22, 0.23, 0.25), (0.1, 0.1, 0.11), scale=4)
m_door = lib.mat_stripes("roller_door", (0.32, 0.33, 0.35), (0.2, 0.21, 0.23), scale=40,
                         rough=0.6)
m_paint = lib.mat_basic("paint", (0.85, 0.82, 0.7), rough=0.7)
m_dark = lib.mat_basic("dark", (0.03, 0.03, 0.035), rough=0.5)
m_cabin = lib.mat_grimy("cabin", (0.55, 0.55, 0.5), (0.3, 0.3, 0.28), scale=6)
m_yellow = lib.mat_basic("forklift", (0.75, 0.55, 0.05), rough=0.4)
m_steel = lib.mat_basic("steel", (0.5, 0.5, 0.52), rough=0.35, metal=1.0)


def container(name, loc, rot_z, color):
    # Set down by a crane: a few centimeters and a degree or two off.
    with lib.prop(name, move=0.08, turn=1.5):
        lib.box(name, loc, (2.44, 6.0, 2.6), lib.mat_stripes(name, color,
                tuple(c * 0.6 for c in color), scale=30, rough=0.6), rot=(0, 0, rot_z))


# ---------------------------------------------------------------- yard
lib.box("ground", (0, 10, -0.05), (40, 40, 0.1), m_ground)
# Warehouse 6 ahead, wide and tall.
WY = 13.0
lib.box("warehouse", (1.0, WY + 3, 4.0), (18, 6, 8), m_wall)
lib.box("roller_door", (1.0, WY - 0.02, 2.6), (6.0, 0.1, 5.2), m_door)
lib.box("door_frame", (1.0, WY - 0.06, 5.3), (6.4, 0.12, 0.3), m_dark)
six = lib.text("big_six", "6", (1.0, WY - 0.05, 6.6), 2.0, m_paint)
lib.text("warehouse_label", "BONDED WAREHOUSE", (1.0, WY - 0.05, 5.6), 0.35, m_paint)
lib.hotspot("warehouse", (1.0, WY, 2.6), (6.2, 0.2, 5.3))
# Sodium lights on the warehouse wall and a tall pole. None in the middle:
# a lamp there sat in the painted "6" and made the numeral glow.
for x in (-4.5, 6.5):
    lib.box(f"wall_lamp_{x}", (x, WY - 0.3, 7.0), (0.6, 0.3, 0.2),
            lib.mat_emit(f"wall_lamp_{x}", SODIUM, 25.0))
    lib.point_light(f"wall_light_{x}", (x, WY - 0.8, 6.8), SODIUM, 420, 0.3)
lib.cylinder("pole", (-6.0, 6.0, 4.5), 0.12, 9.0, m_steel)
lib.box("pole_lamp", (-5.4, 6.0, 8.9), (1.2, 0.4, 0.2), lib.mat_emit("pole_lamp", SODIUM, 25.0))
lib.point_light("pole_light", (-5.4, 6.0, 8.6), SODIUM, 700, 0.4)

# ---------------------------------------------------------------- containers (left)
container("c_a", (-5.5, 9.0, 1.3), math.radians(90), CONTAINERS[0])
container("c_b", (-5.5, 9.0, 3.9), math.radians(90), CONTAINERS[1])
container("c_c", (-6.2, 5.6, 1.3), math.radians(90), CONTAINERS[2])
container("c_d", (-6.0, 12.0, 1.3), math.radians(90), CONTAINERS[3])
container("c_e", (-9.0, 8.0, 1.3), 0.0, CONTAINERS[4])
lib.hotspot("containers", (-5.5, 9.0, 2.6), (6.0, 2.5, 5.2))

# ---------------------------------------------------------------- inspector's office (right)
OX, OY = 4.6, 6.2
# A hollow cabin (walls, floor, roof), so Fuse can stand inside at its
# window. The window opens on the yard (toward -x): y from WIN_Y0 to
# WIN_Y1, z from WIN_Z0 to WIN_Z1.
CW, CD, CZ0, CZ1, T = 2.4, 4.0, 0.15, 2.75, 0.08
WIN_Y0, WIN_Y1, WIN_Z0, WIN_Z1 = OY - 1.15, OY + 0.55, 1.2, 2.2
FRONT = OX - CW / 2 + T / 2
lib.box("cabin_back", (OX + CW / 2 - T / 2, OY, (CZ0 + CZ1) / 2), (T, CD, CZ1 - CZ0), m_cabin)
for side in (-1, 1):
    lib.box(f"cabin_side_{side}", (OX, OY + side * (CD / 2 - T / 2), (CZ0 + CZ1) / 2),
            (CW, T, CZ1 - CZ0), m_cabin)
lib.box("cabin_floor", (OX, OY, CZ0 + 0.04), (CW, CD, 0.08), m_dark)
# The front wall, built around the window opening.
lib.box("cabin_front_low", (FRONT, OY, (CZ0 + WIN_Z0) / 2), (T, CD, WIN_Z0 - CZ0), m_cabin)
lib.box("cabin_front_high", (FRONT, OY, (WIN_Z1 + CZ1) / 2), (T, CD, CZ1 - WIN_Z1), m_cabin)
lib.box("cabin_front_left", (FRONT, (OY - CD / 2 + WIN_Y0) / 2, (WIN_Z0 + WIN_Z1) / 2),
        (T, WIN_Y0 - (OY - CD / 2), WIN_Z1 - WIN_Z0), m_cabin)
lib.box("cabin_front_right", (FRONT, (WIN_Y1 + OY + CD / 2) / 2, (WIN_Z0 + WIN_Z1) / 2),
        (T, OY + CD / 2 - WIN_Y1, WIN_Z1 - WIN_Z0), m_cabin)
for z in (WIN_Z0, WIN_Z1):
    lib.box(f"window_frame_{z}", (FRONT - 0.03, OY - 0.3, z), (0.06, WIN_Y1 - WIN_Y0 + 0.06, 0.05),
            m_dark)
for y in (WIN_Y0, WIN_Y1):
    lib.box(f"window_post_{y}", (FRONT - 0.03, y, (WIN_Z0 + WIN_Z1) / 2), (0.06, 0.05, 1.0),
            m_dark)
# A desk behind him, under the lamp.
lib.box("cabin_desk", (OX + 0.6, OY + 0.5, 0.9), (0.9, 1.4, 0.05), m_dark)
lib.box("cabin_roof", (OX, OY, 2.8), (2.6, 4.2, 0.12), m_dark)
for dy in (-1.4, 1.4):
    lib.box(f"cabin_leg_{dy}", (OX, OY + dy, 0.08), (2.3, 0.2, 0.16), m_dark)
lib.box("window_sill", (OX - 1.28, OY - 0.3, 1.18), (0.18, 1.9, 0.05), m_paint)
lib.text("cabin_sign", "CUSTOMS  NIGHT INSPECTION", (OX - 1.23, OY, 2.45), 0.16, m_dark,
         rot=lib.text_rot((-1, 0)))
lib.area_light("cabin_inside", (OX - 0.2, OY - 0.3, 2.5), (1.5, 1.5), (1.0, 0.92, 0.75), 50,
               rot=(0, 0, 0))
# A stack of stamped forms on the sill.
for k in range(4):
    with lib.prop(f"forms_{k}", move=0.01, turn=6.0):
        lib.box(f"forms_{k}", (OX - 1.3, OY + 0.4, 1.22 + k * 0.012), (0.2, 0.28, 0.01),
                lib.mat_basic(f"forms_{k}", (0.9, 0.88, 0.8), rough=0.8))
lib.hotspot("forms", (OX - 1.3, OY + 0.4, 1.24), (0.3, 0.35, 0.1))

# ---------------------------------------------------------------- forklift and kiosk
# Parked side-on to the camera, forks toward the warehouse door: a yellow
# body, a counterweight, an open mast of two rails, and an overhead guard
# on thin posts, so it reads as a forklift and not a slab.
FX, FY = -1.6, 8.2
lib.box("fork_body", (FX, FY, 0.7), (1.8, 1.1, 0.9), m_yellow, bevel=0.05)
lib.box("fork_weight", (FX - 0.95, FY, 0.65), (0.3, 1.1, 0.8), m_dark, bevel=0.04)
for dy in (-0.42, 0.42):
    lib.box(f"fork_rail_{dy}", (FX + 1.0, FY + dy, 1.4), (0.12, 0.08, 2.6), m_steel)
for z in (0.45, 2.55):
    lib.box(f"fork_cross_{z}", (FX + 1.0, FY, z), (0.1, 0.92, 0.08), m_steel)
for dy in (-0.3, 0.3):
    lib.box(f"fork_tine_{dy}", (FX + 1.55, FY + dy, 0.12), (1.0, 0.1, 0.06), m_steel)
lib.box("fork_roof", (FX - 0.1, FY, 2.1), (1.2, 1.1, 0.05), m_dark)
for dx in (-0.6, 0.45):
    for dy in (-0.5, 0.5):
        lib.box(f"fork_post_{dx}_{dy}", (FX + dx, FY + dy, 1.6), (0.05, 0.05, 1.0), m_dark)
m_fork_screen = lib.mat_emit("fork_screen", (1.0, 0.75, 0.2), 3.0)
lib.box("fork_screen", (FX + 0.2, FY - 0.56, 1.35), (0.3, 0.02, 0.2), m_fork_screen)
# A tiny SUNNY logo in the screen's corner, in ink, its face in the
# screen's gold: even the forklift is rated.
sunny_logo.build("fork_sun", (FX + 0.1, FY - 0.575, 1.4), (0, -1), 0.04,
                 m_dark, m_dark, m_fork_screen)
lib.hotspot("forklift", (FX + 0.2, FY, 1.1), (3.0, 1.2, 2.2))
# In the open yard, left of the office window as the camera sees it, so
# it no longer stands between the camera and Fuse.
KX, KY = 2.6, 7.6
lib.box("kiosk", (KX, KY, 0.9), (0.5, 0.4, 1.8), lib.mat_basic("kiosk", (0.9, 0.9, 0.92),
                                                               rough=0.4))
lib.box("kiosk_face", (KX, KY - 0.21, 1.2), (0.4, 0.01, 0.5),
        lib.mat_emit("kiosk_face", (1.0, 0.72, 0.25), 3.0))
lib.text("kiosk_text", "SUNNY", (KX, KY - 0.22, 1.55), 0.09, lib.mat_emit(
    "kiosk_ink", (1.0, 0.85, 0.5), 3.0))
lib.hotspot("kiosk", (KX, KY, 0.9), (0.55, 0.45, 1.85))

# The yard gate, just ahead: a barrier housing right of the lane, its arm
# down across it, and the road back into the city behind the camera.
GX, GY = 0.3, 3.2
lib.box("gate_housing", (GX, GY, 0.5), (0.34, 0.3, 1.0), m_yellow, bevel=0.03)
lib.box("gate_cap", (GX, GY, 1.02), (0.38, 0.34, 0.04), m_dark)
# An amber dome that glows; switched off (the beacon blinks, see
# assets/fx/harbor.json) it reads as an unlit lamp, not a black ball.
lib.sphere("gate_beacon", (GX, GY, 1.08), (0.035, 0.035, 0.045),
           lib.mat_basic("gate_beacon", (0.55, 0.28, 0.06), rough=0.25,
                         emit=(1.0, 0.45, 0.08), strength=5.0))
lib.text("gate_text", "EXIT", (GX, GY - 0.16, 0.78), 0.08, m_dark)
lib.point_light("gate_light", (GX - 0.3, GY - 0.9, 1.4), (1.0, 0.6, 0.3), 20, 0.1)
lib.box("gate_arm", (GX - 1.85, GY, 0.9), (3.4, 0.1, 0.1), lib.mat_stripes(
    "gate_arm", (0.9, 0.1, 0.1), (0.95, 0.95, 0.95), scale=6, rough=0.5))
lib.hotspot("gate", (GX, GY, 0.57), (0.4, 0.34, 1.14))

# ---------------------------------------------------------------- Fuse at the window
# Inside his office, at the window, watching the yard; the walls hide him
# below the sill, so his hotspot starts there.
lib.add_character("fuse", (OX - 0.75, OY - 0.3, CZ0 + 0.08), facing=(-1.0, -0.6),
                  hotspot_min_z=WIN_Z0,
                  hotspot_through=[(FRONT, y, z) for y in (WIN_Y0, WIN_Y1)
                                   for z in (WIN_Z0, WIN_Z1)])
lib.point_light("fuse_key", (FRONT + 0.25, OY - 0.9, 2.0), (1.0, 0.85, 0.65), 18, 0.3)

lib.camera((-0.6, -0.5, 1.6), (1.0, 10.0, 2.2), lens=24)
lib.world(color=(0.01, 0.01, 0.015), haze=0.01, haze_color=(1.0, 0.75, 0.5))
lib.finish(scene, args)
