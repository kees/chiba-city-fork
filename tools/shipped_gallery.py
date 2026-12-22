#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build the shipped-art gallery: the game as it ships, in
build/gallery/index.html.

    tools/shipped_gallery.py

Every street location composed as the game first shows it (background
plus every character layer, placed by its regions file), the street map
with every place known (one screenshot from the game, under xvfb-run),
and every dialog portrait. Needs only the game's own art, so it takes
seconds.
"""

import html
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "gallery"
LOC = ROOT / "game" / "data" / "locations"
W, H = 1600, 900


def compose(scene):
    """The background with every character layer, as a JPEG at W x H."""
    loc = json.loads((LOC / f"{scene}.json").read_text())
    regions = json.loads((LOC / f"{scene}.regions.json").read_text())
    cmd = ["magick", str(ROOT / "game" / loc["background"].removeprefix("res://")),
           "-resize", f"{W}x{H}!"]
    for layer in loc.get("layers", []):
        if layer["id"] not in regions.get("layers", {}):
            continue
        x, y, w, h = regions["layers"][layer["id"]]
        img = ROOT / "game" / layer["image"].removeprefix("res://")
        cmd += ["(", str(img), "-resize", f"{round(w * W)}x{round(h * H)}!", ")",
                "-geometry", f"+{round(x * W)}+{round(y * H)}", "-composite"]
    dest = OUT / f"shipped.{scene}.jpg"
    subprocess.run(cmd + ["-quality", "88", str(dest)], check=True)
    return loc["name"], dest.name


def map_shot():
    """The street map from the Starlight, with every place shown."""
    places = json.loads((ROOT / "game" / "data" / "map.json").read_text())["places"]
    flags = {"lease_recovered", "combat_tutorial", "met_gonda"}
    flags |= {p["show_if"] for p in places if "show_if" in p}
    dest = OUT / "shipped.map.png"
    subprocess.run(["xvfb-run", "-a", "godot", "--path", str(ROOT / "game"), "--",
                    "--scene=street", "--location=hotel_corridor",
                    "--flags=" + ",".join(sorted(flags)), "--action=map",
                    f"--shot={dest}", "--wait=2"],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["magick", str(dest), "-quality", "90", str(OUT / "shipped.map.jpg")],
                   check=True)
    return "shipped.map.jpg"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    scenes = sorted(p.name.removesuffix(".regions.json")
                    for p in LOC.glob("*.regions.json"))
    shots = [compose(s) for s in scenes]
    cast = json.loads((ROOT / "game" / "data" / "dialog" / "cast.json").read_text())
    portraits = []
    for cid, c in cast["characters"].items():
        path = c.get("portrait", "")
        if path.startswith("res://") and (ROOT / "game" / path[6:]).exists():
            portraits.append((c.get("name", cid), "../../game/" + path[6:]))
    players = sorted((ROOT / "game" / "art" / "portraits").glob("player_*.png"))
    portraits += [(f"Player preset {p.stem[-1]}", "../../game/art/portraits/" + p.name)
                  for p in players]
    map_img = map_shot()

    def fig(src, caption, big=False):
        cls = " class=wide" if big else ""
        return (f'<figure{cls}><a href="{html.escape(src)}"><img src="{html.escape(src)}" '
                f'alt="{html.escape(caption)}" loading="lazy"></a>'
                f'<figcaption>{html.escape(caption)}</figcaption></figure>')

    locs = "".join(fig(f, name) for name, f in shots)
    faces = "".join(fig(src, name) for name, src in portraits)
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Chiba City Fork as it ships</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Chakra+Petch:wght@600&family=IBM+Plex+Sans:wght@400;600&display=swap" rel="stylesheet">
<style>
:root {{ color-scheme: dark; --bg: #0b0d12; --ink: #e6edf3; --dim: #8b9bab; --cyan: #33d9ff; --gold: #ffb840; }}
* {{ box-sizing: border-box; min-width: 0; }}
body {{ margin: 0; background: var(--bg); color: var(--ink);
  font: 16px/1.55 "IBM Plex Sans", system-ui, sans-serif; }}
main {{ max-width: 1600px; margin: 0 auto; padding: 24px 16px 64px; }}
h1, h2 {{ font-family: "Chakra Petch", system-ui, sans-serif; line-height: 1.05; }}
h1 {{ color: var(--cyan); font-size: clamp(32px, 5vw, 52px); margin: 8px 0 8px; }}
h2 {{ color: var(--gold); font-size: 26px; margin: 40px 0 12px; }}
p {{ color: var(--dim); max-width: 70ch; }}
.grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }}
.faces {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 12px; }}
@media (max-width: 800px) {{ .grid {{ grid-template-columns: minmax(0, 1fr); }} }}
figure {{ margin: 0; }}
img {{ display: block; width: 100%; height: auto; border: 1px solid #1c2a36; }}
a:focus-visible img {{ outline: 2px solid var(--cyan); outline-offset: 2px; }}
figcaption {{ color: var(--dim); font-size: 14px; margin-top: 6px; }}
</style></head><body><main>
<h1>Chiba City Fork as it ships</h1>
<p>Every location as the game first shows it, with its characters; the street map with
every place known; and every dialog portrait. Click an image for full size. Animated
scene effects are not shown.</p>
<h2>Street map</h2>
{fig(map_img, "The street map from the Starlight, every place known")}
<h2>Locations</h2>
<div class=grid>{locs}</div>
<h2>Portraits</h2>
<div class=faces>{faces}</div>
</main></body></html>
"""
    (OUT / "index.html").write_text(page, encoding="utf-8")
    print(f"wrote {OUT / 'index.html'} ({len(shots)} locations, {len(portraits)} portraits)")


if __name__ == "__main__":
    main()
