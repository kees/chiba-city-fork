# SPDX-License-Identifier: Apache-2.0
"""Kanshin Customer Futures: the onboarding facility's lobby.

Everything white and lit from everywhere at once, so nothing casts a
shadow, under a ceiling of glowing panels in graphite T-bars. Behind a
long glass wall, rows of sleeping pods recede into the building, each
with a small gold light; the lobby has no right wall, and the glass and
the pods run on past the edge of the view. A dark five-star rating sign
hangs over the reception desk, a steel counter with a stone top staffed
by a SUNNY panel on a stand. The onboarding console stands to the right,
and the glass exit doors are in the left wall, near the glass. The
finale starts here.

Run with tools/art.sh (blender -b --python this.py -- --out ...).
"""

import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402
from parts import glass, sunny_logo  # noqa: E402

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

# The lobby: its left wall at -W/2, open to the right, past the edge of
# the view (to XR); the glass stands at G, where the left wall ends.
W, D, H = 10.0, 7.0, 3.6
G = D + 1.0
XL, XR = -W / 2, 12.0
LOBBY_X, LOBBY_W = (XL + XR) / 2, XR - XL
lib.box("floor", (LOBBY_X, (G - 1) / 2, -0.05), (LOBBY_W, G + 1, 0.1), m_floor)
lib.box(f"side_{-1}", (XL - 0.05, (G - 1) / 2, H / 2), (0.1, G + 1, H), m_wall)
# The wall behind the camera, never seen: without it, the steel counters'
# fronts mirror an empty void and come out nearly black.
lib.box("front_wall", (LOBBY_X, -1.05, H / 2), (LOBBY_W, 0.1, H), m_wall)
lib.area_light("ceiling_light", (LOBBY_X, D / 2, H - 0.1), (LOBBY_W - 1, D), WHITE, 750)

# The ceiling: a grid of glowing panels in slim graphite T-bars, so the
# room stays lit from everywhere at once but has lines leading to the
# glass. Two panels run a little dimmer, as real ones do.
lib.box("ceiling", (LOBBY_X, (G - 1) / 2, H + 0.06), (LOBBY_W, G + 1, 0.1),
        lib.mat_basic("ceiling_tbar", (0.12, 0.12, 0.13), rough=0.5))
NX, NY = 14, 7
PITCH_X, PITCH_Y = LOBBY_W / NX, (G + 1) / NY
m_panel = lib.mat_emit("ceiling_panel", WHITE, 1.25)
m_panel_dim = lib.mat_emit("ceiling_panel_dim", WHITE, 0.9)
for i in range(NX):
    for j in range(NY):
        lib.box(f"ceiling_panel_{i}_{j}",
                (XL + PITCH_X * (i + 0.5), -1 + PITCH_Y * (j + 0.5), H + 0.005),
                (PITCH_X - 0.07, PITCH_Y - 0.07, 0.01),
                m_panel_dim if (i, j) in ((2, 4), (6, 2)) else m_panel)

# ---------------------------------------------------------------- the pod hall
# The glass runs from the left wall on past the right edge of the view,
# with a mullion every two pods; the hall behind it runs as far.
GR = 16.0
lib.box("glass_base", ((XL + GR) / 2, G + 0.05, 0.08), (GR - XL, 0.12, 0.16), m_glass_frame)
lib.box("glass_top", ((XL + GR) / 2, G + 0.05, H - 0.08), (GR - XL, 0.12, 0.16), m_glass_frame)
for k in range(9):
    x = -3.3 + 2.2 * k
    lib.box(f"mullion_{k}", (x, G + 0.05, H / 2), (0.05, 0.08, H), m_glass_frame)
for row in range(6):
    for col in range(-4, 14):
        x = col * 1.1
        y = G + 1.4 + row * 1.5
        lib.box(f"pod_{row}_{col}", (x, y, 0.55), (0.8, 1.2, 0.7), m_pod, bevel=0.15)
        lib.box(f"pod_window_{row}_{col}", (x, y - 0.1, 0.92), (0.5, 0.6, 0.02),
                lib.mat_basic(f"pod_window_{row}_{col}", (0.6, 0.7, 0.75), rough=0.05))
        lib.box(f"pod_light_{row}_{col}", (x, y - 0.61, 0.6), (0.06, 0.01, 0.03),
                lib.mat_emit(f"pod_light_{row}_{col}", GOLD, 8.0))
HALL_X = (XL + GR) / 2
lib.area_light("hall_light", (HALL_X, G + 5, 3.4), (GR - XL - 2, 8), WHITE, 600)
lib.box("hall_floor", (HALL_X, G + 5, -0.06), (GR - XL + 4, 10, 0.1), m_floor)
lib.box("hall_back", (HALL_X, G + 10.5, 2), (GR - XL + 4, 0.1, 4), m_wall)
PX0, PX1 = XL + 0.5, GR
lib.hotspot("pods", ((PX0 + PX1) / 2, G + 0.05, 1.5), (PX1 - PX0, 0.1, 2.6))

# ---------------------------------------------------------------- reception and the sign
# A short desk, toward the middle of the view, under the rating sign.
RX = -0.75
def brushed_steel(name):
    """Brushed stainless steel, built by hand: an anisotropic glossy metal
    whose color and roughness streak vertically (a noise squeezed
    sideways). It has no Principled BSDF, so the textured look leaves it
    alone: no photo set has a brushed finish, and the plate sets read as
    dark or blotchy metal here."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (90.0, 90.0, 1.5)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 4.0
    noise.inputs["Detail"].default_value = 6.0
    nt.links.new(coord.outputs["Object"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    tone = nt.nodes.new("ShaderNodeMapRange")
    tone.inputs["To Min"].default_value = 0.68
    tone.inputs["To Max"].default_value = 0.82
    rough = nt.nodes.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.18
    rough.inputs["To Max"].default_value = 0.32
    for node in (tone, rough):
        nt.links.new(noise.outputs["Fac"], node.inputs["Value"])
    color = nt.nodes.new("ShaderNodeCombineColor")
    for k in ("Red", "Green", "Blue"):
        nt.links.new(tone.outputs["Result"], color.inputs[k])
    gloss = nt.nodes.new("ShaderNodeBsdfGlossy")
    gloss.inputs["Anisotropy"].default_value = 0.7
    gloss.inputs["Rotation"].default_value = 0.25    # streaks run up and down
    nt.links.new(color.outputs["Color"], gloss.inputs["Color"])
    nt.links.new(rough.outputs["Result"], gloss.inputs["Roughness"])
    nt.links.new(gloss.outputs["BSDF"], out.inputs["Surface"])
    return mat


m_steel = brushed_steel("brushed_steel")
m_marble = lib.mat_basic("marble", (0.95, 0.95, 0.95), rough=0.15)
m_reveal = lib.mat_emit("counter_reveal", GOLD, 1.5)


def counter(name, cx, cy, size):
    """A corporate counter: a brushed steel body with a fluted front, a
    stone top, and a thin gold reveal along the foot of the front. size is
    the body's (width, depth, height); the top sits on it."""
    w, d, h = size
    lib.box(f"{name}_body", (cx, cy, h / 2), (w, d, h), m_steel, bevel=0.03)
    lib.box(f"{name}_top", (cx, cy, h + 0.03), (w + 0.08, d + 0.08, 0.06), m_marble, bevel=0.01)
    front = cy - d / 2
    flutes = int(w / 0.11)
    for k in range(flutes):
        x = cx - w / 2 + (k + 0.5) * w / flutes
        lib.box(f"{name}_flute_{k}", (x, front - 0.012, h / 2 + 0.04), (w / flutes - 0.025, 0.024,
                h - 0.2), m_steel, bevel=0.01)
    lib.box(f"{name}_reveal", (cx, front - 0.006, 0.07), (w - 0.04, 0.012, 0.02), m_reveal)


counter("reception", RX, 3.6, (1.3, 0.8, 1.04))
# SUNNY's screen: its logo, the sun of its portrait, on dark glass, on a
# stand (a neck from a foot plate on the desk).
lib.box("sunny_foot", (RX, 3.85, 1.115), (0.32, 0.2, 0.03), m_glass_frame, bevel=0.01)
lib.box("sunny_neck", (RX, 3.88, 1.17), (0.07, 0.04, 0.14), m_glass_frame)
lib.box("sunny_panel", (RX, 3.85, 1.45), (0.8, 0.04, 0.5),
        lib.mat_stripes("sunny_glass", (0.02, 0.025, 0.035), (0.05, 0.04, 0.02), scale=40))
sunny_logo.build("sunny_logo", (RX, 3.82, 1.45), (0, -1), 0.21,
                 lib.mat_emit("sunny_sun", GOLD, 2.5), lib.mat_emit("sunny_rays", GOLD, 3.5),
                 m_dark)
lib.hotspot("reception", (RX, 3.6, 1.0), (1.4, 0.9, 1.9))
# The rating sign: a dark panel with a thin gold edge, white letters, and
# gold stars.
SX, SY, SZ, SW, SH = -1.5, 5.2, 2.8, 3.4, 0.55
lib.box("rating_sign", (SX, SY, SZ), (SW, 0.06, SH),
        lib.mat_basic("rating_panel", (0.06, 0.06, 0.07), rough=0.35))
m_edge = lib.mat_emit("rating_edge", GOLD, 1.2)
for name, loc, size in (("top", (SX, SY - 0.035, SZ + SH / 2 - 0.02), (SW, 0.01, 0.015)),
                        ("bottom", (SX, SY - 0.035, SZ - SH / 2 + 0.02), (SW, 0.01, 0.015)),
                        ("left", (SX - SW / 2 + 0.02, SY - 0.035, SZ), (0.015, 0.01, SH)),
                        ("right", (SX + SW / 2 - 0.02, SY - 0.035, SZ), (0.015, 0.01, SH))):
    lib.box(f"rating_edge_{name}", loc, size, m_edge)
lib.text("rating_title", "OUR RATING", (SX, SY - 0.04, 2.95), 0.12,
         lib.mat_emit("rating_text", WHITE, 1.5))
lib.text("rating_stars", "\u2605\u2605\u2605\u2605\u2605", (SX, SY - 0.04, 2.72), 0.24,
         lib.mat_emit("rating_stars", GOLD, 6.0))
lib.hotspot("sign", (SX, SY, SZ), (SW, 0.1, 0.6))

# ---------------------------------------------------------------- the onboarding console
CX, CY = 2.8, 3.2
counter("console_base", CX, CY, (0.9, 0.6, 0.94))
lib.box("console_screen", (CX, CY - 0.1, 1.25), (0.8, 0.05, 0.5), m_dark,
        rot=(math.radians(-20), 0, 0))
lib.box("console_glow", (CX, CY - 0.13, 1.25), (0.72, 0.01, 0.42), lib.mat_emit("console_glow", GOLD, 3.0),
        rot=(math.radians(-20), 0, 0))
lib.text("console_text", "ONBOARDING", (CX, CY - 0.15, 1.36), 0.07, m_dark,
         rot=(math.radians(70), 0, 0))
lib.hotspot("console", (CX, CY, 0.9), (1.0, 0.7, 1.5))

# ---------------------------------------------------------------- exit door (left wall)
# A pair of glass automatic doors in the left wall, a metre short of the
# glass, each pane in a thin frame, showing the night outside; a motion
# sensor over them and a lit sign above that. They face the room.
EY, EW, EH = D, 0.72, 2.2
WX = XL
lib.box("exit_frame", (WX + 0.01, EY, EH / 2 + 0.02), (0.04, EW + 0.08, EH + 0.04), m_glass_frame)
# The night through the glass: dark, so the panes read as glass doors.
lib.box("exit_night", (WX + 0.015, EY, EH / 2), (0.01, EW, EH - 0.02),
        lib.mat_basic("exit_night", (0.02, 0.025, 0.035), rough=0.6))
m_pane = glass.material("exit_glass", (0.92, 0.96, 0.97), reflect=0.8)
for s in (-1, 1):
    x = WX + 0.03 + (s > 0) * 0.02
    y = EY + s * EW / 4
    lib.box(f"exit_pane_{s}", (x, y, EH / 2), (0.01, EW / 2 - 0.05, EH - 0.08), m_pane)
    for name, loc, size in (("top", (x, y, EH - 0.03), (0.025, EW / 2 - 0.01, 0.04)),
                            ("bottom", (x, y, 0.03), (0.025, EW / 2 - 0.01, 0.06)),
                            ("near", (x, y - EW / 4 + 0.02, EH / 2), (0.025, 0.03, EH - 0.02)),
                            ("far", (x, y + EW / 4 - 0.02, EH / 2), (0.025, 0.03, EH - 0.02))):
        lib.box(f"exit_pane_{s}_{name}", loc, size, m_glass_frame)
lib.box("exit_sensor", (WX + 0.04, EY, EH + 0.08), (0.06, 0.2, 0.05), m_dark)
lib.box("exit_sign", (WX + 0.02, EY, 2.5), (0.03, 0.42, 0.14),
        lib.mat_emit("exit_sign", (0.25, 1.0, 0.45), 4.0))
lib.text("exit_text", "EXIT", (WX + 0.04, EY, 2.5), 0.09, m_dark, rot=lib.text_rot((1, 0)))
lib.hotspot("exit", (WX + 0.03, EY, 1.29), (0.1, EW + 0.08, 2.58))

lib.camera((0.0, -0.8, 1.6), (0.3, D + 2, 1.3), lens=24)
lib.world(color=(0.9, 0.9, 0.92), strength=0.4, haze=0.003, haze_color=(1.0, 1.0, 1.0))
lib.finish(scene, args)
