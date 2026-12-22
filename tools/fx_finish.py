#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Finish a location's scene effects: tools/fx_finish.py SCENE [--photo]

Reads build/fx/SCENE/fx.json (from assets/blender/fx.py). For each light
group it pastes the group's off crop into a copy of the full raw render
(build/render/SCENE.png), finishes the whole frame exactly as
tools/art.sh does (tools/paint.py, --photo for the textured look), and
subtracts that from the shipped background: what is left is the group's
light, spill and bloom included, saved as game/art/fx/SCENE.ID.png. The
game subtracts it from the background, a little or all of it, to dim
the group. Writes game/data/locations/SCENE.fx.json for the game.
"""

import argparse
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
# Below this many levels (of 255) a difference is render noise, not light.
FLOOR = 1.5
# Pixels over which a group's light fades out toward the crop's edges.
FEATHER = 64


def load8(path):
    return np.asarray(Image.open(path).convert("RGB")).astype(np.float64)


def light_delta(scene, fx, work, photo):
    raw = os.path.join(ROOT, "build", "render", f"{scene}.png")
    off = os.path.join(work, fx["off"])
    x0, y0, x1, y1 = fx["crop"]
    with Image.open(off) as im:
        if im.size != (x1 - x0, y1 - y0):
            raise SystemExit(f"{fx['id']}: off crop is {im.size}, expected "
                             f"{(x1 - x0, y1 - y0)}")
    full = os.path.join(work, f"{fx['id']}.raw.png")
    subprocess.run(["magick", raw, off, "-geometry", f"+{x0}+{y0}", "-composite",
                    "-depth", "16", full], check=True)
    finished = os.path.join(work, f"{fx['id']}.finished.png")
    cmd = [sys.executable, os.path.join(ROOT, "tools", "paint.py")]
    cmd += ["--photo"] if photo else []
    subprocess.run(cmd + [full, finished], check=True)

    on = load8(os.path.join(ROOT, "game", "art", "bg", f"{scene}.png"))
    dark = load8(finished)
    d = on - dark
    # Outside the crop, only the bloom (paint.py's widest blur is width / 40)
    # can differ. Farther out the two must agree: if not,
    # build/render/SCENE.png is not the render the background came from.
    h, w, _ = d.shape
    reach = w // 10
    rx0, ry0 = max(0, x0 - reach), max(0, y0 - reach)
    rx1, ry1 = min(w, x1 + reach), min(h, y1 + reach)
    far = np.ones((h, w), bool)
    far[ry0:ry1, rx0:rx1] = False
    if far.any() and np.abs(d[far]).max() > 1.0:
        raise SystemExit(f"{fx['id']}: the background differs from a finish of "
                         f"build/render/{scene}.png; re-render the scene first")
    d = d[ry0:ry1, rx0:rx1]
    # The off render's own noise differs from the background's: smooth
    # it out of the difference, keeping lit edges (a median keeps them),
    # and drop what is too faint to be light.
    d = np.stack([ndimage.median_filter(d[..., c], size=5) for c in range(3)], axis=-1)
    d = np.stack([ndimage.gaussian_filter(d[..., c], fx.get("blur", 1.2))
                  for c in range(3)], axis=-1)
    d = np.clip(d, 0, None)
    # Light that reaches past the rendered crop stops at its edge; fade
    # it out over FEATHER pixels inside the crop so no seam shows, and
    # report how much was there (a big number wants a bigger box).
    cx0, cy0, cx1, cy1 = x0 - rx0, y0 - ry0, x1 - rx0, y1 - ry0
    yy, xx = np.mgrid[0:d.shape[0], 0:d.shape[1]]
    dist = np.full(d.shape[:2], np.inf)
    for edge, at_frame in ((xx - cx0, x0 == 0), (cx1 - 1 - xx, x1 == w),
                           (yy - cy0, y0 == 0), (cy1 - 1 - yy, y1 == h)):
        if not at_frame:
            dist = np.minimum(dist, edge)
    weight = np.clip(dist / FEATHER, 0, 1)
    weight = weight * weight * (3 - 2 * weight)
    inside = (xx >= cx0) & (xx < cx1) & (yy >= cy0) & (yy < cy1)
    rim = inside & (dist < 2)
    seam = d[rim].max() if rim.any() else 0.0
    d = d * np.where(inside, weight, 0.0)[..., None]
    d[d.max(axis=-1) < fx.get("floor", FLOOR)] = 0
    ys, xs = np.nonzero(d.max(axis=-1) > 0)
    if len(xs) == 0:
        raise SystemExit(f"{fx['id']}: turning the group off changes nothing")
    bx0, by0 = max(0, xs.min() - 1), max(0, ys.min() - 1)
    bx1, by1 = min(d.shape[1], xs.max() + 2), min(d.shape[0], ys.max() + 2)
    crop = d[by0:by1, bx0:bx1]
    bx0, bx1, by0, by1 = bx0 + rx0, bx1 + rx0, by0 + ry0, by1 + ry0
    os.makedirs(os.path.join(ROOT, "game", "art", "fx"), exist_ok=True)
    dest = os.path.join(ROOT, "game", "art", "fx", f"{scene}.{fx['id']}.png")
    Image.fromarray((crop + 0.5).astype(np.uint8)).save(dest, optimize=True)
    print(f"{scene}.{fx['id']}: {bx1 - bx0}x{by1 - by0} at {bx0},{by0}, "
          f"peak {crop.max():.0f}, at the crop's edge {seam:.0f}")
    return {"rect": [round(bx0 / w, 5), round(by0 / h, 5), round((bx1 - bx0) / w, 5),
                     round((by1 - by0) / h, 5)],
            "image": f"res://art/fx/{scene}.{fx['id']}.png"}


def occluder(scene, fx, work):
    """What stands in front of an effect (a stall's signs in front of its
    pot's steam): the finished background's pixels where the occluder mask
    covers, transparent elsewhere, for the game to draw over the effect."""
    x0, y0, x1, y1 = fx["mask_crop"]
    with Image.open(os.path.join(work, fx["mask"])) as im:
        alpha = np.asarray(im.convert("RGBA"))[..., 3]
    bg = load8(os.path.join(ROOT, "game", "art", "bg", f"{scene}.png"))[y0:y1, x0:x1]
    if bg.shape[:2] != alpha.shape:
        raise SystemExit(f"{fx['id']}: occluder mask is {alpha.shape[::-1]}, expected "
                         f"{bg.shape[1::-1]}")
    rgba = np.dstack([np.clip(bg + 0.5, 0, 255).astype(np.uint8), alpha])
    ys, xs = np.nonzero(alpha)
    if len(xs) == 0:
        raise SystemExit(f"{fx['id']}: its occluders cover nothing over the effect")
    bx0, by0, bx1, by1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
    dest = os.path.join(ROOT, "game", "art", "fx", f"{scene}.{fx['id']}.occluder.png")
    Image.fromarray(rgba[by0:by1, bx0:bx1]).save(dest, optimize=True)
    h, w = Image.open(os.path.join(ROOT, "game", "art", "bg", f"{scene}.png")).size[::-1]
    return {"image": f"res://art/fx/{scene}.{fx['id']}.occluder.png",
            "rect": [round((x0 + bx0) / w, 5), round((y0 + by0) / h, 5),
                     round((bx1 - bx0) / w, 5), round((by1 - by0) / h, 5)]}


def cover_colors(scene, points):
    """Each point with the finished background's color just around it
    (the median of a thin ring outside the lamp), so the game can cover a
    lamp that is off with what surrounds it. Subtracting the lamp instead
    took the rack behind it too and left a black dot."""
    bg = load8(os.path.join(ROOT, "game", "art", "bg", f"{scene}.png"))
    h, w = bg.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    out = []
    for q in points:
        px, py, r = q[0] * w, q[1] * h, max(q[2] * h, 1.0)
        r0, r1 = 2.2 * r + 1.5, 2.2 * r + 4.5
        x0, x1 = int(max(px - r1 - 1, 0)), int(min(px + r1 + 2, w))
        y0, y1 = int(max(py - r1 - 1, 0)), int(min(py + r1 + 2, h))
        d = np.hypot(xx[y0:y1, x0:x1] - px, yy[y0:y1, x0:x1] - py)
        ring = bg[y0:y1, x0:x1][(d >= r0) & (d <= r1)]
        c = np.median(ring, axis=0) / 255.0 if len(ring) else np.zeros(3)
        out.append(list(q) + [round(float(v), 4) for v in c])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("scene")
    ap.add_argument("--photo", action="store_true", help="textured look (paint.py --photo)")
    args = ap.parse_args()
    work = os.path.join(ROOT, "build", "fx", args.scene)
    with open(os.path.join(work, "fx.json"), encoding="utf-8") as f:
        raw = json.load(f)
    # How and when each effect animates comes from the declaration as it is now
    # (tools/fx.sh skips the Blender pass when only that changed).
    with open(os.path.join(ROOT, "assets", "fx", f"{args.scene}.json"), encoding="utf-8") as f:
        decl = {fx["id"]: fx for fx in json.load(f)["effects"]}
    effects = []
    for fx in raw["effects"]:
        entry = {k: v for k, v in fx.items()
                 if k not in ("crop", "off", "style", "params", "over", "when", "mask",
                              "mask_crop")}
        for k in ("style", "params", "over", "when"):
            if k in decl[fx["id"]]:
                entry[k] = decl[fx["id"]][k]
        if fx["kind"] == "light":
            entry.update(light_delta(args.scene, fx, work, args.photo))
        if fx.get("mask"):
            entry["occluder"] = occluder(args.scene, fx, work)
        if fx["kind"] == "points":
            entry["points"] = cover_colors(args.scene, fx["points"])
        effects.append(entry)
    dest = os.path.join(ROOT, "game", "data", "locations", f"{args.scene}.fx.json")
    # One effect per line: point lists would run to thousands of lines.
    with open(dest, "w", encoding="utf-8") as f:
        f.write('{"effects": [\n')
        f.write(",\n".join(json.dumps(e) for e in effects))
        f.write("\n]}\n")


if __name__ == "__main__":
    main()
