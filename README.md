# Demesne

*Your machine. Your estate.*

Demesne is a Linux distribution built on Fedora. It is local-first, private by default,
and every system change is meant to be reversible.

Status: 0.1 "Freehold", development builds only.

## Build on an Apple Silicon Mac

```sh
brew install lima
limactl start --name=demesne-builder lima/demesne-builder.yaml
limactl shell demesne-builder bash /Users/shingi-mk/Projects/demesne/scripts/build-packages.sh
limactl shell demesne-builder bash /Users/shingi-mk/Projects/demesne/scripts/build.sh
limactl shell demesne-builder bash /Users/shingi-mk/Projects/demesne/scripts/boot.sh
```

`build-packages.sh` builds Demesne's own RPMs (`packaging/`) into `mkosi.packages/`,
which mkosi uses as a local repository. Run it again after changing `packaging/`.

Profiles (pass to both `build.sh` and `boot.sh`):

| Profile | Image | Use |
| --- | --- | --- |
| *(none)* | `mkosi.output/demesne_0.1.0.raw` | Console base image. First boot asks for a root password. |
| `--profile desktop` | `mkosi.output/demesne-desktop_0.1.0.raw` | COSMIC desktop. First boot runs COSMIC Initial Setup to create your account. |
| `--profile dev` | base image | Test-only: root password `demesne` and console autologin. Never ship it. |

The Lima VM mounts this folder at the same path as on macOS
(`/Users/shingi-mk/Projects/demesne`); adjust the paths above if your checkout lives elsewhere.

Headless smoke test (boots a `--profile dev` build, checks the autologin shell and os-release, powers off):

```sh
limactl shell demesne-builder bash /Users/shingi-mk/Projects/demesne/scripts/build.sh --profile dev
limactl shell demesne-builder bash -c 'cd /var/tmp/demesne && sudo timeout 600 expect /Users/shingi-mk/Projects/demesne/scripts/boot-test.exp --profile dev'
```

## Run the desktop in a window on the Mac

```sh
brew install qemu
scripts/run-desktop-mac.sh          # add --fresh to start again from first boot
```

It opens full screen with the picture scaled to fit (Cmd-F toggles full screen; in a window,
drag the corner and the picture scales). `WINDOWED=1` starts in a window; `XRES`/`YRES` set the
guest resolution (default 1664x1080, the MacBook Air screen shape).

This boots `mkosi.output/demesne-desktop_0.1.0.raw` with HVF acceleration through a copy-on-write
overlay, so the built image is never modified. Serial console log: `mkosi.output/desktop-serial.log`.

## Continuous integration

`.github/workflows/build.yml` builds the base image on x86_64 and arm64 for every push and
pull request to `main`, and attaches each as a zstd-compressed artifact.

## Layout

| Path | Purpose |
| --- | --- |
| `mkosi.conf` | Base image definition |
| `mkosi.conf.d/10-release.conf` | Fedora release to build from |
| `mkosi.profiles/desktop/`, `mkosi.profiles/dev/` | Optional profiles |
| `packaging/demesne-release/` | os-release, issue, motd; replaces fedora-release |
| `packaging/demesne-desktop/` | Desktop first boot: COSMIC Initial Setup creates the first account |
| `lima/demesne-builder.yaml` | Build VM for macOS |
| `scripts/` | Build, boot and test helpers |
