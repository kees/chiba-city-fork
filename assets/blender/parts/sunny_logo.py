# SPDX-License-Identifier: Apache-2.0
"""SUNNY's logo for location scenes: the sun of its dialog portrait
(assets/blender/portraits/sunny.py), a disc ringed by sixteen rays, with
two eyes and a smile that is a little too wide.

A scene imports it with `from parts import sunny_logo`; the Makefile
re-renders exactly the scenes that do when this file changes.
"""

import math

import lib

# The portrait's proportions: disc radius, and the ray tips' reach.
DISC = 0.62
REACH = 0.96


def build(name, center, facing, size, sun, rays, ink):
    """A logo whose rays reach size from center, flat on a surface that
    faces the unit vector facing (x, y), in the materials sun (the disc),
    rays, and ink (eyes and smile). A screen uses the portrait's glowing
    gold sun with dark features; printed on a gold sign, it is dark ink
    with gold features."""
    s = size / REACH
    # Local coordinates as in the portrait: x right, z up, the front
    # toward -y; turn = the Z rotation that points the front at facing.
    turn = math.atan2(facing[0], -facing[1])
    cx, cy, cz = center

    def at(x, y, z):
        return (cx + (x * math.cos(turn) - y * math.sin(turn)) * s,
                cy + (x * math.sin(turn) + y * math.cos(turn)) * s,
                cz + z * s)

    lib.cylinder(f"{name}_disc", at(0, 0.0, 0), DISC * s, 0.04 * s, sun,
                 rot=(math.radians(90), 0, turn), verts=64)
    for i in range(16):
        a = 2 * math.pi * i / 16
        r = 0.86 if i % 2 == 0 else 0.8
        lib.box(f"{name}_ray_{i}", at(math.cos(a) * r, 0.0, math.sin(a) * r),
                (0.06 * s, 0.03 * s, (0.2 if i % 2 == 0 else 0.12) * s), rays,
                rot=(0, -a + math.pi / 2, turn))
    for k, x in enumerate((-0.2, 0.2)):
        eye = lib.sphere(f"{name}_eye_{k}", at(x, -0.03, 0.15),
                         (0.07 * s, 0.03 * s, 0.09 * s), ink)
        eye.rotation_euler = (0, 0, turn)
    for i in range(13):
        a = math.radians(200 + i * 140 / 12)
        bead = lib.sphere(f"{name}_smile_{i}",
                          at(math.cos(a) * 0.36, -0.03, -0.03 + math.sin(a) * 0.3),
                          (0.035 * s, 0.03 * s, 0.035 * s), ink)
        bead.rotation_euler = (0, 0, turn)
