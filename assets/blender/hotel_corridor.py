# SPDX-License-Identifier: Apache-2.0
"""Starlight Capsule Inn, floor nine: the corridor.

First-person view from the elevator vestibule. Left: NetBooth kiosk and
stairwell door. Right: SUNNY vending machine under the inn's neon sign.
Ahead: two tiers of capsules receding to 0917 on the end wall, with
Mr. Kuroda standing in the corridor.

Run with tools/render.sh (blender -b --python this.py -- --out ...).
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

# ---------------------------------------------------------------- palette
FLUOR = (0.80, 0.93, 1.00)
NEON_PINK = (1.00, 0.18, 0.55)
EXIT_GREEN = (0.20, 1.00, 0.45)
SUNNY_GOLD = (1.00, 0.72, 0.25)
NET_CYAN = (0.20, 0.85, 1.00)

m_wall = lib.mat_grimy("wall", (0.16, 0.20, 0.21), (0.09, 0.10, 0.10))
m_wall_dark = lib.mat_grimy("wall_dark", (0.08, 0.09, 0.11), (0.04, 0.04, 0.045))
m_ceiling = lib.mat_grimy("ceiling", (0.07, 0.075, 0.08), (0.035, 0.035, 0.035))
m_tile = lib.mat_grimy("tile", (0.10, 0.11, 0.12), (0.04, 0.04, 0.04),
                       rough=(0.08, 0.35), scale=5)
m_carpet = lib.mat_stripes("carpet", (0.22, 0.03, 0.06), (0.05, 0.06, 0.10),
                           scale=9)
m_hatch = lib.mat_grimy("hatch", (0.78, 0.76, 0.70), (0.35, 0.32, 0.26),
                        rough=(0.25, 0.6), scale=4)
m_recess = lib.mat_basic("recess", (0.04, 0.04, 0.05), rough=0.6)
m_trim = lib.mat_basic("trim", (0.35, 0.36, 0.38), rough=0.3, metal=0.8)
m_fluor = lib.mat_emit("fluor", FLUOR, 9.0)
m_fluor_dead = lib.mat_basic("fluor_dead", (0.5, 0.5, 0.5), rough=0.4)
m_plate = lib.mat_emit("plate", (0.95, 0.85, 0.65), 1.5)
m_plate_text = lib.mat_basic("plate_text", (0.02, 0.02, 0.02), rough=0.5)
m_neon = lib.mat_emit("neon_pink", NEON_PINK, 18.0)
m_exit = lib.mat_emit("exit", EXIT_GREEN, 6.0)
m_sunny = lib.mat_emit("sunny", SUNNY_GOLD, 10.0)
m_sunny_screen = lib.mat_emit("sunny_screen", (1.0, 0.85, 0.55), 3.0)
m_net = lib.mat_emit("net_screen", NET_CYAN, 1.6)
m_metal = lib.mat_grimy("metal", (0.25, 0.27, 0.30), (0.08, 0.07, 0.06),
                        rough=(0.3, 0.7))
m_coat = lib.mat_basic("coat", (0.025, 0.025, 0.03), rough=0.7)
m_skin = lib.mat_basic("skin", (0.42, 0.29, 0.22), rough=0.55)
m_hair = lib.mat_basic("hair", (0.02, 0.02, 0.02), rough=0.5)
m_tablet = lib.mat_emit("tablet", (0.75, 0.9, 1.0), 4.0)
m_door = lib.mat_grimy("door", (0.20, 0.24, 0.22), (0.06, 0.06, 0.05))

STATUS = [lib.mat_emit("st_green", (0.2, 1.0, 0.4), 6.0),
          lib.mat_emit("st_amber", (1.0, 0.6, 0.1), 6.0),
          lib.mat_basic("st_off", (0.05, 0.05, 0.05), rough=0.3)]

# ---------------------------------------------------------------- shell
VEST_W, VEST_D, VEST_H = 4.0, 3.0, 2.6     # vestibule
COR_W, COR_END, COR_H = 1.7, 10.5, 2.4      # corridor
HALF = COR_W / 2

lib.box("vest_floor", (0, VEST_D / 2 - 1, -0.05), (VEST_W, VEST_D + 2, 0.1), m_tile)
lib.box("vest_ceiling", (0, VEST_D / 2 - 1, VEST_H + 0.05), (VEST_W, VEST_D + 2, 0.1),
        m_ceiling)
lib.box("vest_wall_l", (-VEST_W / 2 - 0.05, VEST_D / 2 - 1, VEST_H / 2),
        (0.1, VEST_D + 2, VEST_H), m_wall)
lib.box("vest_wall_r", (VEST_W / 2 + 0.05, VEST_D / 2 - 1, VEST_H / 2),
        (0.1, VEST_D + 2, VEST_H), m_wall)
# Face walls either side of the corridor mouth.
face_w = VEST_W / 2 - HALF
for side in (-1, 1):
    lib.box(f"face_{side}", (side * (HALF + face_w / 2), VEST_D + 0.05, VEST_H / 2),
            (face_w, 0.1, VEST_H), m_wall)
lib.box("lintel", (0, VEST_D + 0.05, (VEST_H + COR_H) / 2),
        (COR_W, 0.1, VEST_H - COR_H), m_wall)

cor_len = COR_END - VEST_D
cor_mid = (VEST_D + COR_END) / 2
lib.box("cor_floor", (0, cor_mid, -0.05), (COR_W, cor_len, 0.1), m_carpet)
lib.box("cor_ceiling", (0, cor_mid, COR_H + 0.05), (COR_W, cor_len, 0.1), m_ceiling)
lib.box("end_wall", (0, COR_END + 0.05, COR_H / 2), (COR_W, 0.1, COR_H), m_wall_dark)
for side in (-1, 1):
    lib.box(f"cor_wall_{side}", (side * (HALF + 0.05), cor_mid, COR_H / 2),
            (0.1, cor_len, COR_H), m_wall_dark)
    # Baseboard trim
    lib.box(f"base_{side}", (side * (HALF - 0.01), cor_mid, 0.04),
            (0.03, cor_len, 0.08), m_trim)

# ---------------------------------------------------------------- capsules
MOD = 1.05           # module pitch along the corridor
TIER_Z = (0.08, 1.20)
HATCH_W, HATCH_H = 0.82, 0.88
number = 901


def capsule_face(name, center, facing, num, status):
    """A capsule hatch on a wall. facing: unit vector the hatch faces."""
    fx, fy = facing
    rot = (0, 0, lib.facing_rot(facing))
    cx, cy, cz = center
    lib.box(f"{name}_recess", (cx - fx * 0.01, cy - fy * 0.01, cz),
            (HATCH_W + 0.12, 0.04, HATCH_H + 0.12), m_recess, bevel=0.1, rot=rot)
    lib.box(f"{name}_hatch", (cx + fx * 0.02, cy + fy * 0.02, cz),
            (HATCH_W, 0.04, HATCH_H), m_hatch, bevel=0.14, segments=6, rot=rot)
    # Handle
    lib.box(f"{name}_handle", (cx + fx * 0.05, cy + fy * 0.05, cz - 0.1),
            (0.3, 0.03, 0.04), m_trim, bevel=0.015, rot=rot)
    # Number plate above the hatch, lit from within
    pz = cz + HATCH_H / 2 + 0.11
    lib.box(f"{name}_plate", (cx + fx * 0.02, cy + fy * 0.02, pz),
            (0.22, 0.02, 0.07), m_plate, rot=rot)
    lib.text(f"{name}_num", f"0{num}", (cx + fx * 0.035, cy + fy * 0.035, pz),
             0.055, m_plate_text, rot=lib.text_rot(facing))
    # Status light right of the plate
    if status is not None:
        lib.sphere(f"{name}_status",
                   (cx + fx * 0.03 - fy * 0.2, cy + fy * 0.03 + fx * 0.2, pz),
                   (0.018, 0.018, 0.018), STATUS[status])


for i in range(int(cor_len // MOD)):
    y = VEST_D + 0.6 + i * MOD
    for side in (-1, 1):
        for tier, z0 in enumerate(TIER_Z):
            status = random.choices([0, 1, 2], weights=[5, 3, 2])[0]
            capsule_face(f"cap_{number}", (side * HALF, y, z0 + HATCH_H / 2 + 0.06),
                         (-side, 0), number, status)
            number += 1
        # Ladder rungs to the upper tier, between modules
        for r in range(3):
            lib.box(f"rung_{side}_{i}_{r}",
                    (side * (HALF - 0.05), y + MOD / 2, 0.35 + r * 0.32),
                    (0.08, 0.3, 0.025), m_trim, bevel=0.01)
        # Tier divider ledge
        lib.box(f"ledge_{side}_{i}", (side * (HALF - 0.03), y, TIER_Z[1] - 0.02),
                (0.06, MOD - 0.02, 0.04), m_trim)

# 0917 on the end wall, lower tier. Its status light is drawn by the game,
# red or green, at the "hatch_light" marker, so it is left dark here.
end_c = (0, COR_END - 0.05, TIER_Z[0] + HATCH_H / 2 + 0.06)
capsule_face("cap_0917", end_c, (0, -1), 917, None)
capsule_face("cap_0918", (0, COR_END - 0.05, TIER_Z[1] + HATCH_H / 2 + 0.06),
             (0, -1), 918, 2)
lib.marker("hatch_light", (0.2, COR_END - 0.09, end_c[2] + HATCH_H / 2 + 0.11))

# SUNNY panel beside 0917
lib.box("sunny_panel", (0.62, COR_END - 0.02, 1.05), (0.2, 0.03, 0.3), m_recess,
        bevel=0.02)
lib.box("sunny_panel_screen", (0.62, COR_END - 0.04, 1.08), (0.16, 0.01, 0.2),
        m_sunny_screen)
lib.cylinder("sunny_panel_logo", (0.62, COR_END - 0.05, 1.11), 0.035, 0.01,
             m_sunny, rot=(math.radians(90), 0, 0))
lib.hotspot("door", (0.15, COR_END - 0.1, 0.75), (1.25, 0.1, 1.3))
# A warm pool of light on 0917, so the eye ends up there.
lib.area_light("end_pool", (0, COR_END - 0.6, COR_H - 0.08), (0.5, 0.3),
               (1.0, 0.78, 0.55), 30)

# ---------------------------------------------------------------- ceiling lights
for i, y in enumerate([3.9, 5.5, 7.1, 8.7]):
    dead = i == 2
    lib.box(f"strip_{i}", (0, y, COR_H - 0.02), (0.12, 0.9, 0.03),
            m_fluor_dead if dead else m_fluor)
    if not dead:
        lib.area_light(f"strip_light_{i}", (0, y, COR_H - 0.05), (0.12, 0.9),
                       FLUOR, 30)
# The vestibule panel is failing; most light here comes from signs and machines.
lib.box("vest_panel", (0, 1.0, VEST_H - 0.02), (1.2, 0.6, 0.03),
        lib.mat_emit("fluor_weak", FLUOR, 0.8))
lib.area_light("vest_light", (0, 1.0, VEST_H - 0.05), (1.2, 0.6), FLUOR, 10)

# ---------------------------------------------------------------- vending machine
vx, vy = 1.35, VEST_D - 0.42
lib.box("vend_body", (vx, vy, 0.93), (0.95, 0.75, 1.86), m_metal, bevel=0.02)
lib.box("vend_glass", (vx - 0.08, vy - 0.38, 1.12), (0.68, 0.02, 1.1),
        lib.mat_emit("vend_glow", (1.0, 0.93, 0.80), 1.3))
can_colors = [(0.9, 0.2, 0.2), (0.2, 0.5, 0.95), (0.95, 0.8, 0.2),
              (0.3, 0.85, 0.4), (0.9, 0.9, 0.9), (0.95, 0.4, 0.7)]
for row in range(4):
    for col in range(5):
        c = can_colors[(row * 5 + col * 2) % len(can_colors)]
        lib.cylinder(f"can_{row}_{col}",
                     (vx - 0.33 + col * 0.125, vy - 0.405, 0.7 + row * 0.26),
                     0.035, 0.12, lib.mat_basic(f"can_{row}_{col}", c, rough=0.3,
                                                metal=0.6))
lib.box("vend_logo", (vx - 0.08, vy - 0.385, 1.76), (0.68, 0.02, 0.14), m_sunny)
lib.text("vend_logo_text", "SUNNY", (vx - 0.08, vy - 0.40, 1.76), 0.1,
         lib.mat_basic("logo_ink", (0.15, 0.06, 0.0), rough=0.4))
lib.box("vend_slot", (vx + 0.33, vy - 0.385, 0.95), (0.12, 0.02, 0.3), m_recess)
lib.box("vend_tray", (vx - 0.08, vy - 0.385, 0.28), (0.6, 0.02, 0.18), m_recess)
lib.area_light("vend_spill", (vx - 0.08, vy - 0.6, 1.1), (0.7, 1.0),
               (1.0, 0.9, 0.75), 25, rot=(math.radians(90), 0, 0))
lib.hotspot("vending", (vx, vy, 0.93), (0.95, 0.75, 1.86))

# Neon sign above it
lib.text("neon_starlight", "STARLIGHT", (1.42, VEST_D - 0.01, 2.24), 0.2, m_neon,
         extrude=0.01)
lib.text("neon_sub", "CAPSULE INN  9F", (1.42, VEST_D - 0.01, 2.06), 0.075,
         lib.mat_emit("neon_sub", (0.6, 0.8, 1.0), 6.0))
lib.point_light("neon_glow", (1.42, VEST_D - 0.3, 2.15), NEON_PINK, 40, 0.3)

# Vertical katakana sign on the right wall: "kapuseru" (capsule).
JP_FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "..", "fonts", "notosansjp", "NotoSansJP-VF.ttf")
lib.box("kana_backing", (VEST_W / 2 - 0.03, 1.8, 1.55), (0.04, 0.32, 1.25), m_recess,
        bevel=0.02)
kana = lib.text("kana_sign", "カ\nプ\nセ\nル", (VEST_W / 2 - 0.06, 1.8, 1.55), 0.26,
                lib.mat_emit("kana_neon", NET_CYAN, 30.0), rot=lib.text_rot((-1, 0)),
                font=JP_FONT)
kana.data.offset = 0.006   # the variable font's default instance is thin
lib.point_light("kana_glow", (VEST_W / 2 - 0.4, 1.8, 1.55), NET_CYAN, 15, 0.3)
# "Emergency exit" under the EXIT sign, and a no-smoking plate.
exit_jp = lib.text("exit_jp", "非常口", (-(HALF + face_w / 2), VEST_D - 0.02, 2.47),
                   0.09, lib.mat_emit("exit_jp", EXIT_GREEN, 5.0), font=JP_FONT)
exit_jp.data.offset = 0.003
lib.box("nosmoke_plate", (-1.97, 2.55, 1.75), (0.02, 0.3, 0.12),
        lib.mat_basic("plate_white", (0.7, 0.7, 0.68), rough=0.4))
lib.text("nosmoke", "禁煙", (-1.955, 2.55, 1.75), 0.08,
         lib.mat_basic("plate_red", (0.6, 0.03, 0.03), rough=0.4),
         rot=lib.text_rot((1, 0)), font=JP_FONT)

# ---------------------------------------------------------------- stair door
dx = -(HALF + face_w / 2)
lib.box("stair_frame", (dx, VEST_D - 0.01, 1.05), (0.98, 0.06, 2.14), m_trim)
lib.box("stair_door", (dx, VEST_D - 0.04, 1.03), (0.88, 0.05, 2.06), m_door,
        bevel=0.01)
lib.box("stair_window", (dx, VEST_D - 0.07, 1.5), (0.22, 0.01, 0.45),
        lib.mat_emit("stair_window", (0.25, 0.3, 0.28), 0.6))
lib.box("stair_bar", (dx, VEST_D - 0.1, 0.95), (0.7, 0.04, 0.05), m_trim, bevel=0.01)
lib.box("exit_sign", (dx, VEST_D - 0.05, 2.3), (0.42, 0.04, 0.16), m_exit)
lib.text("exit_text", "EXIT", (dx, VEST_D - 0.075, 2.3), 0.1,
         lib.mat_basic("exit_ink", (0.0, 0.05, 0.02), rough=0.5))
lib.point_light("exit_glow", (dx, VEST_D - 0.3, 2.25), EXIT_GREEN, 8, 0.2)
lib.hotspot("stairs", (dx, VEST_D - 0.05, 1.1), (0.98, 0.1, 2.4))

# ---------------------------------------------------------------- NetBooth
nb = (-1.45, 1.55)
nb_face = math.radians(-40)          # turned toward the camera and corridor
nb_rot = (0, 0, nb_face - math.pi / 2)
lib.box("nb_body", (nb[0], nb[1], 0.6), (0.6, 0.5, 1.2), m_metal, bevel=0.03,
        rot=nb_rot)
lib.box("nb_head", (nb[0], nb[1], 1.45), (0.62, 0.42, 0.5), m_metal, bevel=0.04,
        rot=nb_rot)
fx, fy = math.cos(nb_face), math.sin(nb_face)
lib.box("nb_screen", (nb[0] + fx * 0.22, nb[1] + fy * 0.22, 1.47), (0.46, 0.02, 0.34),
        m_net, rot=nb_rot)
lib.box("nb_hood", (nb[0] + fx * 0.12, nb[1] + fy * 0.12, 1.75), (0.7, 0.4, 0.06),
        m_metal, rot=nb_rot)
lib.text("nb_label", "NETBOOTH", (nb[0] + fx * 0.335, nb[1] + fy * 0.335, 1.75),
         0.06, lib.mat_emit("nb_label", NET_CYAN, 8.0), rot=lib.text_rot((fx, fy)))
nb_ink = lib.mat_basic("nb_ink", (0.0, 0.08, 0.12), rough=0.5)
for i, line in enumerate(["JACK IN", "\u00a5200 / MIN", "CASH ONLY"]):
    lib.text(f"nb_screen_{i}", line,
             (nb[0] + fx * 0.235, nb[1] + fy * 0.235, 1.55 - i * 0.08),
             0.05 if i else 0.07, nb_ink, rot=lib.text_rot((fx, fy)))
lib.cylinder("nb_cable", (nb[0] + fx * 0.3, nb[1] + fy * 0.3, 0.95), 0.012, 0.5,
             m_recess)
lib.sphere("nb_trode", (nb[0] + fx * 0.3, nb[1] + fy * 0.3, 0.68), (0.05, 0.05, 0.03),
           m_trim)
lib.area_light("nb_spill", (nb[0] + fx * 0.45, nb[1] + fy * 0.45, 1.45), (0.4, 0.3),
               NET_CYAN, 12, rot=(math.radians(90), 0, nb_rot[2] + math.pi))
lib.hotspot("netbooth", (nb[0], nb[1], 0.9), (0.75, 0.75, 1.85))

# ---------------------------------------------------------------- Mr. Kuroda
kx, ky = 0.45, 5.0
lib.cylinder("k_leg_l", (kx - 0.09, ky, 0.42), 0.07, 0.84, m_coat)
lib.cylinder("k_leg_r", (kx + 0.09, ky, 0.42), 0.07, 0.84, m_coat)
lib.cone("k_coat", (kx, ky, 0.95), 0.3, 0.22, 0.95, m_coat)
lib.sphere("k_shoulders", (kx, ky, 1.42), (0.25, 0.14, 0.09), m_coat)
lib.cylinder("k_neck", (kx, ky, 1.52), 0.055, 0.12, m_skin)
lib.sphere("k_head", (kx, ky, 1.64), (0.09, 0.1, 0.12), m_skin)
lib.sphere("k_hair", (kx, ky + 0.015, 1.69), (0.095, 0.1, 0.09), m_hair)
lib.cylinder("k_arm_l", (kx - 0.27, ky, 1.1), 0.055, 0.6, m_coat)
lib.cylinder("k_arm_r", (kx + 0.2, ky - 0.12, 1.2), 0.05, 0.45, m_coat,
             rot=(math.radians(55), 0, 0))
lib.box("k_tablet", (kx + 0.12, ky - 0.28, 1.28), (0.18, 0.01, 0.24), m_tablet,
        rot=(math.radians(-60), 0, 0))
lib.point_light("k_tablet_glow", (kx + 0.1, ky - 0.36, 1.4), (0.75, 0.9, 1.0), 3, 0.1)
lib.area_light("k_rim", (kx, ky + 1.2, 1.8), 0.6, (0.6, 0.8, 1.0), 40,
               rot=(math.radians(-70), 0, 0))
lib.hotspot("kuroda", (kx, ky, 0.9), (0.7, 0.4, 1.85))

# ---------------------------------------------------------------- camera, world
lib.camera((0.0, -0.9, 1.62), (0.05, COR_END, 1.25), lens=22)
lib.world(haze=0.008, haze_color=(0.85, 0.9, 1.0))
lib.finish(scene, args)
