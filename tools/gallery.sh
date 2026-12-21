#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Render the look gallery: each scene photorealistic (no paint pass) and
# photorealistic with CC0 textures, then compose build/gallery/index.html
# next to the painted look the game uses. Needs tools/fetch_textures.py
# run once. Renders go through the render queue (tools/render_queue.sh),
# one at a time at full width. Usage: tools/gallery.sh [SCENE...]
set -euo pipefail
cd "$(dirname "$0")/.."
scenes=("$@")
[ ${#scenes[@]} -gt 0 ] || scenes=(hotel_corridor faraday pachinko noodle auction harbor
	karaoke depot callcenter clinic datacenter kcf)
export RES=${RES:-1280x720} SAMPLES=${SAMPLES:-768} BLENDER=${BLENDER:-blender}
out=build/gallery
mkdir -p "$out"

render() {
	local scene=$1 look=$2 env=(CHIBA_COMPOSITE=1)
	[ "$look" = textured ] && env+=(CHIBA_TEXTURES="$PWD/cache/textures")
	if tools/render_queue.sh env "${env[@]}" $BLENDER -b --factory-startup \
		--python-exit-code 1 --python "assets/blender/$scene.py" -- \
		--out "$PWD/build/gallery/$scene.$look.png" --res "$RES" --samples "$SAMPLES" \
		> "build/gallery/$scene.$look.log" 2>&1; then
		echo "$scene.$look: ok"
	else
		echo "$scene.$look: FAILED"; tail -20 "build/gallery/$scene.$look.log"; return 1
	fi
}
for scene in "${scenes[@]}"; do
	render "$scene" photo
	render "$scene" textured
done
python3 tools/gallery.py "${scenes[@]}"
