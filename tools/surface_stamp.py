#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Write each location's surfaces stamp, build/surfaces/SCENE.json: the
textured look's treatment (assets/blender/surfaces.py) of every material
the scene uses, from the material list its last render wrote to its
regions file. A scene without one yet gets every entry that could apply
to it (its own and the shared ones), which is safe, if broad.

The Makefile runs this as it starts, and each location's render and
effects depend on their stamp instead of on surfaces.py. A stamp is
rewritten only when its contents change, and dated with surfaces.py's own
time, so editing an entry re-renders exactly the scenes whose materials
it changes, and a fresh clone (whose files all share one checkout time)
re-renders nothing. Before each render the Makefile keeps the stamp it
starts from, with its date, as SCENE.rendered.json; a stamp back to that
one takes its date, so undoing an edit re-renders nothing either.

    tools/surface_stamp.py SCENE...
"""

import fnmatch
import json
import os
import pathlib
import runpy
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parent.parent
BLENDER = ROOT / "assets" / "blender"
# Compiled from source every time: an import may trust a cached .pyc that
# matches the source's size and its mtime to the second, which an edit
# undone within that second also does.
surfaces = types.SimpleNamespace(**runpy.run_path(str(BLENDER / "surfaces.py")))

OUT = ROOT / "build" / "surfaces"
REGIONS = ROOT / "game" / "data" / "locations"


def stamp(scene):
    """What decides a scene's textured surfaces."""
    regions = REGIONS / f"{scene}.regions.json"
    materials = None
    if regions.exists():
        materials = json.loads(regions.read_text(encoding="utf-8")).get("materials")
    if materials is None:
        # No list yet: every entry that could match one of its materials.
        return {"entries": [[pat, spec] for pat, spec in surfaces.SURFACES
                            if fnmatch.fnmatchcase(scene, pat.split(":", 1)[0])]}
    return {"materials": {m: surfaces.surface_for(scene, m) for m in materials}}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    edited = (BLENDER / "surfaces.py").stat().st_mtime
    for scene in sys.argv[1:]:
        path = OUT / f"{scene}.json"
        text = json.dumps(stamp(scene), indent=1, sort_keys=True) + "\n"
        # tools/art.sh keeps the stamp each render started from, dated as
        # it was then. A stamp back to that (an edit undone) takes its
        # date, older than the render, so the render stands.
        record = OUT / f"{scene}.rendered.json"
        when = edited
        if record.exists() and record.read_text(encoding="utf-8") == text:
            when = record.stat().st_mtime
        if path.exists() and path.read_text(encoding="utf-8") == text \
                and path.stat().st_mtime <= when:
            continue
        path.write_text(text, encoding="utf-8")
        os.utime(path, (when, when))


if __name__ == "__main__":
    main()
