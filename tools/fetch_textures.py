#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Fetch the CC0 Poly Haven texture sets used by the textured render
look the locations ship in: 2K color, roughness, OpenGL normal, and height
maps into cache/textures/<id>/, plus info.json with the set's real-world
size (to map it at true scale) and mean brightness (to tint it without
changing a material's value). Poly Haven publishes every asset under
CC0 1.0 (https://polyhaven.com/license). Nothing downloaded is executed.
The sets are the ones assets/blender/surfaces.py SURFACES names.
"""

import json
import pathlib
import re
import subprocess
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "cache" / "textures"
RES = "2k"
# Poly Haven's file keys for each map; some sets name the color map
# differently, so the first key present wins.
MAPS = {"diff": ("Diffuse", "diff_png", "Color", "col1", "coll1"), "rough": ("Rough", "rough_ao"),
        "nor": ("nor_gl",), "disp": ("Displacement", "disp")}
UA = {"User-Agent": "chiba-city-texture-fetch"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()


def sets_in_lib():
    src = (ROOT / "assets" / "blender" / "surfaces.py").read_text()
    block = src[src.index("SURFACES = ["):src.index("\n]\n", src.index("SURFACES = ["))]
    return sorted(set(re.findall(r'"set": "([a-z0-9_]+)"', block)))


def main():
    sets = sys.argv[1:] or sets_in_lib()
    for tid in sets:
        dest = OUT / tid
        dest.mkdir(parents=True, exist_ok=True)
        if not (dest / "info.json").exists():
            info = json.loads(get(f"https://api.polyhaven.com/info/{tid}"))
            (dest / "info.json").write_text(json.dumps(
                {"dimensions_mm": info.get("dimensions"), "name": info.get("name")}) + "\n")
        files = None
        for short, keys in MAPS.items():
            path = dest / f"{short}.jpg"
            if path.exists() and (dest / "res").exists() and (dest / "res").read_text() == RES:
                continue
            files = files or json.loads(get(f"https://api.polyhaven.com/files/{tid}"))
            key = next((k for k in keys if k in files), None)
            if key is None:
                if short == "disp":
                    continue   # optional: the normal map stands in
                sys.exit(f"{tid}: no {short} map among {sorted(files)}")
            path.write_bytes(get(files[key][RES]["jpg"]["url"]))
        (dest / "res").write_text(RES)
        # Mean linear brightness of the color map, so tinting can keep
        # each material's intended value.
        info = json.loads((dest / "info.json").read_text())
        if "mean" not in info:
            mean = subprocess.run(["magick", str(dest / "diff.jpg"), "-colorspace", "RGB",
                                   "-colorspace", "Gray", "-format", "%[fx:mean]", "info:"],
                                  capture_output=True, text=True, check=True).stdout
            info["mean"] = round(float(mean), 4)
            (dest / "info.json").write_text(json.dumps(info) + "\n")
        print(f"{tid}: ok")


if __name__ == "__main__":
    main()
