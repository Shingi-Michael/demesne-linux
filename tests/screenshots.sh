#!/usr/bin/env bash
# Boot a dev desktop image headless (never UTM) and save screenshots of the
# boot splash, greeter, Welcome, desktop, Ledger and Agents.
#   tests/screenshots.sh [image] [out-dir]
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
IMG="${1:-$ROOT/mkosi.output/demesne-desktop-test}"
OUT="${2:-$HOME/DemesneShared/screenshots}"
P=4570
VM="$ROOT/tests/qemu-vm.sh"
RUN="$ROOT/tests/vm-run.exp"
mkdir -p "$OUT"
trap '"$VM" stop $P >/dev/null' EXIT
shot() { "$VM" shot $P "$OUT/$1.png" >/dev/null && echo "  $1.png"; }
as_tester='runuser -u tester -- env XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-1 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus'

"$VM" start "$IMG" $P
sleep 7;  shot 01-boot-splash
sleep 4;  shot 02-boot-splash-later
for _ in $(seq 40); do "$RUN" $P true 10 >/dev/null 2>&1 && break; sleep 5; done
sleep 20; shot 03-greeter
"$RUN" $P "echo '--- theme debug'; for k in accent bg_color destructive; do echo \$k: \$(cat /usr/share/cosmic/com.system76.CosmicTheme.Dark.Builder/v2/\$k); done; ls /var/lib/cosmic-greeter/.config/cosmic/ 2>&1; cat /usr/share/cosmic/com.system76.CosmicBackground/v1/all" 30 > "$OUT/theme-debug.txt"

# Log the test user in automatically (test image only), so the session starts.
"$RUN" $P "printf '\n[initial_session]\ncommand = \"start-cosmic\"\nuser = \"tester\"\n' >> /etc/greetd/cosmic-greeter.toml; rm -f /run/greetd.run; systemctl restart cosmic-greeter" 30
sleep 45; shot 04-welcome

# Some agent activity for the Ledger and Agents apps (a harmless probe agent).
"$RUN" $P "mkdir -p /etc/demesne/charters /home/tester/project && chown tester: /home/tester/project
cat > /etc/demesne/charters/claude.toml <<'EOF'
[agent]
title = \"Claude Code (demo)\"
command = [\"/usr/local/bin/demo-agent\"]
[permissions]
hosts = [\"example.com\"]
steward_tools = [\"system_status\"]
max_runtime = \"10m\"
EOF
cat > /usr/local/bin/demo-agent <<'EOF'
#!/usr/bin/bash
echo 'notes from the agent' > notes.md; echo 'print(1)' > tool.py
curl -s -o /dev/null https://example.com/; curl -s -o /dev/null https://tracker.example.net/ || true
sleep \${DEMO_SLEEP:-0}
EOF
chmod 755 /usr/local/bin/demo-agent
$as_tester sh -c 'cd /home/tester/project && demesne agent run claude /home/tester/project </dev/null >/dev/null 2>&1'
$as_tester sh -c 'cd /home/tester/project && DEMO_SLEEP=600 setsid demesne agent run claude /home/tester/project </dev/null >/dev/null 2>&1 &'
pkill -f demesne-welcome; true" 180
sleep 8;  shot 05-desktop
"$RUN" $P "$as_tester sh -c 'setsid demesne-ledger-app >/dev/null 2>&1 &'" 20
sleep 12; shot 06-ledger
"$RUN" $P "pkill -f demesne-ledger-app; $as_tester sh -c 'setsid demesne-agents >/dev/null 2>&1 &'" 20
sleep 12; shot 07-agents
"$RUN" $P "pkill -f demesne-agents; $as_tester sh -c 'setsid demesne-welcome >/dev/null 2>&1 &'" 20
sleep 10; shot 08-welcome-again
echo "screenshots in $OUT"
