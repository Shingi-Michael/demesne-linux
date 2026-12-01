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

- **Super+A** opens the app library. **Super+Shift+D** starts your default agent in `~/Work`. **Agents** (in the dock) shows what's
  running, with a stop button and a *Stop all* kill switch. **Ledger** shows what agents did,
  with an Undo for each session.
- First login runs **Welcome** ("Claim your demesne"): pick an agent (or none), privacy
  defaults and light or dark.
- `demesne` is the one command: `agent`, `charter`, `ledger`, `undo`, `update`, `model`,
  `theme`, `version`. Run `demesne help`.

## Build and run on an Apple Silicon Mac

```sh
brew install lima qemu
brew install --cask utm
limactl start --name=demesne-builder lima/demesne-builder.yaml
limactl shell demesne-builder bash /Users/$USER/Projects/demesne/scripts/build-packages.sh
limactl shell demesne-builder bash /Users/$USER/Projects/demesne/scripts/build-overrides.sh
limactl shell demesne-builder bash /Users/$USER/Projects/demesne/scripts/build.sh --profile desktop
scripts/run-desktop-mac.sh        # makes a GPU-accelerated UTM VM and starts it
```

The builder VM mounts this folder at the same path as on macOS; adjust the paths if your
checkout lives elsewhere. `build-packages.sh` builds Demesne's own RPMs (`packaging/`),
`build-overrides.sh` rebuilds the few patched Fedora packages (`overrides/`).

| Profile | Image (`mkosi.output/`) | Use |
| --- | --- | --- |
| *(none)* | `demesne` | Console base image. First boot asks for a root password. |
| `--profile desktop` | `demesne-desktop` | COSMIC desktop with everything above. |
| `--profile dev` | (add to either) | Test-only: root password `demesne`, console autologin, user `tester`. Never ship it. |

### Developing in the VM

- **Snapshots:** `scripts/vm-snapshot.sh save|list|restore <name>`.
- **Shared folder:** `~/DemesneShared` on the Mac is `~/Shared` inside Demesne.
- **Updates:** `demesne update` inside the VM pulls Demesne's packages from the repository
  GitHub publishes (`.github/workflows/publish-rpms.yml`), snapshotting first.
- **Tests:** `tests/keep-ci.sh` (sandbox, Steward, local ports; also runs in CI) and
  `tests/run-vm-tests.sh` (Keep + Undo inside a headless dev image, never in UTM).

## Layout

| Path | Purpose |
| --- | --- |
| `mkosi.conf`, `mkosi.conf.d/`, `mkosi.profiles/` | Image definitions |
| `packaging/demesne-release` | os-release, issue, motd, package repo; replaces fedora-release |
| `packaging/demesne-cli` | `demesne` command, Keep, Steward, Ledger, theme and model tools, default charters |
| `packaging/demesne-apps` | Welcome, Agents, Ledger and System Monitor apps (GTK 4), shortcuts |
| `packaging/demesne-search` | Quick search on Super Space: apps, files, Settings, Ledger, sums, Ask Demesne |
| `packaging/demesne-themes` | Milky Way Night / Dawn themes, wallpapers, boot splashes |
| `packaging/demesne-logos` | The mark as system logos and icons |
| `packaging/demesne-desktop` | First-boot account setup, shared folder service |
| `overrides/` | Patches for Fedora packages Demesne rebuilds |
| `branding/` | Palette, mark, wordmark, badges, wallpapers and their generator |
| `docs/` | Design and agent docs |
| `scripts/`, `tests/` | Build, run and test helpers |
| `lima/demesne-builder.yaml` | Build VM for macOS |
