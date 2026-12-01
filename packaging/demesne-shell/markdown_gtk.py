"""Markdown for the composer, drawn like the Demesne app's .markdown.

The harness renders model replies with marked (CommonMark + GFM) in
apps/desktop/workspace/markdown.ts, styled by live.css: paragraphs, headings,
nested lists, inline code as small chips, fenced code on a darker plate,
quotes, tables and links. GTK has no Markdown widget, so this parses the reply
with markdown-it-py (the same CommonMark rules, with GFM tables and
strikethrough) and turns the tree into a column of GTK widgets with Pango
markup inside. It is re-run as a reply streams in, so it never fails: if
anything goes wrong the reply shows as plain text.
"""
import re

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk, Pango  # noqa: E402

try:
    from markdown_it import MarkdownIt
    from markdown_it.tree import SyntaxTreeNode
    _MD = MarkdownIt("commonmark", {"breaks": False, "html": False}).enable(["table", "strikethrough"])
except ImportError:  # pragma: no cover - the package Requires it
    _MD = None

MONO = "JetBrains Mono, DejaVu Sans Mono, monospace"

CSS = """
.md {{ font-size: 14px; color: {paper}; }}
.md label {{ color: {paper}; }}
.md .md-h1 {{ font-size: 19px; font-weight: 600; color: {strong}; letter-spacing: -0.3px; margin-top: 4px; }}
.md .md-h2 {{ font-size: 16px; font-weight: 600; color: {strong}; letter-spacing: -0.3px; margin-top: 4px; }}
.md .md-h3 {{ font-size: 14px; font-weight: 600; color: {strong}; margin-top: 2px; }}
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


_AUTOLINK = re.compile(r"\bhttps?://[^\s<>()\"']+[^\s<>()\"'.,;:!?]")
_TASK = re.compile(r"^\[( |x|X)\]\s+")


def _esc(text):
    return GLib.markup_escape_text(text)


def _text(text, colors):
    """Plain text with bare web addresses made into links."""
    out, last = [], 0
    for m in _AUTOLINK.finditer(text):
        out.append(_esc(text[last:m.start()]))
        url = _esc(m.group(0))
        out.append(f'<a href="{url}"><span foreground="{colors["blue"]}">{url}</span></a>')
        last = m.end()
    out.append(_esc(text[last:]))
    return "".join(out)


def _inline(nodes, colors, in_link=False):
    """markdown-it inline nodes -> Pango markup."""
    out = []
    for node in nodes:
        t = node.type
        if t == "text":
            out.append(_esc(node.content) if in_link else _text(node.content, colors))
        elif t == "code_inline":
            # A chip: monospace, a touch smaller, on a raised tone, with hair spaces.
            out.append(f'<span font_family="{MONO}" size="90%" background="{colors["chip"]}" '
                       f'foreground="{colors["strong"]}"> {_esc(node.content)} </span>')
        elif t == "strong":
            out.append(f'<span weight="600" foreground="{colors["strong"]}">'
                       f'{_inline(node.children, colors, in_link)}</span>')
        elif t == "em":
            out.append(f"<i>{_inline(node.children, colors, in_link)}</i>")
        elif t == "s":
            out.append(f"<s>{_inline(node.children, colors, in_link)}</s>")
        elif t == "link":
            href = _esc(str(node.attrs.get("href", "")))
            out.append(f'<a href="{href}"><span foreground="{colors["blue"]}">'
                       f'{_inline(node.children, colors, True)}</span></a>')
        elif t == "image":
            out.append(_esc(node.content or str(node.attrs.get("src", ""))))
        elif t == "softbreak":
            out.append(" ")
        elif t == "hardbreak":
            out.append("\n")
        else:  # html_inline and anything new: show what was written
            out.append(_esc(node.content or ""))
    return "".join(out)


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


def _inline_of(node):
    """The inline children of a paragraph, heading or table cell."""
    kids = node.children or []
    return kids[0].children if kids and kids[0].type == "inline" else []


def _code(text, lang):
    pre = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    pre.add_css_class("md-pre")
    if lang:
        pre.append(_para(_esc(lang), "md-lang", selectable=False))
    code = Gtk.Label(xalign=0, wrap=True, wrap_mode=Pango.WrapMode.CHAR)
    code.set_text(text.rstrip("\n"))
    code.set_selectable(True)
    code.set_can_focus(False)
    pre.append(code)
    return pre


def _list(node, colors, depth):
    lst = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    ordered = node.type == "ordered_list"
    start = int(node.attrs.get("start", 1)) if ordered else 0
    for k, item in enumerate(node.children):
        row = Gtk.Box(spacing=8)
        row.set_margin_start(4 if depth == 0 else 0)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        body.set_hexpand(True)
        kids = list(item.children)
        bullet = f"{start + k}{item.markup or '.'}" if ordered else ("•", "◦", "▪")[min(depth, 2)]
        # A GFM task item: "- [ ] do it" / "- [x] done".
        if kids and kids[0].type == "paragraph":
            inl = _inline_of(kids[0])
            if inl and inl[0].type == "text" and (task := _TASK.match(inl[0].content)):
                bullet = "☑" if task.group(1).lower() == "x" else "☐"
                inl[0].token.content = inl[0].content[task.end():]
        b = Gtk.Label(label=bullet, xalign=1, yalign=0)
        b.add_css_class("md-bullet")
        b.set_size_request(22 if ordered else 12, -1)
        row.append(b)
        for child in kids:
            _block(child, body, colors, depth + 1)
        row.append(body)
        lst.append(row)
    return lst


def _table(node, colors):
    grid = Gtk.Grid()
    grid.add_css_class("md-table")
    grid.set_halign(Gtk.Align.START)
    r = 0
    for section in node.children:  # thead, tbody
        for tr in section.children:
            for c, cell in enumerate(tr.children):
                classes = ["md-cell"] + (["md-th"] if cell.type == "th" else []) + (["md-row-top"] if r else [])
                lbl = _para(_inline(_inline_of(cell), colors), *classes)
                style = str(cell.attrs.get("style", ""))
                if "right" in style:
                    lbl.set_xalign(1)
                elif "center" in style:
                    lbl.set_xalign(0.5)
                lbl.set_hexpand(True)
                grid.attach(lbl, c, r, 1, 1)
            r += 1
    return grid


def _block(node, box, colors, depth=0):
    t = node.type
    if t == "paragraph":
        box.append(_para(_inline(_inline_of(node), colors)))
    elif t == "heading":
        level = min(int(node.tag[1:]), 3)
        box.append(_para(_inline(_inline_of(node), colors), f"md-h{level}"))
    elif t in ("fence", "code_block"):
        box.append(_code(node.content, (node.info or "").split(" ")[0]))
    elif t in ("bullet_list", "ordered_list"):
        box.append(_list(node, colors, depth))
    elif t == "blockquote":
        q = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        q.add_css_class("md-quote")
        for child in node.children:
            _block(child, q, colors, depth)
        box.append(q)
    elif t == "hr":
        hr = Gtk.Box()
        hr.add_css_class("md-rule")
        box.append(hr)
    elif t == "table":
        box.append(_table(node, colors))
    elif node.content:  # html_block and the like: the text as written
        box.append(_para(_esc(node.content.rstrip("\n"))))


def render(text, colors):
    """The whole reply as one vertical box of blocks."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    box.add_css_class("md")
    try:
        tree = SyntaxTreeNode(_MD.parse(text))
        for node in tree.children:
            _block(node, box, colors)
    except Exception:  # never lose the reply over a rendering problem
        while (child := box.get_first_child()):
            box.remove(child)
        box.append(_para(_esc(text)))
    return box
