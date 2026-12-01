#!/usr/bin/env bash
# Build Demesne's own RPMs into mkosi.packages/, which mkosi uses as a local repository.
# Needs rpm-build (Fedora). In the Lima VM:  bash /Users/shingi-mk/Projects/demesne/scripts/build-packages.sh
# In CI it runs inside a fedora:45 container.
set -euo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$SRC/mkosi.packages"
# Not /tmp: in the Lima builder that is a small tmpfs and a Rust build fills it.
TOP="$(mktemp -d /var/tmp/demesne-packages-XXXX)"
SUDO=sudo; [[ $EUID -eq 0 ]] && SUDO=""
trap 'rm -rf "$TOP"' EXIT
# DEMESNE_RPM_CACHE (CI): compiled packages (Rust) are reused from an earlier
# build when nothing in their folder changed. See build-overrides.sh.
CACHE="${DEMESNE_RPM_CACHE:-}"
mkdir -p "$OUT"
for spec in "$SRC"/packaging/*/*.spec; do
    # demesne-engine packages a prebuilt engine.tar.gz (scripts/build-engine.sh, needs bun).
    if [[ "$(basename "$spec")" == demesne-engine.spec && ! -f "$(dirname "$spec")/engine.tar.gz" ]]; then
        echo "Skipping demesne-engine: run scripts/build-engine.sh first" >&2
        continue
    fi
    name="$(basename "$spec" .spec)"
    key=""
    if [[ -n "$CACHE" ]] && grep -qE '^BuildRequires: *cargo' "$spec"; then
        key="$name-$( { cat "$0"; find "$(dirname "$spec")" -type f | sort | xargs cat; } | sha256sum | cut -c1-16)"
        if compgen -G "$CACHE/$key/*.rpm" >/dev/null; then
            echo "$name: unchanged since an earlier build ($key), reusing it"
            cp -f "$CACHE/$key"/*.rpm "$OUT/"
            touch "$CACHE/$key/.used"
            continue
        fi
    fi
    # Each package's sources, plus shared brand assets under branding/ if present.
    srcdir="$TOP/SOURCES/$(basename "$spec" .spec)"
    mkdir -p "$srcdir"
    cp -a "$(dirname "$spec")"/. "$srcdir"/
    if [[ -d "$SRC/branding" ]]; then cp -a "$SRC/branding" "$srcdir/branding"; fi
    # Some packages compile (demesne-dock in Rust).
    if grep -qE '^BuildRequires: *(cargo|gcc)' "$spec" && command -v dnf >/dev/null; then
        $SUDO dnf builddep -y -q "$spec" >/dev/null
    fi
    rpmbuild -bb --quiet \
        --define "_topdir $TOP" \
        --define "_sourcedir $srcdir" \
        --define "_rpmdir $TOP/RPMS" \
        "$spec"
    if [[ -n "$key" ]]; then
        mkdir -p "$CACHE/$key"
        find "$TOP/RPMS" -name "$name-*.rpm" ! -name '*-debug*' -exec cp -f {} "$CACHE/$key/" \;
        touch "$CACHE/$key/.used"
    fi
done
find "$TOP/RPMS" -name '*.rpm' -exec cp -f {} "$OUT/" \;
ls -1 "$OUT"
