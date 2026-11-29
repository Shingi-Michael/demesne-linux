# Patched Fedora packages

Demesne normally uses Fedora's packages unchanged. When one needs a small fix,
its patch lives here, one folder per package, and `scripts/build-overrides.sh`
rebuilds the current Fedora source RPM with the patch applied into
`mkosi.packages/` (release suffix `.demesne1`, so it wins over Fedora's build
until Fedora ships a newer release; then rebuild).

| Package | Patch | Why |
| --- | --- | --- |
| cosmic-initial-setup | `0001-screen-reader-off-by-default.patch` | Upstream turns the screen reader on when first boot starts; Demesne leaves it off (still one toggle away). |

Only the desktop image uses these, so CI (base image) does not build them.
Building a Rust package takes a while; run it in the builder VM:

    limactl shell demesne-builder bash /Users/shingi-mk/Projects/demesne/scripts/build-overrides.sh
