#!/usr/bin/bash
# The terminal's snapshot helper must never hang a command when snapper does
# not answer (a stuck snapperd froze every terminal in the VM on 2026-12-02).
# Uses a stand-in snapper, so it runs anywhere.
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
TERM_HELPER="$ROOT/packaging/demesne-cli/demesne-term"
WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/bin" "$WORK/state"
export XDG_STATE_HOME="$WORK/state" DEMESNE_SNAPPER_WAIT=1
export PATH="$WORK/bin:$PATH"
STATE="$WORK/state/demesne/term"
fail=0
check() { if eval "$2"; then echo "ok   $1"; else echo "FAIL $1"; fail=1; fi; }
# Milliseconds: whole seconds made "at once" fail whenever a second ticked over.
took() { local t0; t0=$(date +%s%N); "$@" >"$WORK/out" 2>&1; echo $(( ($(date +%s%N) - t0) / 1000000 )); }

# --- a snapper that never answers
printf '#!/usr/bin/bash\nsleep 600\n' >"$WORK/bin/snapper"; chmod +x "$WORK/bin/snapper"
secs=$(took "$TERM_HELPER" pre)
check "pre gives up on a stuck snapper (took ${secs} ms)" '(( secs <= 3000 ))'
check "pre prints no snapshot number" '[[ ! -s "$WORK/out" ]]'
check "it remembers snapper was slow" '[[ -f "$STATE/snapper-slow" ]]'
check "it does not write snapper off for good" '[[ ! -f "$STATE/no-snapper" ]]'
secs=$(took "$TERM_HELPER" pre)
check "the next command does not wait at all (took ${secs} ms)" '(( secs < 700 ))'
secs=$(took "$TERM_HELPER" post 7 0 1 "$HOME" "touch x")
check "post skips while snapper is slow (took ${secs} ms)" '(( secs < 700 )) && [[ ! -s "$WORK/out" ]]'

# --- undo and diff say so at once instead of waiting out the long operation
printf 'pre=1\npost=2\ntoken=t\ncode=0\nsecs=1\nwhen=0\ncwd=%s\ncmd=touch x\n' "$HOME" >"$STATE/5"
echo "$HOME/x" >"$STATE/5.files"
secs=$(took "$TERM_HELPER" undo)
check "undo answers at once while snapper is slow (took ${secs} ms)" '(( secs < 700 )) && grep -q "isn.t answering, so nothing was put back" "$WORK/out"'
check "undo did not mark the change as undone" '[[ ! -f "$STATE/5.undone" ]]'
secs=$(took "$TERM_HELPER" diff)
check "diff answers at once too (took ${secs} ms)" '(( secs < 700 )) && grep -q "isn.t answering" "$WORK/out"'
rm -f "$STATE/snapper-slow"
secs=$(took "$TERM_HELPER" undo)
check "undo with no slow mark gives up after the short wait (took ${secs} ms)" '(( secs <= 3000 )) && grep -q "isn.t answering" "$WORK/out"'
rm -f "$STATE/5" "$STATE/5.files"

# --- a snapper that works: snapshots come back once the slow mark is old
cat >"$WORK/bin/snapper" <<'S'
#!/usr/bin/bash
case " $* " in
  *" list "*) echo 0 ;;
  *" create "*) echo 41 ;;
esac
S
touch -d '10 minutes ago' "$STATE/snapper-slow"
"$TERM_HELPER" pre >"$WORK/out" 2>&1
check "snapshots resume after five minutes" '[[ "$(cat "$WORK/out")" == 41 ]]'
check "the slow mark is cleared" '[[ ! -f "$STATE/snapper-slow" ]]'

# --- no snapper answer on the first ever call: still fast, still not written off
rm -rf "$STATE"
printf '#!/usr/bin/bash\nsleep 600\n' >"$WORK/bin/snapper"
secs=$(took "$TERM_HELPER" pre)
check "first ever call gives up too (took ${secs} ms)" '(( secs <= 3000 )) && [[ ! -f "$STATE/no-snapper" ]]'

exit $fail
