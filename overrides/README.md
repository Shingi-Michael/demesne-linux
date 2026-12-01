# Patched Fedora packages

Demesne normally uses Fedora's packages unchanged. When one needs a small fix,
its patch lives here, one folder per package, and `scripts/build-overrides.sh`
rebuilds the current Fedora source RPM with the patch applied into
`mkosi.packages/` (release suffix `.demesne1`, so it wins over Fedora's build
until Fedora ships a newer release; then rebuild). When a package's patches
change, bump the number in `overrides/<package>/RELEASE` (`.demesne2`, …) so
installed systems pick up the new build.

| Package | Patch | Why |
| --- | --- | --- |
| cosmic-initial-setup | `0001-screen-reader-off-by-default.patch` | Upstream turns the screen reader on when first boot starts; Demesne leaves it off (still one toggle away). |
| cosmic-greeter | `0001-demesne-milky-way-login.patch` | The sign-in screen as part of the desktop: the wallpaper's blurred copy (`<name>-blur.png` beside it, when the theme ships one) under the overview's veil, the Islands top bar (d mark, date and time, status), one glass sheet with your planet, "Welcome back, <name>", the date and a pill password field, and a glass shelf in the dock's spot with session, on-screen keyboard, accessibility and power. Adds `src/demesne.rs`, the glass pieces both screens share. |
| cosmic-greeter | `0002-demesne-milky-way-lock.patch` | The lock screen in the same layout: lock icon, date and time in the middle island, "Locked since <time>" in the sheet, and your running agents on the shelf (asked from the Demesne engine every 4 s). An agent's ask shows as the slim ask pill in the sheet and an amber middle island, without the command and without Allow until you unlock. |
| cosmic-app-library | `0001-demesne-ask-or-open.patch` | The app library as one glass sheet under the top bar ("Ask or open"): a field that opens apps or asks Demesne, the dock's pinned apps, every app A to Z in a hairline box (no folders), results as rows, and an "Ask Demesne" row that hands the text to `demesne-composer --ask`. Written against COSMIC epoch-1.12.0. |
| cosmic-workspaces | `0001-demesne-sky-map.patch` | The workspaces overview as a sky map: workspaces in a row under the top bar, windows over a dimmed, blurred desktop with plain titles, and a glass agents shelf from the Demesne engine where the dock was, with the slim ask pill (Deny / Allow) above it. Written against COSMIC epoch-1.12.0. |
| cosmic-notifications | `0001-demesne-milky-way-cards.patch` | Notifications as Demesne cards, like the composer's: 340 px wide with 12 px corners, the app on a header row over a hairline, then the summary in semibold over the body. |
| cosmic-files | `0001-demesne-who-touched-it.patch` | Files knows who touched what (design/files, direction A): no side panel (places are chips under the header), a "Changed by" column ("You", or the agent with an accent edge on the row and Undo for that file), and a strip above the list while an agent works in the folder (Pause) or after it changed files there (Review, Undo all). Reads `demesne ledger --tsv` and `demesne agent ps --tsv`; stays plain COSMIC Files without them. Written against COSMIC epoch-1.12.0. |
| cosmic-edit | `0001-demesne-agent-lines.patch` | The Text Editor knows which lines an agent wrote: a blue number, bar and wash in the gutter (from `demesne undo <session> --diff`), a strip above the text with Pause while the agent works or Review and Undo after, and "Ask about this" for selected text (`demesne-composer --ask`). Written against COSMIC epoch-1.12.0. |
| cosmic-store | `0001-demesne-quiet-rows.patch` | The Store as quiet rows: no side panel, its pages as chips (Discover, categories, Installed apps, Updates with a count), and every grid as one column of rows in one rounded box with hairlines, buttons on the right. Written against COSMIC epoch-1.12.0. |
| cosmic-osd | `0001-demesne-power-menu.patch` | The power menu as a row of five (design/power, direction B): Lock, Sleep, Log out, Restart and Shut down as round glass buttons on the blurred desktop, opened by `cosmic-osd log-out/restart/shutdown/power-menu` (the power key and the panel's power applet) with that choice selected. When agents in the Demesne engine are working, the slim pill offers "Pause and restart" (cancels their turns, notes them in `~/.local/state/demesne/resume-after-restart`, and cosmic-osd carries them on after the next sign-in) or "Restart when done" (a pill under the top bar polls the engine and acts when they finish, with Cancel); the agents shelf sits in the dock's spot. No 60-second countdown. Written against COSMIC epoch-1.12.0. |
| cosmic-term | `0001-demesne-click-quiet-line.patch` | The shell's quiet line under a command (Ask why, Show diff, Undo; see `packaging/demesne-themes/demesne-prompt.sh`) is printed as `demesne-term:` OSC 8 links; those open on a plain click with a pointer cursor. Every other link still needs Ctrl, as upstream. Written against COSMIC epoch-1.12.0. |
| cosmic-osd | `0002-demesne-volume-island.patch` | Volume, mute, mic, brightness and keyboard-light pop-ups as the top bar's right island growing to the left (design/osd, direction A): a 40 px glass capsule anchored top right over the island with the icon, a thin level and the number ("Muted" when muted); airplane mode, touchpad, display mode and keyboard layout show the icon and a few words. 1.5 s instead of 3. Touches only `osd_indicator.rs` plus two small hunks in `app.rs` (`handle_overlap`: keep the island margin and full rounding). Written against COSMIC epoch-1.12.0. |
| cosmic-comp | `0001-demesne-agent-window-light.patch` | The window an agent is working in carries the composer's light: when a turn starts, the focused window is marked; a line of blue light laps along its title bar every 3.2 s while the agent works, and it gets a quiet amber hairline while it waits on you (the ask itself is the slim pill on its bottom edge). Reads `$XDG_RUNTIME_DIR/demesne/agent` (`working`, `asking`, `idle`), written by the composer. |

Only the desktop image uses these, so the base-image CI does not build them;
`.github/workflows/overrides.yml` builds them on pull requests that touch this
folder, and `publish-rpms.yml` builds and publishes them from main.
Building a Rust package takes a while; run it in the builder VM:

    limactl shell demesne-builder bash /Users/shingi-mk/Projects/demesne/scripts/build-overrides.sh
