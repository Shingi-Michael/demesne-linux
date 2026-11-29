# Demesne palette: modern heraldic

Heraldic tinctures, modernised. Flat colour only: no gradients, textures or glow.
`generate.py` uses these exact values.

| Tincture | Role | Hex |
| --- | --- | --- |
| Vert | Primary green; light-mode accent | `#1F5A45` |
| Gules | Oxblood; warnings, destructive actions | `#8C2F2B` |
| Azure | Ink blue; secondary fields | `#1E3557` |
| Or | Gold accent; dark-mode accent, the chevron | `#C9A247` |
| Parchment | Light background | `#F2EBDD` |
| Sable | Dark background | `#16181C` |
| Stone | Muted text, lines | `#8A8478` |

## Mark

A rounded square tile divided per chevron: Parchment above, Vert below, the
chevron band in Or (about 9% of the tile wide) with its apex 35% from the top,
and a small Or lozenge centred above the apex. It reads as a roof, an estate.
No shields, crowns, swords or lions.

- `mark.svg`: full colour. `mark-mono-white.svg`, `mark-mono-black.svg`: one
  colour, with the band and lozenge cut out.
- `png/mark-{16,32,48,64,128,256,512}.png`

## Wordmark

"DEMESNE" in capitals, widely tracked, set in Cormorant SemiBold (SIL OFL 1.1,
Fedora package `catharsis-cormorant-fonts`) and outlined to paths, so the SVGs
need no font. `lockup.svg` (on light) and `lockup-dark.svg` (on dark) put the
mark beside the wordmark.

## Wallpapers

`wallpapers/demesne-dark` (Sable, Azure per bend sinister, Vert per chevron) and
`wallpapers/demesne-light` (Parchment, Stone, Vert), 3840x2160, each with one
thin Or line and the mark small in the lower-left corner.

Regenerate everything with `python3 branding/generate.py` in the builder VM.
