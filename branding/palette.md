# Demesne palette: Milky Way

The Demesne app's own Milky Way palette (demesne-cli `packages/brand/src/theme.ts`),
so the OS and the app match. `generate.py` and the theme files use these exact values.

| Name | Night | Dawn | Role |
| --- | --- | --- | --- |
| Ink | `#08090D` | `#F7F7FC` | Background: the black of space |
| Surface | `#0E1016` | `#EFF0F7` | Windows, panels |
| Raised | `#181B23` | `#E3E5F0` | Cards, hover, dock |
| Rule | `#1F2330` | `#CDD1E0` | Hairlines |
| Paper | `#DCDEE2` | `#24283A` | Text (starlight) |
| Secondary | `#B3B7BD` | `#4A4F63` | Quieter text |
| Muted | `#80858C` | `#565D75` | Labels |
| Electric | `#8FB0FB` | `#3054C0` | The accent |
| Electric bright | `#A9C4FF` | `#2A4AAB` | The planet in the mark, hover |
| Thinking | `#E7B96A` | `#855400` | An agent is working |
| Citron | `#71C994` | `#166A3F` | Allowed |
| Signal | `#EF8B8B` | `#B3302A` | Refused, destructive |

## Mark

A lowercase d whose full stop is the release's sign; for Milky Way, a ringed
planet in Electric bright, tilted 20 degrees, its ring passing behind the
planet at the top and in front at the bottom. Drawn on a 100-unit square
exactly as the app draws it (circle r15 at 43,59 with a 9-unit stroke, stem
from y24 to y74 at x58, planet r7.2 at 80,66.5).

- `mark.svg`: the app icon (the mark on a rounded Ink tile with a faint edge).
- `mark-mono-white.svg`, `mark-mono-black.svg`: one colour, no tile.
- `png/mark-{16,32,48,64,128,256,512}.png`

## Wordmark and lockups

"Demesne" in Inter SemiBold, with "Milky Way" in Inter Regular beneath it in
the lockups, outlined to paths so no font is needed.
`lockup.svg` / `wordmark.svg` are for light backgrounds, `lockup-dark.svg` /
`wordmark-light.svg` for dark ones.

## Wallpapers

`wallpapers/demesne-dark.*` (Night), `demesne-dusk.*` (Dusk) and
`demesne-light.*` (Dawn): the planet edge from orbit, drawn in code by
`wallpaper_art.py` (numpy + Pillow, no photos), 2880x1800. A huge planet curves
across the lower third with one thin line of light along its rim and open sky
above, so the bar and windows sit on quiet colour. Night is the black of space
with a blue rim, Dusk a deep blue sky with a warm rim, Dawn a pale sky with the
sun rising on the right. PNG for the greeter, JPEG XL for COSMIC's paths.

## Badges

Each agent is a small planet in a role colour on a Raised tile: Claude
Thinking amber, Codex Electric, opencode Citron, a local model Paper with a
ring, any other agent Muted.
