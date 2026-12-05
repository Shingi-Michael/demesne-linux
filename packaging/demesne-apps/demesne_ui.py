"""Shared bits for Demesne's GTK apps: theme colours, CSS, agent badges, helpers."""
import json
import os
import pathlib
import subprocess
import tomllib

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

HOME = pathlib.Path.home()
CONFIG = pathlib.Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config")) / "demesne"
BADGES = pathlib.Path(os.environ.get("DEMESNE_BADGES", "/usr/share/demesne/badges"))
THEMES = pathlib.Path("/usr/share/demesne/themes")
MARK = "/usr/share/demesne/branding/mark.svg"

AGENTS = {
    "none":     ("No agent", "Demesne works fine without one. You can add one later."),
    "claude":   ("Claude Code", "Anthropic's coding agent. Needs an Anthropic account."),
    "codex":    ("Codex", "OpenAI's coding agent. Needs an OpenAI account."),
    "opencode": ("opencode", "Open-source agent that works with many model providers."),
    "local":    ("Local model", "Runs on this computer, offline. Slower, fully private."),
}


def current_theme():
    try:  # demesne-themes: also knows a theme picked in Settings > Appearance
        import sys
        if "/usr/share/demesne/python" not in sys.path:
            sys.path.append("/usr/share/demesne/python")
        import demesne_theme
        return demesne_theme.current()
    except ImportError:
        pass
    f = CONFIG / "theme"
    name = f.read_text().strip() if f.exists() else "milky-way-night"
    return {"heraldic-dark": "milky-way-night", "heraldic-light": "milky-way-dawn"}.get(name, name)


def theme_colors(name=None):
    name = name or current_theme()
    try:
        with open(THEMES / name / "theme.toml", "rb") as fh:
            return tomllib.load(fh)
    except OSError:
        return {"mode": "dark", "colors": {"background": "#08090D", "foreground": "#DCDEE2",
                                           "accent": "#8FB0FB", "muted": "#80858C",
                                           "destructive": "#EF8B8B", "secondary": "#B3B7BD",
                                           "surface": "#0E1016", "raised": "#181B23",
                                           "rule": "#1F2330", "info": "#8FB0FB",
                                           "success": "#71C994", "warning": "#E7B96A"}}


def install_css():
    t = theme_colors()
    c = t["colors"]
    css = f"""
    :root {{ --accent-bg-color: {c['accent']}; --accent-color: {c['accent']};
             --accent-fg-color: {c['background']};
             --destructive-bg-color: {c['destructive']}; --destructive-color: {c['destructive']};
             --window-bg-color: {c['background']}; --view-bg-color: {c['background']};
             --headerbar-bg-color: {c['background']}; --card-bg-color: {c['surface']};
             --window-fg-color: {c['foreground']}; --view-fg-color: {c['foreground']}; }}
    @define-color accent_bg_color {c['accent']};
    @define-color accent_color {c['accent']};
    @define-color destructive_bg_color {c['destructive']};
    @define-color window_bg_color {c['background']};
    @define-color view_bg_color {c['background']};
    @define-color card_bg_color {c['surface']};
    @define-color headerbar_bg_color {c['background']};
    @define-color window_fg_color {c['foreground']};
    @define-color view_fg_color {c['foreground']};
    window, label, button, entry {{ font-family: "Inter", "Inter Variable", sans-serif; }}
    .demesne-wordmark {{ font-family: "Inter", sans-serif; font-weight: 600; font-size: 40px;
                         letter-spacing: -0.02em; }}
    list.boxed-list, .card {{ border: 1px solid {c.get('rule', c['surface'])}; border-radius: 12px; }}
    list.boxed-list > row {{ border-bottom: 1px solid {c.get('rule', c['surface'])}; }}
    .demesne-working {{ color: {c.get('warning', c['accent'])}; }}
    .demesne-muted {{ color: {c['muted']}; }}
    .demesne-allowed {{ color: {c.get('success', c['secondary'])}; }}
    .demesne-blocked {{ color: {c['destructive']}; }}
    .demesne-mono {{ font-family: monospace; }}
    """
    provider = Gtk.CssProvider()
    provider.load_from_string(css)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
                                              Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    Adw.StyleManager.get_default().set_color_scheme(
        Adw.ColorScheme.FORCE_DARK if t.get("mode") == "dark" else Adw.ColorScheme.FORCE_LIGHT)


def badge(agent, size=32):
    f = BADGES / f"{agent}.svg"
    if not f.exists():
        f = BADGES / "default.svg"
    img = Gtk.Image.new_from_file(str(f))
    img.set_pixel_size(size)
    return img


def mark(size=96):
    img = Gtk.Image.new_from_file(MARK)
    img.set_pixel_size(size)
    return img


def run(*cmd):
    """Run a command, return (rc, stdout)."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True)
        return p.returncode, p.stdout
    except FileNotFoundError:
        return 127, ""


def spawn_terminal(*cmd):
    """Open a terminal running cmd (COSMIC Terminal, else any)."""
    for term, flag in (("cosmic-term", "-e"), ("ptyxis", "--"), ("gnome-terminal", "--"), ("xterm", "-e")):
        if GLib.find_program_in_path(term):
            subprocess.Popen([term, flag, *cmd])
            return True
    return False


def settings():
    f = CONFIG / "settings.toml"
    if f.exists():
        with open(f, "rb") as fh:
            return tomllib.load(fh)
    return {}


def save_settings(values):
    CONFIG.mkdir(parents=True, exist_ok=True)
    lines = ["# Demesne settings (written by Demesne apps; safe to edit)"]
    for k, v in values.items():
        lines.append(f"{k} = {json.dumps(v)}")
    (CONFIG / "settings.toml").write_text("\n".join(lines) + "\n")
