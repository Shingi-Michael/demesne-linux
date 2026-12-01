#!/usr/bin/env bash
# Rebuild patched Fedora packages (overrides/<package>/*.patch) into mkosi.packages/.
# Run in the builder VM. Usage: build-overrides.sh [package ...]  (default: all)
set -euo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$SRC/mkosi.packages"
mkdir -p "$OUT"
SUDO=sudo; [[ $EUID -eq 0 ]] && SUDO=""
# DEMESNE_RPM_CACHE (CI): a folder of earlier builds. A package is rebuilt only
# when Fedora's source RPM, its patches or this script changed; otherwise the
# earlier build is reused (each Rust package otherwise takes ~40 minutes).
CACHE="${DEMESNE_RPM_CACHE:-}"
cd "$SRC/overrides"
pkgs=("$@")
[[ ${#pkgs[@]} -gt 0 ]] || mapfile -t pkgs < <(find . -mindepth 1 -maxdepth 1 -type d -printf '%f\n' | sort)

for pkg in "${pkgs[@]}"; do
    echo "== $pkg"
    top="$(mktemp -d /var/tmp/override-XXXX)"
    (cd "$top" && dnf download -q --source "$pkg")
    srpm="$(ls "$top"/*.src.rpm)"
    key=""
    if [[ -n "$CACHE" ]]; then
        key="$pkg-$( { basename "$srpm"; cat "$0"; find "$SRC/overrides/$pkg" -type f | sort | xargs cat; } | sha256sum | cut -c1-16)"
        if compgen -G "$CACHE/$key/*.rpm" >/dev/null; then
            echo "   unchanged since an earlier build ($key), reusing it"
            cp -f "$CACHE/$key"/*.rpm "$OUT/"
            touch "$CACHE/$key/.used"
            rm -rf "$top"
            continue
        fi
    fi
    mkdir -p "$top/SOURCES"
    (cd "$top/SOURCES" && rpm2cpio "$srpm" | cpio -idm --quiet)
    spec="$top/SOURCES/$pkg.spec"
    cp "$SRC/overrides/$pkg"/*.patch "$top/SOURCES/"
    # Add our patches (applied by %autosetup -p1) and mark the release as Demesne's.
    n=9000
    for p in "$SRC/overrides/$pkg"/*.patch; do
        sed -i "0,/^Source0:/s//Patch$n: $(basename "$p")\n&/" "$spec"
        n=$((n + 1))
    done
    rel="$(rpm -q --qf '%{RELEASE}\n' --specfile "$spec" 2>/dev/null | head -1 || true)"
    # overrides/<pkg>/RELEASE counts Demesne's own revisions of the same Fedora
    # build; bump it when the patches change so installed systems update.
    drel="$(cat "$SRC/overrides/$pkg/RELEASE" 2>/dev/null || echo 1)"
    sed -i "s/^Release:.*/Release: ${rel:-1}.demesne${drel}/" "$spec"
    $SUDO dnf builddep -y -q "$spec" >/dev/null
    # Fedora's Rust flags (codegen-units=1, full debuginfo, linker-plugin LTO)
    # need more RAM than the 6 GiB builder has; build leaner, without debuginfo.
    CARGO_BUILD_JOBS="${CARGO_BUILD_JOBS:-3}" \
    rpmbuild -bb --quiet \
        --define "build_rustflags -Copt-level=3 -Cdebuginfo=0 -Ccodegen-units=16 --cap-lints=warn" \
        --define "debug_package %{nil}" \
        --define "_topdir $top" \
        --define "_sourcedir $top/SOURCES" \
        --define "_rpmdir $top/RPMS" \
        "$spec"
    find "$top/RPMS" -name '*.rpm' ! -name '*-debug*' -exec cp -f {} "$OUT/" \;
    if [[ -n "$key" ]]; then
        mkdir -p "$CACHE/$key"
        find "$top/RPMS" -name '*.rpm' ! -name '*-debug*' -exec cp -f {} "$CACHE/$key/" \;
        touch "$CACHE/$key/.used"
    fi
    rm -rf "$top"
done
ls -1 "$OUT"
