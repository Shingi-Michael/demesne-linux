"""Markdown for the composer, drawn like the Demesne app's .markdown.

The harness renders model replies as Markdown (apps/desktop/workspace/
markdown.ts + live.css): paragraphs, headings, lists, inline code as small
chips, fenced code on a darker plate, quotes, tables and links. GTK has no
Markdown widget, so this turns the text into a column of GTK widgets with
Pango markup inside. It is re-run as a reply streams in, so it never fails:
anything it doesn't know stays as plain text.
"""
import re

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk, Pango  # noqa: E402

MONO = "JetBrains Mono, DejaVu Sans Mono, monospace"

CSS = """
.md {{ font-size: 14px; color: {paper}; }}
.md label {{ color: {paper}; }}
.md .md-h1 {{ font-size: 19px; font-weight: 600; color: {strong}; letter-spacing: -0.3px; }}
.md .md-h2 {{ font-size: 16px; font-weight: 600; color: {strong}; letter-spacing: -0.3px; }}
.md .md-h3 {{ font-size: 14px; font-weight: 600; color: {strong}; }}
.md .md-bullet {{ color: {muted}; }}
.md .md-pre {{ background: rgba(255,255,255,0.05); border-radius: 8px; padding: 10px 12px; }}
.md .md-pre label {{ font-family: "JetBrains Mono", "DejaVu Sans Mono", monospace; font-size: 12px; color: {strong}; }}
.md .md-pre label.md-lang {{ font-size: 11px; color: {muted}; }}
.md .md-quote {{ border-left: 2px solid {rule}; padding-left: 12px; }}
.md .md-quote label {{ color: {sec}; }}
.md .md-rule {{ min-height: 1px; background: {rule}; }}
.md .md-table {{ border: 1px solid {rule}; border-radius: 8px; }}
.md .md-th {{ font-weight: 600; color: {strong}; }}
.md .md-cell {{ padding: 5px 10px; font-size: 13px; }}
.md .md-row-top {{ border-top: 1px solid {rule}; }}
"""


def css(colors):
    return CSS.format(**colors)


_CODE = re.compile(r"`([^`\n]+)`")
_BOLD = re.compile(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1")
_ITAL = re.compile(r"(?<![\w*])([*_])(?=\S)(.+?)(?<=\S)\1(?![\w*])")
_STRIKE = re.compile(r"~~(?=\S)(.+?)(?<=\S)~~")
_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_AUTOLINK = re.compile(r"(?<![\"'(=])\bhttps?://[^\s<>)]+")


def inline(text, colors):
    """Markdown inline syntax -> Pango markup. Code spans first, so nothing
    inside them is read as emphasis."""
    chips = []

    def keep(m):
        chips.append(m.group(1))
        return f"\ue000{len(chips) - 1}\ue000"
    text = _CODE.sub(keep, text)
    links = []

    def keep_link(m):
        links.append((m.group(1), m.group(2)))
        return f"\ue001{len(links) - 1}\ue001"
    text = _LINK.sub(keep_link, text)
    text = GLib.markup_escape_text(text)
    text = _AUTOLINK.sub(lambda m: f'<a href="{m.group(0)}">{m.group(0)}</a>', text)
    text = _BOLD.sub(lambda m: f'<span weight="600" foreground="{colors["strong"]}">{m.group(2)}</span>', text)
    text = _STRIKE.sub(r"<s>\1</s>", text)
    text = _ITAL.sub(r"<i>\2</i>", text)

    def put_link(m):
        label_text, url = links[int(m.group(1))]
        return (f'<a href="{GLib.markup_escape_text(url)}">'
                f'<span foreground="{colors["blue"]}">{GLib.markup_escape_text(label_text)}</span></a>')
    text = re.sub("\ue001(\\d+)\ue001", put_link, text)

    def put_chip(m):
        code = GLib.markup_escape_text(chips[int(m.group(1))])
        # A chip: monospace, a touch smaller, on a raised tone, with hair spaces.
        return (f'<span font_family="{MONO}" size="90%" background="{colors["chip"]}" '
                f'foreground="{colors["strong"]}"> {code} </span>')
    return re.sub("\ue000(\\d+)\ue000", put_chip, text)


def _para(markup, *classes, selectable=True):
    lbl = Gtk.Label(xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR)
    lbl.set_use_markup(True)
    try:
        lbl.set_markup(markup)
    except GLib.Error:
        lbl.set_text(markup)
    lbl.set_selectable(selectable)
    lbl.set_can_focus(False)
    for c in classes:
        lbl.add_css_class(c)
    return lbl


_FENCE = re.compile(r"^\s*(```+|~~~+)\s*([\w+#.-]*)\s*$")
_HEAD = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_ITEM = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
_TASK = re.compile(r"^\[( |x|X)\]\s+")
_RULE = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")
_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")


def _cells(line):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in line.split("|")]


def render(text, colors):
    """The whole reply as one vertical box of blocks."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    box.add_css_class("md")
    lines = text.replace("\r\n", "\n").split("\n")
    i, n = 0, len(lines)
    para = []

    def flush():
        if para:
            box.append(_para(inline(" ".join(s.strip() for s in para), colors)))
            para.clear()

    while i < n:
        line = lines[i]
        fence = _FENCE.match(line)
        if fence:
            flush()
            mark, lang = fence.group(1), fence.group(2)
            body = []
            i += 1
            while i < n and not lines[i].strip().startswith(mark[:3]):
                body.append(lines[i])
                i += 1
            i += 1  # the closing fence (or the end while streaming)
            pre = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            pre.add_css_class("md-pre")
            if lang:
                pre.append(_para(GLib.markup_escape_text(lang), "md-lang", selectable=False))
            code = Gtk.Label(xalign=0, wrap=True, wrap_mode=Pango.WrapMode.CHAR)
            code.set_text("\n".join(body))
            code.set_selectable(True)
            code.set_can_focus(False)
            pre.append(code)
            box.append(pre)
            continue
        if not line.strip():
            flush()
            i += 1
            continue
        head = _HEAD.match(line)
        if head:
            flush()
            level = min(len(head.group(1)), 3)
            box.append(_para(inline(head.group(2), colors), f"md-h{level}"))
            i += 1
            continue
        if _RULE.match(line):
            flush()
            hr = Gtk.Box()
            hr.add_css_class("md-rule")
            box.append(hr)
            i += 1
            continue
        if line.lstrip().startswith(">"):
            flush()
            quoted = []
            while i < n and lines[i].lstrip().startswith(">"):
                quoted.append(lines[i].lstrip()[1:].lstrip())
                i += 1
            q = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            q.add_css_class("md-quote")
            q.append(render("\n".join(quoted), colors))
            box.append(q)
            continue
        if "|" in line and i + 1 < n and _TABLE_SEP.match(lines[i + 1]):
            flush()
            rows = [_cells(line)]
            i += 2
            while i < n and "|" in lines[i] and lines[i].strip():
                rows.append(_cells(lines[i]))
                i += 1
            grid = Gtk.Grid()
            grid.add_css_class("md-table")
            grid.set_halign(Gtk.Align.START)
            for r, cells in enumerate(rows):
                for c, cell in enumerate(cells):
                    lbl = _para(inline(cell, colors), "md-cell", *(["md-th"] if r == 0 else []))
                    if r:
                        lbl.add_css_class("md-row-top")
                    grid.attach(lbl, c, r, 1, 1)
            box.append(grid)
            continue
        item = _ITEM.match(line)
        if item:
            flush()
            lst = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            base = len(item.group(1))
            while i < n:
                m = _ITEM.match(lines[i])
                if not m:
                    # A wrapped continuation line belongs to the last item.
                    if lines[i].strip() and lines[i].startswith(" ") and lst.get_last_child():
                        last = lst.get_last_child().get_last_child()
                        last.set_markup(last.get_label() + " " + inline(lines[i].strip(), colors))
                        i += 1
                        continue
                    break
                depth = 1 if len(m.group(1)) > base else 0
                marker, body = m.group(2), m.group(3)
                row = Gtk.Box(spacing=8)
                row.set_margin_start(8 + 18 * depth)
                task = _TASK.match(body)
                if task:
                    bullet = "☑" if task.group(1).lower() == "x" else "☐"
                    body = body[task.end():]
                elif marker[0].isdigit():
                    bullet = marker
                else:
                    bullet = "•" if depth == 0 else "◦"
                b = Gtk.Label(label=bullet, xalign=1, yalign=0)
                b.add_css_class("md-bullet")
                b.set_size_request(14 if not marker[0].isdigit() else 20, -1)
                row.append(b)
                p = _para(inline(body, colors))
                p.set_hexpand(True)
                row.append(p)
                lst.append(row)
                i += 1
            box.append(lst)
            continue
        para.append(line)
        i += 1
    flush()
    return box
