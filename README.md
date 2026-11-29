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

Add `--profile desktop` to both scripts for the desktop image (written as
`mkosi.output/demesne-desktop_0.1.0.raw`; the base image is `demesne_0.1.0.raw`).

The Lima VM mounts this folder at the same path as on macOS
(`/Users/shingi-mk/Projects/demesne`); adjust the paths above if your checkout lives elsewhere.

Headless smoke test (boots the base image, checks the autologin shell and os-release, powers off):

```sh
limactl shell demesne-builder bash -c 'cd /var/tmp/demesne && sudo timeout 600 expect /Users/shingi-mk/Projects/demesne/scripts/boot-test.exp'
```

The builder needs `expect` for the smoke test; it is installed by the Lima provisioning script.

Test logins (development builds only): `root` / `demesne` on the console;
the desktop image also has `demesne` / `demesne` ("Demesne Tester", in `wheel`) for the COSMIC login screen.

## Run the desktop in a window on the Mac

```sh
brew install qemu
scripts/run-desktop-mac.sh          # add --fresh to discard changes made inside the VM
```

This boots `mkosi.output/demesne-desktop_0.1.0.raw` with HVF acceleration through a copy-on-write
overlay, so the built image is never modified. Serial console log: `mkosi.output/desktop-serial.log`.

## Layout

| Path | Purpose |
| --- | --- |
| `mkosi.conf` | Base image definition |
| `mkosi.conf.d/10-release.conf` | Fedora release to build from |
| `mkosi.profiles/desktop/` | Optional desktop profile |
| `mkosi.extra/` | Files copied into the image (branding) |
| `lima/demesne-builder.yaml` | Build VM for macOS |
| `mkosi.postinst.chroot` | Post-install step (desktop test user) |
| `scripts/` | Build and boot helpers |
