#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Fetch GodotSteam's export templates (MIT; Steamworks compiled into the
# engine) for the engine version in use, verified against the digest
# GitHub publishes for the release file, and unpack the 64-bit Linux and
# Windows release templates with Valve's Steamworks runtime
# (libsteam_api.so, steam_api64.dll) into cache/godotsteam/. make
# export-steam exports with them. Nothing here is ever run on this
# machine: an export only copies a template and appends the game.
#
# Valve's runtime may ship inside a Steam build but must never be
# committed to the public repo; cache/ is git-ignored.
set -euo pipefail
cd "$(dirname "$0")/.."
# GodotSteam's templates match one engine version exactly: 4.19 is the
# release built for Godot 4.6.3. Bump both together.
release=v4.19
file=godotsteam-g463-s164-gs419-templates.tar.xz
sha256=15cf1f37338a1c8dfdabd44a70f44ef44304cb1cddd274ffcd8753852483c59d
engine=$(godot --version | grep -oE '^[0-9]+\.[0-9]+\.[0-9]+')
[ "$engine" = 4.6.3 ] || { echo "GodotSteam $release is for Godot 4.6.3, not $engine" >&2; exit 1; }
dl=cache/dl/godotsteam-$release
out=cache/godotsteam
mkdir -p "$dl" "$out"
if [ ! -f "$dl/$file" ]; then
	curl -fL --retry 3 -o "$dl/$file.part" \
		"https://github.com/GodotSteam/GodotSteam/releases/download/$release/$file"
	mv "$dl/$file.part" "$dl/$file"
fi
echo "$sha256  $dl/$file" | sha256sum -c --quiet - || { echo "checksum mismatch for $file" >&2; exit 1; }
tar -xJf "$dl/$file" -C "$out" --strip-components=1 \
	linux64/godotsteam.463.template.x86_64 linux64/libsteam_api.so \
	win64/godotsteam.463.template.win64.exe win64/steam_api64.dll
echo "GodotSteam $release templates in $out"
