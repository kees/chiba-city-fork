#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Write the SteamPipe app build script for the Steam builds into
build/steam/app_build.vdf, from game/data/steam.json (app_id, and the
Windows and Linux depot ids): each depot takes its Steam export folder
whole (make export-steam). Upload it, as the account that owns the app:

    steamcmd +login ACCOUNT +run_app_build "$PWD/build/steam/app_build.vdf" +quit

The build is uploaded unpublished; set it live from the Steamworks site.
Until the ids are filled in, the script is written with them as 0 and
this says so.
"""

import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "steam"
FOLDERS = {"windows": ROOT / "build" / "export" / "steam-windows",
           "linux": ROOT / "build" / "export" / "steam-linux"}


def main():
    spec = json.loads((ROOT / "game" / "data" / "steam.json").read_text(encoding="utf-8"))
    app = int(spec.get("app_id", 0))
    depots = {k: int(v) for k, v in spec.get("depots", {}).items()}
    rev = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                         capture_output=True, text=True).stdout.strip()
    OUT.mkdir(parents=True, exist_ok=True)
    lines = ['"AppBuild"', "{", f'\t"AppID" "{app}"', f'\t"Desc" "Chiba City Fork {rev}"',
             f'\t"BuildOutput" "{OUT / "output"}"', '\t"ContentRoot" ""', '\t"SetLive" ""',
             '\t"Depots"', "\t{"]
    for platform, folder in FOLDERS.items():
        if not (folder / "chiba-city.pck").exists():
            sys.exit(f"steam_build: no Steam {platform} build in {folder}; run make export-steam")
        lines += [f'\t\t"{depots.get(platform, 0)}"', "\t\t{", '\t\t\t"FileMapping"', "\t\t\t{",
                  f'\t\t\t\t"LocalPath" "{folder}/*"', '\t\t\t\t"DepotPath" "."',
                  '\t\t\t\t"recursive" "1"', "\t\t\t}", "\t\t}"]
    lines += ["\t}", "}"]
    (OUT / "app_build.vdf").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"steam_build: {OUT.relative_to(ROOT)}/app_build.vdf")
    missing = [name for name, value in [("app_id", app)] + list(depots.items()) if not value]
    if missing:
        print(f"steam_build: fill in {', '.join(missing)} in game/data/steam.json before uploading")


if __name__ == "__main__":
    main()
