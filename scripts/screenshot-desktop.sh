#!/usr/bin/env bash
# Headless desktop check, run in the builder VM: boots the last desktop build
# (from /var/tmp/demesne) with no window, waits, and saves a screenshot of the
# virtual screen. Never touches the image you run on the Mac.
# Experimental: nested inside the 6 GiB builder the desktop may not be up yet
# after the default wait; pass a longer wait if the screen is still blank.
#   sudo bash /Users/shingi-mk/Projects/demesne/scripts/screenshot-desktop.sh [seconds] [out.png]
set -euo pipefail
WAIT="${1:-75}"
OUT="${2:-/var/tmp/desktop-screenshot.png}"
IMG=/var/tmp/demesne/mkosi.output/demesne-desktop_0.1.0.raw
T="$(mktemp -d /var/tmp/shot-XXXX)"
QPID=""
trap 'kill "$QPID" 2>/dev/null || true; rm -rf "$T"' EXIT
qemu-img create -q -f qcow2 -b "$IMG" -F raw "$T/overlay.qcow2"
cp /usr/share/edk2/aarch64/vars-template-pflash.raw "$T/vars.raw"
qemu-system-aarch64 -machine virt -accel kvm -cpu host -smp 2 -m 3G \
    -drive if=pflash,format=raw,readonly=on,file=/usr/share/edk2/aarch64/QEMU_EFI-pflash.raw \
    -drive if=pflash,format=raw,file="$T/vars.raw" \
    -drive if=virtio,format=qcow2,file="$T/overlay.qcow2" \
    -device virtio-gpu-pci,xres=1664,yres=1080 -display none \
    -nic user,model=virtio-net-pci \
    -serial file:"$T/serial.log" \
    -qmp unix:"$T/qmp.sock",server=on,wait=off &
QPID=$!
sleep "$WAIT"
python3 - "$T/qmp.sock" "$T/screen.ppm" <<'PY'
import json, socket, sys
s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); f = s.makefile("rw")
f.readline()
for cmd in ({"execute": "qmp_capabilities"},
            {"execute": "screendump", "arguments": {"filename": sys.argv[2]}}):
    f.write(json.dumps(cmd) + "\n"); f.flush(); print(f.readline().strip())
PY
python3 - "$T/screen.ppm" "$OUT" <<'PY'
import sys, zlib, struct
data = open(sys.argv[1], "rb").read()
parts = data.split(b"\n", 3)
w, h = map(int, parts[1].split()); pix = parts[3]
raw = b"".join(b"\0" + pix[y*w*3:(y+1)*w*3] for y in range(h))
def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
open(sys.argv[2], "wb").write(png)
PY
echo "screenshot: $OUT"
