# Demesne

*Your machine. Your estate.*

Demesne is a Linux distribution built on Fedora. It is local-first, private by default,
and every system change is meant to be reversible.

Status: 0.1 "Freehold", development builds only.

## Build on an Apple Silicon Mac

```sh
brew install lima
limactl start --name=demesne-builder lima/demesne-builder.yaml
limactl shell demesne-builder bash /Users/shingi-mk/Projects/demesne/scripts/build.sh
limactl shell demesne-builder bash /Users/shingi-mk/Projects/demesne/scripts/boot.sh
```

Add `--profile desktop` to both scripts for the desktop image.

Test login: `root` / `demesne` (development builds only).

## Layout

| Path | Purpose |
| --- | --- |
| `mkosi.conf` | Base image definition |
| `mkosi.conf.d/10-release.conf` | Fedora release to build from |
| `mkosi.profiles/desktop/` | Optional desktop profile |
| `mkosi.extra/` | Files copied into the image (branding) |
| `lima/demesne-builder.yaml` | Build VM for macOS |
| `scripts/` | Build and boot helpers |
