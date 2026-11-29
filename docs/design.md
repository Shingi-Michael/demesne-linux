# Demesne design

*Your machine. Your estate.*

Demesne is an agent OS that stays yours: agents work for you inside walls you
set, everything they do is written down, and anything can be undone. The look
says the same thing. It borrows from heraldry, the old language of who holds
what, made flat and modern.

## Principles

1. **You hold the land.** The owner decides; agents are tenants with a charter.
   No agent runs, reaches the network or touches a file without a rule that
   allows it, and "no agent at all" is a first-class choice.
2. **Nothing is hidden.** Every agent session is in the Ledger: when it ran,
   what it changed, which hosts it reached or was refused.
3. **Everything can be undone.** Updates and agent sessions are snapshotted.
   Undo is one command or one button, never a recovery procedure.
4. **Local first.** Local models and offline agents are as easy to pick as cloud ones.
5. **Calm, not clever.** Flat colour, plain words, few surfaces. The OS
   should feel like a well-kept house, not a dashboard.

## Palette: tinctures, modernised

| Tincture | Hex | Role |
| --- | --- | --- |
| Sable | `#16181C` | Dark background |
| Parchment | `#F2EBDD` | Light background, text on dark |
| Or | `#C9A247` | Accent on dark (focus, selection, progress) |
| Vert | `#1F5A45` | Accent on light, "safe / allowed" |
| Gules | `#8C2F2B` | Destructive actions, "blocked / refused" |
| Azure | `#1E3557` | Information, links, secondary fields |
| Stone | `#8A8478` | Muted text, lines, disabled |

Rules:

- Flat colour only: no gradients, glows or textures.
- One accent per surface: Or on Sable (dark) or Vert on Parchment (light).
- Gules means "this removes or refuses something". Never use it for decoration.
- Colours come from the theme file; apps don't hard-code hex values.

## Type

- **Wordmark and display:** Cormorant SemiBold, capitals, widely tracked
  (0.32 em). Used for the wordmark and large headings only.
- **Interface:** the COSMIC default (Open Sans / Noto Sans). Body 11 pt, line height 1.4.
- **Mono:** Noto Sans Mono for the terminal, paths, hosts and commands.
- Sentence case everywhere except the wordmark.

## Spacing and shape

- 4 px base grid: 4, 8, 12, 16, 24, 32, 48.
- Corner radius: 8 px for controls, 12 px for cards and windows. The mark's
  tile uses ~11% of its width.
- Lines are 1 px Stone at 30–40% opacity. No drop shadows inside apps.

## Iconography

- **The mark:** a rounded tile divided per chevron, with a Parchment chief, a Vert
  base, an Or chevron and an Or lozenge. It reads as a roof, an estate. Used as
  the OS logo, the boot splash, and small in a wallpaper corner. No shields,
  crowns, swords or lions.
- **Agent badges:** each agent gets a simple heraldic badge, a tincture plus
  one charge (e.g. Claude: Or field, Sable pale; Codex: Azure, Parchment bend;
  opencode: Vert, Or chevronel; local model: Sable, Parchment roundel). They're
  used in the Agents app and the Ledger so you can tell agents apart at a glance.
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
| Welcome ("Claim your demesne") | Runs once after first login. Choose agents (None is first), privacy defaults and light or dark. |
| Agents app + panel launcher | See running agent sessions and what their charters allow; pause or stop them; Super+A opens your default agent. |
| Ledger | Timeline of agent sessions: files changed, hosts allowed or blocked, with an Undo per session. |
| `demesne` CLI | Everything above from a terminal: `demesne agent`, `charter`, `undo`, `ledger`, `theme`, `model`, `update`. |

## Themes

A theme is one data file, `/usr/share/demesne/themes/<name>/theme.toml`, with
its wallpaper next to it. It holds colours for the interface and terminal,
light or dark mode, the wallpaper file and the boot splash name.
`demesne theme set <name>` applies it to COSMIC (accent, background, mode,
wallpaper) and the terminal. Run with sudo, it also sets the boot splash.
Themes can't run code. Shipped: `heraldic-dark` (default) and `heraldic-light`.

Brand assets (mark, wordmark, wallpapers, splash images) are generated from
the palette by `branding/generate.py`. See `branding/palette.md`.
