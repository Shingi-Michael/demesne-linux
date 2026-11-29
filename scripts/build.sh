#!/usr/bin/env bash
# Run inside the demesne-builder VM:  bash /Users/shingi-mk/Projects/demesne/scripts/build.sh [--profile desktop]
# Builds on the VM's own disk (faster, avoids shared-folder permission issues),
# then copies the image back to the shared folder.
set -euo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
WORK=/var/tmp/demesne
sudo mkdir -p "$WORK"
sudo rsync -a --delete --exclude mkosi.output --exclude mkosi.cache "$SRC/" "$WORK/"
cd "$WORK"
sudo mkosi "$@" -f build
mkdir -p "$SRC/mkosi.output"
sudo cp -a mkosi.output/. "$SRC/mkosi.output/"
echo "Image copied to $SRC/mkosi.output/"
