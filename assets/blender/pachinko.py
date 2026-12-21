# SPDX-License-Identifier: Apache-2.0
"""Hoshikuzu Pachinko, after hours: Ms. Tokiwa's prize window.

A narrow aisle between two rows of machines that never stop blinking,
leading to the prize-exchange window at the back, where Ms. Tokiwa sells
things that are not prizes. A staff curtain to the right of the window
hides her back booth; the glass exit doors are to the left. Bright,
garish, and empty at this hour.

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
random.seed(4649)

JP_FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "..", "fonts", "notosansjp", "NotoSansJP-VF.ttf")
TUBE = (0.85, 0.95, 1.0)
PINK = (1.0, 0.2, 0.6)
GOLD = (1.0, 0.72, 0.25)
GREEN = (0.25, 1.0, 0.45)
FIELD_COLORS = [(1.0, 0.3, 0.5), (0.3, 0.7, 1.0), (1.0, 0.75, 0.2),
                (0.5, 1.0, 0.4), (0.8, 0.4, 1.0), (1.0, 0.5, 0.2)]
# Machine names by row, nearest first. The two nearest machines in each
# row are out of the camera's view, so the clickable ones are the third:
# LUCKY CARP on the left (the `machine` hotspot) and SUNNY FEVER, SUNNY's
# own machine and the only one of its kind, on the right.
HOT_K = 2
NAMES = {-1: ["DEBT DRAGON", "OVERTIME!!", "LUCKY CARP", "NEKO JACKPOT", "SALARY MAN"],
         1: ["SALARY MAN", "NEKO JACKPOT", "SUNNY FEVER", "MOON RABBIT", "LAST TRAIN"]}

m_carpet = lib.mat_stripes("carpet", (0.32, 0.03, 0.08), (0.2, 0.02, 0.06), scale=18, rough=0.95)
m_wall = lib.mat_grimy("wall", (0.12, 0.1, 0.16), (0.05, 0.04, 0.07), scale=8)
m_ceiling = lib.mat_basic("ceiling", (0.08, 0.08, 0.1), rough=0.8)
m_chrome = lib.mat_basic("chrome", (0.8, 0.82, 0.85), rough=0.15, metal=1.0)
m_cab = lib.mat_basic("cabinet", (0.06, 0.06, 0.08), rough=0.35, metal=0.3)
m_bench = lib.mat_basic("bench", (0.1, 0.07, 0.06), rough=0.5)
m_seat = lib.mat_basic("seat", (0.45, 0.04, 0.08), rough=0.4)
m_tray = lib.mat_basic("tray", (0.7, 0.7, 0.72), rough=0.2, metal=0.9)
m_tube = lib.mat_emit("tube", TUBE, 18.0)
m_counter = lib.mat_basic("counter", (0.85, 0.82, 0.74), rough=0.4)
m_grille = lib.mat_basic("grille", (0.75, 0.72, 0.6), rough=0.3, metal=1.0)
m_curtain = lib.mat_stripes("curtain", (0.08, 0.1, 0.3), (0.05, 0.06, 0.2), scale=5, rough=0.9)
m_ink = lib.mat_basic("ink", (0.95, 0.95, 0.92), rough=0.6)

W, D, H = 5.2, 5.8, 2.9
# ---------------------------------------------------------------- room
lib.box("floor", (0, D / 2, -0.05), (W, D + 2, 0.1), m_carpet)
lib.box("ceiling", (0, D / 2, H + 0.05), (W, D + 2, 0.1), m_ceiling)
for side in (-1, 1):
    lib.box(f"side_{side}", (side * (W / 2 + 0.05), D / 2, H / 2), (0.1, D + 2, H), m_wall)

# Fluorescent tubes down the aisle, and the light they give.
for i in range(4):
    y = 1.6 + i * 1.15
    for x in (-0.45, 0.45):
        lib.box(f"tube_{i}_{x}", (x, y, H - 0.04), (0.05, 1.0, 0.04), m_tube)
    lib.area_light(f"tube_light_{i}", (0, y, H - 0.1), (1.2, 1.0), TUBE, 22)

# ---------------------------------------------------------------- machines
ROW_X = 1.25          # cabinet centers; faces point toward the aisle
Y0, STEP, COUNT = 1.3, 0.62, 5


def machine(side, k, y):
    """One pachinko cabinet facing the aisle (side -1: left row)."""
    # Box sizes below are in world axes (x across the aisle), so boxes are
    # not rotated; only text needs turning toward the aisle.
    face = (-side, 0)
    x = side * ROW_X
    lib.box(f"cab_{side}_{k}", (x, y, 1.2), (0.3, 0.56, 1.1), m_cab, bevel=0.015)
    color = FIELD_COLORS[(k * 2 + (side > 0)) % len(FIELD_COLORS)]
    fx = x - side * 0.16
    # The playfield: a glowing disc behind glass, in a chrome ring.
    lib.cylinder(f"ring_{side}_{k}", (fx, y, 1.28), 0.22, 0.02, m_chrome,
                 rot=(0, math.radians(90), 0))
    lib.cylinder(f"field_{side}_{k}", (fx - side * 0.006, y, 1.28), 0.2, 0.02,
                 lib.mat_emit(f"field_{side}_{k}", color, random.uniform(1.2, 2.2)),
                 rot=(0, math.radians(90), 0))
    # Brass pins in staggered rows across the field.
    for r in range(5):
        for c in range(6):
            py = y - 0.15 + c * 0.06 + (0.03 if r % 2 else 0.0)
            pz = 1.28 + 0.12 - r * 0.06
            if (py - y) ** 2 + (pz - 1.28) ** 2 > 0.17 ** 2 or abs(pz - 1.3) < 0.05 \
                    and abs(py - y) < 0.07:
                continue
            lib.cylinder(f"pin_{side}_{k}_{r}_{c}", (fx - side * 0.02, py, pz), 0.006, 0.03,
                         m_grille, rot=(0, math.radians(90), 0), verts=8)
    # Lit name panel on top, and a small LCD in the middle of the field.
    name = NAMES[side][k]
    lib.box(f"top_{side}_{k}", (fx, y, 1.66), (0.04, 0.5, 0.14),
            lib.mat_emit(f"top_{side}_{k}", color, 2.0))
    lib.text(f"name_{side}_{k}", name, (fx - side * 0.025, y, 1.66), 0.07,
             lib.mat_basic(f"name_ink_{side}_{k}", (0.02, 0.01, 0.02), rough=0.5),
             rot=lib.text_rot(face))
    lib.box(f"lcd_{side}_{k}", (fx - side * 0.012, y, 1.3), (0.01, 0.1, 0.075),
            lib.mat_emit(f"lcd_{side}_{k}", (0.5, 0.85, 1.0), 1.5))
    # Ball tray and handle.
    lib.box(f"tray_{side}_{k}", (fx - side * 0.05, y, 0.92), (0.12, 0.46, 0.08), m_tray)
    lib.cylinder(f"handle_{side}_{k}", (fx - side * 0.06, y + 0.18, 0.82), 0.035, 0.06,
                 m_chrome, rot=(0, math.radians(90), 0))
    # Stool in the aisle.
    sx = x - side * 0.55
    lib.cylinder(f"stool_pole_{side}_{k}", (sx, y, 0.25), 0.025, 0.5, m_chrome)
    lib.cylinder(f"stool_seat_{side}_{k}", (sx, y, 0.52), 0.17, 0.06, m_seat)
    return color


for side in (-1, 1):
    lib.box(f"bench_{side}", (side * ROW_X, Y0 + STEP * (COUNT - 1) / 2, 0.33),
            (0.42, STEP * COUNT, 0.66), m_bench)
    lib.box(f"row_top_{side}", (side * ROW_X, Y0 + STEP * (COUNT - 1) / 2, 1.85),
            (0.36, STEP * COUNT, 0.12), m_cab)
    for k in range(COUNT):
        y = Y0 + k * STEP
        color = machine(side, k, y)
        if k % 2 == 0:
            lib.point_light(f"field_glow_{side}_{k}", (side * (ROW_X - 0.5), y, 1.3),
                            color, 6, 0.2)

# LUCKY CARP on the left, and SUNNY's own machine on the right, which
# wears its sponsor's badge on the row top.
lib.hotspot("machine", (-ROW_X, Y0 + HOT_K * STEP, 1.25), (0.35, 0.58, 1.1))
lib.hotspot("sunny_machine", (ROW_X, Y0 + HOT_K * STEP, 1.25), (0.35, 0.58, 1.1))
lib.box("sunny_badge", (ROW_X - 0.2, Y0 + HOT_K * STEP, 1.85), (0.04, 0.3, 0.12),
        lib.mat_emit("sunny_badge", GOLD, 2.0))
lib.text("sunny_badge_text", "KANSHIN", (ROW_X - 0.225, Y0 + HOT_K * STEP, 1.85), 0.06,
         lib.mat_basic("sunny_badge_ink", (0.05, 0.03, 0.01), rough=0.5),
         rot=lib.text_rot((-1, 0)))

# ---------------------------------------------------------------- prize window
CX, WIN_W = 0.0, 1.5
# The window is a hole in the back wall: walls either side, a counter
# below, and a lit booth behind with Tokiwa and the shelves.
lib.box("booth_back", (CX, D + 1.25, H / 2), (2.2, 0.1, H), m_wall)
for s in (-1, 1):
    lib.box(f"booth_side_{s}", (CX + s * 1.1, D + 0.6, H / 2), (0.1, 1.3, H), m_wall)
lib.box("booth_floor", (CX, D + 0.6, 0.0), (2.2, 1.3, 0.02), lib.mat_basic(
    "booth_floor", (0.3, 0.28, 0.25), rough=0.7))
# The back wall, built around the window opening.
for s in (-1, 1):
    seg_w = (W - WIN_W) / 2
    lib.box(f"back_{s}", (s * (WIN_W / 2 + seg_w / 2), D + 0.05, H / 2), (seg_w, 0.12, H), m_wall)
lib.box("back_low", (CX, D + 0.05, 0.45), (WIN_W, 0.12, 0.9), m_counter)
lib.box("back_high", (CX, D + 0.05, 2.4), (WIN_W, 0.12, 1.0), m_wall)
lib.box("counter_top", (CX, D - 0.12, 0.92), (WIN_W + 0.1, 0.4, 0.05), m_counter, bevel=0.01)
# A brass grille and a small pass-through slot.
for i in range(11):
    gx = CX - WIN_W / 2 + 0.07 + i * (WIN_W - 0.14) / 10
    lib.box(f"grille_{i}", (gx, D - 0.01, 1.47), (0.012, 0.012, 0.85), m_grille)
lib.box("slot", (CX, D - 0.02, 0.99), (0.45, 0.05, 0.08), lib.mat_basic(
    "slot", (0.01, 0.01, 0.01), rough=0.9))
# Sign above the window.
lib.box("sign_board", (CX, D - 0.03, 2.3), (1.6, 0.04, 0.48), lib.mat_emit(
    "sign_board", (1.0, 0.95, 0.85), 1.0))
# Noto Sans JP's CJK glyphs come out about half the size of Latin ones
# at the same text size, hence the larger size here.
sign_jp = lib.text("sign_jp", "\u666f\u54c1\u4ea4\u63db\u6240", (CX, D - 0.06, 2.4), 0.38,
                   lib.mat_basic("sign_jp_ink", (0.6, 0.02, 0.05), rough=0.5), font=JP_FONT)
sign_jp.data.offset = 0.003   # the variable font's default instance is thin
lib.text("sign_en", "PRIZE EXCHANGE", (CX, D - 0.06, 2.17), 0.1,
         lib.mat_basic("sign_en_ink", (0.05, 0.05, 0.08), rough=0.5))
# Prize shelves inside the booth: boxes, cartons, and a row of plush cats.
for j, z in enumerate((1.25, 1.65, 2.05)):
    lib.box(f"prize_shelf_{j}", (CX, D + 1.05, z), (1.9, 0.3, 0.03), m_counter)
    x = CX - 0.88
    while x < CX + 0.85:
        w = random.uniform(0.08, 0.2)
        h = random.uniform(0.1, 0.28)
        col = random.choice([(0.9, 0.2, 0.2), (0.2, 0.4, 0.9), (0.95, 0.8, 0.2),
                             (0.9, 0.9, 0.9), (0.3, 0.8, 0.4), (0.9, 0.4, 0.7)])
        with lib.prop(f"prize_{j}_{x:.2f}", move=0.015, turn=6.0):
            lib.box(f"prize_{j}_{x:.2f}", (x + w / 2, D + 1.05, z + h / 2 + 0.015),
                    (w, 0.2, h), lib.mat_basic(f"prize_{j}_{x:.2f}", col, rough=0.5))
        x += w + random.uniform(0.02, 0.06)
lib.area_light("booth_light", (CX, D + 0.5, H - 0.15), (1.6, 0.8), (1.0, 0.95, 0.85), 60)
lib.hotspot("prizes", (CX, D + 1.05, 1.7), (1.9, 0.3, 1.0))

# ---------------------------------------------------------------- staff curtain
KX = 1.75
lib.box("curtain_frame", (KX, D - 0.02, 1.1), (0.9, 0.06, 2.2), m_cab)
for i in range(3):
    lib.box(f"curtain_{i}", (KX - 0.28 + i * 0.28, D - 0.06, 1.35), (0.26, 0.02, 1.4),
            m_curtain)
lib.text("staff_jp", "\u95a2\u4fc2\u8005\u4ee5\u5916\u7acb\u5165\u7981\u6b62",
         (KX, D - 0.08, 1.62), 0.05, m_ink, font=JP_FONT)
lib.text("staff_en", "STAFF ONLY", (KX, D - 0.08, 1.5), 0.06, m_ink)
lib.point_light("curtain_glow", (KX, D - 0.25, 0.3), (0.4, 0.5, 1.0), 4, 0.2)
lib.hotspot("booth", (KX, D - 0.05, 1.1), (0.9, 0.1, 2.2))

# ---------------------------------------------------------------- exit doors
EX = -1.75
lib.box("exit_frame", (EX, D - 0.02, 1.1), (0.95, 0.06, 2.2), m_chrome)
lib.box("exit_glass", (EX, D - 0.04, 1.05), (0.85, 0.02, 2.05), lib.mat_basic(
    "exit_glass", (0.05, 0.08, 0.12), rough=0.05))
lib.box("exit_sign", (EX, D - 0.06, 2.4), (0.45, 0.03, 0.16), lib.mat_emit(
    "exit_sign", GREEN, 5.0))
lib.text("exit_text", "\u51fa\u53e3 EXIT", (EX, D - 0.08, 2.4), 0.085,
         lib.mat_basic("exit_ink", (0, 0.05, 0.02), rough=0.5), font=JP_FONT)
lib.hotspot("exit", (EX, D - 0.05, 1.1), (0.95, 0.1, 2.2))

# ---------------------------------------------------------------- neon name
neon = lib.text("neon_name", "\u661f\u5c51  HOSHIKUZU", (0, D - 0.06, 2.7), 0.17,
                lib.mat_emit("neon_name", PINK, 14.0), font=JP_FONT, extrude=0.008)
neon.data.offset = 0.006
lib.point_light("neon_name_glow", (0, D - 0.5, 2.7), PINK, 20, 0.3)

# ---------------------------------------------------------------- Tokiwa
lib.add_character("tokiwa", (CX + 0.1, D + 0.45, 0.0), facing=(0.0, -1.0),
                  hotspot_min_z=0.98)
lib.area_light("tokiwa_key", (CX - 0.4, D - 0.3, 2.2), 0.4, (1.0, 0.9, 0.8), 14,
               rot=(math.radians(40), 0, math.radians(-20)))

lib.camera((0.0, 0.6, 1.5), (0.0, D, 1.38), lens=24)
lib.world(color=(0.01, 0.008, 0.015), haze=0.005, haze_color=(1.0, 0.85, 0.95))
lib.finish(scene, args)
