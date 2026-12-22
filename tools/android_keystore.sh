#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Create the key that signs release APKs, keys/android-release.keystore
# (git-ignored), with a random password kept in local.mk
# (ANDROID_KEYSTORE_PASSWORD, also git-ignored). Android installs an
# update only over an APK signed with the same key, and uninstalling
# loses the saves, so back up both files. Does nothing if the key exists.
set -euo pipefail
cd "$(dirname "$0")/.."
key=keys/android-release.keystore
[ -f "$key" ] && exit 0
grep -q '^ANDROID_KEYSTORE_PASSWORD' local.mk 2>/dev/null && {
	echo "local.mk has a keystore password but $key is missing; restore it from backup" >&2
	exit 1
}
mkdir -p keys
pass=$(openssl rand -hex 16)
keytool -genkeypair -keystore "$key" -alias chiba -keyalg RSA -keysize 4096 \
	-validity 10000 -storepass "$pass" -keypass "$pass" -dname "CN=Chiba City Fork"
printf '# Signs release APKs (keys/android-release.keystore); back up both.\nANDROID_KEYSTORE_PASSWORD = %s\n' "$pass" >> local.mk
echo "created $key; back it up with local.mk"
