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

    tools/release.py stamp [DIR ...]   bump if the game changed, write
                                       DIR/override.cfg (config/version)
    tools/release.py stamp --android DIR
                                       also set the staged project's
                                       Android version code
    tools/release.py show              print VERSION.BUILD

Commit release.json after an export that bumped it.
"""

import json
import os
import pathlib
import re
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


def stamp(dirs, android):
    rel = load()
    content = fingerprint()
    if content != rel.get("content"):
        rel["build"] = int(rel["build"]) + 1
        rel["code"] = int(rel["code"]) + 1
        rel["content"] = content
        RELEASE.write_text(json.dumps(rel, indent="\t") + "\n", encoding="utf-8")
        print(f"release: new build {label(rel)} (Android code {rel['code']})", file=sys.stderr)
    for d in dirs:
        path = pathlib.Path(d)
        (path / "override.cfg").write_text(
            f'[application]\n\nconfig/version="{label(rel)}"\n', encoding="utf-8")
    if android:
        presets = pathlib.Path(android) / "export_presets.cfg"
        text = presets.read_text(encoding="utf-8")
        new, n = re.subn(r"^version/code=\d+$", f"version/code={rel['code']}", text, flags=re.M)
        if n != 1:
            sys.exit(f"release: expected one version/code in {presets}, found {n}")
        presets.write_text(new, encoding="utf-8")
    print(label(rel))


def main():
    args = sys.argv[1:]
    if args[:1] == ["show"]:
        print(label(load()))
    elif args[:1] == ["stamp"]:
        rest = args[1:]
        android = None
        if "--android" in rest:
            i = rest.index("--android")
            android = rest[i + 1]
            rest = rest[:i] + rest[i + 2:] + [android]
        stamp(rest, android)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
