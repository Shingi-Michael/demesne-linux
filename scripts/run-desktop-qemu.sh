#!/usr/bin/env bash
# Fallback: boot the Demesne desktop image with Homebrew QEMU (no GPU acceleration,
# so it is slow; prefer scripts/run-desktop-mac.sh, which uses UTM).
#   brew install qemu
#   scripts/run-desktop-qemu.sh            # reuse the overlay (keeps changes made in the VM)
#   scripts/run-desktop-qemu.sh --fresh    # throw away the overlay and start clean
# The built image is never modified: the VM writes to a copy-on-write qcow2 overlay.
# The serial console is logged to mkosi.output/desktop-serial.log.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/mkosi.output"
IMAGE="${IMAGE:-$OUT/demesne-desktop_0.1.0.raw}"
OVERLAY="$OUT/desktop-overlay.qcow2"
VARS="$OUT/desktop-efivars.fd"
SHARE="$(brew --prefix qemu)/share/qemu"
# The VM opens full screen and the picture is scaled to fit, so the desktop is
# a comfortable size on a Retina MacBook (QEMU otherwise draws one guest pixel
# per Retina pixel, which looks tiny). The default size matches the MacBook Air
# screen shape. Cmd-F leaves/enters full screen; in a window, drag the corner
# to resize and the picture scales with it. Set WINDOWED=1 to start in a window.
XRES="${XRES:-1664}"
YRES="${YRES:-1080}"
FULLSCREEN=on
[[ -n "${WINDOWED:-}" ]] && FULLSCREEN=off

[[ -f "$IMAGE" ]] || { echo "No image at $IMAGE; build it with: build.sh --profile desktop" >&2; exit 1; }
if [[ "${1:-}" == "--fresh" ]]; then rm -f "$OVERLAY" "$VARS"; fi
[[ -f "$OVERLAY" ]] || qemu-img create -q -f qcow2 -b "$IMAGE" -F raw "$OVERLAY" 20G
[[ -f "$VARS" ]] || cp "$SHARE/edk2-arm-vars.fd" "$VARS"

exec qemu-system-aarch64 \
  -name Demesne \
  -machine virt -accel hvf -cpu host -smp 4 -m 4G \
  -drive if=pflash,format=raw,readonly=on,file="$SHARE/edk2-aarch64-code.fd" \
  -drive if=pflash,format=raw,file="$VARS" \
  -drive if=virtio,format=qcow2,file="$OVERLAY" \
  -device virtio-gpu-pci,xres="$XRES",yres="$YRES" \
  -display cocoa,full-screen="$FULLSCREEN",zoom-to-fit=on,zoom-interpolation=on \
  -device qemu-xhci -device usb-kbd -device usb-tablet \
  -nic user,model=virtio-net-pci \
  -serial file:"$OUT/desktop-serial.log"
