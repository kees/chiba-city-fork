# SPDX-License-Identifier: Apache-2.0
"""Gonda's noodle stand: a wooden yatai cart under an elevated expressway.

Night, wet asphalt, two red paper lanterns, curtains across the front of
the cart's roof, and Gonda behind the counter with the stock pot. A
hand-painted sign advertises the stand's terrible SUNNY rating. Concrete
pillars and distant neon behind; a vending machine to the left; the
street runs off to the right. Rain is added in the game.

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
random.seed(8823)

JP_FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "..", "fonts", "notosansjp", "NotoSansJP-VF.ttf")
LANTERN = (1.0, 0.28, 0.12)
WARM = (1.0, 0.72, 0.42)
NEONS = [(0.2, 0.8, 1.0), (1.0, 0.2, 0.6), (0.4, 1.0, 0.5), (1.0, 0.6, 0.15), (0.7, 0.4, 1.0)]

m_road = lib.mat_grimy("wet_asphalt", (0.035, 0.035, 0.04), (0.015, 0.015, 0.018),
                       rough=(0.04, 0.35), scale=3)
m_concrete = lib.mat_grimy("concrete", (0.2, 0.2, 0.21), (0.08, 0.08, 0.085), scale=5)
m_wood = lib.mat_stripes("cart_wood", (0.32, 0.18, 0.09), (0.2, 0.1, 0.05), scale=9, rough=0.6)
m_wood_dark = lib.mat_stripes("cart_wood_dark", (0.14, 0.07, 0.04), (0.08, 0.04, 0.02),
                              scale=9, rough=0.5)
m_noren = lib.mat_basic("noren", (0.025, 0.03, 0.09), rough=0.95)
m_noren_ink = lib.mat_basic("noren_ink", (0.9, 0.88, 0.8), rough=0.8)
m_steel = lib.mat_basic("steel", (0.7, 0.7, 0.72), rough=0.25, metal=1.0)
m_dark = lib.mat_basic("dark", (0.03, 0.03, 0.035), rough=0.6)
m_bowl = lib.mat_basic("bowl", (0.85, 0.2, 0.12), rough=0.3)
m_stool = lib.mat_basic("stool", (0.5, 0.06, 0.05), rough=0.5)
m_sign = lib.mat_basic("sign_board", (0.85, 0.8, 0.65), rough=0.8)
m_sign_ink = lib.mat_basic("sign_ink", (0.05, 0.04, 0.04), rough=0.8)
m_star = lib.mat_emit("star", (1.0, 0.75, 0.2), 4.0)

# ---------------------------------------------------------------- ground and overpass
lib.box("road", (0, 8, -0.05), (30, 24, 0.1), m_road)
lib.box("curb", (-3.2, 6, 0.06), (0.3, 14, 0.12), m_concrete)
lib.box("deck", (0, 7.5, 5.4), (30, 9, 0.8), m_concrete)
for x in (-6.5, -2.6, 3.4, 7.5):
    lib.box(f"pillar_{x}", (x, 8.2, 2.5), (1.0, 1.0, 5.0), m_concrete)
lib.box("deck_beam", (0, 4.6, 4.85), (30, 0.6, 0.5), m_concrete)

# Distant neon beyond the overpass.
# Tall vertical shop signs, as on a Japanese street, dim enough to keep
# their color.
for i in range(14):
    x = random.uniform(-12, 12)
    y = random.uniform(13, 20)
    w, h = random.uniform(0.35, 0.7), random.uniform(1.6, 3.6)
    z = random.uniform(1.2, 4.6 - h / 2) + h / 2 - 0.6
    col = random.choice(NEONS)
    lib.box(f"far_neon_{i}", (x, y, z), (w, 0.1, h), lib.mat_emit(f"far_neon_{i}", col,
                                                                    random.uniform(1.2, 2.2)))
lib.box("far_wall", (0, 21, 4), (40, 0.5, 8), lib.mat_basic("far_wall", (0.03, 0.03, 0.05),
                                                           rough=0.8))

# ---------------------------------------------------------------- the cart
CY = 3.3        # counter front edge
lib.box("cart_body", (0, CY + 0.45, 0.5), (2.4, 0.9, 1.0), m_wood)
lib.box("counter", (0, CY + 0.2, 1.03), (2.6, 0.5, 0.06), m_wood_dark, bevel=0.01)
for side in (-1, 1):
    lib.cylinder(f"wheel_{side}", (side * 1.25, CY + 0.45, 0.32), 0.3, 0.08, m_wood_dark,
                 rot=(0, math.radians(90), 0))
    for dy in (0.0, 0.85):
        lib.box(f"post_{side}_{dy}", (side * 1.15, CY + 0.05 + dy, 1.65), (0.07, 0.07, 1.3),
                m_wood_dark)
# The roof runs forward past the posts as an eave over the stools, so
# the customers sit out of the rain.
EAVE = CY - 0.75   # the eave's front edge
ROOF_BACK = CY + 1.045
lib.box("roof", (0, (EAVE + ROOF_BACK) / 2, 2.33), (2.7, ROOF_BACK - EAVE, 0.08), m_wood_dark)
lib.box("roof_front", (0, EAVE + 0.025, 2.24), (2.7, 0.05, 0.16), m_wood)
# A back panel closes the cart behind Gonda, hung with wooden menu tags.
lib.box("back_panel", (0, CY + 0.95, 1.65), (2.3, 0.05, 1.3), m_wood_dark)
for i, item in enumerate(["\u91a4\u6cb9", "\u5473\u564c", "\u5869", "\u9905\u5b50", "\u30d3\u30fc\u30eb"]):
    tx = -0.95 + i * 0.32
    with lib.prop(f"menu_tag_{i}", move=0.0, tilt=3.0, hang="Y"):
        lib.box(f"menu_tag_{i}", (tx, CY + 0.92, 1.95), (0.22, 0.02, 0.42), m_sign)
        t = lib.text(f"menu_ink_{i}", "\n".join(item), (tx, CY + 0.905, 1.95), 0.15,
                     m_sign_ink, font=JP_FONT)
        t.data.space_line = 0.85

# Curtains across the front of the eave, with the stand's name.
for i, (glyph) in enumerate(["\u6a29", "\u7530", "\u30e9", "\u30fc", "\u30e1", "\u30f3"]):
    x = -1.05 + i * 0.42
    lib.box(f"noren_{i}", (x, EAVE - 0.015, 2.04), (0.38, 0.02, 0.3), m_noren)
    g = lib.text(f"noren_ink_{i}", glyph, (x, EAVE - 0.03, 2.04), 0.3, m_noren_ink,
                 font=JP_FONT)
    g.data.offset = 0.004

# Red paper lanterns at the eave's corners.
LY = EAVE + 0.1
for side in (-1, 1):
    lx = side * 1.38
    lib.cylinder(f"lantern_cord_{side}", (lx, LY, 2.15), 0.006, 0.2, m_dark)
    lib.sphere(f"lantern_{side}", (lx, LY, 1.85), (0.19, 0.19, 0.26),
               lib.mat_emit(f"lantern_{side}", (1.0, 0.12, 0.04), 1.6))
    lib.cylinder(f"lantern_cap_{side}", (lx, LY, 2.1), 0.1, 0.03, m_dark)
    lib.point_light(f"lantern_light_{side}", (lx, LY - 0.3, 1.85), LANTERN, 35, 0.2)
lib.hotspot("lanterns", (1.38, LY, 1.85), (0.42, 0.42, 0.56))

# Inside the cart: the stock pot on its burner, bowls, a ladle.
lib.cylinder("burner", (0.7, CY + 0.55, 1.1), 0.25, 0.1, m_dark)
lib.cylinder("pot", (0.7, CY + 0.55, 1.35), 0.24, 0.42, m_steel)
lib.cylinder("broth", (0.7, CY + 0.55, 1.555), 0.22, 0.01,
             lib.mat_basic("broth", (0.55, 0.35, 0.15), rough=0.15))
lib.point_light("burner_glow", (0.7, CY + 0.3, 1.05), (1.0, 0.4, 0.1), 6, 0.1)
lib.hotspot("pot", (0.7, CY + 0.55, 1.35), (0.5, 0.5, 0.5))
for k in range(4):
    with lib.prop(f"bowl_{k}", move=0.01):
        lib.cone(f"bowl_{k}", (-0.85, CY + 0.6, 1.12 + k * 0.07), 0.07, 0.13, 0.07, m_bowl)
lib.cone("served_bowl", (-0.25, CY + 0.1, 1.11), 0.06, 0.12, 0.07, m_bowl)
with lib.prop("chopsticks", move=0.01, turn=12.0):
    lib.box("chopsticks", (-0.05, CY + 0.08, 1.075), (0.22, 0.012, 0.01), m_wood)

# The rating sign, leaning against the cart.
# The sign stands upright, turned a little toward the camera; its text
# and stars sit just in front of its face.
SX, SY = -1.7, CY - 0.1
turn = math.radians(14)
front = (math.sin(turn), -math.cos(turn))          # the face's outward normal


def on_sign(dx, z, out=0.022):
    """A point on the sign's face, dx along its width, out in front."""
    return (SX + dx * math.cos(turn) + front[0] * out,
            SY + dx * math.sin(turn) + front[1] * out, z)


lib.box("rating_sign", (SX, SY, 0.62), (0.7, 0.03, 0.95), m_sign, rot=(0, 0, turn))
# A steel post behind the sign holds it up, on a round iron base that sits
# on the road; the post stops short of the sign's top edge.
post = (SX - front[0] * 0.04, SY - front[1] * 0.04)
lib.cylinder("rating_post", (*post, 0.5), 0.022, 1.0, m_steel)
lib.cylinder("rating_base", (*post, 0.02), 0.2, 0.04, m_dark)
for line, z in (("SUNNY RATING", 0.96), ("ASK ME WHY", 0.36)):
    lib.text(f"rating_{z}", line, on_sign(0, z), 0.075, m_sign_ink,
             rot=(math.radians(90), 0, turn))
for k in range(5):
    lib.cylinder(f"star_{k}", on_sign(-0.24 + k * 0.12, 0.66), 0.04, 0.01,
                 m_star if k == 0 else m_dark, rot=(math.radians(90), 0, turn), verts=5)
lib.hotspot("rating", (SX, SY, 0.62), (0.75, 0.15, 1.0))

# Stools on the customer side.
for i, sx in enumerate((-0.75, 0.0, 0.75)):
    with lib.prop(f"stool_{i}", move=0.08):
        lib.cylinder(f"stool_leg_{i}", (sx, CY - 0.45, 0.3), 0.03, 0.6, m_steel)
        lib.cylinder(f"stool_seat_{i}", (sx, CY - 0.45, 0.62), 0.16, 0.05, m_stool)

# ---------------------------------------------------------------- vending machine
VX = -3.0
lib.box("vend", (VX, 4.6, 0.95), (0.9, 0.7, 1.9), lib.mat_basic("vend", (0.85, 0.85, 0.9),
                                                                rough=0.4))
lib.box("vend_face", (VX + 0.46, 4.6, 1.1), (0.02, 0.62, 1.2),
        lib.mat_emit("vend_face", (0.8, 0.95, 1.0), 2.5))
for r in range(3):
    for c in range(4):
        lib.box(f"can_{r}_{c}", (VX + 0.48, 4.37 + c * 0.15, 1.45 - r * 0.3), (0.02, 0.07, 0.14),
                lib.mat_basic(f"can_{r}_{c}", random.choice(NEONS), rough=0.3))
lib.point_light("vend_glow", (VX + 1.0, 4.6, 1.2), (0.8, 0.95, 1.0), 20, 0.4)
lib.hotspot("vending", (VX, 4.6, 0.95), (0.95, 0.75, 1.95))

# A manhole out on the lit, wet street right of the cart. Built like a
# Japanese municipal cover: a 60 cm cast-iron lid
# flush with the road in a frame ring, a dark seam between them, rings of
# raised non-slip lugs worn bright on top, two lifting slots, and a ward
# emblem (an original wave mark) in the middle. Out in the lit street
# under the lamp, and far enough back that the wide lens draws it as a
# circle seen at an angle (near the frame's corner it projected as a
# tilted ellipse; at the pillar's foot it sat in shadow).
MX, MY = 3.3, 6.0
m_iron = lib.mat_basic("manhole_iron", (0.07, 0.068, 0.066), rough=0.55, metal=0.85)
m_worn = lib.mat_basic("manhole_worn", (0.34, 0.33, 0.31), rough=0.28, metal=1.0)
m_seam = lib.mat_basic("manhole_seam", (0.01, 0.01, 0.01), rough=0.9)
# Frame ring, seam, and lid: their tops sit at the road surface.
lib.cylinder("manhole_frame", (MX, MY, 0.0), 0.345, 0.006, m_iron, verts=96)
lib.cylinder("manhole_seam", (MX, MY, 0.0002), 0.304, 0.006, m_seam, verts=96)
lib.cylinder("manhole", (MX, MY, 0.0004), 0.298, 0.006, m_iron, verts=96)
# Rings of raised lugs, set tangentially, worn bright where tires run.
for ring, (radius, count) in enumerate(((0.262, 40), (0.212, 32), (0.162, 24))):
    for i in range(count):
        a = 2 * math.pi * (i + 0.5 * (ring % 2)) / count
        lib.box(f"manhole_lug_{ring}_{i}",
                (MX + radius * math.cos(a), MY + radius * math.sin(a), 0.0045),
                (0.012, 0.03, 0.003), m_worn, rot=(0, 0, a))
# Raised rings framing the lug bands and the emblem.
for i, radius in enumerate((0.288, 0.115)):
    lib.cylinder(f"manhole_band_{i}", (MX, MY, 0.0035), radius, 0.003, m_worn, verts=96)
    lib.cylinder(f"manhole_band_{i}_in", (MX, MY, 0.004), radius - 0.008, 0.0032, m_iron,
                 verts=96)
# The emblem: three short waves stacked in the middle.
for i, dy in enumerate((-0.04, 0.0, 0.04)):
    for j in range(4):
        lib.box(f"manhole_wave_{i}_{j}", (MX - 0.045 + j * 0.03, MY + dy, 0.0045),
                (0.026, 0.008, 0.003), m_worn, rot=(0, 0, 0.5 if j % 2 else -0.5))
# Two lifting slots, opposite each other near the edge.
for side in (-1, 1):
    lib.box(f"manhole_slot_{side}", (MX + side * 0.275, MY, 0.0031), (0.012, 0.05, 0.001),
            m_seam)

# The street, off to the right.
lib.hotspot("street", (4.2, 4.0, 1.3), (1.4, 3.0, 2.6))
lib.point_light("street_lamp", (4.5, 5.5, 4.0), (0.9, 0.85, 1.0), 120, 0.3)

# ---------------------------------------------------------------- Gonda
lib.add_character("gonda", (-0.15, CY + 0.75, 0.0), facing=(0.05, -1.0), hotspot_min_z=1.06)
lib.area_light("gonda_key", (-0.2, CY - 0.6, 2.05), 0.6, WARM, 30,
               rot=(math.radians(35), 0, 0))
lib.point_light("under_roof", (0, CY + 0.3, 2.15), WARM, 25, 0.3)

lib.camera((0.2, -0.9, 1.5), (0.0, 5.0, 1.55), lens=24)
lib.world(color=(0.008, 0.01, 0.018), haze=0.02, haze_color=(0.7, 0.8, 1.0))
lib.finish(scene, args)
