#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Fetch the official Blender build (GPL) that renders the locations and
# their light effects, verified against a pinned SHA-256, and unpack it into
# cache/blender-official/. Debian's Blender has Cycles' HIP backend but no
# precompiled GPU kernels; the official build ships them, HIP-RT included,
# for AMD GPUs such as the RX 6700 XT (gfx1031). It needs the ROCm HIP
# runtime (Debian's libamdhip64-6) and access to /dev/kfd and /dev/dri;
# without a GPU it renders on the CPU (assets/blender/gpu.py). Same
# version as Debian's, so the scene scripts behave the same.
set -euo pipefail
cd "$(dirname "$0")/.."
ver=5.2.3
sha256=78486c018b4443efe5e75ab54c290ed8c15abafd249b862c2c9ce2530a918eec
tarball=blender-$ver-linux-x64.tar.xz
dl=cache/dl/blender-$ver
out=cache/blender-official
mkdir -p "$dl" "$out"
if [ ! -f "$dl/$tarball" ]; then
	curl -fL --retry 3 -o "$dl/$tarball.part" \
		"https://download.blender.org/release/Blender${ver%.*}/$tarball"
	mv "$dl/$tarball.part" "$dl/$tarball"
fi
echo "$sha256  $dl/$tarball" | sha256sum -c --quiet - \
	|| { echo "checksum mismatch for $tarball" >&2; exit 1; }
rm -rf "$out/blender-$ver-linux-x64"
tar -xJf "$dl/$tarball" -C "$out"
echo "Blender $ver in $out/blender-$ver-linux-x64"
