#!/usr/bin/env bash
# Run inside WSL Ubuntu from a Linux-disk copy of this project (not /mnt/d).
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m pip install --user buildozer Cython
buildozer android debug
echo "APK under bin/. Install with: adb install -r bin/*.apk"
