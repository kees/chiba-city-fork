# SPDX-License-Identifier: Apache-2.0
"""The Mizuchi Auction House lobby, after hours.

Rows of empty chairs face a podium under Mizuchi's water emblem and a
screen announcing the next sale. Repossessed lots wait on lit plinths:
a robot dog, a capsule-hotel coffin, a vending machine. A framed
plaque on the left wall: RECORD SALE, 3,112 UNITS, ONE GAVEL. On the
right, the records counter behind glass, with Ms. Ebara, and a catalog
terminal for bidders. Glass exit doors at the back left.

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
random.seed(4444)

JP_FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "..", "fonts", "notosansjp", "NotoSansJP-VF.ttf")
TEAL = (0.2, 0.95, 0.85)
SPOT = (1.0, 0.93, 0.82)

m_floor = lib.mat_grimy("marble", (0.07, 0.075, 0.085), (0.03, 0.03, 0.035),
                        rough=(0.08, 0.25), scale=2.5)
m_wall = lib.mat_grimy("wall", (0.16, 0.17, 0.19), (0.09, 0.09, 0.1), scale=6)
m_ceiling = lib.mat_basic("ceiling", (0.05, 0.05, 0.06), rough=0.8)
m_chair = lib.mat_basic("chair", (0.28, 0.04, 0.06), rough=0.5)
m_chrome = lib.mat_basic("chrome", (0.8, 0.82, 0.85), rough=0.15, metal=1.0)
m_dark = lib.mat_basic("dark", (0.025, 0.025, 0.03), rough=0.4, metal=0.3)
m_plinth = lib.mat_basic("plinth", (0.85, 0.85, 0.83), rough=0.3)
m_wood = lib.mat_stripes("podium_wood", (0.18, 0.09, 0.05), (0.1, 0.05, 0.03), scale=8, rough=0.4)
m_tag = lib.mat_basic("tag", (0.95, 0.92, 0.85), rough=0.6)
m_ink = lib.mat_basic("ink", (0.03, 0.03, 0.04), rough=0.6)

W, D, H = 8.0, 9.0, 3.6
# ---------------------------------------------------------------- room
lib.box("floor", (0, D / 2, -0.05), (W, D + 2, 0.1), m_floor)
lib.box("ceiling", (0, D / 2, H + 0.05), (W, D + 2, 0.1), m_ceiling)
lib.box("back_wall", (0, D + 0.05, H / 2), (W, 0.1, H), m_wall)
for side in (-1, 1):
    lib.box(f"side_{side}", (side * (W / 2 + 0.05), D / 2, H / 2), (0.1, D + 2, H), m_wall)
# Recessed ceiling lights.
for i, y in enumerate((2.0, 4.5, 7.0)):
    for x in (-2.2, 0.0, 2.2):
        lib.cylinder(f"downlight_{i}_{x}", (x, y, H - 0.01), 0.12, 0.02,
                     lib.mat_emit(f"downlight_{i}_{x}", SPOT, 12.0))
    lib.area_light(f"ceiling_light_{i}", (0, y, H - 0.1), (5.0, 1.2), SPOT, 60)

# ---------------------------------------------------------------- chairs
for r, y in enumerate((3.4, 4.3, 5.2)):
    for c in range(5):
        x = -1.6 + c * 0.75
        with lib.prop(f"chair_{r}_{c}", move=0.05, turn=6.0):
            lib.box(f"seat_{r}_{c}", (x, y, 0.46), (0.5, 0.48, 0.06), m_chair)
            lib.box(f"back_{r}_{c}", (x, y + 0.23, 0.75), (0.5, 0.05, 0.55), m_chair)
            for lx in (-0.2, 0.2):
                lib.box(f"leg_{r}_{c}_{lx}", (x + lx, y, 0.22), (0.03, 0.4, 0.44), m_chrome)

# ---------------------------------------------------------------- podium, emblem, screen
lib.box("stage", (0, D - 1.1, 0.12), (4.0, 2.0, 0.24), m_dark)
lib.box("podium", (0, D - 1.4, 0.75), (0.8, 0.5, 1.05), m_wood, bevel=0.02)
lib.cylinder("podium_mic", (0.15, D - 1.5, 1.42), 0.01, 0.3, m_chrome,
             rot=(math.radians(25), 0, 0))
lib.hotspot("podium", (0, D - 1.4, 0.75), (0.9, 0.6, 1.2))
# Mizuchi's emblem: a ring with the character for water.
lib.cylinder("emblem_ring", (0, D - 0.02, 2.55), 0.42, 0.02,
             lib.mat_emit("emblem_ring", TEAL, 5.0), rot=(math.radians(90), 0, 0))
lib.cylinder("emblem_disc", (0, D - 0.03, 2.55), 0.38, 0.02, m_dark,
             rot=(math.radians(90), 0, 0))
mz = lib.text("emblem_glyph", "\u6c34", (0, D - 0.05, 2.55), 0.62,
              lib.mat_emit("emblem_glyph", TEAL, 6.0), font=JP_FONT)
mz.data.offset = 0.006
lib.text("emblem_name", "MIZUCHI", (0, D - 0.05, 1.98), 0.16, lib.mat_emit(
    "emblem_name", TEAL, 3.0))
lib.point_light("emblem_glow", (0, D - 0.6, 2.5), TEAL, 15, 0.3)
# The schedule screen, to the right of the emblem.
SX = 2.0
lib.box("screen", (SX, D - 0.04, 2.45), (1.6, 0.04, 0.9), lib.mat_emit(
    "screen", (0.05, 0.12, 0.2), 1.0))
for k, (line, size) in enumerate((("NEXT SALE: THURSDAY", 0.09), ("ESTATE LOTS 45-60", 0.07),
                                  ("ALL ITEMS SOLD AS IS", 0.07))):
    lib.text(f"screen_{k}", line, (SX, D - 0.07, 2.7 - k * 0.2), size,
             lib.mat_emit(f"screen_ink_{k}", (0.85, 0.95, 1.0), 4.0))
lib.hotspot("screen", (SX, D - 0.04, 2.45), (1.6, 0.06, 0.9))

# ---------------------------------------------------------------- lots on plinths (left)
PX = -3.0


def plinth(name, y, label):
    lib.box(f"{name}_plinth", (PX, y, 0.4), (0.9, 0.9, 0.8), m_plinth)
    lib.box(f"{name}_tag", (PX + 0.46, y, 0.6), (0.01, 0.3, 0.12), m_tag)
    lib.text(f"{name}_tag_ink", label, (PX + 0.47, y, 0.6), 0.06, m_ink,
             rot=lib.text_rot((1, 0)))
    lib.area_light(f"{name}_spot", (PX + 0.3, y, H - 0.2), 0.3, SPOT, 70)


plinth("dog", 3.6, "LOT 52")
# A robot dog, sitting.
m_dog = lib.mat_basic("dog", (0.75, 0.75, 0.78), rough=0.3, metal=0.6)
lib.box("dog_body", (PX, 3.6, 1.05), (0.25, 0.5, 0.25), m_dog, bevel=0.05)
lib.box("dog_head", (PX + 0.02, 3.4, 1.35), (0.2, 0.25, 0.2), m_dog, bevel=0.05)
lib.box("dog_eye", (PX + 0.13, 3.32, 1.38), (0.01, 0.12, 0.03),
        lib.mat_emit("dog_eye", (1.0, 0.3, 0.2), 4.0))
for dy in (-0.15, 0.15):
    lib.box(f"dog_leg_{dy}", (PX, 3.6 + dy, 0.9), (0.06, 0.06, 0.2), m_dog)
plinth("coffin", 5.4, "LOT 47")
# A capsule-hotel coffin, end on, with its hatch.
lib.box("coffin", (PX, 5.4, 1.25), (0.9, 0.85, 0.9), m_plinth, bevel=0.06)
lib.cylinder("coffin_hatch", (PX + 0.46, 5.4, 1.25), 0.3, 0.02, m_dark,
             rot=(0, math.radians(90), 0))
lib.box("coffin_light", (PX + 0.47, 5.4, 1.62), (0.01, 0.08, 0.04),
        lib.mat_emit("coffin_light", (1.0, 0.1, 0.1), 5.0))
lib.hotspot("lots", (PX, 4.5, 1.0), (1.0, 2.8, 2.0))

# The record-sale plaque on the back wall, between the exit and the
# podium: Mizuchi's pride in the Second Wind sale, with no lot number (the
# number comes only from Gonda). Its last line in red.
LX = -1.15
lib.box("placard_frame", (LX, D - 0.02, 1.75), (0.8, 0.04, 0.6), m_chrome)
lib.box("placard", (LX, D - 0.05, 1.75), (0.72, 0.02, 0.52), m_tag)
for k, (line, size, z) in enumerate((("RECORD SALE", 0.09, 1.89), ("3,112 UNITS", 0.075, 1.76),
                                     ("ONE GAVEL", 0.075, 1.62))):
    lib.text(f"placard_{k}", line, (LX, D - 0.065, z),
             size, lib.mat_basic(f"placard_ink_{k}", (0.6, 0.02, 0.04) if k == 2 else (0.03, 0.03, 0.04),
                                 rough=0.6))
lib.area_light("placard_spot", (LX, D - 0.9, 2.9), 0.3, SPOT, 25,
               rot=(math.radians(-40), 0, 0))
lib.hotspot("placard", (LX, D - 0.05, 1.75), (0.85, 0.1, 0.65))

# ---------------------------------------------------------------- exit doors (back left)
EX = -2.6
lib.box("exit_frame", (EX, D - 0.03, 1.15), (1.5, 0.06, 2.3), m_chrome)
lib.box("exit_glass", (EX, D - 0.05, 1.1), (1.4, 0.02, 2.2), lib.mat_basic(
    "exit_glass", (0.02, 0.03, 0.05), rough=0.05))
lib.box("exit_sign", (EX, D - 0.06, 2.45), (0.45, 0.03, 0.15), lib.mat_emit(
    "exit_sign", (0.25, 1.0, 0.45), 5.0))
lib.text("exit_text", "EXIT", (EX, D - 0.08, 2.45), 0.09, m_ink)
lib.hotspot("exit", (EX, D - 0.05, 1.15), (1.5, 0.1, 2.3))

# ---------------------------------------------------------------- records counter (right)
CX, CY = 2.75, 3.6
# An L: a narrow front run facing the room, and a return at its near end
# back to the right wall, so the clerk stands in the open corner behind
# the front run, in view of the room.
FRONT_X0, FRONT_X1 = CX - 0.5, CX - 0.1          # front run, 0.4 deep
RET_Y0, RET_Y1 = CY - 1.1, CY - 0.7              # return, 0.4 deep
lib.box("counter", ((FRONT_X0 + FRONT_X1) / 2, CY, 0.55), (FRONT_X1 - FRONT_X0, 2.2, 1.1),
        m_wood, bevel=0.02)
lib.box("counter_return", ((FRONT_X1 + W / 2) / 2, (RET_Y0 + RET_Y1) / 2, 0.55),
        (W / 2 - FRONT_X1, RET_Y1 - RET_Y0, 1.1), m_wood, bevel=0.02)
lib.box("counter_top", ((FRONT_X0 - 0.15 + FRONT_X1 + 0.05) / 2, CY, 1.12),
        (FRONT_X1 + 0.05 - (FRONT_X0 - 0.15), 2.3, 0.05), m_plinth)
lib.box("counter_return_top", ((FRONT_X1 + W / 2) / 2, (RET_Y0 + RET_Y1) / 2, 1.12),
        (W / 2 - FRONT_X1, RET_Y1 - RET_Y0 + 0.1, 0.05), m_plinth)
# A brass rail on posts marks the counter (glass would hide the clerk).
for dy in (-1.0, 0.0, 1.0):
    lib.cylinder(f"rail_post_{dy}", (CX - 0.45, CY + dy, 1.45), 0.015, 0.6, m_chrome)
lib.cylinder("rail", (CX - 0.45, CY, 1.75), 0.018, 2.0, m_chrome,
             rot=(math.radians(90), 0, 0))
lib.box("records_sign", (CX + 0.2, CY + 1.0, 2.5), (0.04, 1.4, 0.3), lib.mat_emit(
    "records_sign", (0.95, 0.95, 1.0), 0.7))
rs = lib.text("records_text", "RECORDS  \u8a18\u9332", (CX + 0.17, CY + 1.0, 2.5), 0.13,
              m_ink, rot=lib.text_rot((-1, 0)), font=JP_FONT)
rs.data.offset = 0.003
lib.area_light("counter_light", (CX + 0.2, CY, H - 0.2), (1.0, 2.0), (0.9, 0.95, 1.0), 80)
# Catalog terminal on a stand, in front of the counter.
TX, TY = 1.5, 2.5
lib.cylinder("terminal_pole", (TX, TY, 0.55), 0.04, 1.1, m_chrome)
lib.box("terminal", (TX, TY, 1.25), (0.5, 0.08, 0.38), m_dark, bevel=0.02,
        rot=(math.radians(-20), 0, math.radians(-25)))
lib.box("terminal_screen", (TX - 0.02, TY - 0.045, 1.25), (0.44, 0.01, 0.32),
        lib.mat_emit("terminal_screen", TEAL, 3.0), rot=(math.radians(-20), 0, math.radians(-25)))
lib.point_light("terminal_glow", (TX - 0.2, TY - 0.4, 1.3), TEAL, 6, 0.2)
# The screen only: the pole is not something to click.
lib.hotspot("terminal", (TX, TY, 1.25), (0.6, 0.3, 0.5))

# ---------------------------------------------------------------- Ebara
# In the corner of the L, behind the front run (whose back edge is at
# FRONT_X1), not inside it.
lib.add_character("ebara", (CX + 0.15, CY + 0.1, 0.0), facing=(-1.0, -0.45),
                  hotspot_min_z=1.12)
lib.area_light("ebara_key", (CX - 1.2, CY - 1.0, 2.4), 0.5, (0.95, 0.97, 1.0), 22,
               rot=(math.radians(45), 0, math.radians(-60)))

lib.camera((0.2, -0.4, 1.6), (0.4, D, 1.55), lens=24)
lib.world(color=(0.01, 0.012, 0.016), haze=0.006, haze_color=(0.85, 0.9, 1.0))
lib.finish(scene, args)
