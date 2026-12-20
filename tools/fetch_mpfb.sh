#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Install MPFB (MakeHuman's Blender extension, GPL-3 code, CC0 assets) and
# the CC0 MakeHuman system asset pack into a project-local Blender user
# directory, cache/blender, so the user's own Blender config is untouched.
# Character scripts run Blender with BLENDER_USER_RESOURCES pointing there.
#
# MPFB is a build tool only: nothing from its code ships with the game.
# Its assets and anything rendered from them are CC0 (see its LICENSE.md,
# sections C and D).
set -euo pipefail
cd "$(dirname "$0")/.."

MPFB_TAG=v2.0.18
PACK_BASE=https://files.makehumancommunity.org/asset_packs
# name  sha256 (all CC0; licenses listed on static.makehumancommunity.org)
PACKS=(
	"makehuman_system_assets b542127a8e25547c7c29c19f2d1d2adb9a664c80396ecd694095dbc8028a0107"
	"makehuman_system_poses c4675523714854d86b2fc1315bae152646254b0badfce8e9ad0cf624d9ef5689"
)

cache=$PWD/cache
dl=$cache/downloads
export BLENDER_USER_RESOURCES=$cache/blender
mkdir -p "$dl" "$BLENDER_USER_RESOURCES"

# MPFB source at a pinned tag, zipped as an extension.
if [ ! -f "$dl/mpfb-$MPFB_TAG.zip" ]; then
	rm -rf "$dl/mpfb2"
	git clone -q --depth 1 --branch "$MPFB_TAG" \
		https://github.com/makehumancommunity/mpfb2.git "$dl/mpfb2"
	(cd "$dl/mpfb2/src/mpfb" && zip -qr "$dl/mpfb-$MPFB_TAG.zip" . -x '*__pycache__*')
fi

blender -b --factory-startup --command extension install-file \
	-r user_default -e "$dl/mpfb-$MPFB_TAG.zip"

# MPFB looks for assets in its user data directory.
data=$BLENDER_USER_RESOURCES/extensions/.user/user_default/mpfb/data
mkdir -p "$data"
for entry in "${PACKS[@]}"; do
	read -r name sha <<< "$entry"
	zip=$dl/${name}_cc0.zip
	if [ ! -f "$zip" ]; then
		curl -sSfL --retry 3 -o "$zip.part" "$PACK_BASE/$name/${name}_cc0.zip"
		mv "$zip.part" "$zip"
	fi
	if [ "$sha" = "-" ]; then
		echo "unpinned: $name $(sha256sum "$zip" | cut -d' ' -f1)"
	else
		echo "$sha  $zip" | sha256sum -c --quiet -
	fi
	unzip -qo "$zip" -d "$data"
done

# Facial expressions: 52 ARKit-style face unit targets by Mika Suominen,
# needed by MPFB's FaceService (2.0.16+). The pack states no license; the
# user judged it follows MakeHuman's CC0 assets (see assets/CREDITS.md).
FACE_URL=https://files.makehumancommunity.org/functional/faceunits01.zip
FACE_SHA=d113107bd7eb59f3af4df6fc0ec29bfcc593f496d0b336aec14f086a80ce7146
zip=$dl/faceunits01.zip
if [ ! -f "$zip" ]; then
	curl -sSfL --retry 3 -o "$zip.part" "$FACE_URL"
	mv "$zip.part" "$zip"
fi
echo "$FACE_SHA  $zip" | sha256sum -c --quiet -
unzip -qo "$zip" -d "$data"
echo "MPFB and assets installed under $BLENDER_USER_RESOURCES"
