#!/usr/bin/env bash
# Run inside the demesne-builder VM:  bash /Users/shingi-mk/Projects/demesne/scripts/build.sh [--profile desktop]
# Builds on the VM's own disk (faster, avoids shared-folder permission issues),
# then copies the image back to the shared folder (skip with NO_COPY=1, e.g.
# while a VM on the Mac is running from the previous image).
set -euo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
WORK=/var/tmp/demesne
sudo mkdir -p "$WORK"
sudo rsync -a --delete --exclude mkosi.output --exclude mkosi.cache "$SRC/" "$WORK/"
cd "$WORK"
sudo mkosi "$@" -f build
if [[ "${NO_COPY:-}" == 1 ]]; then
    echo "NO_COPY=1: image left in $WORK/mkosi.output/"
    exit 0
fi
mkdir -p "$SRC/mkosi.output"
sudo cp -a mkosi.output/. "$SRC/mkosi.output/"
echo "Image copied to $SRC/mkosi.output/"
