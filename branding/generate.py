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
from PIL import Image, ImageEnhance, ImageFilter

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
# Graphite (neutral dark): its flat wallpaper.
GRAPHITE_INK = "#181818"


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
        # The lock and sign-in screens draw a blurred copy (the greeter can't blur),
        # like the desktop's overview: small, because blur hides the detail anyway.
        soft = im.resize((1280, 800), Image.LANCZOS).filter(ImageFilter.GaussianBlur(16))
        ImageEnhance.Color(soft).enhance(1.1).save(WALL / f"{name}-blur.png", optimize=True)
    # Graphite has no art: one flat colour, and the same for the lock screen.
    Image.new("RGB", (W, H), GRAPHITE_INK).save(WALL / "demesne-graphite.png", optimize=True)
    Image.new("RGB", (1280, 800), GRAPHITE_INK).save(WALL / "demesne-graphite-blur.png", optimize=True)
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
# The script (packaging/demesne-themes/plymouth.script.in) places these layers.


def plymouth_assets():
    """The boot splash is the sign-in screen with nothing on it yet: the same
    softly blurred, darkened wallpaper the lock and sign-in screens draw, the
    mark, and a short line of light. The disk password asks in the same glass
    sheet as sign-in. Everything is an image (no fonts in the initrd)."""
    from PIL import ImageDraw, ImageEnhance, ImageFilter
    PLY.mkdir(exist_ok=True)
    for old in PLY.glob("*.png"):
        old.unlink()
    # As cosmic-greeter draws it: wallpaper-blur.png (1280x800, blur 16, colour
    # 1.1) under its veil, rgba(#05060A, 0.45). Baked in: Plymouth can't blur.
    for name, src in (("backdrop", "demesne-dark"), ("backdrop-dawn", "demesne-light")):
        im = Image.open(WALL / f"{src}.png").convert("RGB").resize((1280, 800), Image.LANCZOS)
        im = ImageEnhance.Color(im.filter(ImageFilter.GaussianBlur(16))).enhance(1.1)
        im = Image.blend(im, Image.new("RGB", im.size, "#05060A"), 0.45)
        im.save(PLY / f"{name}.png", optimize=True)
    render(mark_bare_svg(D_STROKE, ELECTRIC_BRIGHT), PLY / "mark.png", 72, 72)
    Image.new("RGBA", (120, 2), (255, 255, 255, 31)).save(PLY / "track.png")
    sweep = Image.new("RGBA", (40, 2))
    sweep.putdata([(169, 196, 255, int(255 * max(0.0, 1 - abs(x - 19.5) / 20) ** 1.5)) for x in range(40)] * 2)
    sweep.save(PLY / "sweep.png")
    # The sheet's soft shadow (0 18 48, black 45%) is drawn here: cairosvg's blur clips.
    sheet = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=sheet_svg().encode()))).convert("RGBA")
    m = Image.new("L", sheet.size, 0)
    m.paste(255, (SHEET_PAD + 12, SHEET_PAD + 18, SHEET_PAD + SHEET_W - 12, SHEET_PAD + SHEET_H))
    m = m.filter(ImageFilter.GaussianBlur(20)).point(lambda v: int(v * 0.45))
    # Only outside the sheet, as a CSS box-shadow: the glass stays see-through.
    ImageDraw.Draw(m).rounded_rectangle((SHEET_PAD, SHEET_PAD, SHEET_PAD + SHEET_W - 1, SHEET_PAD + SHEET_H - 1), 24, fill=0)
    shadow = Image.new("RGBA", sheet.size, (0, 0, 0, 0))
    shadow.putalpha(m)
    Image.alpha_composite(shadow, sheet).save(PLY / "sheet.png", optimize=True)
    render(svg(8, 8, f'<circle cx="4" cy="4" r="3.5" fill="{STRONG}"/>'), PLY / "bullet.png")


# The disk-password sheet, as the sign-in screen's: 380 wide, glass, a planet
# circle (a disk in it), a title, a line under it and the pill field. PAD is the
# room left round it for its shadow; the script positions dots from these.
SHEET_W, SHEET_H, SHEET_PAD = 380, 208, 48
SHEET_FIELD_Y = 146


def sheet_svg():
    w, h, p = SHEET_W, SHEET_H, SHEET_PAD
    title, tw = outline("Unlock this disk", INTER_SEMIBOLD, 20, -0.02)
    sub, sw = outline("Demesne is encrypted", INTER_REGULAR, 13)
    fy = SHEET_FIELD_Y
    cx = w / 2
    defs = (
        '<linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#424754" stop-opacity="0.62"/>'
        '<stop offset="1" stop-color="#181B24" stop-opacity="0.8"/></linearGradient>'
        '<radialGradient id="av" cx="0.35" cy="0.3" r="0.7">'
        '<stop offset="0" stop-color="#3A4A72"/><stop offset="1" stop-color="#141A2A"/></radialGradient>'
    )
    body = (
        f'<g transform="translate({p} {p})">'
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="23.5" fill="url(#g)" stroke="#FFFFFF" stroke-opacity="0.1"/>'
        f'<path d="M24.5 1.5H{w - 24.5}" stroke="#FFFFFF" stroke-opacity="0.09"/>'
        # planet circle with its ring, a disk drawn in it
        f'<circle cx="{cx}" cy="48" r="26" fill="url(#av)" stroke="#A9C4FF" stroke-opacity="0.35"/>'
        f'<path d="M{cx - 37} 61 A37 7 0 0 0 {cx + 37} 61" fill="none" stroke="#8FB0FB" stroke-opacity="0.5" stroke-width="2" transform="rotate(-14 {cx} 61)"/>'
        f'<g transform="translate({cx - 11} 37) scale(0.9167)" fill="none" stroke="{STRONG}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        f'<rect x="3" y="6" width="18" height="12" rx="3"/><path d="M7 14h.01M11 14h6"/></g>'
        f'<path d="{title}" fill="{STRONG}" transform="translate({cx - tw / 2:.1f} 106)"/>'
        f'<path d="{sub}" fill="{MUTED}" transform="translate({cx - sw / 2:.1f} 128)"/>'
        # the field: pill, blue rim with a faint halo, and the go button
        f'<rect x="17" y="{fy - 3}" width="{w - 34}" height="50" rx="25" fill="none" stroke="#8FB0FB" stroke-opacity="0.12" stroke-width="3"/>'
        f'<rect x="20.5" y="{fy + 0.5}" width="{w - 41}" height="43" rx="21.5" fill="#000" fill-opacity="0.38" stroke="#8FB0FB" stroke-opacity="0.6"/>'
        f'<circle cx="{w - 20 - 22}" cy="{fy + 22}" r="17" fill="{ELECTRIC}"/>'
        f'<g transform="translate({w - 42 - 8} {fy + 14}) scale(0.6667)" fill="none" stroke="#0B1020" stroke-width="3.3" stroke-linecap="round" stroke-linejoin="round">'
        f'<path d="M5 12h14M13 6l6 6-6 6"/></g>'
        '</g>'
    )
    return svg(w + 2 * p, h + 2 * p, body, defs)


def render(svg_text, dst, w=None, h=None):
    cairosvg.svg2png(bytestring=svg_text.encode(), write_to=str(dst), output_width=w, output_height=h)


def main():
    import sys
    if sys.argv[1:] == ["--plymouth"]:
        plymouth_assets()
        return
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
