<p align="center"><img src="branding/png/lockup-dark.png" alt="Demesne" height="72"></p>

# Demesne

*Your machine, your rules.*

Demesne is an agent OS built on Fedora. AI agents can work for you, but only inside
walls you set: each agent runs in a sandbox (**the Keep**) under a written set of rules
(**its Charter**), everything it does is recorded (**the Ledger**), and anything it
changed can be undone (**Undo**). "No agent at all" is a first-class choice, and local
models make offline agents as easy as cloud ones.

Status: 0.3 "Milky Way", development builds. COSMIC desktop, Fedora 45.
It wears the same Milky Way look as the [Demesne app](https://github.com/Shingi-Michael/demesne-cli).

## The agent model

| Piece | What it does | Try |
| --- | --- | --- |
| **Keep** | Runs an agent CLI (Claude Code, Codex, opencode, a local model) as you, sandboxed: only its project folder is writable, the rest of your home is hidden, no sudo, and only its charter's websites are reachable. | `demesne agent run claude ~/Work` |
| **Charter** | A small TOML file per agent: which hosts, extra folders, local ports and Steward tools it may use, and how long it may run. | `demesne charter show claude` |
| **Ledger** | A record of every session: when, where, files changed, sites reached or refused, Steward tools used. | `demesne ledger`, Ledger app |
| **Undo** | Every update and every agent session is snapshotted (btrfs + snapper). | `demesne undo --list` |
| **Steward** | An MCP server agents can use to look after the computer (status, logs, snapshots, Flatpak apps, theme), with every call checked against the charter. | registered automatically |

More in [docs/agents.md](docs/agents.md). The look and voice are in [docs/design.md](docs/design.md).

## Using it

| Keys | What happens |
| --- | --- |
| **Super** | The composer: a glass bar over whatever is open. Say what to do, pick the model and folder. |
| **Super Space** | Quick search: apps, files, Settings, Ledger, sums, or Ask Demesne. |
| **Super+.** | Point at anything on screen and ask about it. |
| **Super+A** | Every app, in quick search. |
| **Super+Shift+A** / **Super+Shift+L** | Agents & trust in Settings (which agents may run and what they reach) and the Ledger (what was done, with Undo). What is running now is in the top bar's middle island. |
| **Print**, **Super+Shift+S** / **Super+Shift+R** | Screenshot / record the screen (press again to stop). |

- First boot says hello, makes your account, then the composer shows you round: sign in
  to a provider (or pick a local model, or none), allow your first ask, learn the keys.
- **Signing in to ChatGPT, Codex or OpenRouter** opens the provider's page in Firefox
  *inside Demesne*; finish there, and the page hands the sign-in back to Demesne on this
  computer. A browser on another machine (or on the host, when Demesne runs in a VM)
  can't do that, so the sign-in never finishes. If no browser comes up, use
  *Open the sign-in page* or *Copy the link* under the provider. Skipped the tour? Press
  **Super**, click the model name, then **Providers**, or run `demesne-providers list`
  and `demesne-providers signin <key>` in a terminal. Anthropic takes an API key instead.
- `demesne` is the one command: `update`, `undo`, `agent`, `charter`, `ledger`, `model`,
  `theme`, `version`. Run `demesne help`.

## Install

There is no installer or downloadable image yet: Demesne is built from this repository
and runs in a virtual machine. Pick your machine:

- **Apple Silicon Mac**: the main setup, below. The image is built in a Lima VM and runs
  in UTM with GPU acceleration.
- **Linux** (any distro, aarch64 or x86_64): see [Build and run on Linux](#build-and-run-on-linux).
  No Homebrew needed. x86_64 builds in CI but has had less testing than the Mac.

### 1. Get the tools and the code

```sh
brew install lima qemu
brew install --cask utm
git clone https://github.com/Shingi-Michael/demesne-linux ~/Projects/demesne
cd ~/Projects/demesne
```

Clone into `~/Projects/demesne` exactly: the builder VM mounts that folder
(`lima/demesne-builder.yaml`), and the scripts expect it at the same path inside.

### 2. Build the image

```sh
limactl start --name=demesne-builder lima/demesne-builder.yaml   # once; Fedora 45 + mkosi
B="limactl shell demesne-builder bash $HOME/Projects/demesne/scripts"
$B/build-engine.sh                 # the composer's engine (needs bun on PATH, see below)
$B/build-packages.sh               # Demesne's own RPMs (packaging/)
$B/build-overrides.sh              # patched COSMIC packages (overrides/), slow the first time
$B/build.sh --profile desktop      # the image, into mkosi.output/
```

- `build-engine.sh` needs [bun](https://bun.sh) in the builder (CI uses 1.4.4):
  `limactl shell demesne-builder bash -c 'curl -fsSL https://bun.sh/install | bash -s bun-v1.4.4 && sudo ln -sf ~/.bun/bin/bun /usr/local/bin/bun'`.
  Without the engine, `build-packages.sh` skips `demesne-engine` and the composer has
  nothing to talk to.
- The first full build takes a while (the dock and the COSMIC overrides are Rust); later
  builds reuse those parts. `limactl stop demesne-builder` gives its memory back.

### 3. Run it

```sh
scripts/run-desktop-mac.sh           # makes the "Demesne 0.2 preview" UTM VM on first use and starts it
scripts/run-desktop-mac.sh --fresh   # rebuild the VM from the latest image (first boot again)
```

First boot asks for your name and a password and makes your account.

### Keeping it up to date

Inside Demesne, `demesne update` snapshots the system, then upgrades everything: Fedora's
packages, and Demesne's own from the repository GitHub publishes on every merge to `main`
(`https://shingi-michael.github.io/demesne-linux/rpm/fedora/45/<arch>/`, set up by
`demesne-release`). `demesne undo --list` shows the snapshots if an update goes wrong.
Packages are not signed yet. A new image (`--fresh`) is only needed for changes to the
image itself, such as partitions or first-boot setup.

## Build and run on Linux

On Linux there is no builder VM: the scripts run on your machine, inside a Fedora 45
environment. Fedora 45 itself works directly; on any other distro use a Fedora 45
[distrobox](https://distrobox.it) (or toolbox) for the build steps.

```sh
git clone https://github.com/Shingi-Michael/demesne-linux ~/Projects/demesne
cd ~/Projects/demesne

# Other distros only: a Fedora 45 box with root, and work inside it.
distrobox create --root --name demesne-builder --image registry.fedoraproject.org/fedora:45
distrobox enter --root demesne-builder

# Fedora 45 (or inside the box): the same tools the Mac's builder VM installs.
sudo dnf install -y mkosi qemu-img systemd-ukify systemd-repart dosfstools mtools \
  erofs-utils git rsync rpm-build systemd-rpm-macros python3-fonttools \
  python3-cairosvg python3-pillow libjxl-utils rsms-inter-fonts
curl -fsSL https://bun.sh/install | bash -s bun-v1.4.4 && export PATH="$HOME/.bun/bin:$PATH"

scripts/build-engine.sh
scripts/build-packages.sh
scripts/build-overrides.sh
scripts/build.sh --profile desktop    # image in mkosi.output/demesne-desktop
```

Then run it outside the box in virt-manager / libvirt, with 3D acceleration (needs
`virt-install` and KVM, which most Linux PCs have):

```sh
qemu-img convert -O qcow2 mkosi.output/demesne-desktop mkosi.output/demesne-desktop.qcow2
virt-install --name demesne --memory 4096 --vcpus 4 --boot uefi --import \
  --disk mkosi.output/demesne-desktop.qcow2 --osinfo fedora-unknown \
  --video virtio --graphics spice,gl.enable=yes,listen=none
```

GNOME Boxes also works: create a VM from `demesne-desktop.qcow2` and turn on 3D
acceleration. The Mac-only scripts (`run-desktop-mac.sh`, `make-utm-vm.sh`,
`vm-snapshot.sh`) don't apply; use virt-manager's snapshots instead. `demesne update`
inside the VM works the same way.

## Build options

| Profile | Image (`mkosi.output/`) | Use |
| --- | --- | --- |
| *(none)* | `demesne` | Console base image. First boot asks for a root password. |
| `--profile desktop` | `demesne-desktop` | COSMIC desktop with everything above. |
| `--profile dev` | (add to either) | Test-only: root password `demesne`, console autologin, user `tester`. Never ship it. |

### Developing in the VM

- **Testing a change without waiting for GitHub:** build the packages in the builder
  (`build-packages.sh`, or `build-overrides.sh <package>`), copy `mkosi.packages/*.rpm`
  into the shared folder on the Mac, and inside the VM `sudo dnf reinstall ~/Shared/*.rpm`.
- **Snapshots:** `scripts/vm-snapshot.sh save|list|restore <name>`.
- **Shared folder:** `~/<VM name>Shared` on the Mac (`~/Demesne-0.2-previewShared` for the
  default VM) is `~/Shared` inside Demesne.
- **Tests:** `tests/keep-ci.sh` (sandbox, Steward, local ports; also runs in CI) and
  `tests/run-vm-tests.sh` (Keep + Undo inside a headless dev image, never in UTM).

## Layout

| Path | Purpose |
| --- | --- |
| `mkosi.conf`, `mkosi.conf.d/`, `mkosi.profiles/` | Image definitions |
| `packaging/demesne-release` | os-release, issue, motd, package repo; replaces fedora-release |
| `packaging/demesne-cli` | `demesne` command, Keep, Steward, Ledger, theme and model tools, default charters |
| `packaging/demesne-apps` | Welcome, Agents, Ledger and System Monitor apps (GTK 4), keyboard shortcuts |
| `packaging/demesne-shell` | The composer (Super), Point (Super+.), the screenshot Lens, Settings' Demesne pages |
| `packaging/demesne-engine` | The composer's engine (`demesned` from the Demesne app), built by `scripts/build-engine.sh` |
| `packaging/demesne-dock` | The slim dock, top bar islands and agent planets (Rust) |
| `packaging/demesne-automation` | Errands, computer use and "While you were away" |
| `packaging/demesne-search` | Quick search on Super Space: apps, files, Settings, Ledger, sums, Ask Demesne |
| `packaging/demesne-themes` | Milky Way Night / Dawn themes, wallpapers, boot splashes |
| `packaging/demesne-logos` | The mark as system logos and icons |
| `packaging/demesne-desktop` | First-boot account setup, shared folder service |
| `overrides/` | Patches for Fedora packages Demesne rebuilds |
| `branding/` | Palette, mark, wordmark, badges, wallpapers and their generator |
| `docs/` | Design and agent docs |
| `scripts/`, `tests/` | Build, run and test helpers |
| `lima/demesne-builder.yaml` | Build VM for macOS |
