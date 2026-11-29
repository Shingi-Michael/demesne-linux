#!/usr/bin/env bash
# Add the macOS <-> Demesne shared folder to an existing UTM VM (made before
# make-utm-vm.sh had it). The VM must be stopped. Inside Demesne, the folder
# appears as ~/Shared once demesne-desktop 0.1-3 or newer is installed.
#   scripts/vm-enable-share.sh            # VM "Demesne"
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NAME="${VM:-Demesne}"
BUNDLE="$ROOT/mkosi.output/$NAME.utm"
CFG="$BUNDLE/config.plist"
[[ -f "$CFG" ]] || { echo "No VM bundle at $BUNDLE" >&2; exit 1; }
if utmctl status "$NAME" 2>/dev/null | grep -qx started; then
    echo "$NAME is running; stop it first (shut down inside Demesne, or utmctl stop $NAME)." >&2; exit 1
fi
if plutil -p "$CFG" | grep -q demesneshare; then echo "Shared folder already set up."; exit 0; fi
mkdir -p "$BUNDLE/Shared"
ln -sfn "$BUNDLE/Shared" "$HOME/${NAME}Shared"
/usr/libexec/PlistBuddy \
  -c "Delete :QEMU:AdditionalArguments" -c "Add :QEMU:AdditionalArguments array" \
  -c "Add :QEMU:AdditionalArguments:0 string -fsdev" \
  -c "Add :QEMU:AdditionalArguments:1 string local,id=demesneshare,path=$BUNDLE/Shared,security_model=mapped-xattr" \
  -c "Add :QEMU:AdditionalArguments:2 string -device" \
  -c "Add :QEMU:AdditionalArguments:3 string virtio-9p-pci,fsdev=demesneshare,mount_tag=share" "$CFG"
echo "Done. Restart UTM (or the VM) to pick it up. Mac side: ~/${NAME}Shared"
