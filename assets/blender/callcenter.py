# SPDX-License-Identifier: Apache-2.0
"""The Kanshin call center: SUNNY's human staff, late shift.

Rows of desks under yellow monitor glow, each with a headset on a hook.
Agents sit at about half of them with their backs to us, one layer that
the fire drill empties. A wall banner counts the day's five-star
reviews. Motivational posters (SMILE: THEY CAN HEAR IT). Team Lead Aoki stands at the lead's desk in
the foreground. Across the floor, the break room door is at the back
left, and the exit doors are at the back right, beside the lobby kiosk
that asks you to rate the building.

Run with tools/art.sh (blender -b --python this.py -- --out ...).
"""

import math
import os
import random
import sys

from mathutils import Vector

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
# The agents on shift, seated with their backs to us: (row, col) -> which
# extra. They are one layer, gone once the fire drill empties the floor.
# Seats behind Aoki, and in the back rows under the break room, kiosk,
# and exit, stay empty so nobody's head covers what can be clicked.
SEATED = {(0, 0): "extra_agent_b", (0, 2): "extra_agent_c",
          (1, -2): "extra_agent_a", (1, 0): "extra_agent_c", (1, 1): "extra_agent_b",
          (1, 3): "extra_agent_a",
          (2, -3): "extra_agent_b", (2, -1): "extra_agent_c", (2, 0): "extra_agent_a",
          (2, 3): "extra_agent_c",
          (3, -3): "extra_agent_c", (3, -1): "extra_agent_b", (3, 1): "extra_agent_a"}
agents = []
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
        # A swivel chair, left wherever its last shift pushed it; an
        # occupied one is pulled in to the desk, near square to it.
        sitter = SEATED.get((row, col))
        move, turn = (0.03, 7.0) if sitter else (0.1, 25.0)
        with lib.prop(f"chair_{row}_{col}", move=move, turn=turn):
            cy = y - 0.55
            lib.cylinder(f"chair_base_{row}_{col}", (x, cy, 0.05), 0.27, 0.04, m_chair_frame)
            lib.cylinder(f"chair_post_{row}_{col}", (x, cy, 0.25), 0.025, 0.36, m_chair_frame)
            seat = lib.box(f"chair_seat_{row}_{col}", (x, cy, 0.46), (0.48, 0.46, 0.07),
                           m_chair, bevel=0.02)
            # A mid-height back, so a seated agent's shoulders show over it.
            lib.box(f"chair_back_{row}_{col}", (x, cy - 0.24, 0.73), (0.44, 0.05, 0.38),
                    m_chair, bevel=0.02)
        if sitter:
            # Sit back in the chair as it ended up, facing where it faces.
            # (A box's mesh holds its position: its origin is the world's.)
            corners = [seat.matrix_world @ Vector(c) for c in seat.bound_box]
            fwd = seat.matrix_world.to_3x3() @ Vector((0, 1, 0))
            at = sum(corners, Vector()) / len(corners) - fwd * 0.06
            top = max(c.z for c in corners)
            agents.append((sitter, (at.x, at.y, top), (fwd.x, fwd.y)))
lib.add_crowd("agents", agents, seated=True)
lib.hotspot("floor_rows", (0, 5.5, 1.0), (7.5, 5.0, 0.8))

# ---------------------------------------------------------------- the banner
lib.box("banner", (0, D - 0.04, 2.3), (4.2, 0.05, 0.7), lib.mat_emit("banner", (0.08, 0.06, 0.02), 1.0))
lib.text("banner_title", "TODAY'S FIVE-STAR REVIEWS", (0, D - 0.07, 2.5), 0.14,
         lib.mat_emit("banner_ink", GOLD, 6.0))
lib.text("banner_count", "49,962  \u2605\u2605\u2605\u2605\u2605", (0, D - 0.07, 2.2), 0.2,
         lib.mat_emit("banner_count", GOLD, 8.0))
lib.hotspot("banner", (0, D - 0.04, 2.3), (4.2, 0.1, 0.7))
# Posters on the left wall.
for k, line in enumerate(("SMILE:", "THEY CAN", "HEAR IT")):
    lib.text(f"poster_a_{k}", line, (-W / 2 + 0.04, 6.0, 1.9 - k * 0.18), 0.13, m_dark,
             rot=lib.text_rot((1, 0)))
lib.box("poster_a", (-W / 2 + 0.02, 6.0, 1.72), (0.02, 1.0, 0.75), m_poster)
lib.hotspot("poster", (-W / 2 + 0.03, 6.0, 1.72), (0.06, 1.0, 0.75))

# ------------------------------------------------- break room, exit, and kiosk (back wall)
# The desk partitions hide the back wall below about 1.1 m, so these
# hotspots cover only what shows above them.
BRX = -3.5
lib.box("break_frame", (BRX, D - 0.02, 1.08), (1.05, 0.04, 2.16), m_chair_frame)
lib.box("break_door", (BRX, D - 0.05, 1.03), (0.9, 0.04, 2.06), m_divider)
# A frosted window in the door, lit warm from the break room behind it
# (the dialog looks "through the glass" at people eating).
lib.box("break_window_frame", (BRX, D - 0.072, 1.52), (0.56, 0.01, 0.66), m_dark)
lib.box("break_window", (BRX, D - 0.078, 1.52), (0.5, 0.01, 0.6),
        lib.mat_emit("break_window", (1.0, 0.9, 0.74), 1.4))
lib.box("break_sign", (BRX, D - 0.06, 2.3), (0.6, 0.02, 0.16), m_poster)
lib.text("break_text", "BREAK ROOM", (BRX, D - 0.08, 2.3), 0.08, m_dark)
lib.hotspot("break_room", (BRX, D - 0.03, 1.75), (1.0, 0.1, 1.3))
# Glass double doors out to the elevator lobby.
EX = 3.55
lib.box("exit_frame", (EX, D - 0.03, 1.1), (1.5, 0.06, 2.2), m_chair_frame)
for dx in (-0.35, 0.35):
    lib.box(f"exit_glass_{dx}", (EX + dx, D - 0.065, 1.05), (0.62, 0.02, 2.0),
            lib.mat_emit(f"exit_glass_{dx}", (0.35, 0.33, 0.28), 0.6))
lib.box("exit_sign", (EX, D - 0.06, 2.4), (0.5, 0.03, 0.18),
        lib.mat_emit("exit_sign", (0.2, 1.0, 0.45), 4.0))
lib.text("exit_text", "EXIT", (EX, D - 0.08, 2.4), 0.12, m_dark)
lib.hotspot("exit", (EX, D - 0.03, 1.8), (1.55, 0.1, 1.4))
# The lobby kiosk stands by the doors, screen raised above the partitions.
KX, KY = 2.3, D - 0.3
lib.box("kiosk", (KX, KY, 0.85), (0.5, 0.4, 1.7), lib.mat_basic("kiosk", (0.12, 0.12, 0.14),
                                                               rough=0.3))
lib.box("kiosk_face", (KX, KY - 0.21, 1.35), (0.4, 0.01, 0.36),
        lib.mat_emit("kiosk_face", GOLD, 3.0))
lib.text("kiosk_text", "RATE THIS BUILDING", (KX, KY - 0.22, 1.6), 0.045,
         lib.mat_emit("kiosk_ink", GOLD, 5.0))
lib.hotspot("kiosk", (KX, KY, 1.41), (0.55, 0.45, 0.62))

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
