#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Build one location's scene effects: tools/fx.sh SCENE
# Rebuilds assets/blender/SCENE.py without rendering it, then
# assets/blender/fx.py projects the effects declared in assets/fx/SCENE.json
# and renders each light group's crop with the group dark (through the
# render queue, at the background's RES, SAMPLES, and LOOK). Then
# tools/fx_finish.py makes game/art/fx/SCENE.ID.png (each group's light,
# for the game to subtract) and game/data/locations/SCENE.fx.json.
# Needs the scene's background and its raw render (tools/art.sh) first.
set -euo pipefail
cd "$(dirname "$0")/.."
scene=$1
RES=${RES:-2560x1440}
SAMPLES=${SAMPLES:-384}
LOOK=${LOOK:-textured}
env=(CHIBA_FX_DECL="$PWD/assets/fx/$scene.json" CHIBA_FX_OUT="$PWD/build/fx/$scene")
finish=()
case $LOOK in
textured)
	[ -d cache/textures ] || { echo "run tools/fetch_textures.py first" >&2; exit 1; }
	env+=(CHIBA_TEXTURES="$PWD/cache/textures")
	finish=(--photo)
	;;
painted) ;;
*) echo "unknown LOOK: $LOOK" >&2; exit 1 ;;
esac
[ -e "build/render/$scene.png" ] || { echo "no build/render/$scene.png: run make art" >&2; exit 1; }
# The shared parts the scene imports (the Makefile's scene_parts).
mapfile -t parts < <(grep -oP '^from parts import \K[a-z0-9_, ]+' "assets/blender/$scene.py" \
	| tr ', ' '\n\n' | grep . | sed 's|.*|assets/blender/parts/&.py|')
# The scene's surfaces stamp (tools/surface_stamp.py) counts as a part:
# the textured look's treatment of its materials, out of lib.py.
parts+=("build/surfaces/$scene.json")
# The Blender pass depends on the effects' geometry, not on how the game
# animates them: tuning a style, its params, or when it shows skips
# straight to the finish.
key=$( {
	python3 -c 'import json, sys
d = json.load(open(sys.argv[1]))
for fx in d["effects"]:
    for k in ("style", "params", "over", "when"):
        fx.pop(k, None)
print(json.dumps(d, sort_keys=True))' "assets/fx/$scene.json"
	cat assets/blender/fx.py assets/blender/lib.py assets/blender/gpu.py \
		"assets/blender/$scene.py" "${parts[@]}"
	echo "$RES $SAMPLES $LOOK ${BLENDER:-blender}"
	sha256sum "build/render/$scene.png"
} | sha256sum | cut -d' ' -f1)
if [ "$(cat "build/fx/$scene/key" 2>/dev/null)" != "$key" ]; then
	# Keep the directory: fx.py reuses each light group's off render while
	# its own inputs are unchanged (the .off.png.key files).
	mkdir -p "build/fx/$scene"
	# fx.py keys each light group's off render on the scene script and
	# lib.py, not on the parts, the surfaces stamp, or the renderer (the
	# Blender build and gpu.py's device), so a change to one discards the
	# scene's off renders here: an off render must come from the renderer
	# the background did, or the subtraction keeps the difference.
	parts_key=$( { cat /dev/null "${parts[@]}" assets/blender/gpu.py; echo "${BLENDER:-blender}"; } \
		| sha256sum | cut -d' ' -f1)
	if [ "$(cat "build/fx/$scene/parts.key" 2>/dev/null)" != "$parts_key" ]; then
		rm -f build/fx/"$scene"/*.off.png.key
	fi
	tools/render_queue.sh env "${env[@]}" ${BLENDER:-blender} -b --factory-startup \
		--python-exit-code 1 --python-expr "exec(open('assets/blender/gpu.py').read())" \
		--python "assets/blender/$scene.py" \
		--python assets/blender/fx.py -- --out /dev/null --no-render \
		--res "$RES" --samples "$SAMPLES" > "build/fx/$scene/blender.log" 2>&1 \
		|| { tail -30 "build/fx/$scene/blender.log"; exit 1; }
	echo "$key" > "build/fx/$scene/key"
	echo "$parts_key" > "build/fx/$scene/parts.key"
fi
rm -f game/art/fx/"$scene".*.png
python3 tools/fx_finish.py "${finish[@]}" "$scene"
