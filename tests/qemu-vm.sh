#!/usr/bin/env bash
# Boot a Demesne image headless with Homebrew QEMU for automated tests (macOS).
# Never touches UTM. The image is used through a throwaway overlay.
#   tests/qemu-vm.sh start <image.raw> [port] [shared-dir]   # serial on 127.0.0.1:<port>
#   tests/qemu-vm.sh shot <port> <out.png>
#   tests/qemu-vm.sh stop [port]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STATE="$ROOT/mkosi.output/test-vm"
SHARE="$(brew --prefix qemu)/share/qemu"
case "${1:-}" in
start)
    img="$2"; port="${3:-4560}"; shared="${4:-}"
    mkdir -p "$STATE"
    fmt=raw; [[ "$img" == *.qcow2 ]] && fmt=qcow2
    qemu-img create -q -f qcow2 -b "$(cd "$(dirname "$img")" && pwd)/$(basename "$img")" -F "$fmt" "$STATE/$port.qcow2" 32G
    cp "$SHARE/edk2-arm-vars.fd" "$STATE/$port-vars.fd"
    share_args=()
    if [[ -n "$shared" ]]; then
        share_args=(-fsdev "local,id=demesneshare,path=$shared,security_model=mapped-xattr"
                    -device "virtio-9p-pci,fsdev=demesneshare,mount_tag=share")
    fi
    qemu-system-aarch64 -machine virt -accel hvf -cpu host -smp 4 -m 4G \
        -drive if=pflash,format=raw,readonly=on,file="$SHARE/edk2-aarch64-code.fd" \
        -drive if=pflash,format=raw,file="$STATE/$port-vars.fd" \
        -drive if=virtio,format=qcow2,file="$STATE/$port.qcow2" \
        -device virtio-gpu-pci,xres=1600,yres=1000 -display none -nic user,model=virtio-net-pci \
        ${share_args[@]+"${share_args[@]}"} \
        -serial "tcp:127.0.0.1:$port,server=on,wait=off" \
        -qmp "unix:$STATE/$port.qmp,server=on,wait=off" \
        -pidfile "$STATE/$port.pid" -daemonize
    echo "started test VM (serial 127.0.0.1:$port)"
    ;;
shot)
    # tests/qemu-vm.sh shot <port> <out.png>: screenshot of the VM's screen (QEMU monitor).
    port="$2"; out="$3"
    python3 - "$STATE/$port.qmp" "$(cd "$(dirname "$out")" && pwd)/$(basename "$out")" <<'PY'
import json, socket, sys
s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); f = s.makefile("rw")
f.readline()
for cmd in ({"execute": "qmp_capabilities"},
            {"execute": "screendump", "arguments": {"filename": sys.argv[2], "format": "png"}}):
    f.write(json.dumps(cmd) + "\n"); f.flush()
    r = json.loads(f.readline())
    if "error" in r: sys.exit(r["error"]["desc"])
PY
    echo "saved $out"
    ;;
stop)
    port="${2:-4560}"
    [[ -f "$STATE/$port.pid" ]] && kill "$(cat "$STATE/$port.pid")" 2>/dev/null || true
    sleep 2; rm -f "$STATE/$port".*  "$STATE/$port-vars.fd"
    echo "stopped test VM $port"
    ;;
*) sed -n '2,6p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
esac
