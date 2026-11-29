#!/usr/bin/env bash
# Turn an Apple Silicon build (mkosi --profile asahi) into an Asahi installer
# package, the way Fedora Asahi Remix and Omarchy M ship theirs. Run in the
# builder VM after build.sh --profile asahi:
#
#   sudo bash scripts/package-asahi.sh [image.raw] [repo-base-url]
#
# Output (in mkosi.output/asahi-installer/ of the shared folder):
#   os/<name>.zip         esp/ (ESP contents) + root.img (btrfs root)
#   installer_data.json   the OS entry the Asahi installer shows
#   bootstrap.sh          Asahi's bootstrap script pointed at this repo
#
# Installing (NOT done by this script): serve the folder at repo-base-url and
# run bootstrap.sh in macOS. The installer shrinks macOS and adds Demesne next
# to it; see asahi/README.md before doing that.
set -euo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
IMAGE="${1:-/var/tmp/demesne/mkosi.output/demesne-asahi_0.1.0.raw}"
REPO_BASE="${2:-http://localhost:8000}"
OUT="$SRC/mkosi.output/asahi-installer"
ESP_VOLUME_ID=0x44454d45          # fstab in the image expects UUID=4445-4D45
STAMP="$(date -u +%Y%m%d%H%M)"
base="$(basename "$IMAGE" .raw)"
NAME="${NAME:-Demesne 0.1 (Freehold)}"   # shown in the installer's OS list
OSNAME="${OSNAME:-Demesne}"              # name in the Mac's startup picker
PKG="${base}-${STAMP}.zip"

[[ -f "$IMAGE" ]] || { echo "No image at $IMAGE" >&2; exit 1; }
work="$(mktemp -d /var/tmp/asahi-pkg-XXXX)"
lo=""
cleanup() {
    mountpoint -q "$work/espmnt" && umount "$work/espmnt"
    [[ -n "$lo" ]] && losetup -d "$lo"
    rm -rf "$work"
}
trap cleanup EXIT

lo="$(losetup -P -r -f --show "$IMAGE")"
udevadm settle || true
esp="${lo}p1"; root="${lo}p2"
[[ "$(blkid -o value -s TYPE "$esp")" == vfat ]] || { echo "p1 is not the ESP" >&2; exit 1; }
[[ "$(blkid -o value -s LABEL "$root")" == demesne-root ]] || { echo "p2 is not demesne-root" >&2; exit 1; }

mkdir -p "$work/stage/esp" "$work/espmnt" "$OUT/os"
mount -o ro "$esp" "$work/espmnt"
cp -a "$work/espmnt/." "$work/stage/esp/"
umount "$work/espmnt"
dd if="$root" of="$work/stage/root.img" bs=4M status=none
root_size="$(stat -c %s "$work/stage/root.img")"
(( root_size % 4096 == 0 )) || { echo "root.img size not a multiple of 4 KiB" >&2; exit 1; }
[[ -e "$work/stage/esp/m1n1/boot.bin" ]] || { echo "ESP has no m1n1/boot.bin" >&2; exit 1; }

echo "Writing $OUT/os/$PKG ..."
python3 - "$work/stage" "$OUT/os/$PKG" <<'PY'
import os, sys, zipfile
stage, out = sys.argv[1], sys.argv[2]
# mkosi images have reproducible (1970) timestamps, which ZIP cannot store.
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, allowZip64=True, compresslevel=6,
                     strict_timestamps=False) as z:
    for top, dirs, files in os.walk(stage):
        dirs.sort()
        rel = os.path.relpath(top, stage)
        if rel != ".":
            z.write(top, rel + "/")
        for f in sorted(files):
            p = os.path.join(top, f)
            z.write(p, os.path.relpath(p, stage))
PY

# Take boot objects and the supported macOS firmware list from upstream's
# current Fedora Asahi Remix entry, so they stay in step with Asahi.
curl -fsSL -o "$work/upstream.json" https://github.com/AsahiLinux/asahi-installer-data/raw/prod/data/installer_data.json
python3 - "$NAME" "$OSNAME" "$PKG" "$root_size" "$ESP_VOLUME_ID" "$OUT/installer_data.json" "$work/upstream.json" <<'PY'
import json, sys
name, osname, pkg, root_size, volid, out, upf = sys.argv[1:]
up = json.load(open(upf))
fed = next(o for o in up["os_list"] if o["name"].startswith("Fedora Asahi Remix") and "Minimal" in o["name"])
entry = {
    "name": name,
    "default_os_name": osname,
    "boot_object": fed["boot_object"],
    "next_object": fed["next_object"],
    "package": pkg,
    "supported_fw": fed["supported_fw"],
    "partitions": [
        {"name": "EFI", "type": "EFI", "size": "524288000B", "format": "fat",
         "volume_id": volid, "copy_firmware": True, "copy_installer_data": True,
         "source": "esp"},
        {"name": "Root", "type": "Linux", "size": f"{int(root_size)}B",
         "expand": True, "image": "root.img"},
    ],
}
try:
    data = json.load(open(out))
    data["os_list"] = [o for o in data["os_list"] if o["name"] != name]
except FileNotFoundError:
    data = {"os_list": []}
data["os_list"].insert(0, entry)
json.dump(data, open(out, "w"), indent=2)
PY

# Asahi's bootstrap script, pointed at this repository instead of Asahi's.
curl -fsSL https://alx.sh \
  | sed -e "s|^\( *export INSTALLER_DATA=\).*|\1$REPO_BASE/installer_data.json|" \
        -e "s|^\( *export INSTALLER_DATA_ALT=\).*|\1$REPO_BASE/installer_data.json|" \
        -e "s|^\( *export REPO_BASE=\).*|\1$REPO_BASE|" \
        -e "s|^\( *export REPORT=\).*|\1|" \
        -e "s|^\( *export REPORT_TAG=\).*|\1demesne|" \
  > "$OUT/bootstrap.sh"
grep -q "INSTALLER_DATA=$REPO_BASE" "$OUT/bootstrap.sh" || { echo "bootstrap.sh rewrite failed" >&2; exit 1; }
chmod +x "$OUT/bootstrap.sh"
chown -R --reference="$SRC" "$OUT" 2>/dev/null || true

ls -la "$OUT" "$OUT/os"
echo "Package ready. Nothing has been installed."
