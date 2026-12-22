#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Stage the phone build's copy of the project in build/android/game/: the
# game as it is, except that location art (game/art/bg, game/art/fx) is
# resized to 1920x1080 from 2560x1440, which a phone screen cannot tell
# apart and which needs 44% less texture memory. Every placement is in
# normalized coordinates, so nothing moves. Only art changed since the
# last run is resized again, with no timestamps in the files, so Godot
# reimports only what changed. The desktop build is untouched.
#
# Usage: tools/android_stage.sh [GAME_DIR]; GAME_DIR (default game) may be
# a clean checkout's, to build a release without uncommitted work.
set -euo pipefail
cd "$(dirname "$0")/.."
from=${1:-game}
stage=build/android/game
mkdir -p "$stage"
# The export preset finds templates at ../cache, relative to the project.
ln -sfn ../../cache build/android/cache
# The stage keeps its own import cache (.godot), which the export's
# import brings up to date.
rsync -a --delete --exclude '/.godot/' --exclude '/art/bg/*.png' --exclude '/art/fx/*.png' \
	"$from/" "$stage/"
for dir in art/bg art/fx; do
	mkdir -p "$stage/$dir"
	for src in "$from"/$dir/*.png; do
		dst=$stage/$dir/$(basename "$src")
		[ "$dst" -nt "$src" ] && continue
		convert "$src" -resize 75% -strip -define png:exclude-chunks=date,time "$dst"
	done
	for dst in "$stage/$dir"/*.png; do
		[ -e "$from/$dir/$(basename "$dst")" ] || rm -f "$dst"
	done
done
echo "staged $stage"
