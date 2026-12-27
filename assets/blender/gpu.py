# SPDX-License-Identifier: Apache-2.0
"""The render device for location renders and their light effects
(tools/art.sh, tools/fx.sh), loaded before the scene script with
--python-expr so the scene stays the first --python argument, which
lib.scene_name() reads. It wraps lib.setup_render: Cycles renders on the
AMD GPU through HIP with hardware ray tracing (HIP-RT) when the Blender
build and the machine have one, else on the CPU. RENDER_DEVICE=CPU forces
the CPU.

Kept out of lib.py, which characters and portraits depend on too: they
render on the CPU in Debian's Blender (MPFB), and switching the location
renderer should not rebuild them. Measured 2026-12-26 on the Faraday at
2560x1440 and 512 samples: 155 s on an RX 6700 XT with HIP-RT, 245 s on
the 64-core CPU, with images that match within the renders' own noise;
adding the CPU to the GPU gained nothing.
"""

import os
import sys

import bpy

sys.path.insert(0, os.path.join(os.getcwd(), "assets", "blender"))
import lib  # noqa: E402

_setup = lib.setup_render


def _use_gpu(scene):
    """Render on the first HIP devices, with HIP-RT. Returns whether any
    was found."""
    if os.environ.get("RENDER_DEVICE", "GPU").upper() == "CPU":
        return False
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = "HIP"
    except TypeError:
        return False
    prefs.refresh_devices()
    found = False
    for d in prefs.devices:
        d.use = d.type == "HIP"
        found = found or d.use
    if not found:
        return False
    prefs.use_hiprt = True
    scene.cycles.device = "GPU"
    return True


def setup_render(scene, args):
    _setup(scene, args)
    if _use_gpu(scene):
        names = [d.name for d in bpy.context.preferences.addons["cycles"].preferences.devices
                 if d.use]
        print("render device: GPU (HIP-RT):", ", ".join(names), flush=True)
    else:
        scene.cycles.device = "CPU"
        print("render device: CPU", flush=True)


lib.setup_render = setup_render
