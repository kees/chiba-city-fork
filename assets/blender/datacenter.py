# SPDX-License-Identifier: Apache-2.0
"""Makuhari Digital Harbor: a data center lobby at night.

A cold glass lobby with nobody in it. Ahead, a glass wall onto the server
hall, rows of racks blinking blue and green. A reception desk staffed by
a SUNNY panel, a turnstile, a squat security robot on patrol, and a
maintenance console by the hall door, and a fire exit on the right wall.
The copy physically runs here.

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
lib.box("glass_base", (0, D + 0.05, 0.1), (W, 0.12, 0.2), m_frame)
lib.box("glass_top", (0, D + 0.05, H - 0.1), (W, 0.12, 0.2), m_frame)
for x in (-3.0, -1.0, 1.0, 3.0):
    lib.box(f"glass_mullion_{x}", (x, D + 0.05, H / 2), (0.06, 0.1, H), m_frame)
for row in range(4):
    for col in range(-4, 5):
        x = col * 1.0
        y = D + 1.5 + row * 1.6
        lib.box(f"rack_{row}_{col}", (x, y, 1.1), (0.7, 1.0, 2.2), m_rack)
        for k in range(10):
            if random.random() < 0.6:
                lib.box(f"led_{row}_{col}_{k}", (x + random.uniform(-0.25, 0.25), y - 0.51,
                                                 0.3 + k * 0.18), (0.03, 0.01, 0.02),
                        lib.mat_emit(f"led_{row}_{col}_{k}", random.choice(LEDS), 12.0))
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
lib.box("sunny_panel", (RX, RY + 0.2, 1.45), (0.7, 0.04, 0.5),
        lib.mat_emit("sunny_panel", (1.0, 0.72, 0.25), 3.0))
lib.text("sunny_face", ": )", (RX, RY + 0.17, 1.45), 0.2, m_dark)
# On the part of the desk front the camera sees (its left end is out of
# frame), so the whole label reads.
lib.text("sunny_label", "RECEPTION BY SUNNY", (RX + 0.35, RY - 0.36, 0.85), 0.07, m_dark)
lib.hotspot("reception", (RX, RY, 1.0), (1.9, 0.8, 1.9))

# ---------------------------------------------------------------- turnstile and robot
for dx in (-0.45, 0.45):
    lib.box(f"turnstile_{dx}", (0.4 + dx, 3.0, 0.5), (0.18, 0.9, 1.0), m_frame)
lib.box("turnstile_glass", (0.4, 3.0, 0.75), (0.7, 0.02, 0.6), lib.mat_basic(
    "turnstile_glass", (0.6, 0.75, 0.85), rough=0.05))
lib.box("turnstile_light", (0.4 + 0.45, 2.55, 1.02), (0.1, 0.02, 0.04),
        lib.mat_emit("turnstile_light", (1.0, 0.15, 0.15), 6.0))
lib.hotspot("turnstile", (0.4, 3.0, 0.6), (1.2, 1.0, 1.2))
BX, BY = 1.6, 4.4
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

lib.camera((-0.3, -0.4, 1.55), (0.3, D + 2, 1.4), lens=24)
lib.world(color=(0.02, 0.025, 0.03), haze=0.004, haze_color=(0.8, 0.9, 1.0))
lib.finish(scene, args)
