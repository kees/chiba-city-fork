#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""The game's version and build number (release.json).

The version (MAJOR.MINOR) is bumped by hand in release.json; set build to
0 with it. The build number tracks the game itself: every export stamps
the build, and a game whose contents (game/, as git sees it, uncommitted
changes included) differ from the last build's becomes the next build,
while an unchanged game keeps its number, however many commits to the
site or the tools come between. code, the Android version code, goes up
with every new build and never back (Android refuses an update with a
lower code), across version bumps too.

    tools/release.py stamp DIR ...   bump if the game changed, then write
                                     each project DIR's export_presets.cfg
                                     from its export_presets.in.cfg and
                                     its data/build.json
    tools/release.py show            print VERSION.BUILD

The presets carry the build to the exporters (the Windows version
resource, Android's versionName and version code) and build.json to the
game (the Settings screen); both are written files, git-ignored, so they
never count toward the game's contents. Commit release.json after an
export that bumped it.
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
RELEASE = ROOT / "release.json"


def git(*args, env=None):
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True, env=env)
    return out.stdout.decode().strip()


def fingerprint():
    """The game's contents: git's tree hash of game/ as it stands in the
    working tree (an export ships the working tree), uncommitted changes
    and untracked files included. It is made in a throwaway copy of the
    index, so it equals the tree a commit of the same contents records:
    committing what was exported does not make a new build."""
    git_dir = pathlib.Path(git("rev-parse", "--absolute-git-dir"))
    index = git_dir / "release-index"
    shutil.copyfile(git_dir / "index", index)
    env = dict(os.environ, GIT_INDEX_FILE=str(index))
    try:
        git("add", "-A", "--", "game", env=env)
        return git("rev-parse", git("write-tree", env=env) + ":game")
    finally:
        index.unlink(missing_ok=True)


def load():
    return json.loads(RELEASE.read_text(encoding="utf-8"))


def label(rel):
    return f"{rel['version']}.{rel['build']}"


def stamp(dirs):
    rel = load()
    content = fingerprint()
    if content != rel.get("content"):
        rel["build"] = int(rel["build"]) + 1
        rel["code"] = int(rel["code"]) + 1
        rel["content"] = content
        RELEASE.write_text(json.dumps(rel, indent="\t") + "\n", encoding="utf-8")
        print(f"release: new build {label(rel)} (Android code {rel['code']})", file=sys.stderr)
    version = label(rel)
    # Windows wants four numbers.
    windows = ".".join((version.split(".") + ["0"] * 4)[:4])
    for d in dirs:
        path = pathlib.Path(d)
        text = (path / "export_presets.in.cfg").read_text(encoding="utf-8")
        for key, value in (("@VERSION@", version), ("@WINDOWS_VERSION@", windows),
                           ("@CODE@", str(rel["code"]))):
            if key not in text:
                sys.exit(f"release: no {key} in {path / 'export_presets.in.cfg'}")
            text = text.replace(key, value)
        (path / "export_presets.cfg").write_text(text, encoding="utf-8")
        (path / "data" / "build.json").write_text(
            json.dumps({"version": version}) + "\n", encoding="utf-8")
    print(version)


def main():
    args = sys.argv[1:]
    if args[:1] == ["show"]:
        print(label(load()))
    elif args[:1] == ["stamp"] and len(args) > 1:
        stamp(args[1:])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
