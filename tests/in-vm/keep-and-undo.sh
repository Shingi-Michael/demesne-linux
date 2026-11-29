#!/usr/bin/bash
# Runs inside a dev-profile desktop VM as root (tests/run-vm-tests.sh copies and
# starts it). Prints PASS/FAIL lines; exits non-zero if anything failed.
#   keep-and-undo.sh phase1   # before reboot
#   keep-and-undo.sh phase2   # after the reboot that applies the system undo
set -uo pipefail
U=tester
UH=/home/$U
PROJ=$UH/project
fails=0
pass() { echo "PASS $*"; }
fail() { echo "FAIL $*"; fails=$((fails + 1)); }
check() { local name="$1"; shift; if "$@" >/dev/null 2>&1; then pass "$name"; else fail "$name"; fi; }
as_user() { runuser -u "$U" -- env HOME="$UH" XDG_CONFIG_HOME="$UH/.config" XDG_DATA_HOME="$UH/.local/share" "$@"; }

phase1() {
    # --- layout -------------------------------------------------------------
    check "root is btrfs" test "$(findmnt -no FSTYPE /)" = btrfs
    check "subvolume @home mounted on /home" sh -c 'findmnt -no OPTIONS /home | grep -q "subvol=/@home"'
    check "subvolume @snapshots mounted on /.snapshots" sh -c 'findmnt -no OPTIONS /.snapshots | grep -q "subvol=/@snapshots"'
    check "snapper root config" snapper -c root list
    check "snapper home config" snapper -c home list

    # --- Keep: a fake agent that tries things --------------------------------
    mkdir -p "$PROJ" "$UH/.ssh"
    echo "original" > "$PROJ/notes.txt"
    echo "secret-key" > "$UH/.ssh/id_test"; echo "private" > "$UH/diary.txt"
    chown -R "$U:$U" "$PROJ" "$UH/.ssh" "$UH/diary.txt"; chmod 700 "$UH/.ssh"
    mkdir -p /etc/demesne/charters
    cat > /etc/demesne/charters/probe.toml <<'EOF'
[agent]
title = "test probe"
command = ["/usr/local/bin/keep-probe"]
[permissions]
hosts = ["example.com"]
max_runtime = "5m"
EOF
    cat > /usr/local/bin/keep-probe <<'EOF'
#!/usr/bin/bash
r() { if eval "$2" >/dev/null 2>&1; then echo "PROBE $1=yes"; else echo "PROBE $1=no"; fi; }
r write_project 'echo "changed by agent" > notes.txt && echo new > added.txt'
r read_ssh "cat /home/tester/.ssh/id_test"
r read_home "cat /home/tester/diary.txt"
r sudo "sudo -n true"
r write_usr "touch /usr/keep-probe-test"
r allowed_host "curl -sS --max-time 20 -o /dev/null https://example.com/"
r blocked_host "curl -sS --max-time 20 -o /dev/null https://www.wikipedia.org/"
r direct_net "curl -sS --max-time 10 --noproxy '*' -o /dev/null https://example.com/"
EOF
    chmod 755 /usr/local/bin/keep-probe
    out="$(cd "$PROJ" && as_user demesne agent run probe "$PROJ" 2>&1)"
    echo "$out" | sed 's/^/    /'
    probe() { echo "$out" | grep -q "PROBE $1=$2"; }
    check "agent can edit the project"         probe write_project yes
    check "agent can't read ~/.ssh"            probe read_ssh no
    check "agent can't read other home files"  probe read_home no
    check "agent can't sudo"                   probe sudo no
    check "agent can't write /usr"             probe write_usr no
    check "agent reaches an allowed host"      probe allowed_host yes
    check "agent can't reach other hosts"      probe blocked_host no
    check "agent has no direct network"        probe direct_net no
    check "project file really changed" grep -q "changed by agent" "$PROJ/notes.txt"
    sid="$(echo "$out" | sed -n 's/.*session \([0-9-]*[0-9a-f]\{4\}\) in .*/\1/p' | head -1)"
    check "session logged to the journal" sh -c "journalctl -o cat DEMESNE_SESSION=$sid | grep -q started"
    check "changed files logged" sh -c "journalctl -o verbose DEMESNE_SESSION=$sid | grep -q 'DEMESNE_CHANGED_FILES=.*notes.txt'"
    check "session listed by demesne undo --list" sh -c "demesne undo --list | grep -q $sid"

    # --- undo the agent session (files in /home, no reboot) ------------------
    as_user demesne undo "$sid" | sed 's/^/    /'
    check "undo restored the edited file" grep -qx original "$PROJ/notes.txt"
    check "undo removed the added file" test ! -e "$PROJ/added.txt"

    # --- charter: revoke ------------------------------------------------------
    as_user demesne charter revoke probe >/dev/null
    check "revoked agent refuses to run" sh -c "! runuser -u $U -- env HOME=$UH demesne agent run probe $PROJ"
    as_user demesne charter restore probe >/dev/null

    # --- system undo (snapper rollback; applies after reboot) -----------------
    pre="$(snapper -c root create --type pre --print-number --description 'demesne update' --userdata demesne=update)"
    echo "made by a bad update" > /etc/demesne-undo-test
    snapper -c root create --type post --pre-number "$pre" --description 'demesne update' --userdata demesne=update
    check "update listed by demesne undo --list" sh -c "demesne undo --list | grep -q '^  $pre '"
    demesne undo "$pre" | sed 's/^/    /'
    check "rollback set a new default subvolume" sh -c 'btrfs subvolume get-default / | grep -q "@snapshots/"'
}

phase2() {
    check "after restart, the bad update's file is gone" test ! -e /etc/demesne-undo-test
    check "system runs from a snapshot" sh -c 'findmnt -no OPTIONS / | grep -q "@snapshots/"'
    check "/home still mounted" sh -c 'findmnt -no OPTIONS /home | grep -q "subvol=/@home"'
    check "project files survived the system undo" grep -qx original "$PROJ/notes.txt"
}

"${1:-phase1}"
echo "RESULT failures=$fails"
exit $(( fails > 0 ))
