# SPDX-License-Identifier: Apache-2.0
"""The Kanshin call center: SUNNY's human staff, late shift.

Rows of desks under yellow monitor glow, each with a headset on a hook.
A wall banner counts the day's five-star reviews. Motivational posters
(SMILE: THEY CAN HEAR IT). Team Lead Aoki stands at the lead's desk in
the foreground; the break room door is to the left; the lobby kiosk
that asks you to rate the building is by the entrance on the right.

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
random.seed(5555)

GOLD = (1.0, 0.72, 0.25)
TUBE = (1.0, 0.97, 0.9)

m_floor = lib.mat_stripes("carpet", (0.22, 0.2, 0.17), (0.18, 0.16, 0.14), scale=30, rough=0.95)
m_wall = lib.mat_basic("wall", (0.82, 0.8, 0.72), rough=0.7)
m_ceiling = lib.mat_basic("ceiling", (0.9, 0.9, 0.88), rough=0.8)
m_desk = lib.mat_basic("desk", (0.85, 0.84, 0.8), rough=0.4)
m_divider = lib.mat_basic("divider", (0.55, 0.5, 0.3), rough=0.8)
m_dark = lib.mat_basic("dark", (0.03, 0.03, 0.035), rough=0.4)
m_poster = lib.mat_basic("poster", (0.95, 0.85, 0.3), rough=0.6)
m_chair = lib.mat_basic("chair", (0.08, 0.09, 0.11), rough=0.8)
m_chair_frame = lib.mat_basic("chair_frame", (0.04, 0.04, 0.045), rough=0.35, metal=0.3)

W, D, H = 9.0, 9.0, 3.0
lib.box("floor", (0, D / 2, -0.05), (W, D + 2, 0.1), m_floor)
lib.box("ceiling", (0, D / 2, H + 0.05), (W, D + 2, 0.1), m_ceiling)
lib.box("back_wall", (0, D + 0.05, H / 2), (W, 0.1, H), m_wall)
for side in (-1, 1):
    lib.box(f"side_{side}", (side * (W / 2 + 0.05), D / 2, H / 2), (0.1, D + 2, H), m_wall)
for i in range(4):
    for x in (-2.5, 0.0, 2.5):
        lib.box(f"tube_{i}_{x}", (x, 2.0 + i * 2.0, H - 0.02), (1.2, 0.2, 0.03),
                lib.mat_emit(f"tube_{i}_{x}", TUBE, 8.0))
    lib.area_light(f"tube_light_{i}", (0, 2.0 + i * 2.0, H - 0.08), (7.0, 0.4), TUBE, 90)

# ---------------------------------------------------------------- desk rows
for row in range(4):
    y = 3.4 + row * 1.4
    for col in range(-3, 4):
        x = col * 1.15
        lib.box(f"desk_{row}_{col}", (x, y, 0.72), (1.0, 0.6, 0.04), m_desk)
        lib.box(f"divider_{row}_{col}", (x, y + 0.32, 0.95), (1.05, 0.04, 0.5), m_divider)
        glow = random.uniform(1.5, 3.0)
        with lib.prop(f"monitor_{row}_{col}", move=0.02, turn=4.0):
            lib.box(f"monitor_{row}_{col}", (x, y + 0.15, 1.0), (0.45, 0.03, 0.3), m_dark)
            lib.box(f"screen_{row}_{col}", (x, y + 0.13, 1.0), (0.4, 0.01, 0.25),
                    lib.mat_emit(f"screen_{row}_{col}", GOLD, glow))
        # A swivel chair, left wherever its last shift pushed it.
        with lib.prop(f"chair_{row}_{col}", move=0.1, turn=25.0):
            cy = y - 0.55
            lib.cylinder(f"chair_base_{row}_{col}", (x, cy, 0.05), 0.27, 0.04, m_chair_frame)
            lib.cylinder(f"chair_post_{row}_{col}", (x, cy, 0.25), 0.025, 0.36, m_chair_frame)
            lib.box(f"chair_seat_{row}_{col}", (x, cy, 0.46), (0.48, 0.46, 0.07), m_chair,
                    bevel=0.02)
            lib.box(f"chair_back_{row}_{col}", (x, cy - 0.24, 0.8), (0.44, 0.05, 0.5),
                    m_chair, bevel=0.02)
lib.hotspot("floor_rows", (0, 5.5, 1.0), (7.5, 5.0, 0.8))

# ---------------------------------------------------------------- the banner
lib.box("banner", (0, D - 0.04, 2.3), (4.2, 0.05, 0.7), lib.mat_emit("banner", (0.08, 0.06, 0.02), 1.0))
lib.text("banner_title", "TODAY'S FIVE-STAR REVIEWS", (0, D - 0.07, 2.5), 0.14,
         lib.mat_emit("banner_ink", GOLD, 6.0))
lib.text("banner_count", "41,207  \u2605\u2605\u2605\u2605\u2605", (0, D - 0.07, 2.2), 0.2,
         lib.mat_emit("banner_count", GOLD, 8.0))
lib.hotspot("banner", (0, D - 0.04, 2.3), (4.2, 0.1, 0.7))
# Posters on the left wall.
for k, line in enumerate(("SMILE:", "THEY CAN", "HEAR IT")):
    lib.text(f"poster_a_{k}", line, (-W / 2 + 0.04, 6.0, 1.9 - k * 0.18), 0.13, m_dark,
             rot=lib.text_rot((1, 0)))
lib.box("poster_a", (-W / 2 + 0.02, 6.0, 1.72), (0.02, 1.0, 0.75), m_poster)
lib.hotspot("poster", (-W / 2 + 0.03, 6.0, 1.72), (0.06, 1.0, 0.75))

# ---------------------------------------------------------------- break room and kiosk
lib.box("break_door", (-W / 2 + 0.03, 3.0, 1.05), (0.06, 0.95, 2.1), m_divider)
lib.box("break_sign", (-W / 2 + 0.06, 3.0, 2.3), (0.02, 0.6, 0.16), m_poster)
lib.text("break_text", "BREAK ROOM", (-W / 2 + 0.08, 3.0, 2.3), 0.08, m_dark,
         rot=lib.text_rot((1, 0)))
lib.hotspot("break_room", (-W / 2 + 0.03, 3.0, 1.05), (0.1, 1.0, 2.15))
KX, KY = 3.6, 1.6
lib.box("kiosk", (KX, KY, 0.8), (0.5, 0.4, 1.6), lib.mat_basic("kiosk", (0.95, 0.95, 0.96),
                                                              rough=0.3))
lib.box("kiosk_face", (KX - 0.26, KY, 1.15), (0.01, 0.34, 0.45),
        lib.mat_emit("kiosk_face", GOLD, 3.0))
lib.text("kiosk_text", "RATE THIS BUILDING", (KX - 0.27, KY, 1.45), 0.045, m_dark,
         rot=lib.text_rot((-1, 0)))
lib.hotspot("kiosk", (KX, KY, 0.8), (0.55, 0.45, 1.65))
lib.hotspot("exit", (W / 2 - 0.3, 0.5, 1.2), (0.5, 1.0, 2.4))

# ---------------------------------------------------------------- Aoki at the lead's desk
LX, LY = -0.9, 2.2
lib.box("lead_desk", (LX, LY, 0.72), (1.4, 0.7, 0.04), m_desk)
lib.box("lead_modesty", (LX, LY - 0.33, 0.4), (1.35, 0.03, 0.6), m_divider)
lib.box("lead_monitor", (LX + 0.3, LY + 0.2, 1.0), (0.5, 0.03, 0.32), m_dark)
lib.add_character("aoki", (LX - 0.2, LY + 0.6, 0.0), facing=(0.15, -1.0), hotspot_min_z=0.75)
lib.area_light("aoki_key", (LX - 1.0, LY - 1.0, 2.4), 0.5, TUBE, 18,
               rot=(math.radians(45), 0, math.radians(-30)))

lib.camera((0.2, -0.6, 1.6), (0.0, D, 1.35), lens=24)
lib.world(color=(0.02, 0.02, 0.015), haze=0.004, haze_color=(1.0, 0.95, 0.8))
lib.finish(scene, args)
