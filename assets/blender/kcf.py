# SPDX-License-Identifier: Apache-2.0
"""Kanshin Customer Futures: the onboarding facility's lobby.

Everything white and lit from everywhere at once, so nothing casts a
shadow. Behind a long glass wall, rows of sleeping pods recede into the
building, each with a small gold light. A five-star rating sign hangs
over the reception desk, which is staffed by a SUNNY panel. The
onboarding console stands to the right, and the automatic exit doors are
in the solid stretch of wall past the end of the glass. The finale starts
here.

Run with tools/art.sh (blender -b --python this.py -- --out ...).
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402
from parts import sunny_logo  # noqa: E402

args = lib.parse_args()
scene = lib.reset_scene()
lib.setup_render(scene, args)

WHITE = (1.0, 0.99, 0.97)
GOLD = (1.0, 0.72, 0.25)

m_floor = lib.mat_basic("floor", (0.92, 0.92, 0.93), rough=0.08)
m_wall = lib.mat_basic("wall", (0.95, 0.95, 0.96), rough=0.5)
m_pod = lib.mat_basic("pod", (0.97, 0.97, 0.98), rough=0.2)
m_glass_frame = lib.mat_basic("frame", (0.8, 0.8, 0.82), rough=0.2, metal=0.8)
m_dark = lib.mat_basic("dark", (0.05, 0.05, 0.06), rough=0.3)

W, D, H = 10.0, 7.0, 3.6
lib.box("floor", (0, D / 2, -0.05), (W, D + 2, 0.1), m_floor)
lib.box("ceiling", (0, D / 2, H + 0.05), (W, D + 2, 0.1), lib.mat_emit("ceiling_glow", WHITE, 1.2))
for side in (-1, 1):
    lib.box(f"side_{side}", (side * (W / 2 + 0.05), D / 2, H / 2), (0.1, D + 2, H), m_wall)
lib.area_light("ceiling_light", (0, D / 2, H - 0.1), (W - 1, D), WHITE, 400)

# ---------------------------------------------------------------- the pod hall
# The glass runs from the left wall to the last mullion; the bay to its
# right is solid wall, with the exit door.
GX = 3.3
lib.box("glass_base", ((GX - W / 2) / 2, D + 0.05, 0.08), (GX + W / 2, 0.12, 0.16), m_glass_frame)
lib.box("glass_top", ((GX - W / 2) / 2, D + 0.05, H - 0.08), (GX + W / 2, 0.12, 0.16),
        m_glass_frame)
lib.box("exit_bay", ((GX + W / 2) / 2, D + 0.05, H / 2), (W / 2 - GX, 0.1, H), m_wall)
for x in (-3.3, -1.1, 1.1, 3.3):
    lib.box(f"mullion_{x}", (x, D + 0.05, H / 2), (0.05, 0.08, H), m_glass_frame)
for row in range(6):
    for col in range(-4, 5):
        x = col * 1.1
        y = D + 1.4 + row * 1.5
        lib.box(f"pod_{row}_{col}", (x, y, 0.55), (0.8, 1.2, 0.7), m_pod, bevel=0.15)
        lib.box(f"pod_window_{row}_{col}", (x, y - 0.1, 0.92), (0.5, 0.6, 0.02),
                lib.mat_basic(f"pod_window_{row}_{col}", (0.6, 0.7, 0.75), rough=0.05))
        lib.box(f"pod_light_{row}_{col}", (x, y - 0.61, 0.6), (0.06, 0.01, 0.03),
                lib.mat_emit(f"pod_light_{row}_{col}", GOLD, 8.0))
lib.area_light("hall_light", (0, D + 5, 3.4), (10, 8), WHITE, 300)
lib.box("hall_floor", (0, D + 5, -0.06), (14, 10, 0.1), m_floor)
lib.box("hall_back", (0, D + 10.5, 2), (14, 0.1, 4), m_wall)
PX0, PX1 = -W / 2 + 0.5, GX - 0.05
lib.hotspot("pods", ((PX0 + PX1) / 2, D + 0.05, 1.5), (PX1 - PX0, 0.1, 2.6))

# ---------------------------------------------------------------- reception and the sign
lib.box("reception", (-1.5, 3.6, 0.55), (2.6, 0.8, 1.1), m_pod, bevel=0.06)
# SUNNY's screen: its logo, the sun of its portrait, on dark glass.
lib.box("sunny_panel", (-1.5, 3.85, 1.4), (0.8, 0.04, 0.5),
        lib.mat_stripes("sunny_glass", (0.02, 0.025, 0.035), (0.05, 0.04, 0.02), scale=40))
sunny_logo.build("sunny_logo", (-1.5, 3.82, 1.4), (0, -1), 0.21,
                 lib.mat_emit("sunny_sun", GOLD, 2.5), lib.mat_emit("sunny_rays", GOLD, 3.5),
                 m_dark)
lib.hotspot("reception", (-1.5, 3.6, 1.0), (2.7, 0.9, 1.9))
lib.box("rating_sign", (-1.5, 5.2, 2.8), (3.4, 0.06, 0.55), m_pod)
lib.text("rating_title", "OUR RATING", (-1.5, 5.16, 2.95), 0.12, m_dark)
lib.text("rating_stars", "\u2605\u2605\u2605\u2605\u2605", (-1.5, 5.16, 2.72), 0.24,
         lib.mat_emit("rating_stars", GOLD, 6.0))
lib.hotspot("sign", (-1.5, 5.2, 2.8), (3.4, 0.1, 0.6))

# ---------------------------------------------------------------- the onboarding console
CX, CY = 2.8, 3.2
lib.box("console_base", (CX, CY, 0.5), (0.9, 0.6, 1.0), m_pod, bevel=0.05)
lib.box("console_screen", (CX, CY - 0.1, 1.25), (0.8, 0.05, 0.5), m_dark,
        rot=(math.radians(-20), 0, 0))
lib.box("console_glow", (CX, CY - 0.13, 1.25), (0.72, 0.01, 0.42), lib.mat_emit("console_glow", GOLD, 3.0),
        rot=(math.radians(-20), 0, 0))
lib.text("console_text", "ONBOARDING", (CX, CY - 0.15, 1.36), 0.07, m_dark,
         rot=(math.radians(70), 0, 0))
lib.hotspot("console", (CX, CY, 0.9), (1.0, 0.7, 1.5))

# ---------------------------------------------------------------- exit door (back right)
# A pair of frosted automatic doors in the wall beside the glass, with a
# motion sensor over them and a lit sign above that.
EX, EW, EH = 3.7, 0.72, 2.2
m_frost = lib.mat_basic("exit_frost", (0.82, 0.84, 0.86), rough=0.35)
lib.box("exit_frame", (EX, D - 0.01, EH / 2 + 0.02), (EW + 0.08, 0.04, EH + 0.04), m_glass_frame)
for s in (-1, 1):
    lib.box(f"exit_panel_{s}", (EX + s * EW / 4, D - 0.03 - (s > 0) * 0.02, EH / 2),
            (EW / 2 - 0.01, 0.02, EH - 0.02), m_frost)
lib.box("exit_sensor", (EX, D - 0.04, EH + 0.08), (0.2, 0.06, 0.05), m_dark)
lib.box("exit_sign", (EX, D - 0.02, 2.5), (0.42, 0.03, 0.14),
        lib.mat_emit("exit_sign", (0.25, 1.0, 0.45), 4.0))
lib.text("exit_text", "EXIT", (EX, D - 0.04, 2.5), 0.09, m_dark)
lib.hotspot("exit", (EX, D - 0.03, 1.29), (EW + 0.08, 0.1, 2.58))

lib.camera((0.0, -0.8, 1.6), (0.3, D + 2, 1.3), lens=24)
lib.world(color=(0.9, 0.9, 0.92), strength=0.4, haze=0.003, haze_color=(1.0, 1.0, 1.0))
lib.finish(scene, args)
