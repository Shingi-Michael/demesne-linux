#!/usr/bin/env python3
"""Generate the Demesne icon theme's folder, file-type and app icons.

Writes SVGs into packaging/demesne-themes/icons/Demesne/scalable/:
  places/     folders: night-blue folders with a hairline rim; special folders
              carry a line glyph in electric blue
  mimetypes/  files: a dark page with a folded corner, a glyph in the type's
              colour and, for some, a short label
  apps/       line icons in the dock's style, for the apps that had none

Interface (symbolic) icons stay COSMIC's own, as docs/design.md asks. The
colours are the Milky Way palette (palette.md). No dependencies:

    python3 branding/icons.py
"""
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / "packaging/demesne-themes/icons/Demesne/scalable"

PAPER, STRONG, MUTED = "#DCDEE2", "#E8EBF4", "#80858C"
ELECTRIC, BRIGHT = "#8FB0FB", "#A9C4FF"
AMBER, GREEN, RED, VIOLET, CYAN = "#E7B96A", "#71C994", "#EF8B8B", "#B9A8F8", "#86C9E8"


def svg64(body, defs=""):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">'
            f'<defs>{defs}</defs>{body}</svg>\n')


def glyph(path, color, x=32, y=38, scale=1.0, sw=1.7):
    """A 24-unit line glyph centred at (x, y)."""
    s = scale
    return (f'<g transform="translate({x - 12 * s:.2f} {y - 12 * s:.2f}) scale({s})" fill="none" '
            f'stroke="{color}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round">'
            f'<path d="{path}"/></g>')


# ------------------------------------------------------------------ folders
FOLDER_DEFS = (
    '<linearGradient id="back" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#4A5880"/><stop offset="1" stop-color="#2A3248"/></linearGradient>'
    '<linearGradient id="front" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#2F3A58"/><stop offset="1" stop-color="#1A1F2E"/></linearGradient>')


def folder(g="", dot=False):
    back = ('<path d="M6 14a4 4 0 0 1 4-4h13l5 5h26a4 4 0 0 1 4 4v29H6z" fill="url(#back)" '
            'stroke="#FFFFFF" stroke-opacity="0.10"/>')
    front = ('<rect x="4" y="21" width="56" height="35" rx="5" fill="url(#front)" '
             'stroke="#FFFFFF" stroke-opacity="0.12"/>'
             '<path d="M9 21.6h46" stroke="#FFFFFF" stroke-opacity="0.22"/>')
    star = f'<circle cx="51" cy="49" r="2.2" fill="{BRIGHT}"/>' if dot else ""
    return svg64(back + front + g + star, FOLDER_DEFS)


G = dict(
    documents="M7 3h7l4 4v14H7zM14 3v4h4M10 12h5M10 16h5",
    download="M12 4v11M7.5 11 12 15.5 16.5 11M5 20h14",
    music="M9 18V6l10-2v12M9 18a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0zM19 16a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0z",
    pictures="M4 5h16v14H4zM4 16l4.5-4.5 3.5 3.5 3-3 5 5M9 9.5a1 1 0 1 0 0 .1",
    videos="M4 6h11v12H4zM15 10l5-3v10l-5-3",
    public="M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c3 3.5 3 14.5 0 18M12 3c-3 3.5-3 14.5 0 18",
    templates="M5 4h14v16H5zM5 9h14M10 9v11",
    recent="M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM12 8v4l3 2",
    remote="M4 15a4 4 0 0 1 1-8 6 6 0 0 1 11.5 1.5A3.5 3.5 0 0 1 17 15zM12 18v3M8 21h8",
    home="M4 11l8-7 8 7M6 9.5V20h12V9.5M10 20v-5h4v5",
    desktop="M4 5h16v11H4zM9 20h6M12 16v4",
    bookmarks="M7 3h10v18l-5-4-5 4z",
    work="M4 8h16v11H4zM9 8V5h6v3M4 13h16",
    shared="M8 12a3 3 0 1 0 0 .1M16 6a3 3 0 1 0 0 .1M16 18a3 3 0 1 0 0 .1M10.6 10.7l2.8-3.2M10.6 13.3l2.8 3.2",
    trash="M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13M10 11v6M14 11v6",
    network="M12 3a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5zM5 16a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5zM19 16a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5zM12 8v4M12 12l-5.5 4.5M12 12l5.5 4.5",
    server="M5 4h14v6H5zM5 14h14v6H5zM8 7h.01M8 17h.01",
)

PLACES = {
    "folder": ("", True),
    "folder-documents": ("documents", False),
    "folder-download": ("download", False),
    "folder-music": ("music", False),
    "folder-pictures": ("pictures", False),
    "folder-videos": ("videos", False),
    "folder-publicshare": ("public", False),
    "folder-templates": ("templates", False),
    "folder-recent": ("recent", False),
    "folder-remote": ("remote", False),
    "folder-saved-search": ("recent", False),
    "user-home": ("home", False),
    "user-desktop": ("desktop", False),
    "user-bookmarks": ("bookmarks", False),
    "network-workgroup": ("network", False),
    "network-server": ("server", False),
}


def trash(full):
    """The bin: a dark can with the rim of light; full has a bright paper in it."""
    paper = (f'<path d="M24 14l6-6 8 4-4 6z" fill="{PAPER}" fill-opacity="0.85"/>' if full else "")
    body = ('<path d="M14 18h36l-3.2 36a4 4 0 0 1-4 3.6H21.2a4 4 0 0 1-4-3.6z" fill="url(#front)" '
            'stroke="#FFFFFF" stroke-opacity="0.12"/>'
            '<rect x="10" y="13" width="44" height="6" rx="3" fill="url(#back)" stroke="#FFFFFF" stroke-opacity="0.16"/>'
            f'<path d="M26 27v22M32 27v22M38 27v22" stroke="{ELECTRIC}" stroke-width="2" stroke-linecap="round" stroke-opacity="0.8"/>')
    return svg64(paper + body, FOLDER_DEFS)


# -------------------------------------------------------------------- files
PAGE_DEFS = ('<linearGradient id="page" x1="0" y1="0" x2="0" y2="1">'
             '<stop offset="0" stop-color="#232838"/><stop offset="1" stop-color="#151925"/></linearGradient>')


def page(inner, color=None, label=None):
    sheet = ('<path d="M15 6h23l13 13v35a4 4 0 0 1-4 4H15a4 4 0 0 1-4-4V10a4 4 0 0 1 4-4z" fill="url(#page)" '
             'stroke="#FFFFFF" stroke-opacity="0.12"/>'
             '<path d="M38 6v9a4 4 0 0 0 4 4h9" fill="#2F3750" stroke="#FFFFFF" stroke-opacity="0.16"/>')
    tag = ""
    if label:
        w = 8 + 6.2 * len(label)
        tag = (f'<rect x="{31 - w / 2:.1f}" y="45" width="{w:.1f}" height="10" rx="5" fill="{color}"/>'
               f'<text x="31" y="52.6" text-anchor="middle" font-family="Inter, sans-serif" font-size="7.4" '
               f'font-weight="700" letter-spacing="0.4" fill="#0E1016">{label}</text>')
    return svg64(sheet + inner + tag, PAGE_DEFS)


F = dict(
    lines="M6 7h12M6 11h12M6 15h8",
    code="M8.5 8 4.5 12l4 4M15.5 8l4 4-4 4M13.5 6l-3 12",
    image=G["pictures"],
    audio="M9 18V6l10-2v12M9 18a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0zM19 16a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0z",
    video="M8 6l10 6-10 6z",
    box="M12 3l8 4.5v9L12 21l-8-4.5v-9zM12 12l8-4.5M12 12v9M12 12L4 7.5",
    exec="M4 5h16v14H4zM8 10l2.5 2L8 14M13 14h3",
    grid="M4 5h16v14H4zM4 10h16M4 15h16M10 5v14",
    chart="M5 19V5M5 19h14M9 15v-4M13 15V8M17 15v-6",
    globe=G["public"],
    disc="M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 9.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5z",
    font="M4 19 9 5l5 14M6 14h6M15 19v-6a2.5 2.5 0 0 1 5 0v6M15 16h5",
    key="M8 14a4 4 0 1 0 0-.1M11 12l9-0M17 12v3M20 12v2",
    cube=G["templates"],
    binary="M6 6v6M5 6h1M11 6h3v6h-3zM6 14h3v6H6zM12 14v6M11 14h1",
    calendar="M4 6h16v14H4zM4 10h16M8 3v4M16 3v4",
    people="M9 8a3 3 0 1 0 0 .1M3.5 19a5.5 5.5 0 0 1 11 0M16 7a2.5 2.5 0 1 1 0 5M17.5 14.5A4.5 4.5 0 0 1 21 19",
    db="M12 4c4.4 0 8 1.3 8 3s-3.6 3-8 3-8-1.3-8-3 3.6-3 8-3zM4 7v10c0 1.7 3.6 3 8 3s8-1.3 8-3V7M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3",
)


def file_icon(g, color, label=None):
    y = 31 if label else 35
    return page(glyph(F[g], color, 31, y, 1.15, 1.6), color, label)


CODE = {"text-x-script": "SH", "text-x-python": "PY", "text-x-rust": "RS", "text-x-javascript": "JS",
        "text-x-go": "GO", "text-x-c": "C", "text-x-c++": "C++", "text-x-cheader": "H", "text-x-java": "JAVA",
        "text-x-ruby": "RB", "text-x-lua": "LUA", "text-x-perl": "PL", "text-x-php": "PHP",
        "application-x-php": "PHP", "text-x-kotlin": "KT", "text-x-haskell": "HS", "text-x-r": "R",
        "text-x-c#": "C#", "text-x-css": "CSS", "text-x-json": "JSON", "text-x-xml": "XML",
        "text-x-ron": "RON", "text-x-makefile": "MAKE", "text-x-cmake": "CMAKE", "text-x-dockerfile": "DOCK",
        "text-x-just": "JUST", "text-x-godot": "GD", "text-x-flatpak": "PAK", "text-x-generic-template": "TPL",
        "application-x-desktop": "APP", "text-x-csv": "CSV", "text-x-markdown": "MD"}

MIMES = {
    "text-x-generic": ("lines", PAPER, None),
    "text-plain": ("lines", PAPER, None),
    "text-html": ("globe", CYAN, "HTML"),
    "image-x-generic": ("image", GREEN, None),
    "image-x-xcf": ("image", GREEN, "XCF"),
    "audio-x-generic": ("audio", VIOLET, None),
    "playlist": ("audio", VIOLET, "LIST"),
    "video-x-generic": ("video", RED, None),
    "package-x-generic": ("box", AMBER, None),
    "package-x-rpm": ("box", AMBER, "RPM"),
    "package-x-deb": ("box", AMBER, "DEB"),
    "application-zip": ("box", AMBER, "ZIP"),
    "application-x-tar": ("box", AMBER, "TAR"),
    "application-x-compressed-tar": ("box", AMBER, "TGZ"),
    "application-x-executable": ("exec", GREEN, None),
    "application-x-sharedlib": ("binary", MUTED, "LIB"),
    "application-octet-stream": ("binary", MUTED, None),
    "application-pdf": ("lines", RED, "PDF"),
    "application-x-ebook": ("lines", AMBER, "BOOK"),
    "application-x-epub": ("lines", AMBER, "EPUB"),
    "application-x-addon": ("cube", ELECTRIC, None),
    "application-x-firmware": ("binary", ELECTRIC, "FW"),
    "application-x-cd-image": ("disc", CYAN, "ISO"),
    "application-certificate": ("key", AMBER, None),
    "application-pgp": ("key", AMBER, "PGP"),
    "font-x-generic": ("font", PAPER, None),
    "x-office-document": ("lines", ELECTRIC, "DOC"),
    "x-office-spreadsheet": ("grid", GREEN, "SHEET"),
    "x-office-presentation": ("chart", AMBER, "SLIDES"),
    "x-office-drawing": ("image", VIOLET, "DRAW"),
    "x-office-calendar": ("calendar", ELECTRIC, None),
    "x-office-address-book": ("people", ELECTRIC, None),
    "x-office-database": ("db", CYAN, None),
    "x-office": ("lines", ELECTRIC, None),
}

# ----------------------------------------------------------------- app icons
# The dock's style: 24-unit line drawings in starlight, no tiles.
LINE = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path d="{d}" fill="none" stroke="#DCDEE2" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>{extra}</svg>\n'
CONSTELLATION = "".join(
    f'<circle cx="{x}" cy="{y}" r="1.7" fill="{BRIGHT if (x, y) == (12, 12) else PAPER}"/>'
    for x in (5, 12, 19) for y in (5, 12, 19))
APPS = {
    "com.system76.CosmicEdit": ("M7 3h7l4 4v14H7zM14 3v4h4M9.5 17l1-3 5-5 2 2-5 5z", ""),
    "com.system76.CosmicStore": ("M5 8h14l-1 12H6zM9 8V6a3 3 0 0 1 6 0v2", ""),
    "com.system76.CosmicPlayer": ("M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM10 8.5l5.5 3.5-5.5 3.5z", ""),
    "com.system76.CosmicScreenshot": ("M4 8V5h3M17 5h3v3M20 16v3h-3M7 19H4v-3M12 9.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5z", ""),
    "com.system76.CosmicLauncher": ("M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-3.5-3.5", ""),
    "com.system76.CosmicAppLibrary": ("", CONSTELLATION),
    "com.system76.CosmicPanelAppButton": ("", CONSTELLATION),
    "com.system76.CosmicPanelWorkspacesButton": ("M3 7h12v10H3zM9 4h12v10", ""),
    "com.system76.CosmicAppletWorkspaces": ("M3 7h12v10H3zM9 4h12v10", ""),
    "com.system76.CosmicInitialSetup": ("M12 3l2.2 6.8L21 12l-6.8 2.2L12 21l-2.2-6.8L3 12l6.8-2.2z", ""),
    "org.demesne.Monitor": ("M3 12h4l2-6 4 12 2-6h6", ""),
    "org.demesne.Welcome": ("M12 3l2.2 6.8L21 12l-6.8 2.2L12 21l-2.2-6.8L3 12l6.8-2.2z", ""),
    "com.system76.CosmicSettings": None,  # already drawn (gear)
}


def write(sub, name, text):
    d = OUT / sub
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.svg").write_text(text)


def main():
    for name, (g, dot) in PLACES.items():
        write("places", name, folder(glyph(G[g], BRIGHT, 32, 39, 1.05, 1.8) if g else "", dot))
    write("places", "user-trash", trash(False))
    write("places", "user-trash-full", trash(True))
    for name, (g, color, label) in MIMES.items():
        write("mimetypes", name, file_icon(g, color, label))
    for name, label in CODE.items():
        write("mimetypes", name, file_icon("code", ELECTRIC, label))
    write("mimetypes", "inode-directory", folder("", True))
    for name, spec in APPS.items():
        if spec:
            write("apps", name, LINE.format(d=spec[0], extra=spec[1]))
    print("icons written to", OUT)


if __name__ == "__main__":
    main()
