"""Demesne quick search: Super Space from anywhere, find anything or ask.

A glass pill floats in the upper third of the screen with the results in a
second glass card under it ("Beam"). One box finds apps, files and folders in
your home, Settings pages (with a few switches right in the row), what agents
did (the Ledger, with Undo) and sums. A sentence offers "Ask Demesne", which
hands it to the composer; nothing happens until you press Enter.

Runs as one background process per session (started at login with
--background) so it opens at once; Super Space runs `demesne-search`, which
toggles it. Super A runs `demesne-search --apps`: the same box, opened on the
list of every app (the app library is this view, not a second launcher).
"""
import ast
import json
import operator
import os
import pathlib
import re
import shutil
import subprocess
import sys
import threading
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
try:
    gi.require_version("Gtk4LayerShell", "1.0")
    from gi.repository import Gtk4LayerShell as Layer  # noqa: E402
except (ValueError, ImportError):
    Layer = None
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

# The wrapper preloads gtk4-layer-shell for this process, and it is loaded by
# now. Anything started from here must not inherit it: it pulls GTK 4 into
# GTK 3 apps (Claude, ChatGPT), which then abort as they start.
PRELOAD = os.environ.pop("LD_PRELOAD", None)
_others = [p for p in re.split(r"[ :]+", PRELOAD or "") if p and "libgtk4-layer-shell" not in p]
if _others:
    os.environ["LD_PRELOAD"] = ":".join(_others)

# The theme Demesne's own windows wear (demesne-themes): Milky Way Night's
# colours swapped for a dark theme's, such as Graphite. Night without it.
for _p in ("/usr/share/demesne/python",
           os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "demesne-themes")):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.append(_p)
try:
    import demesne_theme as theme  # noqa: E402
except ImportError:
    theme = None
tint = theme.tint if theme else (lambda *c: c[0] if len(c) == 1 else c)
retint = theme.retint if theme else (lambda css: css)

HOME = pathlib.Path.home()
STATE_DIR = pathlib.Path(os.environ.get("XDG_STATE_HOME", HOME / ".local/state")) / "demesne"
STATE = STATE_DIR / "search.json"
COMPOSER_STATE = STATE_DIR / "composer.json"
COSMIC = pathlib.Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config")) / "cosmic"

INK, SURF, RAISED, RULE = "#08090D", "#0E1016", "#181B23", "#1F2330"
PAPER, STRONG, SEC, MUTED = "#DCDEE2", "#E8EBF4", "#B3B7BD", "#80858C"
BLUE, BRIGHT = "#8FB0FB", "#A9C4FF"
HAIR = "rgba(255,255,255,0.07)"
WIDTH = 680
MAX_LIST = 540  # the results scroll past this (the list of every app does)

P = dict(
    search="M11 4.5a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13zM16 16l4.5 4.5",
    folder="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z",
    doc="M6 3h8l4 4v13a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1zM14 3v4h4",
    app="M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z",
    gear="M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9 7 7M17 17l2.1 2.1M4.9 19.1 7 17M17 7l2.1-2.1",
    moon="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z",
    bell="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15zM10 20.5a2 2 0 0 0 4 0",
    undo="M9 7 5 11l4 4M5 11h9a5 5 0 0 1 0 10h-2",
    equals="M5 9h14M5 15h14",
    disk="M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3",
)

CSS = f"""
window.dm-search {{ background: transparent; color: {PAPER};
  font-family: "Inter", "Inter Variable", sans-serif; }}
.glass {{
  background-image: linear-gradient(180deg, rgba(58,62,74,0.86), rgba(24,27,35,0.93));
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.10), 0 0 0 1px rgba(255,255,255,0.10),
              0 18px 40px -16px rgba(0,0,0,0.85);
}}
window.blurred .glass {{
  backdrop-filter: blur(22px);
  background-image: linear-gradient(180deg, rgba(70,75,88,0.55), rgba(28,31,40,0.68));
}}
.beam {{ border-radius: 29px; min-height: 58px; padding: 0 14px 0 20px; }}
.drop {{ border-radius: 22px; padding: 10px; }}
entry.query, entry.query text {{ background: none; border: none; box-shadow: none; outline: none;
  color: {STRONG}; font-size: 17px; caret-color: {BRIGHT}; padding: 0; min-height: 0; }}
entry.query text placeholder {{ color: {MUTED}; }}
.kbd {{ font-size: 11.5px; font-weight: 600; padding: 2px 7px; border-radius: 6px;
  background: rgba(255,255,255,0.08); color: {SEC}; }}
.pill {{ font-size: 12px; font-weight: 600; padding: 3px 10px; border-radius: 999px;
  background: rgba(255,255,255,0.08); color: {SEC}; }}
.act {{ font-size: 12px; font-weight: 600; color: {BRIGHT}; padding: 3px 10px; border-radius: 999px;
  background: rgba(143,176,251,0.14); }}
.act.confirm {{ color: {INK}; background: {BLUE}; }}
.res {{ border-radius: 14px; background: rgba(8,9,13,0.30);
  box-shadow: 0 0 0 1px rgba(255,255,255,0.08); }}
.grp {{ font-size: 11.5px; font-weight: 600; color: {MUTED}; padding: 9px 14px 3px 14px; }}
.grp.line {{ border-top: 1px solid {HAIR}; }}
.row {{ min-height: 44px; padding: 0 14px; }}
.row.line {{ border-top: 1px solid {HAIR}; }}
.row.tall {{ min-height: 52px; }}
.row.ask {{ min-height: 60px; border-radius: 13px; box-shadow: inset 0 0 0 1px rgba(169,196,255,0.45); }}
.row.sel {{ background: rgba(143,176,251,0.12); }}
.row.ask.sel {{ background: rgba(143,176,251,0.14); }}
.title {{ font-size: 14px; color: {PAPER}; }}
.row.sel .title {{ color: {STRONG}; }}
.sub {{ font-size: 13px; color: {MUTED}; }}
.mono {{ font-family: "JetBrains Mono", "DejaVu Sans Mono", monospace; font-size: 12px; }}
.mark {{ font-size: 15px; font-weight: 700; color: {STRONG}; }}
.mark-big {{ font-size: 17px; font-weight: 700; color: {STRONG}; }}
.hints {{ padding: 10px 12px 12px 12px; border-top: 1px solid {HAIR}; }}
.hint {{ font-size: 12px; color: {MUTED}; padding: 3px 9px; border-radius: 999px; background: rgba(255,255,255,0.05); }}
.empty {{ font-size: 13px; color: {MUTED}; padding: 14px; }}
switch {{ min-width: 34px; min-height: 20px; border-radius: 10px; background: rgba(255,255,255,0.14); border: none; }}
switch:checked {{ background: {BLUE}; }}
switch slider {{ min-width: 14px; min-height: 14px; border-radius: 7px; background: {PAPER}; border: none; box-shadow: none; }}
switch:checked slider {{ background: {INK}; }}
"""
INK, SURF, RAISED, RULE, PAPER, STRONG, SEC, MUTED = tint(INK, SURF, RAISED, RULE, PAPER, STRONG, SEC, MUTED)


def svg_icon(name, size=20, color=SEC, width=1.7):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size * 2}" height="{size * 2}" viewBox="0 0 24 24" '
           f'fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round">'
           f'<path d="{P[name]}"/></svg>')
    try:
        img = Gtk.Image.new_from_paintable(Gdk.Texture.new_from_bytes(GLib.Bytes.new(svg.encode())))
    except GLib.Error:
        img = Gtk.Image()
    img.set_pixel_size(size)
    return img


def label(text="", *classes, xalign=0.0, ellipsize=False, markup=False):
    lab = Gtk.Label(xalign=xalign)
    if markup:
        lab.set_markup(text)
    else:
        lab.set_text(text)
    for c in classes:
        lab.add_css_class(c)
    if ellipsize:
        lab.set_ellipsize(3)
    return lab


def esc(s):
    return GLib.markup_escape_text(str(s))


def tilde(path):
    s = str(path)
    h = str(HOME)
    return "~" + s[len(h):] if s == h or s.startswith(h + "/") else s


def when(ts):
    if not ts:
        return ""
    d = time.localtime(ts)
    today = time.localtime()
    if d.tm_yday == today.tm_yday and d.tm_year == today.tm_year:
        return time.strftime("today %H:%M", d)
    if time.localtime(ts + 86400).tm_yday == today.tm_yday:
        return time.strftime("yesterday %H:%M", d)
    return time.strftime("%a %d %b %H:%M", d)


def score(query, *fields):
    """How well the query matches: name prefix > word prefix > substring > fuzzy-ish."""
    q = query.lower()
    best = 0
    for i, f in enumerate(fields):
        if not f:
            continue
        f = f.lower()
        weight = 1.0 if i == 0 else 0.8
        if f == q:
            s = 100
        elif f.startswith(q):
            s = 90
        elif any(w.startswith(q) for w in re.split(r"[\s\-_.;/]+", f)):
            s = 75
        elif q in f:
            s = 55
        else:
            continue
        best = max(best, s * weight)
    return best


# ---- sums ---------------------------------------------------------------
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
       ast.Pow: operator.pow, ast.Mod: operator.mod, ast.FloorDiv: operator.floordiv,
       ast.USub: operator.neg, ast.UAdd: operator.pos}


def calc(text):
    t = text.strip().lstrip("=").replace("×", "*").replace("÷", "/").replace("^", "**").replace(",", "")
    if not t or not re.fullmatch(r"[\d\s.+\-*/%()]+", t) or not re.search(r"\d", t) \
            or not re.search(r"[+\-*/%]", t.strip("-")):
        return None

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and abs(b) > 100:
                raise ValueError
            return OPS[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in OPS:
            return OPS[type(n.op)](ev(n.operand))
        raise ValueError
    try:
        v = ev(ast.parse(t, mode="eval"))
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError, TypeError):
        return None
    if isinstance(v, float):
        if v != v or v in (float("inf"), float("-inf")):
            return None
        v = round(v, 10)
        if v.is_integer():
            v = int(v)
    return f"{v:,}" if isinstance(v, int) else f"{v:,.10g}"


# ---- Settings -----------------------------------------------------------
# COSMIC Settings pages (cosmic-settings <page>) with the words people use.
SETTINGS = [
    ("Appearance", "appearance", "theme dark light accent colour color style icons font"),
    ("Wallpaper", "wallpaper", "background desktop picture"),
    ("Displays", "displays", "screen monitor resolution scale night light refresh"),
    ("Sound", "sound", "audio volume speaker microphone output input"),
    ("Wi-Fi", "wireless", "wifi wireless network internet"),
    ("Network", "wired", "ethernet wired network proxy"),
    ("VPN", "vpn", "vpn tunnel wireguard"),
    ("Bluetooth", "bluetooth", "devices headphones pair"),
    ("Power & battery", "power", "battery sleep suspend energy"),
    ("Keyboard", "keyboard", "layout input language typing"),
    ("Keyboard shortcuts", "keyboard", "shortcuts keys hotkeys bindings super"),
    ("Mouse", "mouse", "pointer cursor speed scroll"),
    ("Touchpad", "touchpad", "trackpad gestures tap scroll"),
    ("Dock", "dock", "dock apps bottom"),
    ("Panel", "panel", "top bar panel"),
    ("Workspaces", "workspaces", "virtual desktops"),
    ("Window management", "window-management", "windows tiling focus super key"),
    ("Date & time", "date-time", "clock timezone date"),
    ("Region & language", "region-language", "language locale formats"),
    ("Users", "users", "accounts password login"),
    ("Default apps", "default-apps", "browser email default applications"),
    ("Startup apps", "startup-apps", "autostart login apps"),
    ("Storage", "about", "disk space free storage"),
    ("About this computer", "about", "system version hardware name"),
    ("Accessibility", "accessibility", "zoom magnifier screen reader contrast on-screen keyboard"),
    ("Apps", "applications", "applications installed"),
    ("Models & providers", "demesne-models", "model provider account sign in claude openai anthropic api key"),
    ("Agents & trust", "demesne-trust", "agents sandbox charter default agent allow revoke undo snapshots"),
]


class Switch:
    """A setting that switches right in its row: a COSMIC config key holding true/false."""

    def __init__(self, title, path, icon, words, invert=False):
        self.title, self.path, self.icon, self.words, self.invert = title, COSMIC / path, icon, words, invert

    def get(self):
        try:
            v = self.path.read_text().strip() == "true"
        except OSError:
            v = False
        return v != self.invert

    def set(self, on):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text("true" if on != self.invert else "false")
        except OSError:
            pass


SWITCHES = [
    Switch("Dark style", "com.system76.CosmicTheme.Mode/v1/is_dark", "moon", "dark mode light theme night appearance"),
    Switch("Do not disturb", "com.system76.CosmicNotifications/v1/do_not_disturb", "bell",
           "notifications quiet focus silence alerts"),
]


# ---- files in your home -------------------------------------------------
class FileIndex:
    """Names of files and folders under ~, rebuilt in the background now and then."""

    SKIP = {"node_modules", "__pycache__", "target", "venv", ".venv", "site-packages", "Trash"}
    LIMIT = 80000

    def __init__(self):
        self.entries = []
        self.built = 0
        self.lock = threading.Lock()
        self.busy = False

    def refresh(self, max_age=180):
        if self.busy or time.time() - self.built < max_age:
            return
        self.busy = True
        threading.Thread(target=self._build, daemon=True).start()

    def _build(self):
        out, stack = [], [(str(HOME), 0)]
        while stack and len(out) < self.LIMIT:
            path, depth = stack.pop()
            try:
                with os.scandir(path) as it:
                    for e in it:
                        n = e.name
                        if n.startswith(".") or n in self.SKIP:
                            continue
                        try:
                            is_dir = e.is_dir(follow_symlinks=False)
                        except OSError:
                            continue
                        out.append((n.lower(), e.path, is_dir))
                        if is_dir and depth < 6:
                            stack.append((e.path, depth + 1))
            except OSError:
                continue
        with self.lock:
            self.entries = out
            self.built = time.time()
        self.busy = False

    def find(self, query, limit=6):
        q = query.lower()
        with self.lock:
            entries = self.entries
        hits = []
        for name, path, is_dir in entries:
            if q not in name:
                continue
            s = 90 if name.startswith(q) else 70 if re.search(r"(^|[\s\-_.])" + re.escape(q), name) else 50
            s -= path.count("/") * 0.5  # shallower first
            if is_dir:
                s += 3
            hits.append((s, path, is_dir))
            if len(hits) > 400:
                break
        hits.sort(key=lambda h: -h[0])
        return hits[:limit]


def folder_count(path):
    try:
        return sum(1 for e in os.scandir(path) if not e.name.startswith("."))
    except OSError:
        return None


# ---- results ------------------------------------------------------------
class Result:
    def __init__(self, kind, title, sub="", icon="app", score=0, run=None, alt=None, key=None,
                 gicon=None, switch=None, action=None, mono_sub=False, ask=False):
        self.kind, self.title, self.sub, self.icon, self.score = kind, title, sub, icon, score
        self.run, self.alt, self.key, self.gicon, self.switch = run, alt, key, gicon, switch
        self.action, self.mono_sub, self.ask = action, mono_sub, ask


GROUPS = [("app", "Apps"), ("file", "Files"), ("setting", "Settings"), ("ledger", "Ledger")]


STOPWORDS = {"what", "which", "where", "when", "that", "this", "with", "from", "have", "make", "into", "about",
             "taking", "could", "would", "should", "please", "there", "their", "them", "then", "than", "your",
             "mine", "some", "does", "will", "just", "also", "like", "want", "need", "show", "tell", "help"}


def looks_like_sentence(q):
    words = q.split()
    return len(words) >= 3 or q.rstrip().endswith("?")


class Search(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.demesne.Search", flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.window = None
        self.files = FileIndex()
        self.ledger = []
        self.results = []
        self.sel = 0
        self.rows = []
        self.armed = None  # a Ledger Undo waiting for its second press
        self.apps = False  # opened with --apps: an empty box lists every app
        self._pointer = None  # where the pointer last was, in the window
        self.state = self._load_state()

    # ---- lifecycle -------------------------------------------------------
    def do_command_line(self, cmdline):
        args = cmdline.get_arguments()[1:]
        first = self.window is None
        if first:
            self._build()
            self._watch_self()
        if "--background" in args and first:
            self.hold()
            self.files.refresh(0)
            if "--show" in args:
                self.show()
        elif "--hide" in args:
            self.hide()
        elif "--apps" in args:
            # Super A on the apps view closes it; on the plain box it switches.
            if self.window.get_visible() and self.apps:
                self.hide()
            else:
                self.show(apps=True)
        else:
            self.toggle()
        return 0

    def toggle(self):
        if self.window.get_visible():
            self.hide()
        else:
            self.show()

    def show(self, apps=False):
        self.apps = apps
        self.entry.set_placeholder_text("Open an app, or ask" if apps else "Find anything, or ask")
        self.keyhint.set_label("Super A" if apps else "Super Space")
        self.entry.set_text("")
        self.armed = None
        self._place()
        self.files.refresh()
        self._load_ledger()
        self.update()
        self.window.set_visible(True)
        self.window.present()
        self.entry.grab_focus()

    def hide(self):
        self.window.set_visible(False)
        self._reload_if_stale()

    def _on_active(self, window, _pspec):
        if window.is_active():
            self._was_active = True
        elif getattr(self, "_was_active", False) and window.get_visible():
            self._was_active = False
            GLib.timeout_add(120, self._away)

    def _away(self):
        if self.window.get_visible() and not self.window.is_active():
            self.hide()
        return False

    # `demesne update` replaces these files under the running search; start
    # again on the new code the next time it is put away.
    def _watch_self(self):
        here = Gio.File.new_for_path(os.path.dirname(os.path.abspath(__file__)))
        try:
            self._monitor = here.monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
            self._monitor.connect("changed", lambda *_: setattr(self, "_stale", True))
        except GLib.Error:
            pass

    def _theme_changed(self):
        """Another theme: start again in its colours (now, unless it is open)."""
        self._stale = True
        if not self.window.get_visible():
            self._reload_if_stale()

    def _reload_if_stale(self):
        if getattr(self, "_stale", False):
            sys.stdout.flush()
            # The new one needs the preload back.
            env = dict(os.environ, **({"LD_PRELOAD": PRELOAD} if PRELOAD else {}))
            os.execve(sys.executable, [sys.executable, os.path.abspath(__file__), "--background"], env)

    def _load_state(self):
        try:
            return json.loads(STATE.read_text())
        except (OSError, ValueError):
            return {}

    def _save_state(self):
        try:
            STATE.parent.mkdir(parents=True, exist_ok=True)
            STATE.write_text(json.dumps(self.state, indent=1))
        except OSError:
            pass

    def _remember(self, key):
        recent = [k for k in self.state.get("recent", []) if k != key]
        self.state["recent"] = [key] + recent[:19]
        self._save_state()

    # ---- building --------------------------------------------------------
    def _build(self):
        provider = Gtk.CssProvider()
        provider.load_from_string(retint(CSS))
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        if theme:
            theme.watch(self._theme_changed)
        self.window = Gtk.Window(application=self, title="Search")
        self.window.add_css_class("dm-search")
        self.window.set_decorated(False)
        if Layer and Layer.is_supported():
            Layer.init_for_window(self.window)
            Layer.set_namespace(self.window, "demesne-search")
            Layer.set_layer(self.window, Layer.Layer.TOP)
            Layer.set_anchor(self.window, Layer.Edge.TOP, True)
            Layer.set_keyboard_mode(self.window, Layer.KeyboardMode.ON_DEMAND)
            Layer.set_exclusive_zone(self.window, 0)
        self.window.connect("notify::is-active", self._on_active)
        if (Gtk.get_major_version(), Gtk.get_minor_version()) >= (4, 22) and not os.environ.get("DEMESNE_NO_BLUR"):
            self.window.add_css_class("blurred")

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        outer.set_size_request(WIDTH, -1)
        outer.set_margin_bottom(30)
        outer.set_margin_start(24)
        outer.set_margin_end(24)
        self.window.set_child(outer)

        beam = Gtk.Box(spacing=12)
        beam.add_css_class("glass")
        beam.add_css_class("beam")
        self.lead = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=120)
        self.lead.add_named(svg_icon("search", 20, MUTED), "search")
        mark = label("d<span color='#A9C4FF'>.</span>", "mark-big", markup=True)
        self.lead.add_named(mark, "mark")
        self.lead.set_valign(Gtk.Align.CENTER)
        beam.append(self.lead)
        self.entry = Gtk.Entry(hexpand=True, placeholder_text="Find anything, or ask")
        self.entry.add_css_class("query")
        self.entry.set_valign(Gtk.Align.CENTER)
        self.entry.connect("changed", lambda *_: self.update())
        self.entry.connect("activate", lambda *_: self.activate_sel())
        beam.append(self.entry)
        self.keyhint = label("Super Space", "kbd")
        self.keyhint.set_valign(Gtk.Align.CENTER)
        beam.append(self.keyhint)
        outer.append(beam)

        self.drop = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.drop.add_css_class("glass")
        self.drop.add_css_class("drop")
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        # The list of every app is longer than the screen: it scrolls here.
        self.scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER,
                                         propagate_natural_height=True, max_content_height=MAX_LIST)
        self.scroll.set_child(self.list)
        self.drop.append(self.scroll)
        outer.append(self.drop)

        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._key)
        self.window.add_controller(keys)

    def _place(self):
        """The beam sits about a fifth of the way down the screen it opens on."""
        if not (Layer and Layer.is_supported()):
            return
        display = Gdk.Display.get_default()
        monitors = display.get_monitors()
        height = 900
        if monitors.get_n_items():
            height = monitors.get_item(0).get_geometry().height
        Layer.set_margin(self.window, Layer.Edge.TOP, int(height * 0.2))

    # ---- keys ------------------------------------------------------------
    def _key(self, _ctl, keyval, _code, mods):
        ctrl = bool(mods & Gdk.ModifierType.CONTROL_MASK)
        if keyval == Gdk.KEY_Escape:
            if self.armed:
                self.armed = None
                self.render()
            elif self.entry.get_text():
                self.entry.set_text("")
            else:
                self.hide()
            return True
        if keyval in (Gdk.KEY_Down, Gdk.KEY_Up) or (ctrl and keyval in (Gdk.KEY_n, Gdk.KEY_p)):
            step = 1 if keyval in (Gdk.KEY_Down, Gdk.KEY_n) else -1
            if self.results:
                self.sel = (self.sel + step) % len(self.results)
                self.armed = None
                self.render()
            return True
        if keyval == Gdk.KEY_Tab:
            for i, r in enumerate(self.results):
                if r.ask:
                    self.sel = i
                    self.render()
            return True
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.activate_sel(alt=ctrl)
            return True
        return False

    # ---- searching -------------------------------------------------------
    def _load_ledger(self):
        if not shutil.which("demesne"):
            return

        def work():
            try:
                out = subprocess.run(["demesne", "ledger", "--json", "--since", "30 days ago"],
                                     capture_output=True, text=True, timeout=8).stdout
                sessions = json.loads(out or "[]")
            except (OSError, ValueError, subprocess.SubprocessError):
                sessions = []
            GLib.idle_add(self._ledger_loaded, sessions)
        threading.Thread(target=work, daemon=True).start()

    def _ledger_loaded(self, sessions):
        self.ledger = [s for s in sessions if isinstance(s, dict)]
        self.update(keep_sel=True)
        return False

    def _ledger_result(self, s, sc):
        files = s.get("files") or []
        what = f"{len(files)} file{'s' if len(files) != 1 else ''} changed"
        steps = s.get("steps") or []
        if steps and not files:
            what = f"{len(steps)} step{'s' if len(steps) != 1 else ''}"
        project = s.get("project") or ""
        title = (s.get("title") or
                 f"{(s.get('agent') or 'Agent').capitalize()} in {tilde(project) if project else 'the Keep'}")
        if s.get("title") and project:
            what += f" in {tilde(project)}"
        sub = f"{what} · {when(s.get('start'))}"
        undo = files and s.get("end")
        return Result("ledger", title, sub, "undo", sc, key="ledger:" + str(s.get("session")),
                      run=lambda: self._spawn(["demesne-ledger-app"]),
                      action=("Undo", lambda: self._undo(s)) if undo else None)

    def _app_results(self, q):
        out = []
        for info in Gio.AppInfo.get_all():
            if not info.should_show():
                continue
            kw = ""
            if isinstance(info, Gio.DesktopAppInfo):
                kw = " ".join(info.get_keywords() or []) + " " + (info.get_generic_name() or "")
            exe = os.path.basename(info.get_executable() or "")
            sc = score(q, info.get_display_name(), kw, exe)
            if sc:
                out.append(Result("app", info.get_display_name(), "app", "app", sc + 2, gicon=info.get_icon(),
                                  key="app:" + (info.get_id() or ""), run=lambda i=info: self._launch(i)))
        return out

    def _all_apps(self):
        """Every app, by name: what Super A opens on."""
        out = []
        for info in Gio.AppInfo.get_all():
            if info.should_show():
                out.append(Result("app", info.get_display_name(), "", "app", gicon=info.get_icon(),
                                  key="app:" + (info.get_id() or ""), run=lambda i=info: self._launch(i)))
        out.sort(key=lambda r: r.title.casefold())
        return out

    def _file_result(self, path, is_dir, sc):
        p = pathlib.Path(path)
        if is_dir:
            n = folder_count(path)
            sub = tilde(path) + (f" · {n} item{'s' if n != 1 else ''}" if n is not None else "")
        else:
            sub = tilde(p.parent)
        return Result("file", "Home" if p == HOME else p.name, sub, "folder" if is_dir else "doc", sc, mono_sub=True, key="file:" + path,
                      run=lambda: self._open_uri(p.as_uri()), alt=lambda: self._open_uri(p.parent.as_uri()))

    def _setting_results(self, q):
        out = []
        for sw in SWITCHES:
            sc = score(q, sw.title, sw.words)
            if sc:
                out.append(Result("setting", sw.title, "Settings", sw.icon, sc, switch=sw,
                                  run=lambda s=sw: (s.set(not s.get()), self.render())))
        for title, page, words in SETTINGS:
            sc = score(q, title, words)
            if sc:
                out.append(Result("setting", title, "Settings", "disk" if title == "Storage" else "gear", sc,
                                  key="setting:" + page,
                                  run=lambda pg=page: self._spawn(["cosmic-settings", pg])))
        return out

    def _ask_result(self, q, top):
        model = ""
        where = "~"
        try:
            st = json.loads(COMPOSER_STATE.read_text())
            model = (st.get("model") or "").split("/")[-1]
            where = tilde(st.get("workspace") or HOME)
        except (OSError, ValueError, AttributeError):
            pass
        if top:
            return Result("ask", "Ask Demesne", f"Sees {where} · nothing changes without you", ask=True,
                          score=0, key=model, run=lambda: self._ask(q))
        return Result("ask", f"Ask Demesne “{q}”", "", ask=True, score=0, key="", run=lambda: self._ask(q))

    def update(self, keep_sel=False):
        q = self.entry.get_text().strip()
        sentence = looks_like_sentence(q)
        self.lead.set_visible_child_name("mark" if sentence else "search")
        self.keyhint.set_visible(not q)
        results = []
        if not q:
            results = self._all_apps() if self.apps else self._recent()
        else:
            v = calc(q)
            if v is not None:
                results.append(Result("calc", v, f"{q.strip().lstrip('=')} =", "equals", 200,
                                      run=lambda val=v: self._copy(val.replace(",", "")), action=None))
            found = self._app_results(q) + self._setting_results(q)
            if len(q) >= 2:
                found += [self._file_result(p, d, s) for s, p, d in self.files.find(q)]
                for s in self.ledger:
                    hay = " ".join([s.get("agent") or "", s.get("project") or ""] + (s.get("files") or [])[:50])
                    sc = score(q, hay)
                    if sc:
                        found.append(self._ledger_result(s, sc - 10))
            if sentence:
                results = [self._ask_result(q, True)]
                # A sentence rarely matches anything whole; its words might.
                for w in re.findall(r"[a-z]{4,}", q.lower()):
                    if w not in STOPWORDS:
                        found += self._app_results(w) + self._setting_results(w)
                        if w == "home":
                            found.append(self._file_result(str(HOME), True, 60))
                also, seen = [], set()
                for r in sorted(found, key=lambda r: -r.score):
                    if r.title not in seen and len(also) < 2:
                        seen.add(r.title)
                        also.append(r)
                results += also
                for r in also:
                    r.kind = "also"
            else:
                found.sort(key=lambda r: -r.score)
                if found and not results:
                    top = found.pop(0)
                    top.kind = "top:" + top.kind
                    results.append(top)
                caps = {"app": 4, "file": 4, "setting": 3, "ledger": 2}
                for kind, _name in GROUPS:
                    results += [r for r in found if r.kind == kind][:caps[kind]]
                results.append(self._ask_result(q, False))
        self.results = results
        if not keep_sel or self.sel >= len(results):
            self.sel = 0
        self.render()

    def _recent(self):
        out = []
        apps = {a.get_id(): a for a in Gio.AppInfo.get_all() if a.get_id()}
        for key in self.state.get("recent", [])[:3]:
            kind, _, ident = key.partition(":")
            if kind == "app" and ident in apps:
                a = apps[ident]
                out.append(Result("recent", a.get_display_name(), "app", "app", gicon=a.get_icon(), key=key,
                                  run=lambda i=a: self._launch(i)))
            elif kind == "file" and os.path.exists(ident):
                r = self._file_result(ident, os.path.isdir(ident), 0)
                r.kind = "recent"
                out.append(r)
            elif kind == "setting":
                for title, page, _w in SETTINGS:
                    if page == ident:
                        out.append(Result("recent", title, "Settings", "gear", key=key,
                                          run=lambda pg=page: self._spawn(["cosmic-settings", pg])))
                        break
        seen = {r.key for r in out}
        for item in Gtk.RecentManager.get_default().get_items()[:6]:
            if len(out) >= 4:
                break
            uri = item.get_uri()
            if not uri.startswith("file://"):
                continue
            path = Gio.File.new_for_uri(uri).get_path()
            if path and os.path.exists(path) and "file:" + path not in seen:
                r = self._file_result(path, os.path.isdir(path), 0)
                r.kind = "recent"
                out.append(r)
        if self.ledger:
            r = self._ledger_result(self.ledger[0], 0)
            r.kind = "recent"
            out.append(r)
        return out

    # ---- drawing ---------------------------------------------------------
    def render(self):
        while (c := self.list.get_first_child()):
            self.list.remove(c)
        self.rows = []
        q = self.entry.get_text().strip()
        if not self.results and not q:
            box = self._res_box()
            box.append(label("Nothing recent yet. Type to find an app, a file, a setting, or ask Demesne.", "empty"))
            self._hints(box)
            self.list.append(box)
            self.scroll.set_min_content_height(min(self.list.measure(Gtk.Orientation.VERTICAL, -1)[1], MAX_LIST))
            return
        box = None
        last_group = None
        names = dict(GROUPS)
        for i, r in enumerate(self.results):
            if r.ask and r.sub:  # the sentence row: its own lit box above the rest
                row = self._row(r, i, ask=True)
                self.list.append(row)
                continue
            group = ("Recent" if r.kind == "recent" else "Top hit" if r.kind.startswith("top:")
                     else "Also" if r.kind == "also" else "" if r.kind in ("ask", "calc") else names.get(r.kind, ""))
            if box is None:
                box = self._res_box()
                if self.list.get_first_child():
                    box.set_margin_top(10)
                self.list.append(box)
            first_in_box = box.get_first_child() is None
            if group and group != last_group:
                g = label(group, "grp")
                if not first_in_box:
                    g.add_css_class("line")
                box.append(g)
                row = self._row(r, i)
            else:
                row = self._row(r, i)
                if not first_in_box:
                    row.add_css_class("line")
            if r.kind.startswith("top:"):
                row.add_css_class("tall")
            last_group = group if group else last_group
            box.append(row)
        if box is not None and not q and not self.apps:
            self._hints(box)
        # The window is as tall as its results, up to where the list scrolls.
        tall = self.list.measure(Gtk.Orientation.VERTICAL, -1)[1]
        self.scroll.set_min_content_height(min(tall, MAX_LIST))
        GLib.idle_add(self._reveal_sel)

    def _reveal_sel(self, tries=0):
        """Keep the chosen row in view when the list scrolls."""
        if not self.results or self.sel >= len(self.rows):
            return False
        adj = self.scroll.get_vadjustment()
        if self.sel == 0:
            adj.set_value(0)
            return False
        sel = self.sel
        ok, rect = self.rows[sel].compute_bounds(self.list)
        if not ok or rect.get_height() <= 1:
            # The rows were just rebuilt and are not laid out yet: look again.
            if tries < 8:
                GLib.timeout_add(16, lambda: self.sel == sel and self._reveal_sel(tries + 1) and False)
            return False
        top, bottom = rect.get_y(), rect.get_y() + rect.get_height()
        if top < adj.get_value():
            adj.set_value(top)
        elif bottom > adj.get_value() + adj.get_page_size():
            adj.set_value(bottom - adj.get_page_size())
        return False

    def _res_box(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.add_css_class("res")
        box.set_overflow(Gtk.Overflow.HIDDEN)
        return box

    def _hints(self, box):
        flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, column_spacing=6, row_spacing=6,
                           max_children_per_line=10)
        flow.add_css_class("hints")
        for h in ("Apps", "Files", "Settings", "Ledger", "= sums", "A sentence asks Demesne"):
            flow.append(label(h, "hint"))
        box.append(flow)

    def _row(self, r, i, ask=False):
        row = Gtk.Box(spacing=12)
        row.add_css_class("row")
        if ask:
            row.add_css_class("ask")
        if i == self.sel:
            row.add_css_class("sel")
        if r.ask:
            icon = label("d<span color='#A9C4FF'>.</span>", "mark", markup=True)
            icon.set_size_request(20, -1)
        elif r.gicon:
            icon = Gtk.Image.new_from_gicon(r.gicon)
            icon.set_pixel_size(20)
        else:
            icon = svg_icon(r.icon, 20, BRIGHT if i == self.sel else SEC)
        icon.set_valign(Gtk.Align.CENTER)
        row.append(icon)
        if ask:
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
            col.append(label(r.title, "title"))
            col.append(label(r.sub, "sub", ellipsize=True))
            col.set_hexpand(True)
            row.append(col)
        else:
            t = label(r.title, "title", ellipsize=not r.sub)
            t.set_valign(Gtk.Align.CENTER)
            row.append(t)
            if r.sub:
                s = label(r.sub, "sub", ellipsize=True)
                if r.mono_sub:
                    s.add_css_class("mono")
                s.set_valign(Gtk.Align.CENTER)
                s.set_hexpand(True)
                row.append(s)
            else:
                t.set_hexpand(True)
        end = Gtk.Box(spacing=8, valign=Gtk.Align.CENTER)
        if r.switch:
            sw = Gtk.Switch(active=r.switch.get(), valign=Gtk.Align.CENTER)
            sw.connect("state-set", lambda _w, on, s=r.switch: (s.set(on), False)[1])
            end.append(sw)
        elif r.action:
            name, fn = r.action
            armed = self.armed == r.key
            b = Gtk.Button(child=label(f"{name}?" if armed else name, "act"))
            b.add_css_class("flat")
            b.set_has_frame(False)
            if armed:
                b.get_child().add_css_class("confirm")
            b.connect("clicked", lambda *_a, rr=r: self._press_action(rr))
            end.append(b)
        if ask and r.key:
            end.append(label(r.key, "pill"))
        if i == self.sel and not r.switch and not r.action:
            hint = {"calc": "↵ Copy", "ask": "↵"}.get(r.kind, "↵ Open")
            if r.kind.startswith("top:") or r.kind in ("calc",) or ask:
                end.append(label(hint, "kbd"))
            elif r.ask:
                end.append(label("Tab", "kbd"))
            else:
                end.append(label("↵", "kbd"))
        elif r.ask and not ask:
            end.append(label("Tab", "kbd"))
        row.append(end)
        click = Gtk.GestureClick()
        click.connect("released", lambda *_a, n=i: self._click(n))
        row.add_controller(click)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", lambda _c, x, y, n=i, w=row: self._hover(n, w, x, y))
        row.add_controller(motion)
        self.rows.append(row)
        return row

    def _hover(self, n, row, x, y):
        # Only a pointer that really moved chooses a row. The rows are rebuilt
        # on every key press, and a row drawn under a resting pointer must not
        # take the selection back from the arrow keys.
        at = row.translate_coordinates(self.window, x, y)
        at = (round(at[0]), round(at[1])) if at else None
        if at == self._pointer:
            return
        self._pointer = at
        if n != self.sel:
            self.sel = n
            for j, row in enumerate(self.rows):
                (row.add_css_class if j == n else row.remove_css_class)("sel")

    def _click(self, n):
        self.sel = n
        self.activate_sel()

    def _press_action(self, r):
        if self.armed == r.key:
            self.armed = None
            r.action[1]()
        else:
            self.armed = r.key  # destructive: the first press only asks
        self.render()

    # ---- doing -----------------------------------------------------------
    def activate_sel(self, alt=False):
        if not self.results:
            return
        r = self.results[self.sel]
        if r.switch:
            r.switch.set(not r.switch.get())
            self.render()
            return
        fn = r.alt if (alt and r.alt) else r.run
        if r.key and r.kind not in ("ask",) and not r.key.startswith("ledger:"):
            self._remember(r.key)
        if fn:
            keep = fn()
            if keep is not True:
                self.hide()

    def _ctx(self):
        return self.window.get_display().get_app_launch_context()

    def _launch(self, info):
        try:
            info.launch([], self._ctx())
        except GLib.Error as e:
            print("launch failed:", e, file=sys.stderr)

    def _open_uri(self, uri):
        try:
            Gio.AppInfo.launch_default_for_uri(uri, self._ctx())
        except GLib.Error as e:
            print("open failed:", e, file=sys.stderr)

    def _spawn(self, argv):
        try:
            subprocess.Popen(argv, start_new_session=True, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as e:
            print("spawn failed:", e, file=sys.stderr)

    def _copy(self, text):
        self.window.get_display().get_clipboard().set(text)

    def _ask(self, q):
        self._spawn(["demesne-composer", "--ask", q])

    def _undo(self, s):
        def work():
            subprocess.run(["demesne", "undo", str(s.get("session"))], capture_output=True, timeout=60)
            GLib.idle_add(lambda: (self._load_ledger(), False)[1])
        threading.Thread(target=work, daemon=True).start()


def main():
    return Search().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
