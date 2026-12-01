"""Shared bits for Demesne's first run (hello.py before the first login,
tour.py after it): the composer's own look, so both read as the composer
talking to you.

The palette, CSS, halo (Rim) and small helpers come straight from the
composer (/usr/share/demesne/shell/composer.py), so the welcome can never
drift from it. Only what the composer doesn't have is added here: chips,
keycaps, the shared ask card and full-screen backdrop.
"""
import json
import os
import pathlib
import pwd
import sys

SHELL = os.environ.get("DEMESNE_SHELL_DIR", "/usr/share/demesne/shell")
sys.path.insert(0, SHELL)

import composer as C  # noqa: E402
from composer import Gdk, Gio, GLib, Gtk, Layer  # noqa: E402,F401

HOME = pathlib.Path.home()
CONFIG = pathlib.Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config")) / "demesne"
WALLPAPER = os.environ.get("DEMESNE_WALLPAPER",
                           "/usr/share/demesne/themes/milky-way-night/wallpaper.png")

STRONG, PAPER, SEC, MUTED = C.STRONG, C.PAPER, C.SEC, C.MUTED
BLUE, AMBER, GREEN, RED, EDGE, HAIR = C.BLUE, C.AMBER, C.GREEN, C.RED, C.EDGE, C.HAIR
label, svg_icon, dot, Rim = C.label, C.svg_icon, C.dot, C.Rim

CSS = f"""
window.dm-full {{ background: #05060a; color: {PAPER}; font-family: "Inter", "Inter Variable", sans-serif; }}
.backdrop-dim {{ background: rgba(5,6,10,0.55); }}
.msg {{ font-size: 15px; color: {PAPER}; }}
.msg-strong {{ color: {STRONG}; font-weight: 600; }}
entry.input {{ background: transparent; border: none; box-shadow: none; outline: none;
  color: {STRONG}; font-size: 16px; caret-color: {BLUE}; min-height: 32px; padding: 0; }}
entry.input > text {{ background: transparent; }}
entry.input text placeholder {{ color: {MUTED}; }}
.chip {{ border-radius: 999px; padding: 7px 14px; background: rgba(255,255,255,0.07);
  border: 1px solid rgba(255,255,255,0.10); box-shadow: none; color: {STRONG}; min-height: 0; }}
.chip:hover {{ background: rgba(255,255,255,0.12); }}
.chip label {{ font-size: 13px; font-weight: 500; color: {STRONG}; }}
.chip.on {{ border-color: rgba(113,201,148,0.55); background: rgba(113,201,148,0.12); }}
.chip.pick {{ border-color: rgba(143,176,251,0.65); background: rgba(143,176,251,0.14); }}
.chip.wait label {{ color: {AMBER}; }}
button.primary {{ border-radius: 11px; padding: 7px 14px; background: {BLUE}; border: none; box-shadow: none; min-height: 0; }}
button.primary label {{ color: #0b1020; font-weight: 600; font-size: 13px; }}
button.primary:disabled {{ background: {C.RAISED}; }}
button.primary:disabled label {{ color: {MUTED}; }}
button.quiet {{ border-radius: 11px; padding: 7px 14px; background: rgba(255,255,255,0.08); border: none; box-shadow: none; min-height: 0; }}
button.quiet label {{ color: {STRONG}; font-weight: 600; font-size: 13px; }}
.kbd {{ font-size: 11px; opacity: 0.6; }}
.cap {{ border-radius: 8px; padding: 3px 9px; min-width: 18px;
  background-image: linear-gradient(180deg, #2a2f3b, #1a1d26);
  border: 1px solid rgba(255,255,255,0.14); border-bottom-width: 3px;
  color: {STRONG}; font-weight: 600; font-size: 12.5px; }}
.plus {{ color: {MUTED}; font-size: 12px; }}
.box {{ border: 1px solid {HAIR}; border-radius: 12px; background: rgba(8,9,13,0.35); }}
.box-row {{ padding: 10px 14px; }}
.box-row:hover {{ background: rgba(255,255,255,0.04); }}
.list-row {{ padding: 8px 14px; }}
list.box > row {{ background: transparent; }}
list.box > row:selected, list.box > row:selected:hover {{ background: rgba(143,176,251,0.16); color: {STRONG}; }}
list.box > row:hover {{ background: rgba(255,255,255,0.04); }}
.field {{ border: 1px solid {EDGE}; border-radius: 10px; background: rgba(8,9,13,0.5); min-height: 34px; padding: 0 10px; color: {STRONG}; }}
.field > text {{ background: transparent; }}
switch {{ background: rgba(255,255,255,0.14); border: none; }}
switch:checked {{ background: {BLUE}; }}
switch > slider {{ background: #E8EBF4; }}
switch:checked > slider {{ background: #0b1020; }}
.hint {{ color: {MUTED}; font-size: 13px; }}
.askpill {{ border-radius: 22px; min-height: 44px; padding: 0 6px 0 16px; margin: 0 18px 18px 18px;
  background: rgba(30,33,42,0.86); border: 1px solid rgba(255,255,255,0.10);
  box-shadow: 0 10px 30px rgba(0,0,0,0.35); font-size: 13px; }}
window.blurred .askpill {{ background: rgba(30,33,42,0.72); backdrop-filter: blur(24px); }}
.ask-name {{ color: {STRONG}; font-weight: 600; font-size: 13px; }}
.ask-verb {{ color: {SEC}; font-size: 13px; }}
.ask-target {{ font-family: "JetBrains Mono", "DejaVu Sans Mono", monospace; font-size: 12.5px; color: {STRONG}; }}
button.deny {{ background: none; border: none; box-shadow: none; padding: 6px 10px; min-height: 0; }}
button.deny label {{ color: {SEC}; font-weight: 500; font-size: 13px; }}
button.allow {{ background: {BLUE}; border: none; box-shadow: none; border-radius: 999px; padding: 6px 14px; min-height: 0; }}
button.allow label {{ color: #0b1020; font-weight: 600; font-size: 13px; }}
"""


def install_css():
    provider = Gtk.CssProvider()
    css = C.CSS + CSS
    try:
        provider.load_from_string(css)
    except AttributeError:  # GTK < 4.12
        provider.load_from_data(css.encode())
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
                                              Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def markup(text):
    """**bold** spans in an otherwise plain sentence."""
    parts = GLib.markup_escape_text(text).split("**")
    return "".join(f'<span foreground="{STRONG}" weight="600">{p}</span>' if i % 2 else p
                   for i, p in enumerate(parts))


def d_mark():
    m = Gtk.Label(xalign=0, valign=Gtk.Align.START)
    m.set_markup(f'd<span foreground="{C.BLUE}">.</span>')
    m.add_css_class("d-mark")
    return m


def say(text, *extra):
    """One of Demesne's lines: the d. mark, then the sentence (and any widgets under it)."""
    row = Gtk.Box(spacing=12)
    row.append(d_mark())
    col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, hexpand=True)
    lab = Gtk.Label(xalign=0, wrap=True)
    lab.set_wrap_mode(2)
    lab.add_css_class("msg")
    lab.set_markup(markup(text))
    col.append(lab)
    for w in extra:
        col.append(w)
    row.append(col)
    row.text_label = lab
    return row


def you(text):
    """What you said, as a bubble on the right like the composer's."""
    b = C.label(text, "bubble")
    b.set_halign(Gtk.Align.END)
    return b


def chip(text, on_click=None, cls=None, icon=None):
    btn = Gtk.Button()
    btn.add_css_class("chip")
    if cls:
        btn.add_css_class(cls)
    box = Gtk.Box(spacing=7)
    if icon is not None:
        box.append(icon)
    lab = Gtk.Label(label=text)
    box.append(lab)
    btn.set_child(box)
    btn.chip_label = lab
    if on_click:
        btn.connect("clicked", lambda *_: on_click())
    return btn


def button(text, on_click, primary=False, kbd=None):
    btn = Gtk.Button()
    btn.add_css_class("primary" if primary else "quiet")
    box = Gtk.Box(spacing=8)
    box.append(Gtk.Label(label=text))
    if kbd:
        k = Gtk.Label(label=kbd)
        k.add_css_class("kbd")
        box.append(k)
    btn.set_child(box)
    btn.connect("clicked", lambda *_: on_click())
    return btn


def link(text, on_click, cls="blue"):
    return C.flat_button(C.label(text, "small", cls), on_click)


def keycaps(keys):
    box = Gtk.Box(spacing=5, valign=Gtk.Align.CENTER)
    for i, k in enumerate(keys):
        if i:
            box.append(C.label("+", "plus"))
        cap = Gtk.Label(label=k)
        cap.add_css_class("cap")
        box.append(cap)
    return box


def clear(box):
    while (child := box.get_first_child()):
        box.remove(child)


def first_name():
    try:
        full = pwd.getpwuid(os.getuid()).pw_gecos.split(",")[0].strip()
    except KeyError:
        full = ""
    return (full.split() or [os.environ.get("USER", "")])[0]


def save_settings(values):
    """~/.config/demesne/settings.toml, in the format the Demesne apps share."""
    f = CONFIG / "settings.toml"
    current = {}
    try:
        import tomllib
        with open(f, "rb") as fh:
            current = tomllib.load(fh)
    except (OSError, ValueError, ImportError):
        pass
    current.update(values)
    CONFIG.mkdir(parents=True, exist_ok=True)
    lines = ["# Demesne settings (written by Demesne apps; safe to edit)"]
    lines += [f"{k} = {json.dumps(v)}" for k, v in current.items()]
    f.write_text("\n".join(lines) + "\n")


def run_async(argv, done, stdin=None):
    """Run a command off the main loop; done(ok, stdout, stderr)."""
    try:
        flags = Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_PIPE
        if stdin is not None:
            flags |= Gio.SubprocessFlags.STDIN_PIPE
        proc = Gio.Subprocess.new(argv, flags)
    except GLib.Error as e:
        done(False, "", e.message)
        return None

    def finished(p, res):
        try:
            _, out, err = p.communicate_utf8_finish(res)
        except GLib.Error as e:
            out, err = "", e.message
        done(p.get_successful(), out or "", (err or "").strip())
    proc.communicate_utf8_async(stdin, None, finished)
    return proc
