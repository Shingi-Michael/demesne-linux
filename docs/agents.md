# Agents on Demesne

Demesne lets AI agents work for you without handing them your computer. Five
pieces make that work: the Keep, the Charter, the Ledger, Undo and the Steward.

## Quick start

```sh
demesne agent list                 # agents with a charter
demesne agent default claude       # or Settings > Agents & trust > Make default
demesne agent run claude ~/Work    # or: cd ~/Work && demesne agent
demesne ledger                     # what happened
demesne undo <session>             # put its changes back
```

The first time you run an agent, Demesne offers to download it. The download
runs inside the Keep, into that agent's own home folder.

## The Keep

`demesne agent run <agent> [folder]` starts the agent's CLI as you, inside
bubblewrap:

- **Files:** the project folder (default: the current one) is writable. The agent
  also gets its own home, `~/.local/share/demesne/agents/<agent>`, for its
  settings, login and the program itself. The rest of `/home` isn't visible at all.
- **System:** `/usr` and `/etc` are read-only. no-new-privileges means `sudo`
  and setuid programs can't work.
- **Network:** the sandbox has no network. The only way out is a small HTTP(S)
  proxy that lets through the hosts in the charter and refuses the rest. Ports
  on this computer listed in `local_ports` are forwarded in (for local models).
- **Control:** each session runs in its own systemd user scope, so
  `demesne agent ps`, `stop`, `pause` and `resume` work, and the Agents app has
  a Stop all kill switch.
- **Before and after:** `/home` is snapshotted before the session and again
  after it. The changed files are listed and recorded in the Ledger.

Offline mode (Welcome, or `offline = true` in `~/.config/demesne/settings.toml`)
gives every agent no hosts at all. Only local ports still work.

## Charters

A charter is TOML. Defaults ship in `/etc/demesne/charters/<agent>.toml`; your
changes go in `~/.config/demesne/charters/<agent>.toml` and override them key by key.

```toml
[agent]
title = "Claude Code (Anthropic)"
command = ["claude"]
install = "curl -fsSL https://claude.ai/install.sh | bash"
install_hosts = ["claude.ai", "storage.googleapis.com"]

[permissions]
hosts = ["api.anthropic.com", "claude.ai", "console.anthropic.com"]  # "*.example.com" allowed
paths_rw = []          # extra writable folders (the project folder always is)
paths_ro = []          # extra read-only folders
local_ports = []       # ports on this computer it may reach
allow_commands = []    # advisory, recorded
max_runtime = "8h"
steward_tools = ["system_status", "list_snapshots", "recent_logs",
                 "flatpak_list", "flatpak_search", "get_setting"]
```

```sh
demesne charter show claude
demesne charter edit claude        # opens your override in $EDITOR
demesne charter revoke claude      # it can't run until: demesne charter restore claude
```

Shipped charters: `claude`, `codex`, `opencode`, `local`.

## The Ledger

Every session is logged to the journal with `DEMESNE_AGENT=` and
`DEMESNE_SESSION=` fields: start and stop, the project, the exit code, the files
it changed, each site allowed or blocked, and each Steward call.

```sh
demesne ledger                      # all sessions
demesne ledger --agent codex --since "2 days ago"
demesne ledger --session <id>       # files, sites, tools, and the undo command
journalctl DEMESNE_AGENT=claude     # the raw entries
```

The Ledger app shows the same as a timeline, with an Undo button per session.

## Undo

The desktop image keeps the system in a btrfs subvolume (`@`), home in `@home`,
and snapper snapshots of both.

- `demesne update` takes a snapshot before upgrading and another after.
- `demesne undo --list` shows updates and agent sessions.
- `demesne undo <number>` rolls the system back to that snapshot. It takes effect
  after a restart. Your home folder isn't touched.
- `demesne undo <session>` restores, straight away, the files that agent session
  changed in `/home`. Changes made since by anyone else are kept.

## The Steward

`demesne-steward` is an MCP server the Keep registers for every agent (Claude
Code, Codex, opencode, local). Inside the Keep it forwards calls to the host,
where each one is checked against the charter's `steward_tools` and recorded in
the Ledger.

| Tool | Changes things? |
| --- | --- |
| `system_status`, `list_snapshots`, `recent_logs` | no |
| `flatpak_list`, `flatpak_search` | no |
| `get_setting` (theme, dark_mode, wallpaper) | no |
| `flatpak_install`, `flatpak_remove` (per user, Flathub) | yes, so it's off by default |
| `set_setting` (theme, dark_mode, wallpaper) | yes, so it's off by default |

All agents also get the shared instructions in `~/.config/demesne/AGENTS.md`
(as `CLAUDE.md` / `AGENTS.md` in their own homes), which explain the Keep, the
Ledger and the Steward. Edit it to give every agent the same house rules.

## Local models

```sh
demesne model pull                 # suggested small model (~1 GB), or name one
demesne model use ollama://qwen2.5-coder:1.5b
demesne agent run local ~/Work     # starts the model, then opencode against it
```

Models run with RamaLama (podman) on `127.0.0.1:8080`. The `local` charter has
no internet hosts, only that port.

## Adding an agent

Write `~/.config/demesne/charters/<name>.toml` with an `[agent]` command (and an
install command if it isn't installed) plus its `[permissions]`. It shows up in
`demesne agent list` and the Agents app with the default badge.
