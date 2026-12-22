#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Set up the little of an Android SDK that Godot's APK export needs, in
# cache/android-sdk/, without root and without Google's SDK installer:
# Debian's apksigner (built from AOSP source, Apache-2.0) unpacked from
# its packages, behind the build-tools/VERSION/apksigner path Godot
# looks for, and a placeholder adb. Java comes from the system (any JDK
# 17 or newer; OpenJDK 25 works).
set -euo pipefail
cd "$(dirname "$0")/.."
dl=cache/dl/android-debs
sdk=cache/android-sdk
mkdir -p "$dl"
(cd "$dl" && apt-get download apksigner libapksig-java)
rm -rf "$dl/root"
for deb in "$dl"/*.deb; do
	dpkg-deb -x "$deb" "$dl/root"
done
jars=$(realpath "$dl/root/usr/share/java")
ver=$(ls "$jars" | sed -n 's/^apksigner-\(.*\)\.jar$/\1/p' | sort -V | tail -1)
[ -n "$ver" ] || { echo "no apksigner jar in $dl" >&2; exit 1; }
bt=$sdk/build-tools/$ver
mkdir -p "$bt" "$sdk/platform-tools"
cat > "$bt/apksigner" <<EOF
#!/bin/sh
exec java -cp "$jars/apksigner-$ver.jar:$jars/apksig.jar" com.android.apksigner.ApkSignerTool "\$@"
EOF
chmod +x "$bt/apksigner"
# The export checks that adb exists but never runs it: adb only deploys to
# a phone plugged into this machine.
cat > "$sdk/platform-tools/adb" <<'EOF'
#!/bin/sh
echo "adb: not installed here; copy the APK to the phone instead" >&2
exit 1
EOF
chmod +x "$sdk/platform-tools/adb"
"$bt/apksigner" version
echo "Android build tools $ver in $sdk"
