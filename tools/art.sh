#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Render one location: tools/art.sh SCENE
# Renders assets/blender/SCENE.py in one full run (the clean background plus
# one layer per character, each with a .json crop sidecar) into
# build/render/, and writes game/data/locations/SCENE.regions.json. The
# render goes through the render queue (tools/render_queue.sh), one Blender
# render at a time. The Makefile finishes the raw renders into game/art/bg/
# with tools/paint.py, so changing the finish never re-renders.
# LOOK picks the materials:
#   textured  CC0 photographed materials (cache/textures, from
#             tools/fetch_textures.py)
#   painted   flat materials, for the painterly finish
#
# A location is rendered whole, never piece by piece: rendering the
# background or one layer on its own was tried and did not reproduce a
# full render's pixels. BLENDER is the official build (the Makefile's
# RENDER_BLENDER); assets/blender/gpu.py, loaded before the scene with
# --python-expr so the scene stays the first --python argument, renders on
# the GPU when there is one.
set -euo pipefail
cd "$(dirname "$0")/.."
scene=$1
RES=${RES:-2560x1440}
SAMPLES=${SAMPLES:-384}
LOOK=${LOOK:-textured}
env=()
case $LOOK in
textured)
	[ -d cache/textures ] || { echo "run tools/fetch_textures.py first" >&2; exit 1; }
	env=(CHIBA_TEXTURES="$PWD/cache/textures")
	;;
painted) ;;
*) echo "unknown LOOK: $LOOK" >&2; exit 1 ;;
esac
mkdir -p build/render
rm -f build/render/"$scene".*.png build/render/"$scene".*.json
tools/render_queue.sh env "${env[@]}" ${BLENDER:-blender} -b --factory-startup \
	--python-exit-code 1 --python-expr "exec(open('assets/blender/gpu.py').read())" \
	--python "assets/blender/$scene.py" -- \
	--out "build/render/$scene.png" \
	--hotspots "game/data/locations/$scene.regions.json" \
	--res "$RES" --samples "$SAMPLES" > "build/render/$scene.log" 2>&1 \
	|| { tail -30 "build/render/$scene.log"; exit 1; }
