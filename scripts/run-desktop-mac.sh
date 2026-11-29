#!/usr/bin/env bash
# Run the Demesne desktop on an Apple Silicon Mac with GPU acceleration, in UTM.
#   brew install --cask utm
#   scripts/run-desktop-mac.sh            # create the VM on first use, then start it
#   scripts/run-desktop-mac.sh --fresh    # recreate the VM from the latest image (first boot again)
# Homebrew's QEMU has no GPU support, so scripts/run-desktop-qemu.sh draws the
# whole desktop on the CPU; UTM's QEMU hands OpenGL to the Mac's GPU (Metal).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# Which UTM VM to run: its bundle (no spaces) and the name UTM shows.
NAME="${UTM_NAME:-Demesne-0.2-preview}"
TITLE="${UTM_TITLE:-Demesne 0.2 preview}"
BUNDLE="$ROOT/mkosi.output/$NAME.utm"
[[ -d /Applications/UTM.app ]] || { echo "Install UTM first: brew install --cask utm" >&2; exit 1; }
if [[ "${1:-}" == "--fresh" || ! -d "$BUNDLE" ]]; then
    UTM_NAME="$NAME" UTM_TITLE="$TITLE" "$ROOT/scripts/make-utm-vm.sh"
fi
open -a UTM "$BUNDLE"
sleep 3
open "utm://start?name=$(python3 -c 'import sys,urllib.parse;print(urllib.parse.quote(sys.argv[1]))' "$TITLE")"
echo "Started $TITLE in UTM. (First time only: close UTM's \"What's New\" sheet, then press ▶ if it hasn't started.)"
