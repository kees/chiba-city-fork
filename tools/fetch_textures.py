#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Fetch the CC0 Poly Haven texture sets used by the textured render
look (tools/gallery.sh): 1K color, roughness, and OpenGL normal maps into
cache/textures/<id>/. Poly Haven publishes every asset under CC0 1.0
(https://polyhaven.com/license). Nothing downloaded is executed.
"""

import json
import pathlib
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "cache" / "textures"
# Material name keywords (in assets/blender scenes) -> Poly Haven set.
SETS = ["asphalt_02", "concrete", "grey_plaster", "dirty_carpet", "dark_wooden_planks",
        "metal_plate", "marble_01", "floor_tiles_02", "corrugated_iron"]
MAPS = {"Diffuse": "diff", "Rough": "rough", "nor_gl": "nor"}
UA = {"User-Agent": "chiba-city-texture-fetch"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def main():
    for tid in SETS:
        dest = OUT / tid
        dest.mkdir(parents=True, exist_ok=True)
        files = json.loads(get(f"https://api.polyhaven.com/files/{tid}"))
        for key, short in MAPS.items():
            path = dest / f"{short}.jpg"
            if path.exists():
                continue
            url = files[key]["1k"]["jpg"]["url"]
            path.write_bytes(get(url))
        print(f"{tid}: ok")


if __name__ == "__main__":
    main()
