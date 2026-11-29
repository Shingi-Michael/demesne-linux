#!/usr/bin/env python3
"""Generate Demesne's brand assets from the palette: mark, wordmark, lockups,
wallpapers and Plymouth images. Run in the builder VM (needs python3-fonttools,
librsvg2-tools, libjxl-utils and catharsis-cormorant-fonts):

    python3 /Users/shingi-mk/Projects/demesne/branding/generate.py

Everything is flat geometry: no gradients, no textures.
"""
import pathlib
import subprocess

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

HERE = pathlib.Path(__file__).resolve().parent
PNG = HERE / "png"
WALL = HERE / "wallpapers"
PLY = HERE / "plymouth"
FONT = "/usr/share/fonts/catharsis-cormorant-fonts/Cormorant-SemiBold.otf"

# Heraldic tinctures, modernised. Keep in sync with palette.md.
VERT = "#1F5A45"
GULES = "#8C2F2B"
AZURE = "#1E3557"
OR = "#C9A247"
PARCHMENT = "#F2EBDD"
SABLE = "#16181C"
STONE = "#8A8478"

# ---------------------------------------------------------------- mark
# 512 x 512 tile, slightly rounded. Per chevron: apex 35% from the top, Or band
# ~9% of the tile wide (measured across the band), Vert below, Parchment above,
# an Or lozenge centred in the parchment above the apex.
T = 512
RADIUS = 56
APEX_Y = 0.35 * T
BAND = 0.09 * T * 2 ** 0.5  # vertical thickness of a 45-degree band 9% wide
LOZ_CY = APEX_Y * 0.5
LOZ_W, LOZ_H = 0.13 * T, 0.18 * T


def _band():
    a = APEX_Y
    b = a + BAND
    return f"0,{a + T / 2} {T / 2},{a} {T},{a + T / 2} {T},{b + T / 2} {T / 2},{b} 0,{b + T / 2}"


def _below():
    b = APEX_Y + BAND
    return f"0,{b + T / 2} {T / 2},{b} {T},{b + T / 2} {T},{T} 0,{T}"


def _lozenge():
    cx, cy, w, h = T / 2, LOZ_CY, LOZ_W / 2, LOZ_H / 2
    return f"{cx},{cy - h} {cx + w},{cy} {cx},{cy + h} {cx - w},{cy}"


def mark_group(prefix="m"):
    """Full-colour mark as an SVG fragment in a 512x512 box."""
    return f"""<clipPath id="{prefix}-tile"><rect width="{T}" height="{T}" rx="{RADIUS}"/></clipPath>
<g clip-path="url(#{prefix}-tile)">
  <rect width="{T}" height="{T}" fill="{PARCHMENT}"/>
  <polygon points="{_below()}" fill="{VERT}"/>
  <polygon points="{_band()}" fill="{OR}"/>
  <polygon points="{_lozenge()}" fill="{OR}"/>
</g>"""


def mark_mono_group(color, prefix="mm"):
    """One-colour mark: the tile, with the chevron band and lozenge cut out."""
    return f"""<mask id="{prefix}-cut">
  <rect width="{T}" height="{T}" rx="{RADIUS}" fill="#fff"/>
  <polygon points="{_band()}" fill="#000"/>
  <polygon points="{_lozenge()}" fill="#000"/>
</mask>
<rect width="{T}" height="{T}" rx="{RADIUS}" fill="{color}" mask="url(#{prefix}-cut)"/>"""


def svg(w, h, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}">\n{body}\n</svg>\n')


# ------------------------------------------------------------ wordmark
def wordmark_path(text="DEMESNE", tracking=0.32):
    """Return (path_d, width, cap_height) in font units, outlined (no font needed)."""
    font = TTFont(FONT)
    gs = font.getGlyphSet()
    cmap = font.getBestCmap()
    upm = font["head"].unitsPerEm
    cap = font["OS/2"].sCapHeight or 0.7 * upm
    x = 0
    parts = []
    for i, ch in enumerate(text):
        name = cmap[ord(ch)]
        pen = SVGPathPen(gs)
        # flip y: font units are y-up, SVG is y-down; baseline at y = cap
        gs[name].draw(TransformPen(pen, (1, 0, 0, -1, x, cap)))
        parts.append(pen.getCommands())
        x += gs[name].width
        if i < len(text) - 1:
            x += tracking * upm
    return " ".join(parts), x, cap


def wordmark_svg(color, height=120):
    d, w, cap = wordmark_path()
    s = height / cap
    return svg(round(w * s), height,
               f'<path d="{d}" fill="{color}" transform="scale({s:.6f})"/>')


def lockup_svg(text_color, mono=None, height=160):
    d, w, cap = wordmark_path()
    cap_h = height * 0.42
    s = cap_h / cap
    gap = height * 0.36
    text_w = w * s
    total = height + gap + text_w
    mark = mark_mono_group(mono) if mono else mark_group()
    return svg(round(total), height, f"""<g transform="scale({height / T:.6f})">{mark}</g>
<path d="{d}" fill="{text_color}" transform="translate({height + gap:.2f} {(height - cap_h) / 2:.2f}) scale({s:.6f})"/>""")


# ----------------------------------------------------------- wallpapers
W, H = 3840, 2160


def wallpaper_svg(dark):
    if dark:
        base, bend, chev, mark_opacity = SABLE, AZURE, VERT, 0.30
    else:
        base, bend, chev, mark_opacity = PARCHMENT, STONE, VERT, 0.35
    # Per bend sinister: the field right of a line from low-left to top-right.
    bend_pts = f"1350,{H} {W},180 {W},{H}"
    # Per chevron, overlapping it: a broad chevron rising from the base.
    ax, ay = 2480, 1180
    half = 1900
    left, right = ax - half, ax + half
    chev_pts = f"{left},{H + 400} {ax},{ay} {right},{H + 400}"
    # One thin Or line, parallel to the chevron's top edge, a little above it.
    off = 70
    line = f"M{left},{H + 400 - off} L{ax},{ay - off} L{right},{H + 400 - off}"
    m = 150  # mark size, bottom-left corner
    mark = mark_group("w") if not dark else mark_mono_group(PARCHMENT, "wm")
    return svg(W, H, f"""<rect width="{W}" height="{H}" fill="{base}"/>
<polygon points="{bend_pts}" fill="{bend}"/>
<polygon points="{chev_pts}" fill="{chev}"/>
<path d="{line}" fill="none" stroke="{OR}" stroke-width="7"/>
<g transform="translate(150 {H - 150 - m}) scale({m / T:.6f})" opacity="{mark_opacity}">{mark}</g>""")


# ---------------------------------------------------------- agent badges
# Each agent gets a tile in one tincture with one simple charge, so agents can
# be told apart at a glance in the Agents app and the Ledger.
BADGES = {
    "claude":   (OR, "pale", SABLE),        # Or, a pale Sable
    "codex":    (AZURE, "bend", PARCHMENT),  # Azure, a bend Parchment
    "opencode": (VERT, "chevron", OR),       # Vert, a chevronel Or
    "local":    (SABLE, "roundel", PARCHMENT),  # Sable, a roundel Parchment
    "default":  (STONE, "fess", PARCHMENT),  # Stone, a fess Parchment (any other agent)
}


def badge_svg(field, charge, color):
    s = 128
    shapes = {
        "pale": f'<rect x="{s*0.38}" y="0" width="{s*0.24}" height="{s}" fill="{color}"/>',
        "bend": f'<polygon points="0,{s*0.22} {s*0.22},0 {s},{s*0.78} {s*0.78},{s}" fill="{color}"/>',
        "chevron": f'<polygon points="0,{s*0.80} {s/2},{s*0.36} {s},{s*0.80} {s},{s*0.98} {s/2},{s*0.54} 0,{s*0.98}" fill="{color}"/>',
        "roundel": f'<circle cx="{s/2}" cy="{s/2}" r="{s*0.24}" fill="{color}"/>',
        "fess": f'<rect x="0" y="{s*0.38}" width="{s}" height="{s*0.24}" fill="{color}"/>',
    }
    return svg(s, s, f"""<clipPath id="b"><rect width="{s}" height="{s}" rx="{s*0.22}"/></clipPath>
<g clip-path="url(#b)"><rect width="{s}" height="{s}" fill="{field}"/>{shapes[charge]}</g>""")


# --------------------------------------------------------------- plymouth
def plymouth_assets():
    PLY.mkdir(exist_ok=True)
    (PLY / "mark.svg").write_text(svg(T, T, mark_group()))
    render(PLY / "mark.svg", PLY / "mark.png", 160, 160)
    (PLY / "bar.svg").write_text(svg(8, 8, f'<rect width="8" height="8" fill="{OR}"/>'))
    render(PLY / "bar.svg", PLY / "bar.png", 8, 8)
    (PLY / "bar-vert.svg").write_text(svg(8, 8, f'<rect width="8" height="8" fill="{VERT}"/>'))
    render(PLY / "bar-vert.svg", PLY / "bar-vert.png", 8, 8)
    (PLY / "track.svg").write_text(svg(8, 8, f'<rect width="8" height="8" fill="{STONE}" opacity="0.35"/>'))
    render(PLY / "track.svg", PLY / "track.png", 8, 8)
    for f in ("mark.svg", "bar.svg", "bar-vert.svg", "track.svg"):
        (PLY / f).unlink()


def render(src, dst, w, h):
    subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(h), "-o", str(dst), str(src)], check=True)


def main():
    PNG.mkdir(exist_ok=True)
    WALL.mkdir(exist_ok=True)

    (HERE / "mark.svg").write_text(svg(T, T, mark_group()))
    (HERE / "mark-mono-white.svg").write_text(svg(T, T, mark_mono_group("#FFFFFF")))
    (HERE / "mark-mono-black.svg").write_text(svg(T, T, mark_mono_group("#000000")))
    for size in (16, 32, 48, 64, 128, 256, 512):
        render(HERE / "mark.svg", PNG / f"mark-{size}.png", size, size)
    for v in ("white", "black"):
        render(HERE / f"mark-mono-{v}.svg", PNG / f"mark-mono-{v}-256.png", 256, 256)

    (HERE / "wordmark.svg").write_text(wordmark_svg(SABLE))
    (HERE / "wordmark-light.svg").write_text(wordmark_svg(PARCHMENT))
    (HERE / "lockup.svg").write_text(lockup_svg(SABLE))            # on light backgrounds
    (HERE / "lockup-dark.svg").write_text(lockup_svg(PARCHMENT))   # on dark backgrounds
    subprocess.run(["rsvg-convert", "-h", "160", "-o", str(PNG / "lockup.png"), str(HERE / "lockup.svg")], check=True)
    subprocess.run(["rsvg-convert", "-h", "160", "-o", str(PNG / "lockup-dark.png"), str(HERE / "lockup-dark.svg")], check=True)

    for name, dark in (("demesne-dark", True), ("demesne-light", False)):
        (WALL / f"{name}.svg").write_text(wallpaper_svg(dark))
        render(WALL / f"{name}.svg", WALL / f"{name}.png", W, H)
        # COSMIC's default wallpaper paths are .jxl (lossless; needs libjxl-utils).
        subprocess.run(["cjxl", "-q", "100", "--quiet", str(WALL / f"{name}.png"), str(WALL / f"{name}.jxl")], check=True)

    plymouth_assets()

    bdir = HERE / "badges"
    bdir.mkdir(exist_ok=True)
    for name, (field, charge, color) in BADGES.items():
        (bdir / f"{name}.svg").write_text(badge_svg(field, charge, color))
        render(bdir / f"{name}.svg", bdir / f"{name}-64.png", 64, 64)
    print("generated into", HERE)


if __name__ == "__main__":
    main()
