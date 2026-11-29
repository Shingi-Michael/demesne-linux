#!/usr/bin/env bash
# Save and restore the whole Demesne VM in UTM (disk, and memory if it's running),
# so a risky change can be undone in one step. Runs on macOS.
#
#   scripts/vm-snapshot.sh save [name]      # e.g. save before-new-kernel
#   scripts/vm-snapshot.sh list
#   scripts/vm-snapshot.sh restore <name>
#   scripts/vm-snapshot.sh delete <name>
#
# Same as UTM's Snapshots tab. VM name defaults to "Demesne" (set VM=... to change).
set -euo pipefail
VM="${VM:-Demesne}"
command -v utmctl >/dev/null || { echo "utmctl not found: brew install --cask utm" >&2; exit 1; }

case "${1:-}" in
    save|create)
        name="${2:-before-$(date +%Y%m%d-%H%M)}"
        utmctl snapshot create --hide "$VM" --name "$name"
        echo "Saved snapshot '$name' of $VM."
        ;;
    list)
        utmctl snapshot list --hide "$VM"
        ;;
    restore)
        [[ -n "${2:-}" ]] || { echo "usage: $0 restore <name>" >&2; exit 2; }
        utmctl snapshot restore --hide "$VM" --snapshot "$2"
        echo "Restored $VM to '$2'."
        ;;
    delete)
        [[ -n "${2:-}" ]] || { echo "usage: $0 delete <name>" >&2; exit 2; }
        utmctl snapshot delete --hide "$VM" --snapshot "$2"
        ;;
    *)
        sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'
        exit 2
        ;;
esac
