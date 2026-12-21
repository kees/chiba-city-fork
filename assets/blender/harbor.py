# SPDX-License-Identifier: Apache-2.0
"""Harbor Customs, warehouse 6, at night.

A customs yard under orange sodium lights. Stacked shipping containers
on the left; warehouse 6's big roller door ahead, its number painted
huge; the night inspector's portable office on the right, lit from
inside, with Inspector Fuse at the window; a parked forklift; a SUNNY
kiosk; wet concrete. Rain is added in the game.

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
# Sodium lights on the warehouse wall and a tall pole.
for x in (-4.5, 1.0, 6.5):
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
lib.box("cabin", (OX, OY, 1.45), (2.4, 4.0, 2.6), m_cabin)
lib.box("cabin_roof", (OX, OY, 2.8), (2.6, 4.2, 0.12), m_dark)
for dy in (-1.4, 1.4):
    lib.box(f"cabin_leg_{dy}", (OX, OY + dy, 0.08), (2.3, 0.2, 0.16), m_dark)
# The window faces the yard (toward -x); the room behind it is lit.
lib.box("window_hole", (OX - 1.21, OY - 0.3, 1.7), (0.04, 1.8, 1.0), m_dark)
lib.box("window_glow", (OX - 1.15, OY - 0.3, 1.7), (0.02, 1.7, 0.9),
        lib.mat_emit("window_glow", (1.0, 0.92, 0.75), 0.6))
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
FX, FY = -1.6, 8.2
lib.box("fork_body", (FX, FY, 0.7), (1.1, 1.8, 0.9), m_yellow, bevel=0.05)
lib.box("fork_mast", (FX, FY - 1.0, 1.5), (0.9, 0.12, 2.6), m_dark)
for dx in (-0.3, 0.3):
    lib.box(f"fork_tine_{dx}", (FX + dx, FY - 1.5, 0.12), (0.1, 1.0, 0.06), m_steel)
lib.box("fork_roof", (FX, FY + 0.2, 2.1), (1.1, 1.4, 0.06), m_dark)
lib.box("fork_screen", (FX, FY - 0.6, 1.35), (0.3, 0.02, 0.2),
        lib.mat_emit("fork_screen", (1.0, 0.75, 0.2), 3.0))
lib.hotspot("forklift", (FX, FY, 1.1), (1.2, 2.6, 2.2))
KX, KY = 2.6, 4.2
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
lib.sphere("gate_beacon", (GX, GY, 1.08), (0.035, 0.035, 0.045),
           lib.mat_emit("gate_beacon", (1.0, 0.45, 0.08), 5.0))
lib.text("gate_text", "EXIT", (GX, GY - 0.16, 0.78), 0.08, m_dark)
lib.point_light("gate_light", (GX - 0.3, GY - 0.9, 1.4), (1.0, 0.6, 0.3), 20, 0.1)
lib.box("gate_arm", (GX - 1.85, GY, 0.9), (3.4, 0.1, 0.1), lib.mat_stripes(
    "gate_arm", (0.9, 0.1, 0.1), (0.95, 0.95, 0.95), scale=6, rough=0.5))
lib.hotspot("gate", (GX, GY, 0.57), (0.4, 0.34, 1.14))

# ---------------------------------------------------------------- Fuse at the window
# Fuse stands in the yard outside his office, where the camera can see him.
lib.add_character("fuse", (2.9, 7.2, 0.0), facing=(-0.5, -1.0))
lib.area_light("fuse_key", (1.6, 5.4, 2.6), 0.6, (1.0, 0.82, 0.62), 45,
               rot=(math.radians(45), 0, math.radians(-30)))

lib.camera((-0.6, -0.5, 1.6), (1.0, 10.0, 2.2), lens=24)
lib.world(color=(0.01, 0.01, 0.015), haze=0.01, haze_color=(1.0, 0.75, 0.5))
lib.finish(scene, args)
