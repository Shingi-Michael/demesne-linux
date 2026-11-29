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

## Run the desktop on the Mac

```sh
brew install --cask utm
scripts/run-desktop-mac.sh          # add --fresh to recreate the VM from the latest image
```

This makes a UTM virtual machine (`mkosi.output/Demesne.utm`) from
`mkosi.output/demesne-desktop_0.1.0.raw` and starts it. UTM gives the guest GPU-accelerated
OpenGL (virtio-gpu-gl, drawn with Metal); the VM has its own copy of the image, so rebuilding
never disturbs it. `scripts/run-desktop-qemu.sh` boots the image with Homebrew QEMU instead:
it has no GPU acceleration, so it is much slower.

Build the desktop image with `NO_COPY=1` (see `scripts/build.sh`) to keep it in the builder VM,
and `scripts/screenshot-desktop.sh` there to boot it headless and save a screenshot (experimental).

## Developing in the VM

- **Snapshots**: `scripts/vm-snapshot.sh save [name]`, `list`, `restore <name>`, `delete <name>`
  save and restore the whole UTM VM (same as UTM's Snapshots tab). Save one before a risky change.
- **Shared folder**: `~/DemesneShared` on the Mac is `~/Shared` inside Demesne (VirtFS share of
  `mkosi.output/Demesne.utm/Shared`, mounted by `demesne-shared-folder.service` with the files shown
  as owned by you). VMs made before this: stop the VM, run `scripts/vm-enable-share.sh`.
- **Tests**: `tests/qemu-vm.sh start <image> [port] [shared-dir]` boots an image headless with
  Homebrew QEMU (never touching UTM), and `tests/vm-run.exp <port> "<command>"` runs a command as
  root on its serial console (images built with `--profile dev`).

## Patched Fedora packages

See [overrides/README.md](overrides/README.md): `scripts/build-overrides.sh` rebuilds Fedora
packages that need a Demesne fix (today: COSMIC Initial Setup, screen reader off by default).
Run it before building the desktop image.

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
| `overrides/` | Patches for Fedora packages Demesne rebuilds |
| `scripts/` | Build, boot and test helpers |
