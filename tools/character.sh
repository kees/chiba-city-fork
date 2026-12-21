#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Build one character: tools/character.sh ID [extra args for character.py]
# Writes build/characters/ID.blend and build/characters/ID.portrait.png.
set -euo pipefail
cd "$(dirname "$0")/.."
id=$1
shift
[ -d cache/blender/extensions ] || { echo "run tools/fetch_mpfb.sh first" >&2; exit 1; }
mkdir -p build/characters
BLENDER_USER_RESOURCES=$PWD/cache/blender tools/render_queue.sh \
	${BLENDER:-blender} -b --python-exit-code 1 \
	--python assets/blender/character.py -- --spec "assets/characters/$id.json" \
	--blend "build/characters/$id.blend" \
	--portrait "build/characters/$id.portrait.png" "$@" \
	> "build/characters/$id.log" 2>&1 || { tail -30 "build/characters/$id.log"; exit 1; }
