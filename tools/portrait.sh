#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Render one character's dialog portrait from its built .blend:
# tools/portrait.sh ID [OUT] writes build/characters/ID.portrait.png (or OUT),
# a raw 16-bit render for the Makefile to paint. Runs like
# tools/character.sh (MPFB's user resources, no --factory-startup) and
# through the render queue.
set -euo pipefail
cd "$(dirname "$0")/.."
id=$1
out=${2:-build/characters/$id.portrait.png}
BLENDER_USER_RESOURCES=$PWD/cache/blender tools/render_queue.sh \
	${BLENDER:-blender} -b --python-exit-code 1 \
	--python assets/blender/portrait.py -- --blend "build/characters/$id.blend" \
	--spec "assets/characters/$id.json" --out "$out" \
	> "build/characters/$id.portrait.log" 2>&1 \
	|| { tail -30 "build/characters/$id.portrait.log"; exit 1; }
