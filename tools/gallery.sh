#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Render the look gallery: each scene photorealistic (no paint pass) and
# photorealistic with CC0 textures, then compose build/gallery/index.html
# next to the painted look the game uses. Needs tools/fetch_textures.py
# run once. Renders run JOBS at a time (default 3): a Cycles render uses
# every thread, but scene setup is single threaded, so overlapping a few
# keeps the machine busy. Usage: tools/gallery.sh [SCENE...]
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
	if env "${env[@]}" $BLENDER -b --factory-startup \
		--python "assets/blender/$scene.py" -- \
		--out "$PWD/build/gallery/$scene.$look.png" --res "$RES" --samples "$SAMPLES" \
		> "build/gallery/$scene.$look.log" 2>&1; then
		echo "$scene.$look: ok"
	else
		echo "$scene.$look: FAILED"; tail -20 "build/gallery/$scene.$look.log"; return 1
	fi
}
export -f render
for scene in "${scenes[@]}"; do printf '%s photo\n%s textured\n' "$scene" "$scene"; done |
	xargs -P "${JOBS:-3}" -L 1 bash -c 'render "$0" "$1"'
python3 tools/gallery.py "${scenes[@]}"
