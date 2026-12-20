# SPDX-License-Identifier: Apache-2.0
"""SUNNY's dialog portrait: the assistant's sun avatar on a panel screen.

Run: blender -b --factory-startup --python this.py -- --out PATH
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import lib  # noqa: E402

args = lib.parse_args()
scene = lib.reset_scene()
lib.setup_render(scene, args)

GOLD = (1.0, 0.68, 0.2)
face = lib.mat_emit("face", GOLD, 1.6)
rays = lib.mat_emit("rays", (1.0, 0.55, 0.15), 2.2)
ink = lib.mat_basic("ink", (0.04, 0.02, 0.0), rough=0.4)

# Screen: dark glass with faint horizontal scanlines.
lib.box("screen", (0, 0.05, 0), (3.0, 0.02, 3.6),
        lib.mat_stripes("glass", (0.02, 0.025, 0.035), (0.05, 0.04, 0.02), scale=40))

# The sun: a glowing disc ringed by rays.
lib.cylinder("disc", (0, 0, 0.15), 0.62, 0.04, face, rot=(math.radians(90), 0, 0), verts=64)
for i in range(16):
    a = 2 * math.pi * i / 16
    r = 0.86 if i % 2 == 0 else 0.8
    lib.box(f"ray_{i}", (math.cos(a) * r, 0, 0.15 + math.sin(a) * r),
            (0.06, 0.03, 0.2 if i % 2 == 0 else 0.12), rays,
            rot=(0, -a + math.pi / 2, 0))

# Eyes and a smile that is a little too wide.
for x in (-0.2, 0.2):
    lib.sphere(f"eye_{x}", (x, -0.03, 0.3), (0.07, 0.03, 0.09), ink)
for i in range(13):
    a = math.radians(200 + i * 140 / 12)
    lib.sphere(f"smile_{i}", (math.cos(a) * 0.36, -0.03, 0.12 + math.sin(a) * 0.3),
               (0.035, 0.03, 0.035), ink)

lib.point_light("glow", (0, -0.6, 0.2), GOLD, 30, 0.5)
lib.camera((0, -4.2, 0.0), (0, 0, 0.0), lens=60)
lib.world(color=(0.0, 0.0, 0.0))
lib.finish(scene, args)
