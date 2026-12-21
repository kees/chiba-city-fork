#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Render and finish one location: tools/art.sh SCENE
# Renders assets/blender/SCENE.py (background plus one layer per character)
# into build/render/, writes game/data/locations/SCENE.regions.json, and
# finishes everything into game/art/bg/. LOOK picks the finish:
#   textured  CC0 photographed materials (cache/textures, from
#             tools/fetch_textures.py), graded but left photographic
#   painted   flat materials and the painterly pass (tools/paint.py)
set -euo pipefail
cd "$(dirname "$0")/.."
scene=$1
RES=${RES:-2560x1440}
SAMPLES=${SAMPLES:-384}
LOOK=${LOOK:-textured}
env=()
finish=()
case $LOOK in
textured)
	[ -d cache/textures ] || { echo "run tools/fetch_textures.py first" >&2; exit 1; }
	env=(CHIBA_TEXTURES="$PWD/cache/textures")
	finish=(--photo)
	;;
painted) ;;
*) echo "unknown LOOK: $LOOK" >&2; exit 1 ;;
esac
mkdir -p build/render game/art/bg
rm -f build/render/"$scene".*.png build/render/"$scene".*.json
tools/render_queue.sh env "${env[@]}" ${BLENDER:-blender} -b --factory-startup \
	--python-exit-code 1 --python "assets/blender/$scene.py" -- \
	--out "build/render/$scene.png" \
	--hotspots "game/data/locations/$scene.regions.json" \
	--res "$RES" --samples "$SAMPLES" > "build/render/$scene.log" 2>&1 \
	|| { tail -30 "build/render/$scene.log"; exit 1; }
python3 tools/paint.py "${finish[@]}" "build/render/$scene.png" "game/art/bg/$scene.png"
for layer in build/render/"$scene".*.png; do
	[ -e "$layer" ] || continue
	id=${layer#build/render/$scene.}
	id=${id%.png}
	python3 tools/paint.py "${finish[@]}" --layer "build/render/$scene.$id.json" "$layer" \
		"game/art/bg/$scene.$id.png"
done
