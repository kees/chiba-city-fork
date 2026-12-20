#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build the render-look gallery: for each location, the painted look the
game uses, a photorealistic render, and a photorealistic render with
photographed textures, side by side in build/gallery/index.html.

    tools/gallery.py SCENE...

Expects build/gallery/SCENE.photo.png and SCENE.textured.png from
tools/gallery.sh; composes SCENE.painted.png from the game's own art
(background plus character layers placed by the regions file).
"""

import html
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "gallery"
W, H = 1280, 720
LOOKS = [("painted", "Painted (current)",
          "Cycles render, then the painterly pass: Kuwahara filtering, ink edges, bloom, grade."),
         ("photo", "Photorealistic",
          "The same scene rendered in Cycles at 768 samples, with no paint pass."),
         ("textured", "Photorealistic + textures",
          "As photorealistic, with CC0 photographed textures (Poly Haven) on floors, walls, "
          "wood, and metal, tinted to keep each scene's palette.")]


def painted(scene):
    """Compose the painted background and character layers at W x H."""
    loc = json.loads((ROOT / "game/data/locations" / f"{scene}.json").read_text())
    regions = json.loads((ROOT / "game/data/locations" / f"{scene}.regions.json").read_text())
    cmd = ["magick", str(ROOT / "game/art/bg" / f"{scene}.png"), "-resize", f"{W}x{H}!"]
    for layer in loc.get("layers", []):
        x, y, w, h = regions["layers"][layer["id"]]
        img = ROOT / "game" / layer["image"].removeprefix("res://")
        cmd += ["(", str(img), "-resize", f"{round(w * W)}x{round(h * H)}!", ")",
                "-geometry", f"+{round(x * W)}+{round(y * H)}", "-composite"]
    cmd.append(str(OUT / f"{scene}.painted.png"))
    subprocess.run(cmd, check=True)


def main():
    scenes = sys.argv[1:]
    OUT.mkdir(parents=True, exist_ok=True)
    for scene in scenes:
        painted(scene)
    rows = []
    for scene in scenes:
        name = json.loads((ROOT / "game/data/locations" / f"{scene}.json").read_text())["name"]
        cells = "".join(
            f'<figure><a href="{scene}.{key}.png"><img src="{scene}.{key}.png" '
            f'alt="{html.escape(label)}"></a><figcaption>{html.escape(label)}</figcaption></figure>'
            for key, label, _ in LOOKS)
        rows.append(f"<section><h2>{html.escape(name)}</h2><div class=row>{cells}</div></section>")
    notes = "".join(f"<li><b>{html.escape(label)}:</b> {html.escape(desc)}</li>"
                    for _, label, desc in LOOKS)
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Chiba City: render looks</title>
<style>
body {{ background: #0b0d12; color: #e6edf3; font-family: sans-serif; margin: 2rem; }}
h1 {{ color: #33d9ff; }} h2 {{ color: #ffb840; margin-top: 2.5rem; }}
.row {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; }}
figure {{ margin: 0; }} img {{ width: 100%; border: 1px solid #234; }}
figcaption {{ color: #8b9bab; font-size: 0.9rem; margin-top: 0.3rem; }}
</style></head><body>
<h1>Chiba City: render looks</h1>
<ul>{notes}</ul>
{''.join(rows)}
</body></html>
"""
    (OUT / "index.html").write_text(page, encoding="utf-8")
    print(f"wrote {OUT / 'index.html'}")


if __name__ == "__main__":
    main()
