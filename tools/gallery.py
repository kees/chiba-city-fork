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
          "The game's art as it ships: a Cycles render, then the painterly pass (Kuwahara "
          "filtering, ink edges, bloom, grade)."),
         ("photo", "Photorealistic",
          "The scene rendered in Cycles at 768 samples, with no paint pass. Movable things "
          "(chairs, stools, bottles, papers, stacked crates, hung frames) now sit a little off "
          "true; fixed fittings such as racks and pods stay square."),
         ("textured", "Photorealistic + textures",
          "As photorealistic, with every surface given a material: 42 CC0 photographed sets "
          "from Poly Haven (color, roughness, and height for bump) at true scale, tinted to "
          "keep each scene's palette, and a procedural finish for plastic, lacquer, and paper.")]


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
        # Compact copies for the page; the PNGs stay for close inspection.
        for key, _, _ in LOOKS:
            subprocess.run(["magick", str(OUT / f"{scene}.{key}.png"), "-quality", "88",
                            str(OUT / f"{scene}.{key}.jpg")], check=True)
    rows = []
    for scene in scenes:
        name = json.loads((ROOT / "game/data/locations" / f"{scene}.json").read_text())["name"]
        cells = "".join(
            f'<figure><a href="{scene}.{key}.jpg"><img src="{scene}.{key}.jpg" '
            f'alt="{html.escape(name)}, {html.escape(label.lower())}" loading="lazy"></a>'
            f'<figcaption>{html.escape(label)}</figcaption></figure>'
            for key, label, _ in LOOKS)
        rows.append(f"<section><h2>{html.escape(name)}</h2><div class=row>{cells}</div></section>")
    notes = "".join(f"<li><b>{html.escape(label)}:</b> {html.escape(desc)}</li>"
                    for _, label, desc in LOOKS)
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Chiba City render looks</title>
<meta name="claude:search" content="A gallery comparing three render looks for the game Chiba City's locations: the painted look in use, a photorealistic render, and a photorealistic render with photographed textures. Each location shows the three side by side; click an image for full size. Dark neon page in the game's colors.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Chakra+Petch:wght@600&family=IBM+Plex+Sans:wght@400;600&display=swap" rel="stylesheet">
<style>
:root {{ color-scheme: dark; --bg: #0b0d12; --ink: #e6edf3; --dim: #8b9bab; --cyan: #33d9ff; --gold: #ffb840; }}
* {{ box-sizing: border-box; min-width: 0; }}
body {{ margin: 0; background: var(--bg); color: var(--ink);
  font: 16px/1.55 "IBM Plex Sans", system-ui, sans-serif; }}
main {{ max-width: 1600px; margin: 0 auto; padding: 24px 16px 64px; }}
h1, h2 {{ font-family: "Chakra Petch", system-ui, sans-serif; line-height: 1.05; }}
h1 {{ color: var(--cyan); font-size: clamp(32px, 5vw, 52px); margin: 8px 0 12px; }}
h2 {{ color: var(--gold); font-size: 26px; margin: 40px 0 12px; }}
ul {{ color: var(--dim); max-width: 70ch; padding-left: 1.2em; }}
b {{ color: var(--ink); }}
.row {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }}
@media (max-width: 800px) {{ .row {{ grid-template-columns: minmax(0, 1fr); }} }}
figure {{ margin: 0; }}
img {{ display: block; width: 100%; height: auto; border: 1px solid #1c2a36; }}
a:focus-visible img {{ outline: 2px solid var(--cyan); outline-offset: 2px; }}
figcaption {{ color: var(--dim); font-size: 14px; margin-top: 6px; }}
</style></head><body><main>
<h1>Chiba City render looks</h1>
<ul>{notes}</ul>
{''.join(rows)}
</main></body></html>
"""
    (OUT / "index.html").write_text(page, encoding="utf-8")
    print(f"wrote {OUT / 'index.html'}")


if __name__ == "__main__":
    main()
