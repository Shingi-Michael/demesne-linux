#!/usr/bin/env bash
# Boot a dev-profile desktop image headless (never UTM), run the Keep and undo
# tests inside it, reboot to apply the system undo, and check again.
#   tests/run-vm-tests.sh [image.raw]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
IMG="${1:-$ROOT/mkosi.output/demesne-desktop-test_0.1.0.raw}"
PORT=4561
SHARE="$(mktemp -d)"
cp "$ROOT/tests/in-vm/keep-and-undo.sh" "$SHARE/"
trap '"$ROOT/tests/qemu-vm.sh" stop $PORT >/dev/null; rm -rf "$SHARE"' EXIT

wait_shell() {
    for _ in $(seq 60); do
        "$ROOT/tests/vm-run.exp" $PORT "true" 10 >/dev/null 2>&1 && return 0
        sleep 5
    done
    echo "VM did not come up" >&2; return 1
}

"$ROOT/tests/qemu-vm.sh" start "$IMG" $PORT "$SHARE"
wait_shell
# The test script reaches the VM through the shared folder (~tester/Shared).
"$ROOT/tests/vm-run.exp" $PORT "for i in \$(seq 30); do test -e /home/tester/Shared/keep-and-undo.sh && break; sleep 2; done; install -m755 /home/tester/Shared/keep-and-undo.sh /usr/local/bin/" 90
rc1=0; "$ROOT/tests/vm-run.exp" $PORT "keep-and-undo.sh phase1" 600 || rc1=$?
"$ROOT/tests/vm-run.exp" $PORT "systemctl reboot" 20 || true
sleep 15
wait_shell
rc2=0; "$ROOT/tests/vm-run.exp" $PORT "keep-and-undo.sh phase2" 120 || rc2=$?
echo "phase1=$rc1 phase2=$rc2"
exit $(( rc1 != 0 || rc2 != 0 ))
