# SPDX-License-Identifier: Apache-2.0
"""The epilogue card for Haru, who is never shown: a door standing half
open onto warm light, potted plants on the step, and a red umbrella
leaning on the frame (the umbrella from the letters), in the rain.

Run: blender -b --factory-startup --python this.py -- --out PATH
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import lib  # noqa: E402

args = lib.parse_args()
scene = lib.reset_scene()
lib.setup_render(scene, args)
random.seed(1225)

WARM = (1.0, 0.72, 0.42)
FLOOR = -1.15        # the step's top
TOP = 0.78           # the doorway's head
wall = lib.mat_basic("wall", (0.07, 0.09, 0.11), rough=0.85)
frame = lib.mat_basic("frame", (0.18, 0.12, 0.08), rough=0.5)
wood = lib.mat_basic("door", (0.32, 0.17, 0.09), rough=0.45)
step = lib.mat_basic("step", (0.22, 0.22, 0.23), rough=0.9)
terracotta = lib.mat_basic("pot", (0.55, 0.24, 0.13), rough=0.7)
leaf = lib.mat_basic("leaf", (0.1, 0.32, 0.12), rough=0.6)
leaf_dark = lib.mat_basic("leaf_dark", (0.05, 0.2, 0.08), rough=0.6)
red = lib.mat_basic("umbrella", (0.62, 0.05, 0.06), rough=0.35)
black = lib.mat_basic("handle", (0.03, 0.03, 0.03), rough=0.4)

# The wall, with a doorway 0.9 wide; past it, a warm room.
lib.box("wall_l", (-1.25, 0.3, 0), (1.6, 0.15, 3.2), wall)
lib.box("wall_r", (1.25, 0.3, 0), (1.6, 0.15, 3.2), wall)
lib.box("lintel", (0, 0.3, TOP + 0.4), (0.9, 0.15, 0.8), wall)
for x in (-0.47, 0.47):
    lib.box(f"jamb_{x}", (x, 0.22, (FLOOR + TOP) / 2), (0.05, 0.05, TOP - FLOOR), frame)
lib.box("head", (0, 0.22, TOP + 0.025), (0.99, 0.05, 0.05), frame)
lib.box("room", (0, 1.4, 0), (2.0, 0.05, 3.2), lib.mat_emit("room", WARM, 1.6))
lib.box("room_floor", (0, 0.9, FLOOR - 0.02), (2.0, 1.2, 0.04),
        lib.mat_basic("room_floor", (0.45, 0.3, 0.18), rough=0.5))
lib.point_light("lamp", (-0.1, 0.9, 0.2), WARM, 90, 0.3)

# The door, hinged on the right and swung half open into the room.
swing = math.radians(55)
hinge_x, hinge_y = 0.44, 0.3
cx = hinge_x - 0.43 * math.cos(swing)
cy = hinge_y + 0.43 * math.sin(swing)
lib.box("door", (cx, cy, (FLOOR + TOP) / 2), (0.86, 0.04, TOP - FLOOR - 0.02), wood,
        rot=(0, 0, math.pi - swing))

# The step, and the plants on it.
lib.box("step", (0, -0.05, FLOOR - 0.06), (2.4, 0.6, 0.12), step)
for k, (x, y, r, h) in enumerate(((-0.78, -0.08, 0.13, 0.22), (-0.56, 0.0, 0.1, 0.17),
                                  (0.74, -0.04, 0.12, 0.2))):
    with lib.prop(f"pot_{k}", move=0.01, turn=4.0):
        lib.cone(f"pot_{k}", (x, y, FLOOR + h / 2), r * 0.8, r, h, terracotta)
        for j in range(7):
            a = random.uniform(0, 2 * math.pi)
            d = random.uniform(0, r * 0.6)
            s = random.uniform(0.6, 1.0) * r
            lib.sphere(f"leaf_{k}_{j}",
                       (x + math.cos(a) * d, y + math.sin(a) * d,
                        FLOOR + h + random.uniform(0.02, 0.18)),
                       (s, s, s * 1.3), leaf if j % 2 else leaf_dark)
# A tall one by the door, leaves climbing a stake.
lib.cone("pot_tall", (-0.68, 0.12, FLOOR + 0.14), 0.12, 0.15, 0.28, terracotta)
lib.cylinder("stake", (-0.68, 0.12, FLOOR + 0.6), 0.008, 0.7, frame)
for j in range(9):
    z = FLOOR + 0.35 + j * 0.06
    a = j * 2.4
    lib.sphere(f"tall_leaf_{j}", (-0.68 + math.cos(a) * 0.07, 0.12 + math.sin(a) * 0.05, z),
               (0.07, 0.03, 0.05), leaf if j % 2 else leaf_dark)

# The umbrella, closed, leaning on the left jamb: canopy, shaft, and the
# hooked handle at the top.
lean = math.radians(-14)
lib.cone("canopy", (-0.36, 0.08, FLOOR + 0.36), 0.012, 0.07, 0.7, red, rot=(0, lean, 0))
lib.cylinder("shaft", (-0.45, 0.08, FLOOR + 0.82), 0.008, 0.26, black, rot=(0, lean, 0))
lib.cylinder("hook", (-0.5, 0.08, FLOOR + 0.97), 0.012, 0.1, black,
             rot=(0, math.radians(70), 0))

# Rain in front of the step, lit by the doorway.
rain = lib.mat_emit("rain", (0.7, 0.8, 0.95), 0.6)
for i in range(60):
    lib.box(f"rain_{i}", (random.uniform(-1.1, 1.1), random.uniform(-1.4, -0.4),
                          random.uniform(-1.2, 1.4)), (0.004, 0.004, random.uniform(0.15, 0.3)),
            rain)
lib.point_light("street", (-1.6, -2.4, 1.6), (0.45, 0.6, 0.9), 90, 0.5)
# The doorway's light falling out across the step and the plants.
lib.point_light("spill", (0.0, -0.15, FLOOR + 0.7), WARM, 30, 0.3)

lib.camera((0.15, -4.2, -0.15), (0, 0, -0.2), lens=55)
lib.world(color=(0.004, 0.006, 0.01))
lib.finish(scene, args)
