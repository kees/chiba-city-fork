# SPDX-License-Identifier: Apache-2.0
"""The epilogue card for the sleepers walking out: one Kanshin Customer
Futures pod (the shape assets/blender/kcf.py builds), its lid raised, its
gold light dark, empty, and rain on the glass wall behind it.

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
random.seed(3112)

WHITE = (0.97, 0.97, 0.98)
pod = lib.mat_basic("pod", WHITE, rough=0.2)
inner = lib.mat_basic("inner", (0.85, 0.87, 0.9), rough=0.6)
glass = lib.mat_basic("pod_window", (0.6, 0.7, 0.75), rough=0.05)
floor = lib.mat_basic("floor", (0.9, 0.9, 0.91), rough=0.1)

# The pod: KCF's 0.8 x 1.2 x 0.7 box, built as a shell so it can stand
# open: a base, four walls, and the windowed lid hinged at the back.
W, L, H, T = 0.8, 1.2, 0.7, 0.06
lib.box("base", (0, 0, T / 2), (W, L, T), pod, bevel=0.03)
for side in (-1, 1):
    lib.box(f"side_{side}", (side * (W - T) / 2, 0, H * 0.4), (T, L, H * 0.8), pod, bevel=0.03)
lib.box("front", (0, -(L - T) / 2, H * 0.4), (W, T, H * 0.8), pod, bevel=0.03)
lib.box("back", (0, (L - T) / 2, H * 0.4), (W, T, H * 0.8), pod, bevel=0.03)
lib.box("bed", (0, 0.02, T + 0.05), (W - 2 * T, L - 2 * T, 0.1), inner, bevel=0.04)
lib.box("pillow", (0, 0.38, T + 0.14), (0.42, 0.22, 0.08), inner, bevel=0.04)
# The lid, raised about its back edge.
lift = math.radians(68)
lid_len = L
hz = H * 0.8
cy = L / 2 - (lid_len / 2) * math.cos(lift)
cz = hz + (lid_len / 2) * math.sin(lift)
lib.box("lid", (0, cy, cz), (W, lid_len, 0.08), pod, bevel=0.03, rot=(-lift, 0, 0))
off = 0.045
lib.box("lid_window", (0, cy - off * math.sin(lift), cz - off * math.cos(lift)),
        (0.5, 0.6, 0.02), glass, rot=(-lift, 0, 0))
# The gold light at the front, dark now.
lib.box("pod_light", (0, -L / 2 - 0.005, H * 0.5), (0.06, 0.01, 0.03),
        lib.mat_basic("light_off", (0.25, 0.2, 0.1), rough=0.3))

# The white floor, and the glass wall behind with rain running down it.
lib.box("floor", (0, 1.5, -0.03), (6, 6, 0.06), floor)
lib.box("glass_wall", (0, 1.9, 1.2), (6, 0.05, 2.6),
        lib.mat_basic("night_glass", (0.03, 0.05, 0.08), rough=0.05))
rain = lib.mat_emit("rain", (0.65, 0.78, 0.95), 0.9)
for i in range(70):
    lib.box(f"streak_{i}", (random.uniform(-1.6, 1.6), 1.86, random.uniform(0.1, 2.4)),
            (0.006, 0.004, random.uniform(0.08, 0.4)), rain)

lib.area_light("ceiling", (0, 0.2, 2.6), (2.5, 2.5), (1.0, 0.98, 0.95), 160)
lib.point_light("dawn", (1.8, 1.5, 1.6), (0.55, 0.7, 1.0), 40, 0.6)

lib.camera((1.7, -3.1, 1.75), (0, 0.2, 0.55), lens=48)
lib.world(color=(0.02, 0.025, 0.035))
lib.finish(scene, args)
