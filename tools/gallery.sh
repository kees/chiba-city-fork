#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Render the look gallery: each scene photorealistic (no paint pass) and
# photorealistic with CC0 textures, then compose build/gallery/index.html
# next to the painted look the game uses. Needs tools/fetch_textures.py
# run once. Usage: tools/gallery.sh [SCENE...]
set -euo pipefail
cd "$(dirname "$0")/.."
scenes=("$@")
[ ${#scenes[@]} -gt 0 ] || scenes=(hotel_corridor noodle pachinko auction harbor)
RES=${RES:-1280x720}
SAMPLES=${SAMPLES:-768}
out=build/gallery
mkdir -p "$out"
for scene in "${scenes[@]}"; do
	for look in photo textured; do
		env=(CHIBA_COMPOSITE=1)
		[ "$look" = textured ] && env+=(CHIBA_TEXTURES="$PWD/cache/textures")
		env "${env[@]}" ${BLENDER:-blender} -b --factory-startup \
			--python "assets/blender/$scene.py" -- \
			--out "$PWD/$out/$scene.$look.png" --res "$RES" --samples "$SAMPLES" \
			> "$out/$scene.$look.log" 2>&1 || { tail -20 "$out/$scene.$look.log"; exit 1; }
		echo "$scene.$look: ok"
	done
done
python3 tools/gallery.py "${scenes[@]}"
