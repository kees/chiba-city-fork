# SPDX-License-Identifier: Apache-2.0
"""Director Mizuchi's dialog portrait: the company emblem on a video
call, because the Director's camera has been off for eleven years.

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

TEAL = (0.2, 0.95, 0.85)
JP_FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "..", "..", "fonts", "notosansjp", "NotoSansJP-VF.ttf")
ink = lib.mat_basic("ink", (0.02, 0.03, 0.03), rough=0.4)

# Screen: dark glass with faint scanlines, and a CAMERA OFF bar.
lib.box("screen", (0, 0.05, 0), (3.0, 0.02, 3.6),
        lib.mat_stripes("glass", (0.02, 0.03, 0.035), (0.02, 0.06, 0.055), scale=40))
lib.cylinder("ring", (0, 0, 0.25), 0.78, 0.04, lib.mat_emit("ring", TEAL, 3.0),
             rot=(math.radians(90), 0, 0), verts=64)
lib.cylinder("disc", (0, -0.01, 0.25), 0.7, 0.04, ink, rot=(math.radians(90), 0, 0), verts=64)
glyph = lib.text("glyph", "\u6c34", (0, -0.04, 0.25), 1.1, lib.mat_emit("glyph", TEAL, 4.0),
                 font=JP_FONT)
glyph.data.offset = 0.01
lib.box("bar", (0, -0.02, -1.15), (1.8, 0.02, 0.22), lib.mat_emit("bar", (0.6, 0.1, 0.1), 1.5))
lib.text("bar_text", "CAMERA OFF", (0, -0.04, -1.15), 0.13, lib.mat_emit("bar_ink", (1, 0.9, 0.9), 2.0))

lib.point_light("glow", (0, -0.6, 0.2), TEAL, 25, 0.5)
lib.camera((0, -4.2, 0.0), (0, 0, 0.0), lens=60)
lib.world(color=(0.0, 0.0, 0.0))
lib.finish(scene, args)
