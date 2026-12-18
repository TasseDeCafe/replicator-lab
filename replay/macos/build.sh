#!/bin/sh
# Build the one-click tour with Apple's command-line tools. Golly runs the Lua.
set -eu
cd "$(dirname "$0")"
mkdir -p ../../build
destination="../../build/Watch Full Cycle.app"
if [ -e "$destination" ] || [ -L "$destination" ]; then
    echo "Move the existing $destination before rebuilding." >&2
    exit 1
fi
stage=$(mktemp -d ../../build/tour.XXXXXXXX)
trap 'rm -rf "$stage"' EXIT
app="$stage/Watch Full Cycle.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp Info.plist "$app/Contents/"
cp Glider.icns Watch.m "$app/Contents/Resources/"
cp ../FullCycle.lua "$app/Contents/Resources/Watch.lua"
xcrun clang -Os -fobjc-arc -framework AppKit Watch.m \
    -Wl,-sectcreate,__TEXT,__tour,../FullCycle.lua -o "$app/Contents/MacOS/Watch"
codesign --force --sign - "$app"
codesign --verify --strict "$app"
mv "$app" "$destination"
echo 'Built build/Watch Full Cycle.app'
