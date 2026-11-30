#!/usr/bin/env python3
"""Generate Demesne's brand assets for the Milky Way release: mark, wordmark,
lockups, wallpapers, Plymouth images and agent badges.

The look is the Demesne app's own (github.com/Shingi-Michael/demesne-cli):
the black of space, starlight text, a cool blue for what you press, and the
"d." mark whose full stop is this release's sign, a ringed planet.

Needs python3-fonttools, python3-cairosvg, python3-pillow and a JPEG XL encoder
(cjxl from libjxl-utils, or the pillow-jxl-plugin), plus Inter (rsms-inter-fonts):

    python3 branding/generate.py
"""
import glob
import io
import os
import pathlib
import shutil
import subprocess

import cairosvg
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
PNG = HERE / "png"
WALL = HERE / "wallpapers"
PLY = HERE / "plymouth"
SRC = HERE / "source"

# Milky Way, from demesne-cli packages/brand/src/theme.ts. Keep in sync with palette.md.
INK = "#08090D"        # the black of space
SURFACE = "#0E1016"
RAISED = "#181B23"
RULE = "#1F2330"
PAPER = "#DCDEE2"      # starlight text
STRONG = "#E8EBF4"
SECONDARY = "#B3B7BD"
MUTED = "#80858C"
ELECTRIC = "#8FB0FB"   # the accent
ELECTRIC_BRIGHT = "#A9C4FF"
THINKING = "#E7B96A"
CITRON = "#71C994"
SIGNAL = "#EF8B8B"
D_STROKE = "#F2F2F3"   # the d on dark
# Dawn (light) counterparts.
DAWN_INK = "#F7F7FC"
DAWN_TEXT = "#24283A"
DAWN_ELECTRIC = "#3054C0"


def font(*names):
    for n in names:
        hits = glob.glob(f"/usr/share/fonts/**/{n}", recursive=True)
        if hits:
            return hits[0]
    raise SystemExit(f"Inter not found ({names}); install rsms-inter-fonts")


INTER_SEMIBOLD = os.environ.get("INTER_SEMIBOLD") or font("Inter-SemiBold.otf", "Inter-SemiBold.ttf")
INTER_REGULAR = os.environ.get("INTER_REGULAR") or font("Inter-Regular.otf", "Inter-Regular.ttf")


def svg(w, h, body, defs=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n'
            f'<defs>{defs}</defs>\n{body}\n</svg>\n')


# ---------------------------------------------------------------- mark
# On a 100-unit square, exactly as the app draws it: a d whose full stop is a
# ringed planet. The ring passes behind the planet at the top and in front of it
# at the bottom, with a small gap where it crosses.
def planet_defs(p):
    return ""  # kept for call sites; the mark needs no masks (librsvg/cairo draw it the same)


def d_mark(p, d_color, planet_color, gap_color=None):
    """gap_color: the background colour, cut between the planet and the front of its
    ring. On a transparent background the gap is left out."""
    gap = (f'<path d="M-14 0A14 4.4 0 0 0 14 0" fill="none" stroke="{gap_color}" stroke-width="6.4"/>'
           if gap_color else "")
    return (f'<circle cx="43" cy="59" r="15" fill="none" stroke="{d_color}" stroke-width="9"/>'
            f'<path d="M58 24V74" stroke="{d_color}" stroke-width="9" stroke-linecap="round"/>'
            f'<g transform="translate(80 66.5) rotate(-20)">'
            f'<path d="M-14 0A14 4.4 0 0 1 14 0" fill="none" stroke="{planet_color}" stroke-width="2.7" stroke-linecap="round"/>'
            f'<circle r="7.2" fill="{planet_color}"/>{gap}'
            f'<path d="M-14 0A14 4.4 0 0 0 14 0" fill="none" stroke="{planet_color}" stroke-width="2.7" stroke-linecap="round"/>'
            f'</g>')


def mark_tile_svg(size=512):
    """App-icon style: the mark on a rounded ink tile with a faint edge."""
    s = size / 100
    return svg(size, size,
               f'<rect width="{size}" height="{size}" rx="{22 * s:.2f}" fill="{INK}"/>'
               f'<rect x="{0.75 * s / 2:.2f}" y="{0.75 * s / 2:.2f}" width="{size - 0.75 * s:.2f}" '
               f'height="{size - 0.75 * s:.2f}" rx="{21.6 * s:.2f}" fill="none" stroke="#FFFFFF" '
               f'stroke-opacity="0.08" stroke-width="{0.75 * s:.2f}"/>'
               f'<g transform="scale({s:.4f})">{d_mark("t", D_STROKE, ELECTRIC_BRIGHT, INK)}</g>',
               planet_defs("t"))


def mark_bare_svg(d_color, planet_color, size=512):
    s = size / 100
    return svg(size, size, f'<g transform="scale({s:.4f})">{d_mark("b", d_color, planet_color)}</g>',
               planet_defs("b"))


# ------------------------------------------------------------ wordmark
def outline(text, path, size, tracking=0.0):
    """Text outlined to an SVG path (no font needed at runtime). Returns (d, width)."""
    f = TTFont(path)
    gs, cmap, upm = f.getGlyphSet(), f.getBestCmap(), f["head"].unitsPerEm
    s = size / upm
    x, parts = 0, []
    for ch in text:
        name = cmap[ord(ch)]
        pen = SVGPathPen(gs)
        gs[name].draw(TransformPen(pen, (s, 0, 0, -s, x, 0)))
        parts.append(pen.getCommands())
        x += gs[name].width * s + tracking * size
    return " ".join(parts), x


def lockup_svg(text_color, sub_color, d_color, planet_color):
    """The mark, "Demesne", and "Milky Way" beneath, as in the app's README hero."""
    name, nw = outline("Demesne", INTER_SEMIBOLD, 46, -0.02)
    sub, sw = outline("Milky Way", INTER_REGULAR, 15)
    w = round(112 + max(nw, sw) + 8)
    return svg(w, 100,
               f'{d_mark("l", d_color, planet_color)}'
               f'<path d="{name}" fill="{text_color}" transform="translate(112 68)"/>'
               f'<path d="{sub}" fill="{sub_color}" transform="translate(112 92)"/>',
               planet_defs("l"))


def wordmark_svg(color):
    d, w = outline("Demesne", INTER_SEMIBOLD, 96, -0.02)
    return svg(round(w) + 4, 100, f'<path d="{d}" fill="{color}" transform="translate(0 82)"/>')


# ----------------------------------------------------------- wallpapers
# The app's own Milky Way art: night (a dark planet's lit edge under the soft
# band of the Milky Way) and dawn. No spiral galaxies.
W, H = 2880, 1800


def wallpapers():
    for name, src in (("demesne-dark", "milky-way-full-night.jpg"), ("demesne-light", "milky-way-full-dawn.jpg")):
        im = Image.open(SRC / src).convert("RGB").resize((W, H), Image.LANCZOS)
        im.save(WALL / f"{name}.png", optimize=True)
        jxl(WALL / f"{name}.png", WALL / f"{name}.jxl")
    for old in WALL.glob("*.svg"):
        old.unlink()


def jxl(src, dst):
    if shutil.which("cjxl"):
        subprocess.run(["cjxl", "-q", "92", "--quiet", str(src), str(dst)], check=True)
    else:
        import pillow_jxl  # noqa: F401  (pip install pillow-jxl-plugin)
        Image.open(src).save(dst, quality=92)


# ---------------------------------------------------------- agent badges
# Each agent is a small planet in its own colour on a raised tile, the same
# colours the app uses for its roles, so agents can be told apart at a glance.
BADGES = {
    "claude": THINKING,
    "codex": ELECTRIC,
    "opencode": CITRON,
    "local": PAPER,
    "default": MUTED,
}


def badge_svg(color, ringed):
    s = 128
    ring = (f'<ellipse cx="64" cy="64" rx="44" ry="13" transform="rotate(-20 64 64)" fill="none" '
            f'stroke="{color}" stroke-width="5" stroke-opacity="0.75"/>') if ringed else \
           f'<circle cx="64" cy="64" r="38" fill="{color}" fill-opacity="0.16"/>'
    return svg(s, s, f'<rect width="{s}" height="{s}" rx="28" fill="{RAISED}"/>'
                     f'<rect x="1" y="1" width="{s - 2}" height="{s - 2}" rx="27" fill="none" stroke="{RULE}" stroke-width="2"/>'
                     f'{ring}<circle cx="64" cy="64" r="20" fill="{color}"/>')


# --------------------------------------------------------------- plymouth
def plymouth_assets():
    PLY.mkdir(exist_ok=True)
    render(mark_bare_svg(D_STROKE, ELECTRIC_BRIGHT), PLY / "mark.png", 160, 160)
    render(mark_bare_svg(DAWN_TEXT, DAWN_ELECTRIC), PLY / "mark-dawn.png", 160, 160)
    solid(PLY / "bar.png", ELECTRIC)
    solid(PLY / "bar-vert.png", DAWN_ELECTRIC)  # the light theme's bar (name kept for the spec)
    solid(PLY / "track.png", RAISED)


def solid(dst, color):
    Image.new("RGB", (8, 8), color).save(dst)


def render(svg_text, dst, w=None, h=None):
    cairosvg.svg2png(bytestring=svg_text.encode(), write_to=str(dst), output_width=w, output_height=h)


def main():
    for d in (PNG, WALL):
        d.mkdir(exist_ok=True)

    (HERE / "mark.svg").write_text(mark_tile_svg())
    (HERE / "mark-mono-white.svg").write_text(mark_bare_svg("#FFFFFF", "#FFFFFF"))
    (HERE / "mark-mono-black.svg").write_text(mark_bare_svg("#000000", "#000000"))
    for size in (16, 32, 48, 64, 128, 256, 512):
        render((HERE / "mark.svg").read_text(), PNG / f"mark-{size}.png", size, size)
    for v in ("white", "black"):
        render((HERE / f"mark-mono-{v}.svg").read_text(), PNG / f"mark-mono-{v}-256.png", 256, 256)

    (HERE / "wordmark.svg").write_text(wordmark_svg(DAWN_TEXT))       # on light backgrounds
    (HERE / "wordmark-light.svg").write_text(wordmark_svg(STRONG))    # on dark backgrounds
    (HERE / "lockup.svg").write_text(lockup_svg(DAWN_TEXT, "#4A4F63", DAWN_TEXT, DAWN_ELECTRIC))
    (HERE / "lockup-dark.svg").write_text(lockup_svg(STRONG, "#D5DBF0", D_STROKE, ELECTRIC_BRIGHT))
    for n in ("lockup", "lockup-dark"):
        render((HERE / f"{n}.svg").read_text(), PNG / f"{n}.png", None, 160)

    wallpapers()
    plymouth_assets()

    bdir = HERE / "badges"
    bdir.mkdir(exist_ok=True)
    for name, color in BADGES.items():
        text = badge_svg(color, ringed=(name == "local"))
        (bdir / f"{name}.svg").write_text(text)
        render(text, bdir / f"{name}-64.png", 64, 64)
    print("generated into", HERE)


if __name__ == "__main__":
    main()
