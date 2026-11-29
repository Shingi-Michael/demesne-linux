#!/usr/bin/env bash
# Boot the last build headless in QEMU inside the builder VM (Ctrl-a x to quit).
set -euo pipefail
cd /var/tmp/demesne
sudo mkosi vm "$@" || sudo mkosi qemu "$@"
