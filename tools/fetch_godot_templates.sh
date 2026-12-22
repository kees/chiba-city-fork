#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Fetch Godot's official export templates (MIT) for the engine version in
# use, verified against the release's SHA512-SUMS.txt, and unpack the
# Linux, Windows, and Android ones into cache/godot-templates/. Unlike Debian's
# templates, which link against Debian's own shared libraries (Embree,
# Recast, ENet, OpenXR, libturbojpeg 3), the official ones are
# self-contained and run on any desktop Linux; `make export-linux` uses
# them when present.
set -euo pipefail
cd "$(dirname "$0")/.."
ver=${GODOT_VERSION:-$(godot --version | grep -oE '^[0-9]+\.[0-9]+(\.[0-9]+)?')}
tag=$ver-stable
dl=cache/dl/godot-$tag
out=cache/godot-templates
mkdir -p "$dl" "$out"
base=https://github.com/godotengine/godot/releases/download/$tag
tpz=Godot_v${tag}_export_templates.tpz
if [ ! -f "$dl/$tpz" ]; then
	curl -fL --retry 3 -o "$dl/$tpz.part" "$base/$tpz"
	mv "$dl/$tpz.part" "$dl/$tpz"
fi
curl -fsSL -o "$dl/SHA512-SUMS.txt" "$base/SHA512-SUMS.txt"
want=$(grep " $tpz\$" "$dl/SHA512-SUMS.txt" | cut -d' ' -f1)
have=$(sha512sum "$dl/$tpz" | cut -d' ' -f1)
[ -n "$want" ] && [ "$want" = "$have" ] || { echo "checksum mismatch for $tpz" >&2; exit 1; }
unzip -o -j -q "$dl/$tpz" -d "$out" \
	templates/version.txt \
	templates/linux_release.x86_64 templates/linux_debug.x86_64 \
	templates/windows_release_x86_64.exe templates/windows_debug_x86_64.exe \
	templates/android_release.apk templates/android_debug.apk
chmod +x "$out"/linux_*.x86_64
echo "templates $(cat "$out/version.txt") in $out"
