#!/usr/bin/env bash
# Build Demesne's own RPMs into mkosi.packages/, which mkosi uses as a local repository.
# Needs rpm-build (Fedora). In the Lima VM:  bash /Users/shingi-mk/Projects/demesne/scripts/build-packages.sh
# In CI it runs inside a fedora:45 container.
set -euo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$SRC/mkosi.packages"
TOP="$(mktemp -d)"
SUDO=sudo; [[ $EUID -eq 0 ]] && SUDO=""
trap 'rm -rf "$TOP"' EXIT
mkdir -p "$OUT"
for spec in "$SRC"/packaging/*/*.spec; do
    # demesne-engine packages a prebuilt engine.tar.gz (scripts/build-engine.sh, needs bun).
    if [[ "$(basename "$spec")" == demesne-engine.spec && ! -f "$(dirname "$spec")/engine.tar.gz" ]]; then
        echo "Skipping demesne-engine: run scripts/build-engine.sh first" >&2
        continue
    fi
    # Each package's sources, plus shared brand assets under branding/ if present.
    srcdir="$TOP/SOURCES/$(basename "$spec" .spec)"
    mkdir -p "$srcdir"
    cp -a "$(dirname "$spec")"/. "$srcdir"/
    if [[ -d "$SRC/branding" ]]; then cp -a "$SRC/branding" "$srcdir/branding"; fi
    # Some packages compile (demesne-dock in Rust, demesne-shell's blur helper in C).
    if grep -qE '^BuildRequires: *(cargo|gcc)' "$spec" && command -v dnf >/dev/null; then
        $SUDO dnf builddep -y -q "$spec" >/dev/null
    fi
    rpmbuild -bb --quiet \
        --define "_topdir $TOP" \
        --define "_sourcedir $srcdir" \
        --define "_rpmdir $TOP/RPMS" \
        "$spec"
done
find "$TOP/RPMS" -name '*.rpm' -exec cp -f {} "$OUT/" \;
ls -1 "$OUT"
