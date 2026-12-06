# Demesne design

*Your machine, your rules.*

Demesne is an agent OS that stays yours: agents work for you inside walls you
set, everything they do is written down, and anything can be undone. The OS
wears the same look as the Demesne app ([demesne-cli](https://github.com/Shingi-Michael/demesne-cli)):
the release is **Milky Way**, so the desktop is the black of space, starlight
text and a cool blue for what you press.

## Principles

1. **You hold the controls.** The owner decides; agents get a charter. No agent
   runs, reaches the network or touches a file without a rule that allows it,
   and "no agent at all" is a first-class choice.
2. **Nothing is hidden.** Every agent session is in the Ledger: when it ran,
   what it changed, which hosts it reached or was refused.
3. **Everything can be undone.** Updates and agent sessions are snapshotted.
   Undo is one command or one button, never a recovery procedure.
4. **Local first.** Local models and offline agents are as easy to pick as cloud ones.
5. **Minimal surface.** Fold a new fact into an existing row, chip or tooltip
   before adding anything new. No extra menus or side panels.

## Palette: Milky Way

The values are the Demesne app's own (`packages/brand/src/theme.ts` in
demesne-cli), so the app and the OS match exactly.

| Name | Night | Dawn | Role |
| --- | --- | --- | --- |
| Ink | `#08090D` | `#F7F7FC` | Background: desktop, login, boot |
| Surface | `#0E1016` | `#EFF0F7` | Windows, panels |
| Raised | `#181B23` | `#E3E5F0` | Cards, hover, the dock |
| Rule | `#1F2330` | `#CDD1E0` | Hairline dividers and borders |
| Paper | `#DCDEE2` | `#24283A` | Text |
| Secondary | `#B3B7BD` | `#4A4F63` | Quieter text |
| Muted | `#80858C` | `#565D75` | Labels, timestamps |
| Electric | `#8FB0FB` | `#3054C0` | **The accent**: what you press, focus, selection |
| Thinking | `#E7B96A` | `#855400` | An agent is thinking or working |
| Citron | `#71C994` | `#166A3F` | Allowed, running |
| Signal | `#EF8B8B` | `#B3302A` | Blocked, stop, remove |

Graphite is a third, neutral dark theme: the same blue, amber, green and red
over greys with no blue in them (Ink `#181818`, Surface `#1F1F1F`, Raised
`#2A2A2A`, Rule `#333333`, Paper `#E6E6E6`, Secondary `#B4B4B4`, Muted
`#949494`). Its wallpaper is the flat Ink.

Rules:

- Blue stays the accent. Pink only ever marks "where you are"; never use it in place of blue.
- Amber means an agent is busy. Red means something was refused or will be removed.
- Colours come from the theme file; apps don't hard-code hex values.

## Type

- **Interface:** Inter (`rsms-inter-fonts`), sentence case everywhere.
  Headings 600, body 400.
- **Mono:** JetBrains Mono (or Noto Sans Mono) for the terminal, paths, hosts and commands.
- The wordmark is "Demesne" in Inter SemiBold with "Milky Way" beneath it.

## Shape and layout

- Rounded corners: 10 to 12 px for windows and boxes, pills for small buttons.
- **Lists always have demarcation:** rows with hairline dividers inside one rounded box.
- **Text never sits on top of a drawing.** Artwork gets its own band (login,
  welcome); words go below it on the plain background.
- Things line up: shared edges and symmetry first, off-centre only on purpose.
- Lines are 1 px in Rule. Shadows only under floating windows.

## Iconography and art

- **The mark:** a lowercase d whose full stop is the release's sign. For Milky
  Way the full stop is a blue ringed planet. On an app-icon tile it sits on Ink
  with a faint edge. Small sizes keep the d and the planet.
- **Art:** the app's Milky Way night (a dark planet's lit edge under the soft
  band of the Milky Way) and dawn images. Drawn starfields with small sparkle
  stars. No spiral galaxies, no photos.
- **Agent badges:** each agent is a small planet in a role colour on a raised
  tile (Claude amber, Codex blue, opencode green, a local model starlight with a ring).
- **Interface icons:** the COSMIC symbolic set. Don't mix in other styles.

## Voice

- Plain, short and calm. Say what happened and what the person can do next.
- Use the estate vocabulary sparingly, for names (Keep, Charter, Ledger,
  Steward), never as jargon in messages.
  - Good: "Claude changed 3 files. Undo?"
  - Bad: "The tenant has altered three holdings."
- Never blame the person. Never use alarm words unless something is really wrong.

## Surfaces

| Surface | What it's for |
| --- | --- |
| Welcome ("Welcome to your Demesne") | Runs once after first login. Choose agents (None is first), privacy defaults and night or dawn. |
| Agents app + panel launcher | See running agent sessions and what their charters allow; pause or stop them; Super+Shift+D opens your default agent (Super+A is the app library). Since 2026-12-03 the app is hidden from the dock and app list: setting agents up is Settings > Agents & trust, watching them is the Activity sheet, and Super+Shift+D is gone. |
| Ledger | Timeline of agent sessions: files changed, hosts allowed or blocked, with an Undo per session. |
| `demesne` CLI | Everything above from a terminal: `demesne agent`, `charter`, `undo`, `ledger`, `theme`, `model`, `update`. |

## The desktop, surface by surface

| Surface | Look |
| --- | --- |
| Boot splash | The black of space, a few stars that twinkle, the lit edge of a dark planet rising at the bottom; the mark, "Demesne" and "Milky Way" in the middle over a hairline progress line. Disk unlock is a glass pill with a dot per character. |
| Login and lock | The wallpaper as a band across the top, "Welcome back" and the password box below (patched cosmic-greeter). |
| Top bar | One slim strip of translucent ink that COSMIC blurs. Left: the app library (a constellation of nine stars, the middle one blue) and the workspaces. Middle: "Monday · 6:59 PM". Right: tray, sound, Bluetooth, network, battery, notifications, power. |
| App library | One glass sheet under the top bar, 700 px wide with 24 px corners ("Ask or open", patched cosmic-app-library). A field that opens an app or asks Demesne; "Pinned" (the dock's apps, icons over names); "All apps" A to Z in three columns inside one hairline box. Typing turns it into rows; a sentence, or nothing that matches, makes "Ask Demesne" the first row with the composer's folder and model, and Enter sends it to the composer. Since 2026-12-03 Super A opens quick search on its list of apps (`demesne-search --apps`) and nothing opens this sheet by default. |
| Workspaces overview | The sky map (patched cosmic-workspaces): workspaces always in a row of rounded thumbnails under the top bar (thin blue ring on the current one), windows spread out over the desktop dimmed to 55% and blurred, plain icon + semibold titles. A glass shelf where the dock was lists agents from the engine; an ask is one slim 44 px pill above it (planet, who, what, Deny, Allow; Enter allows). |
| Agent ask | One look everywhere: the slim pill (design/ask). Neutral glass, one line: planet, agent name, "wants to …", Deny as text, Allow as a blue pill. The reason and "Always allow" open from the name. Amber only marks that something waits (middle island, a 1 px hairline on the asking window, "Waiting for you"). |
| Dock | The glass capsule: the d mark (the composer), app icons, agents as planets. |
| Composer | Glass over anything on Super; one pill at the top right only when something needs you. |
| Notifications | Cards like the composer's (patched cosmic-notifications): 340 px, 12 px corners, the app on a header row over a hairline, the summary in semibold. Top right, under the bar. |
| Settings | Milky Way Night, Dawn and Graphite are theme bundles in Appearance, with their wallpapers. Corners 10 to 12 px, a quiet 1 px focus outline instead of a thick accent one. |
| Files | Demesne folders (night-blue with a hairline rim, a blue line glyph for special folders) and file types (a dark page, a glyph in the type's colour, a short label). |
| Terminal | Milky Way colours and JetBrains Mono 13 by default. |
| Icons | Plain, familiar app icons: a rounded square (14 px corners at 64) in the app's own colour, lit softly from the top, with a simple white drawing; Text Editor and Calendar are white with a dark drawing. Blue folders with white glyphs, white file pages with a coloured glyph. All from `branding/icons.py`. Interface icons stay COSMIC's symbolic set. |

Previews of each are in the project's `design/` folder.

## Themes

A theme is one data file, `/usr/share/demesne/themes/<name>/theme.toml`, with
its wallpaper next to it. It holds colours for the interface and terminal,
light or dark mode, the wallpaper file and the boot splash name.
`demesne theme set <name>` applies it to COSMIC (accent, background, mode,
wallpaper) and the terminal. Run with sudo, it also sets the boot splash.
Themes can't run code. Shipped: `milky-way-night` (default), `milky-way-dawn`
and `graphite` (the 0.2 names `heraldic-dark` and `heraldic-light` still work).
Demesne's own windows (composer, search, Point, Monitor) are written in Night's
colours; a dark theme's `[shell]` table swaps them for its own
(`demesne_theme.py`), whether it was picked with `demesne theme set` or in
Settings > Appearance.

Brand assets (mark, wordmark, wallpapers, splash images, badges) are generated
by `branding/generate.py`. See `branding/palette.md`.
