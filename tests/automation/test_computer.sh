#!/usr/bin/env bash
# demesne-computer end to end: a headless sway as "your desktop", an errand
# screen inside it, a small GTK mail app, then look / click / type / keys,
# a click on Send, and take over. Needs sway, wtype, grim, python3-gobject,
# gtk4 and at-spi2-core.   tests/automation/test_computer.sh [out-dir]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="${1:-$(mktemp -d)}"
C="$ROOT/packaging/demesne-automation/demesne-computer"
PY="${PYTHON:-python3}"
T="$(mktemp -d)"
export XDG_RUNTIME_DIR="$T/run" HOME="$T/home" WLR_RENDERER=pixman WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1
mkdir -p -m 700 "$XDG_RUNTIME_DIR" "$HOME"
printf 'output HEADLESS-1 resolution 1440x900\n' > "$T/host.conf"
sway -c "$T/host.conf" >"$T/host.log" 2>&1 & HOST=$!
trap 'kill $HOST 2>/dev/null; pkill -f "$T" 2>/dev/null || true' EXIT
for _ in $(seq 50); do ls "$XDG_RUNTIME_DIR"/wayland-? >/dev/null 2>&1 && break; sleep 0.1; done
export WAYLAND_DISPLAY="$(basename "$(ls "$XDG_RUNTIME_DIR"/wayland-? | head -1)")"
unset WLR_BACKENDS
run() { dbus-run-session -- bash -c "$1"; }
run "
set -e
$PY $C start --session t
$PY $C open '$PY $ROOT/tests/automation/mail_app.py' >/dev/null
sleep 1.5
$PY $C look | grep -q 'push button: Send'
$PY $C click 1 && $PY $C type 'Sam Okafor'
$PY $C click 2 && $PY $C type 'Hi Sam, here is the reading list.'
$PY $C look | grep -q '= \"Sam Okafor\"'
$PY $C click 4 | grep -q 'Send'
sleep 0.3
$PY $C screenshot $OUT/computer-sent.png >/dev/null
$PY $C takeover >/dev/null
if $PY $C click 3 2>/dev/null; then echo 'click went through while taken over'; exit 1; fi
$PY $C handback >/dev/null
$PY $C status | grep -q running
$PY $C stop >/dev/null
"
echo "demesne-computer: ok ($OUT/computer-sent.png)"
