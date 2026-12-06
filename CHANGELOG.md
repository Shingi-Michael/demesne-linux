# Changelog

## 0.3 "Milky Way" (development)

The OS now wears the Demesne app's Milky Way look.

- **Palette**: the app's own colours: the black of space, starlight text, a
  cool blue accent, amber while an agent works. Themes `milky-way-night`
  (default) and `milky-way-dawn`; the 0.2 names still work.
- **Mark**: the d whose full stop is a ringed planet, as logos, icons and the
  boot splash.
- **Wallpapers**: the app's Milky Way night and dawn art, on the desktop and the
  login screen.
- **Type**: Inter for the interface.
- **Apps**: Welcome, Agents and Ledger use the new palette, hairline-divided
  lists and planet badges. The welcome is now "Welcome to your Demesne".
- Release renamed from "Freehold" to "Milky Way".
- **Claude and ChatGPT open from search**: apps started from quick search,
  the composer or Point inherited a library meant only for Demesne's own
  overlays, and GTK 3 apps such as these two crashed as they started.
- **Errands say who they are**: when an errand has to ask first, the ask
  names the errand (it said "Working"). An errand's instructions use your own
  name, "tonight" said late at night reads "Tomorrow night", and a finished
  errand no longer prints an error line in the terminal.
- **Enter takes the screenshot**: in the screenshot Lens, Enter and Space take
  what is lit (or the whole screen). They used to switch to Area instead.
- **Welcome tour reads right**: the sheet stays against the bottom edge and
  fits what it says at each step, the provider buttons are as wide as their
  names, and if you are already signed in it says so instead of asking which
  model you use. Model names read as names ("GPT-6.1 Sol").
- **An installed Demesne keeps its own boot image**: when a kernel is
  installed the system builds the one file it boots from itself (kernel,
  initrd with the boot splash, command line). Before, only a fresh disk image
  had a current one, so kernel updates were never booted and the splash never
  reached machines already installed. `sudo demesne-boot-image try` rebuilds
  it and uses it for one start; `keep` makes it the normal one once that start
  worked.
- **Activity**: click the middle island of the top bar for one sheet with
  everything about the agent: what is waiting for you (Deny, Allow), what is
  working (Stop), what was done today (Undo) and what is planned for later.
  It is the one place to watch, answer and undo; the Ledger keeps the full
  history.
- **Quick settings is the machine only**: Wi-Fi, Bluetooth, Focus, look,
  sound, brightness and notifications. Its list of agents, Pause all and its
  own copy of the ask moved to Activity, so an ask shows in one place.
  It also no longer piles up stuck Bluetooth checks on a machine without
  Bluetooth, which ended in "Too many open files".
- **The workspaces overview shows places only**: its agents shelf and its own
  ask pill are gone. The middle island stays on screen there and is where the
  agent's work and asks are.
- **Files says Stop, not Pause, for Demesne's own work**: that work can be
  stopped but not paused, so the old Pause button did nothing. Agents in the
  Keep keep Pause and Resume.
- **The lock screen and the power menu have no agents list of their own**:
  the lock screen's middle island says what the agent is doing in one line
  ("3 tasks working", or who asks and "Unlock to answer"), and the power menu
  keeps only its question about restarting while work is running.
- **Settings' ask field asks**: a sentence (three words or more, or ending
  in "?") goes to the composer with the "in Settings" chip; a word or two
  opens the matching page. Before, Enter always opened some page, because
  the search matches loosely. `cosmic-settings demesne-trust` and
  `demesne-models` open those pages, so Super Shift A and quick search work.
- **An ask from another app starts its own chat**: a sentence typed in
  Settings, System Monitor, the editor or the terminal is no longer read as
  the next line of whatever chat the composer had open. Demesne's Settings
  pages say "Loading…" for the first moment instead of "isn't installed".
- **One place to set Demesne up**: Settings > Agents & trust lists your agents,
  what each may reach, which is the default (Make default) and whether it may
  run. The Agents app left the dock and the app list, and Settings no longer
  keeps its own Ledger page: it links to the Ledger. Super Shift A opens
  Agents & trust; Super Shift D is gone.
- **One word for a piece of work**: the composer and the Activity sheet say
  "task" where they said "turn" or "session".
- **One place to find things**: Super A opens quick search on the list of
  every app instead of a second launcher. It is the same box as Super Space,
  so typing finds files, settings and the Ledger too, and a sentence asks
  Demesne. Settings' ask field now tells the composer it came from Settings.
- **The dock is apps only**: the agent planets left the dock. What the agent
  is doing is in the middle island, and the window it works in still carries
  its light.
- **Asks say where they came from**: a sentence typed in System Monitor, the
  Text Editor's "Ask about this" or the terminal opens the composer with a chip
  such as "in Text Editor · ~/notes.md". The chip stays under what you asked,
  and the agent is told which app and file you were in. Each app used to add
  its own words to your sentence instead.
- **Monitor and Agents see the composer**: while Demesne works on something
  you asked, System Monitor and the Agents app list it under what is running,
  named by the chat, with Stop. Before, both said nothing was running.
- **"Sandboxed" only where it is true**: agents you add run in the sandbox,
  and Settings says so. Demesne itself runs as you and asks first, so Settings
  and the top bar now say that instead of "Sandboxed".
- **The ask in the top bar fits**: Deny and Allow were cut off the right edge
  of the pop-up. It is wide enough now, and a command shows as the command
  itself rather than as raw JSON.
- **No black screen in a VM**: Demesne in a virtual machine no longer goes to
  sleep when idle, because a sleeping VM often cannot be woken. Real hardware
  sleeps as before.
- **The terminal cannot freeze on Undo**: if the snapshot service does not
  answer within 3 seconds, the command runs without a snapshot instead of
  waiting forever.
- **The Ledger shows what was done, not only files**: errand runs and what
  Demesne did in apps appear with their steps ("Ran ls -la", "Clicked Send"),
  even when no file changed. Work you stopped, or that failed, is listed too
  when it changed files, so its Undo is not lost.
- **The Ledger sees the composer**: anything you ask Demesne that changes
  files (from the composer, an errand or the top bar) is now an entry in the
  Ledger, named by what you asked, with the files and an Undo. Until now only
  agents started with `demesne agent run` were listed, so the composer's work
  was invisible. Files' "Changed by", the Text Editor's agent lines, the
  Ledger count in Settings and Ledger results in search read the same list,
  so they now show the composer's work too.
- **Settings**: a front page instead of a side panel. An ask field at the top
  (type a setting's name to open it, or a sentence and Enter hands it to the
  composer), a Demesne card (release, model, agents running, sandbox), then
  every page in four groups: Demesne, Look, This computer, System. Pages open
  as one centred column with a back button. New Demesne pages: Models &
  providers (sign in and out), Composer, Trust & safety (the sandbox, what each
  agent can reach with an on/off per charter, undo snapshots with Restore) and
  Ledger (this week's agent sessions).
- **Text Editor**: lines an agent wrote are marked in blue in the gutter, and
  a strip above the text says which agent and when, with Pause while it works
  and Review or Undo (this file only) afterwards. Select text and "Ask about
  this" hands it to the composer.
- **Store**: no side panel. Its pages are chips across the top, and apps are
  rows in one box with hairlines, the Install or Open button on the right.
- **System Monitor**: a new app in the "Quiet tools" look. Four meters
  (processor, memory, disk, network), then Agents above Apps: each running
  agent with the processes it started, its share of the machine, its folder,
  and Pause and Stop. Apps are one row each, however many processes they run.
- **Volume and brightness pop-ups**: pressing the volume, mute or brightness
  keys no longer shows a card at the bottom. The top bar's right island grows
  a little to the left with a thin level and the number, then settles back
  after 1.5 seconds.
- **First run, learn by doing**: first boot says hello in the composer's glass
  panel (your name, a password, then the language, keyboard, time zone and
  network it found, each one click to change) and makes the account, with
  COSMIC Initial Setup as a fallback. After you sign in, the composer opens by
  itself and shows you round: provider chips that sign in right there, how
  agents should work, a real ask pill to allow, and the keys that summon
  Demesne, each ticked when you press it.
- **The composer**: press Super anywhere and a glass bar comes up over what's
  open. Say what to do; pick Ask, Auto or Plan, the folder, the model and how
  hard it thinks, with the context ring beside it. The turn runs in place and
  asks there before it changes anything (Allow ↵, Always, Deny Esc). Cards on
  the right edge show Environment, Context, Changes (with Undo) and Agents.
- **Power menu**: the power key, and Log out, Restart or Shut down from the
  panel, open a row of five round glass buttons (Lock, Sleep, Log out,
  Restart, Shut down) over the blurred desktop. If agents are still working,
  a slim pill names them and offers "Pause and restart" (their turns stop now
  and carry on, asking before changes, after you sign back in) or "Restart
  when done" (a small pill under the top bar waits for them, with Cancel). The
  agents shelf in the dock's spot shows who is busy. Nothing running means no
  countdown: the choice happens straight away.
- **Quick search**: press Super Space anywhere and a glass pill comes up with
  the results in a card under it. It finds apps, files and folders in your
  home, Settings pages (Dark style and Do not disturb switch in the row), what
  agents did (the Ledger, with Undo) and sums. A sentence offers "Ask
  Demesne" and Enter hands it to the composer.
- **Workspaces overview**: a sky map. Your workspaces sit in a row under the
  top bar, the one you are on spreads its windows out over a dimmed, blurred
  desktop, and a glass shelf at the bottom lists your agents ("Working",
  "Waiting for you", "Finished 4 min ago"; click to open one). When an agent
  asks, one slim pill sits above the shelf: who, what, Deny and Allow.
- **App library**: one glass sheet under the top bar, "Ask or open". The
  field opens apps or asks Demesne; under it your dock's pinned apps, then
  every app A to Z in one box. Typing turns it into rows; a sentence (or
  nothing that matches) makes "Ask Demesne" the first row, naming the folder
  and model, and Enter hands it to the composer. No folders to manage.
  It opens with Super+A; starting your default agent moved to Super+Shift+D.
- **Files**: knows who touched what. No side panel: your places are chips
  under the header. A "Changed by" column says "You" or names the agent, whose
  rows get a thin blue edge and their own Undo. While an agent works in the
  folder a strip above the list says so, with Pause; afterwards it says what
  changed, with Review and Undo all (from the snapshot taken before it began).
- **Lock and sign-in screens**: part of the desktop. The wallpaper softly
  blurred, the Islands top bar, one glass sheet with your planet, name and a
  pill password field, and a shelf where the dock sits. When locked the shelf
  shows your running agents; if one asks, the slim ask pill sits in the sheet
  and the middle island turns amber, but the command stays hidden and nothing
  can be allowed until you unlock. Sign-in keeps session, keyboard,
  accessibility and power on the shelf.
- **Windows**: glass title bars, the same frosted glass as the islands and
  the dock, over each window's backdrop; lists, cards and the terminal stay
  solid so text is crisp, and maximised windows go solid. The window an agent
  is working in carries the composer's light: blue along its title bar while
  it works, a quiet amber hairline while it waits on you.
- **Dock**: a slim glass capsule (52 px) that matches the top bar's islands.
  The d mark opens the composer, and after a hairline your agents follow the
  apps as planets: a breathing blue ring while one works, an amber ring when
  it waits for you, dimmed when asleep. Click one to open that chat in the
  composer.
- **Quick settings**: the top bar's right island opens one glass sheet: the
  date with Settings, Lock and Power; anything an agent is waiting on, as the
  slim ask pill; Wi-Fi, Bluetooth, Focus and Appearance tiles; volume with the
  output device and brightness with the battery; a row per agent with Pause
  all; and notifications grouped by app. Focus holds notifications but not
  agent asks.
- **The engine**: the Demesne app's own daemon (from demesne-cli) runs as a
  user service, so the composer shares the app's chats, models, tools and
  permissions. On first run it points at the local model; add Claude from the
  model picker.

## 0.2 "Freehold" (development)

The first agent OS release.

### Agents
- **Keep**: `demesne agent run <agent> [folder]` runs Claude Code, Codex,
  opencode or a local model sandboxed. Only the project folder is writable, the
  rest of home is hidden, there's no sudo, and the network only reaches charter
  hosts through an allowlisting proxy. Agents install on first use, into their
  own home. Sessions run in systemd scopes: `demesne agent ps|stop|pause|resume`.
- **Charter**: per-agent TOML (hosts, folders, local ports, Steward tools,
  max runtime). `demesne charter show|edit|revoke|restore`. Shipped for claude,
  codex, opencode and local.
- **Ledger**: sessions, files changed, sites allowed or blocked and Steward
  calls, in the journal. `demesne ledger` and the Ledger app (with Undo).
- **Undo**: btrfs subvolumes and snapper on the desktop. `demesne update`
  snapshots first; `demesne undo` rolls back updates (after a restart) or an
  agent session's files (straight away).
- **Steward**: MCP server with system tools (status, logs, snapshots, Flatpak,
  theme), checked against the charter and logged. Registered automatically.
- **Local models**: `demesne model` (RamaLama) and an offline `local` agent.
- Default agent and Super+A; offline mode; shared `AGENTS.md`.

### Desktop
- **Look**: "modern heraldic" design system (docs/design.md), the per-chevron
  mark, Heraldic Dark (default) and Heraldic Light themes as data-only files,
  `demesne theme set`, wallpapers, boot splash, terminal colours.
- **Welcome** ("Claim your demesne"): agent (or none), privacy, light or dark.
- **Agents** app with a kill switch, **Ledger** app, heraldic agent badges,
  dock pins and shortcuts (Super+A, Super+Shift+A, Super+Shift+L).
- First boot creates your account with COSMIC Initial Setup (screen reader off
  by default); no baked-in passwords.

### Platform
- Fedora 45, COSMIC 1.12, mkosi images, `demesne-release` replacing
  fedora-release, package repository on GitHub Pages and `demesne update`.
- Mac development: GPU-accelerated UTM VM, VM snapshots, shared folder,
  headless test harness. Native Apple Silicon edition parked (PR #3).

## 0.1 "Freehold"

First bootable image: Fedora 45 base and COSMIC desktop built with mkosi on an
M3 MacBook Air.
