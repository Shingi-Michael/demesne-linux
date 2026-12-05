"""The theme Demesne's own windows wear (composer, quick search, Point, the
screenshot Lens, System Monitor, "While you were away").

They are written in Milky Way Night's colours. A dark theme that lists a
[shell] table in its theme.toml swaps each of those Night colours for its own:

    import demesne_theme as theme
    INK, SURF = theme.tint("#08090D", "#0E1016")
    provider.load_from_string(theme.retint(CSS))
    theme.watch(lambda: provider.load_from_string(theme.retint(CSS)))

Light themes (Dawn) leave these windows in Night, as before. Which theme is
current: COSMIC's dark background names it when it matches a theme (so
Settings > Appearance and `demesne theme set` agree), else
~/.config/demesne/theme, else Milky Way Night.

Installed by demesne-themes as /usr/share/demesne/python/demesne_theme.py.
"""
import os
import pathlib
import re

try:
    import tomllib
except ImportError:  # Python < 3.11: tomli if it's there, else everything stays Night
    try:
        import tomli as tomllib
    except ImportError:
        tomllib = None

HOME = pathlib.Path.home()
CONFIG = pathlib.Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
STATE = CONFIG / "demesne" / "theme"
DARK_BG = CONFIG / "cosmic" / "com.system76.CosmicTheme.Dark.Builder" / "v2" / "bg_color"
DIRS = [HOME / ".local/share/demesne/themes", pathlib.Path("/usr/share/demesne/themes")]
DEFAULT = "milky-way-night"
ALIASES = {"heraldic-dark": "milky-way-night", "heraldic-light": "milky-way-dawn"}

_HEX = re.compile(r"#([0-9A-Fa-f]{6})(?![0-9A-Fa-f])")
_RGBA = re.compile(r"rgba\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,")
_cache = {}
_monitors = []


def themes():
    """name -> folder; a theme in ~/.local/share wins over the system one."""
    dirs = [pathlib.Path(p) for p in os.environ.get("DEMESNE_THEMES", "").split(os.pathsep) if p] or DIRS
    found = {}
    for d in reversed(dirs):
        if d.is_dir():
            for t in d.iterdir():
                if (t / "theme.toml").exists() and not t.is_symlink():
                    found[t.name] = t
    return found


def load(name):
    """A theme's data, or {} when it can't be read."""
    t = themes().get(ALIASES.get(name, name))
    if not t or tomllib is None:
        return {}
    try:
        with open(t / "theme.toml", "rb") as f:
            return tomllib.load(f)
    except (OSError, ValueError):
        return {}


def colour(text):
    """'#RRGGBB' from a COSMIC colour: Some("#181818FF") or Some((red: 0.09, ...))."""
    m = re.search(r"#([0-9A-Fa-f]{6})", text)  # "#RRGGBBAA": the alpha is dropped
    if m:
        return "#" + m.group(1).upper()
    parts = re.findall(r"(red|green|blue)\s*:\s*([0-9.]+)", text)
    if len(parts) >= 3:
        v = dict(parts)
        try:
            return "#" + "".join(f"{round(float(v[k]) * 255):02X}" for k in ("red", "green", "blue"))
        except (KeyError, ValueError):
            return None
    return None


def current():
    """The current theme's name."""
    try:
        bg = colour(DARK_BG.read_text())
    except OSError:
        bg = None
    if bg:
        for name in sorted(themes()):
            t = load(name)
            if t.get("mode", "dark") == "dark" and str(t.get("colors", {}).get("background", "")).upper() == bg:
                return name
    try:
        name = STATE.read_text().strip()
    except OSError:
        name = ""
    return ALIASES.get(name, name) or DEFAULT


def mapping():
    """Night colour ('#RRGGBB', upper case) -> this theme's, for the current theme."""
    name = current()
    if _cache.get("name") != name:
        t = load(name)
        shell = t.get("shell", {}) if t.get("mode", "dark") == "dark" else {}
        _cache["name"] = name
        _cache["map"] = {k.upper(): str(v).upper() for k, v in shell.items()
                         if _HEX.fullmatch(k) and _HEX.fullmatch(str(v))}
    return _cache["map"]


def tint(*colours):
    """Night colours as the current theme's; one in, one out."""
    m = mapping()
    out = tuple(m.get(c.upper(), c) if isinstance(c, str) else c for c in colours)
    return out[0] if len(out) == 1 else out


def retint(css):
    """A stylesheet written in Night's colours, in the current theme's."""
    m = mapping()
    if not m:
        return css

    def hex_(match):
        return m.get("#" + match.group(1).upper(), match.group(0))

    def rgba(match):
        key = "#" + "".join(f"{int(n):02X}" for n in match.groups())
        new = m.get(key)
        if not new:
            return match.group(0)
        return "rgba({},{},{},".format(*(int(new[i:i + 2], 16) for i in (1, 3, 5)))

    return _RGBA.sub(rgba, _HEX.sub(hex_, css))


def watch(callback):
    """Call callback() (on the GLib main loop) after the theme changes."""
    try:
        from gi.repository import Gio, GLib
    except ImportError:
        return
    pending = []

    def fire():
        pending.clear()
        before = dict(_cache)
        _cache.clear()
        if mapping() != before.get("map"):
            callback()
        return False

    def changed(*_args):
        if not pending:
            pending.append(GLib.timeout_add(250, fire))

    for path in (STATE, DARK_BG):
        try:
            if path == STATE:
                path.parent.mkdir(parents=True, exist_ok=True)
            elif not path.parent.is_dir():
                continue
            m = Gio.File.new_for_path(str(path)).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None)
        except (OSError, GLib.Error):
            continue
        m.connect("changed", changed)
        _monitors.append(m)
