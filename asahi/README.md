# Demesne on Apple Silicon (native)

Demesne can run directly on an Apple Silicon Mac, next to macOS, the way
Fedora Asahi Remix and Omarchy M do. You pick macOS or Demesne when the Mac
starts. No virtual machine is involved.

Status: **built and packaged, not yet installed on real hardware.**

## What it is made of

The `asahi` profile (`mkosi.profiles/asahi/`) builds Demesne from Fedora 45
plus Fedora Asahi Remix's Apple Silicon pieces, which come from the Asahi SIG's
COPR repositories (`mkosi.profiles/asahi/sandbox/etc/yum.repos.d/`):

| Piece | Package | Role |
| --- | --- | --- |
| Kernel | `kernel-16k` (Asahi, 16K pages) | Apple Silicon drivers and device trees (M1–M3) |
| Platform | `asahi-platform-metapackage` | Audio safety daemon, Touch Bar, ALSA profiles, firmware updater |
| Boot | `m1n1`, `uboot-images-armv8`, `update-m1n1` | m1n1 stage 2 + device trees + U-Boot in `m1n1/boot.bin` on the ESP |
| Firmware | `dracut-asahi` | Loads the Mac's Wi-Fi/Bluetooth firmware from the ESP at boot |
| Graphics | Asahi Mesa (`@asahi/mesa`) | GPU acceleration on M1/M2. On M3 the GPU driver is still in progress, see below. |

The boot chain on the Mac is: m1n1 stage 1 (installed by the Asahi installer
into the boot picker entry) → `m1n1/boot.bin` on Demesne's ESP → U-Boot (EFI)
→ systemd-boot → a Demesne unified kernel image with a dracut initrd. Later
kernel updates go through `kernel-install` (UKI layout), which also refreshes
`m1n1/boot.bin`.

## Build and package

In the builder VM:

```sh
bash scripts/build-packages.sh
bash scripts/build-overrides.sh                         # desktop only
NO_COPY=1 bash scripts/build.sh --profile asahi          # console
NO_COPY=1 bash scripts/build.sh --profile desktop --profile asahi   # COSMIC desktop
sudo bash scripts/package-asahi.sh /var/tmp/demesne/mkosi.output/demesne-asahi_0.1.0.raw
sudo NAME="Demesne 0.1 (Freehold) with COSMIC" bash scripts/package-asahi.sh \
    /var/tmp/demesne/mkosi.output/demesne-desktop-asahi_0.1.0.raw
```

`package-asahi.sh` writes `mkosi.output/asahi-installer/`:

- `os/*.zip`: an Asahi installer package (`esp/` plus `root.img`, a btrfs root
  that grows to fill its partition on first boot).
- `installer_data.json`: the entries the installer offers. Boot objects and
  supported macOS firmware are copied from upstream's current Fedora entry.
- `bootstrap.sh`: Asahi's own bootstrap script, pointed at this folder instead
  of Asahi's servers. It still downloads the installer program itself from Asahi.

## Installing (not done yet: needs the owner's go)

Installing changes the Mac's internal disk. The installer:

- shrinks the macOS APFS container (Demesne needs ~3 GB minimum; give it 40 GB or more),
- adds an ESP and a root partition for Demesne,
- sets up a new boot picker entry, which needs a reboot into macOS Recovery (the
  installer explains each step).

macOS stays installed and keeps working. Before installing: make a fresh Time
Machine backup, plug the Mac in, and update macOS. To install, serve the folder
and run the bootstrap script in macOS:

```sh
cd mkosi.output/asahi-installer && python3 -m http.server 8000
# in another Terminal window:
sh mkosi.output/asahi-installer/bootstrap.sh
```

To remove it later, delete Demesne's partitions from macOS (`diskutil`) and
grow the macOS container back; check Asahi's current uninstall guidance first.

## What to expect on an M3

From asahilinux.org (late 2026): Asahi has officially supported M3 Macs since
September 2026. On the M3 MacBook Air these work: the built-in display, keyboard, trackpad,
Wi-Fi, Bluetooth, speakers, headphone jack, microphones, webcam, battery
information, sleep, and USB. HDMI, the SD card and Touch ID don't.
External displays over USB-C are in progress.

The M3 GPU driver is still in progress: "Do not expect performant or
power-efficient 3D acceleration right now" (Asahi, 2026-09-06). So the desktop
is drawn by the CPU (Mesa's llvmpipe), as it is for Omarchy M on an M3.
Omarchy's installer is a fork of the same Asahi installer, and we found no sign
of an M3 GPU driver of its own. It still feels much smoother than a virtual machine,
because all CPU cores and memory belong to Linux, but expect higher power use
than macOS until the GPU driver lands.
