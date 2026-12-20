#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Render and paint one location: tools/art.sh SCENE
# Renders assets/blender/SCENE.py (background plus one layer per character)
# into build/render/, writes game/data/locations/SCENE.regions.json, and
# paints everything into game/art/bg/.
set -euo pipefail
cd "$(dirname "$0")/.."
scene=$1
RES=${RES:-2560x1440}
SAMPLES=${SAMPLES:-384}
mkdir -p build/render game/art/bg
rm -f build/render/"$scene".*.png build/render/"$scene".*.json
${BLENDER:-blender} -b --factory-startup --python "assets/blender/$scene.py" -- \
	--out "build/render/$scene.png" \
	--hotspots "game/data/locations/$scene.regions.json" \
	--res "$RES" --samples "$SAMPLES" > "build/render/$scene.log" 2>&1 \
	|| { tail -30 "build/render/$scene.log"; exit 1; }
python3 tools/paint.py "build/render/$scene.png" "game/art/bg/$scene.png"
for layer in build/render/"$scene".*.png; do
	[ -e "$layer" ] || continue
	id=${layer#build/render/$scene.}
	id=${id%.png}
	python3 tools/paint.py --layer "build/render/$scene.$id.json" "$layer" \
		"game/art/bg/$scene.$id.png"
done
