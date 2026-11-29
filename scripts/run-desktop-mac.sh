#!/usr/bin/env bash
# Run the Demesne desktop on an Apple Silicon Mac with GPU acceleration, in UTM.
#   brew install --cask utm
#   scripts/run-desktop-mac.sh            # create the VM on first use, then start it
#   scripts/run-desktop-mac.sh --fresh    # recreate the VM from the latest image (first boot again)
# Homebrew's QEMU has no GPU support, so scripts/run-desktop-qemu.sh draws the
# whole desktop on the CPU; UTM's QEMU hands OpenGL to the Mac's GPU (Metal).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUNDLE="$ROOT/mkosi.output/Demesne.utm"
[[ -d /Applications/UTM.app ]] || { echo "Install UTM first: brew install --cask utm" >&2; exit 1; }
if [[ "${1:-}" == "--fresh" || ! -d "$BUNDLE" ]]; then
    "$ROOT/scripts/make-utm-vm.sh"
fi
open -a UTM "$BUNDLE"
sleep 3
open "utm://start?name=Demesne"
echo "Started Demesne in UTM. (First time only: close UTM's \"What's New\" sheet, then press ▶ if it hasn't started.)"
