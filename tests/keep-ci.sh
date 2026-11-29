#!/usr/bin/env bash
# Keep sandbox tests that run on any Linux with bubblewrap (GitHub's Ubuntu runner):
# the agent can edit its project, can't see the rest of $HOME, can't sudo or
# write /usr, and only reaches hosts in its charter. (Snapshots/undo need the
# Demesne image: tests/run-vm-tests.sh.)  Needs sudo to install into /usr.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
sudo install -Dm755 "$ROOT/packaging/demesne-cli/demesne-keep" /usr/libexec/demesne-keep
sudo install -d /etc/demesne/charters
sudo tee /etc/demesne/charters/probe.toml >/dev/null <<'TOML'
[agent]
title = "test probe"
command = ["/usr/local/bin/keep-probe"]
[permissions]
hosts = ["example.com"]
max_runtime = "5m"
TOML
sudo tee /usr/local/bin/keep-probe >/dev/null <<'PROBE'
#!/usr/bin/env bash
r() { if eval "$2" >/dev/null 2>&1; then echo "PROBE $1=yes"; else echo "PROBE $1=no"; fi; }
r write_project 'echo changed > notes.txt'
r read_ssh "cat $REAL_HOME/.ssh/keep_test_key"
r read_home "cat $REAL_HOME/keep-diary.txt"
r sudo "sudo -n true"
r write_usr "touch /usr/keep-probe-test"
r allowed_host "curl -sS --max-time 20 -o /dev/null https://example.com/"
r blocked_host "curl -sS --max-time 20 -o /dev/null https://www.wikipedia.org/"
r direct_net "curl -sS --max-time 10 --noproxy '*' -o /dev/null https://example.com/"
PROBE
sudo chmod 755 /usr/local/bin/keep-probe
mkdir -p ~/.ssh ~/keep-project
echo key > ~/.ssh/keep_test_key; echo private > ~/keep-diary.txt; echo original > ~/keep-project/notes.txt
out="$(cd ~/keep-project && /usr/libexec/demesne-keep agent run probe ~/keep-project -- 2>&1 || true)"
echo "$out"
fails=0
expect() { if echo "$out" | grep -q "PROBE $1=$2"; then echo "PASS $3"; else echo "FAIL $3"; fails=$((fails+1)); fi; }
expect write_project yes "agent can edit the project"
expect read_ssh no "agent can't read ~/.ssh"
expect read_home no "agent can't read other home files"
expect sudo no "agent can't sudo"
expect write_usr no "agent can't write /usr"
expect allowed_host yes "agent reaches an allowed host"
expect blocked_host no "agent can't reach other hosts"
expect direct_net no "agent has no direct network"
grep -q changed ~/keep-project/notes.txt && echo "PASS project file changed" || { echo "FAIL project file changed"; fails=$((fails+1)); }
echo "RESULT failures=$fails"
exit $(( fails > 0 ))
