#!/usr/bin/env bash
# Build the Demesne engine (demesned, from the demesne-cli harness) for this
# machine's architecture into packaging/demesne-engine/engine.tar.gz, which
# demesne-engine.spec packages. Needs bun and git. CI runs it on each arch's
# runner before build-packages.sh; without the tarball, build-packages.sh
# skips demesne-engine.
set -euo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
PKG="$SRC/packaging/demesne-engine"
COMMIT="$(tr -d '[:space:]' < "$PKG/HARNESS_COMMIT")"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
git -C "$WORK" init -q harness
git -C "$WORK/harness" fetch -q --depth 1 https://github.com/Shingi-Michael/demesne-cli "$COMMIT"
git -C "$WORK/harness" checkout -q FETCH_HEAD
cd "$WORK/harness"
bun install --frozen-lockfile --production
bun run scripts/build-daemon.ts
# The OS's Settings › Providers: the harness's own ProviderAccounts, bundled
# for the engine binary's Bun runtime (see packaging/demesne-engine/demesne-providers).
cp "$PKG/providers-cli.ts" apps/desktop/workspace/demesne-providers-cli.ts
bun build apps/desktop/workspace/demesne-providers-cli.ts --target=bun --outfile dist/providers.js
# sharp ships musl builds too; Fedora is glibc.
find dist/node_modules -maxdepth 2 -name "*linuxmusl*" -exec rm -r {} +
tar -czf "$PKG/engine.tar.gz" -C dist demesned providers.js node_modules
ls -la "$PKG/engine.tar.gz"
