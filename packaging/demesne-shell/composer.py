"""The Demesne composer: press Super anywhere, say what to do.

A glass bar at the bottom of the screen, over whatever is open. It talks to
the Demesne engine (the agent harness's daemon), so chats, models, tools and
permissions are the same as in the Demesne app. Nothing else stays on screen:
one slim pill at the top right shows only when something needs you (the
engine stopped, context nearly full, a task changed files) and fades. A turn runs in
place above the input, and asks for permission there. Esc closes it; the turn
keeps running.

Runs as one background process per session (started at login with
--background); pressing Super runs `demesne-composer`, which toggles it.
"""
import json
import math
import subprocess
import os
import pathlib
import re
import sys
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
import cairo  # noqa: E402
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402
from gi.repository import Gtk4LayerShell as Layer  # noqa: E402

# The wrapper preloads gtk4-layer-shell for this process, and it is loaded by
# now. Anything started from here must not inherit it: it pulls GTK 4 into
# GTK 3 apps (Claude, ChatGPT), which then abort as they start.
PRELOAD = os.environ.pop("LD_PRELOAD", None)
_others = [p for p in re.split(r"[ :]+", PRELOAD or "") if p and "libgtk4-layer-shell" not in p]
if _others:
    os.environ["LD_PRELOAD"] = ":".join(_others)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import demesne_engine as engine  # noqa: E402
import markdown_gtk as md  # noqa: E402
# Errands (demesne-automation): a when in what you type makes it an errand.
for _p in (os.environ.get("DEMESNE_AUTOMATION_DIR"), "/usr/share/demesne/automation",
           os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "demesne-automation")):
    if _p and os.path.isdir(_p) and _p not in sys.path:
        sys.path.append(_p)
try:
    import errands  # noqa: E402
except ImportError:
    errands = None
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
import time  # noqa: E402
import subprocess  # noqa: E402


def pulse_running():
    """Whether the top bar's middle island (demesne-pulse) is up."""
    try:
        return subprocess.run(["pgrep", "-x", "demesne-pulse"], capture_output=True, timeout=1).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False

HOME = pathlib.Path.home()
STATE = pathlib.Path(os.environ.get("XDG_STATE_HOME", HOME / ".local/state")) / "demesne" / "composer.json"

INK, SURF, RAISED, RULE = "#08090D", "#0E1016", "#181B23", "#1F2330"
PAPER, STRONG, SEC, MUTED = "#DCDEE2", "#E8EBF4", "#B3B7BD", "#80858C"
BLUE, AMBER, GREEN, RED, EDGE = "#8FB0FB", "#E7B96A", "#71C994", "#EF8B8B", "#333949"
# Context this full (percent) gets the pill once, with a way to make room.
NEARLY_FULL = 85
HAIR = "rgba(255,255,255,0.09)"
INK, SURF, RAISED, RULE, PAPER, STRONG, SEC, MUTED, EDGE = tint(INK, SURF, RAISED, RULE, PAPER, STRONG, SEC,
                                                                MUTED, EDGE)

P = dict(
    folder="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z",
    term="M4 5h16v14H4zM8 10l2.5 2L8 14M13 14h3",
    file="M7 3h7l4 4v14H7zM14 3v4h4",
    pc="M4 5h16v11H4zM9 20h6M12 16v4",
    cube="M12 3l8 4.5v9L12 21l-8-4.5v-9zM12 12l8-4.5M12 12v9M12 12L4 7.5",
    undo="M9 14 4 9l5-5M4 9h10a6 6 0 0 1 0 12h-3",
    plus="M12 5v14M5 12h14",
    up="M12 19V5M6 11l6-6 6 6",
    stop="M7 7h10v10H7z",
    search="M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4-4",
    pen="M4 20h4L19 9l-4-4L4 16zM14 6l4 4",
    globe="M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c3 3.5 3 14.5 0 18M12 3c-3 3.5-3 14.5 0 18",
    people="M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 6.5M18 14a6 6 0 0 1 3.5 6",
    trash="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13",
    move="M5 12h14M13 6l6 6-6 6",
    x="M7 7l10 10M17 7 7 17",
    target="M12 5a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM12 2v3M12 19v3M2 12h3M19 12h3",
    clock="M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17zM12 7.5V12l3 2",
    branch="M7 4v12M7 16a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM17 4a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM17 8c0 4-10 3-10 8",
)

TOOLS = {
    "read_file": ("Read", "search", BLUE), "read_files": ("Read", "search", BLUE),
    "list_files": ("List", "folder", BLUE), "search_files": ("Search", "search", BLUE),
    "edit_file": ("Edit", "pen", AMBER), "write_file": ("Write", "pen", AMBER),
    "move_path": ("Move", "move", AMBER), "delete_path": ("Delete", "trash", RED),
    "run_command": ("Run", "term", BLUE), "command_logs": ("Logs", "term", BLUE),
    "command_stop": ("Stop", "stop", BLUE), "wait_for": ("Wait", "term", MUTED),
    "git_status": ("Git", "branch", BLUE), "git_diff": ("Diff", "branch", BLUE),
    "git_history": ("History", "branch", BLUE), "ask_user": ("Ask", "people", AMBER),
}
MD_COLORS = dict(paper=PAPER, strong=STRONG, muted=MUTED, sec=SEC, blue=BLUE,
                 rule="rgba(255,255,255,0.12)", chip="#262A35")
CHANGES = {"edit_file", "write_file", "move_path", "delete_path"}
MODES = [("ask", "Ask", PAPER), ("auto", "Auto", AMBER), ("plan", "Plan", BLUE)]

CSS = f"""
window.dm-layer {{ background: transparent; color: {PAPER};
  font-family: "Inter", "Inter Variable", sans-serif; }}
.glass {{
  border-radius: 16px;
  background-image: radial-gradient(circle at 0% 0%, rgba(255,255,255,0.10), transparent 60%),
                    linear-gradient(180deg, rgba(44,47,58,0.86), rgba(16,18,24,0.93));
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.14), 0 0 0 1px rgba(255,255,255,0.10),
              0 18px 40px -16px rgba(0,0,0,0.85);
  margin: 0 18px 18px 18px;
}}
.chat-chip {{ border-radius: 999px; padding: 3px 12px; min-height: 0; background: none; box-shadow: none;
  border: 1px solid rgba(255,255,255,0.10); }}
.chat-chip label {{ font-size: 12px; color: {SEC}; }}
.chat-chip.on {{ background: rgba(143,176,251,0.16); border-color: rgba(143,176,251,0.5); }}
.chat-chip.on label {{ color: {STRONG}; }}
.chat-row {{ border-radius: 8px; padding: 6px 10px; background: none; box-shadow: none; border: none; }}
.chat-row:hover {{ background: rgba(255,255,255,0.06); }}
.chat-row.on {{ background: rgba(143,176,251,0.14); }}
.notice.glass {{ border-radius: 999px; margin: 0 18px 0 18px; padding: 7px 8px 7px 16px; }}
.notice button.act {{ border-radius: 999px; min-height: 0; padding: 4px 12px; background: rgba(255,255,255,0.09);
  border: none; box-shadow: none; }}
.notice button.act label {{ font-size: 12px; color: {STRONG}; }}
window.blurred .glass {{
  backdrop-filter: blur(24px);
  background-image: radial-gradient(circle at 0% 0%, rgba(255,255,255,0.10), transparent 60%),
                    linear-gradient(180deg, rgba(44,47,58,0.62), rgba(16,18,24,0.78));
}}
.hair-top {{ border-top: 1px solid {HAIR}; }}
textview.input, textview.input text {{ background: transparent; color: {STRONG}; font-size: 16px; caret-color: {BLUE}; }}
.placeholder {{ color: {MUTED}; font-size: 16px; }}
button.flat-dm {{ background: none; box-shadow: none; border: none; padding: 0 2px; min-height: 0; min-width: 0; }}
button.flat-dm:hover label {{ color: {STRONG}; }}
button.send {{ border-radius: 999px; min-width: 28px; min-height: 28px; padding: 0; background: {RAISED}; border: none; box-shadow: none; }}
button.send.on {{ background: {BLUE}; }}
.row-text {{ font-size: 13px; color: {SEC}; }}
.mode {{ font-weight: 600; font-size: 13px; }}
label.strong {{ color: {STRONG}; }}
label.paper {{ color: {PAPER}; }}
label.muted {{ color: {MUTED}; }}
label.sec {{ color: {SEC}; }}
.mono {{ font-family: "JetBrains Mono", "DejaVu Sans Mono", monospace; font-size: 12px; }}
.small {{ font-size: 12px; }}
.semibold {{ font-weight: 600; }}
.bubble {{ background: rgba(255,255,255,0.09); border-radius: 14px; padding: 9px 14px; font-size: 14px; color: {STRONG}; }}
.steps {{ border-left: 1px solid {HAIR}; padding-left: 14px; }}
.reply {{ font-size: 14px; color: {PAPER}; }}
.ask-row {{ border: 1px solid {AMBER}; border-radius: 10px; background: rgba(8,9,13,0.55); padding: 10px 14px; font-size: 13px; }}
.ask-row button label {{ font-size: 13px; }}
.error-row {{ border: 1px solid {RED}; border-radius: 10px; background: rgba(8,9,13,0.55); padding: 10px 14px; font-size: 13px; }}
label.amber {{ color: {AMBER}; }} label.green {{ color: {GREEN}; }} label.red {{ color: {RED}; }} label.blue {{ color: {BLUE}; }}
.search {{ border: 1px solid #425072; border-radius: 10px; background: rgba(8,9,13,0.5); min-height: 36px; padding: 0 10px; color: {STRONG}; }}
.search text {{ background: transparent; color: {STRONG}; }}
.models {{ border: 1px solid {HAIR}; border-radius: 10px; background: rgba(8,9,13,0.35); }}
.model-row {{ padding: 9px 14px; }}
.model-row.sel {{ background: rgba(143,176,251,0.14); }}
.caps {{ font-size: 12px; font-weight: 600; letter-spacing: 1px; color: {MUTED}; }}
.response {{ border-left: 2px solid {RULE}; padding-left: 14px; }}
.response.running {{ border-left-color: {BLUE}; }}
.response.failed {{ border-left-color: {RED}; }}
.tool-verb {{ font-size: 13px; font-weight: 600; color: {STRONG}; }}
.tool-target {{ font-family: "JetBrains Mono", "DejaVu Sans Mono", monospace; font-size: 12.5px; color: {PAPER}; }}
.tool-time {{ font-size: 12px; color: {MUTED}; }}
.turn-foot {{ font-size: 12.5px; color: {MUTED}; }}
.d-mark {{ font-size: 17px; font-weight: 700; color: {STRONG}; }}
.target-chip {{ border-radius: 13px; padding: 0 4px 0 4px; min-height: 26px; background: rgba(143,176,251,0.14); }}
.target-chip label {{ color: #A9C4FF; font-size: 12.5px; font-weight: 500; }}
.origin-chip {{ padding: 0 4px 0 11px; }}
.target-num {{ border-radius: 9px; min-width: 18px; min-height: 18px; background: {BLUE}; }}
.target-num label {{ color: #0b1020; font-size: 11px; font-weight: 700; }}
.bubble-targets label {{ color: #A9C4FF; font-size: 12px; }}
.errand {{ border: 1px solid {HAIR}; border-radius: 12px; background: rgba(8,9,13,0.32); }}
.errand-row {{ padding: 9px 14px; border-top: 1px solid {HAIR}; }}
.errand-key {{ font-size: 12.5px; color: {MUTED}; }}
.errand-chip {{ border-radius: 11px; padding: 3px 10px; font-size: 12px; font-weight: 500; background: rgba(255,255,255,0.07); color: {SEC}; }}
.errand-chip.ok {{ background: rgba(113,201,148,0.14); color: #94d9ae; }}
.errand-chip.wait {{ background: rgba(231,185,106,0.14); color: #e9c88a; }}
button.errand-save {{ border-radius: 999px; padding: 4px 14px; min-height: 0; background: {BLUE}; border: none; box-shadow: none; }}
button.errand-save label {{ color: #0b1020; font-weight: 600; font-size: 12.5px; }}
.errand-saved {{ border: 1px solid rgba(143,176,251,0.35); border-radius: 10px; background: rgba(8,9,13,0.45); padding: 10px 14px; font-size: 13px; }}
.key-entry {{ border: 1px solid {EDGE}; border-radius: 10px; background: rgba(8,9,13,0.5); min-height: 34px; padding: 0 10px; }}
"""


def svg_icon(name, size=16, color=SEC, width=1.7):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size * 2}" height="{size * 2}" viewBox="0 0 24 24" '
           f'fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round">'
           f'<path d="{P[name]}"/></svg>')
    try:
        texture = Gdk.Texture.new_from_bytes(GLib.Bytes.new(svg.encode()))
        img = Gtk.Image.new_from_paintable(texture)
    except GLib.Error:
        img = Gtk.Image()
    img.set_pixel_size(size)
    return img


def label(text="", *classes, xalign=0.0, wrap=False, mono=False, ellipsize=False):
    lab = Gtk.Label(label=text, xalign=xalign)
    for c in classes:
        lab.add_css_class(c)
    if mono:
        lab.add_css_class("mono")
    if wrap:
        lab.set_wrap(True)
        lab.set_wrap_mode(2)  # WORD_CHAR
    if ellipsize:
        lab.set_ellipsize(3)  # END
    return lab


def dot(color, size=8):
    area = Gtk.DrawingArea()
    area.set_content_width(size)
    area.set_content_height(size)
    area.set_valign(Gtk.Align.CENTER)
    rgba = Gdk.RGBA()
    rgba.parse(color)

    def draw(_a, cr, w, h):
        cr.set_source_rgba(rgba.red, rgba.green, rgba.blue, rgba.alpha)
        cr.arc(w / 2, h / 2, min(w, h) / 2, 0, 2 * math.pi)
        cr.fill()
    area.set_draw_func(draw)
    return area


class Ring(Gtk.DrawingArea):
    """The context ring: how much of the model's window this chat uses."""

    def __init__(self):
        super().__init__()
        self.pct = 0
        self.set_content_width(16)
        self.set_content_height(16)
        self.set_valign(Gtk.Align.CENTER)
        self.set_draw_func(self._draw)

    def set(self, pct):
        self.pct = max(0, min(100, pct))
        self.queue_draw()

    def _draw(self, _a, cr, w, h):
        def rgb(hexs):
            return tuple(int(hexs[i:i + 2], 16) / 255 for i in (1, 3, 5))
        cr.set_line_width(2)
        cr.set_source_rgb(*rgb(EDGE))
        cr.arc(w / 2, h / 2, 6, 0, 2 * math.pi)
        cr.stroke()
        if self.pct:
            cr.set_source_rgb(*rgb(AMBER if self.pct >= 80 else SEC))
            cr.set_line_cap(1)
            cr.arc(w / 2, h / 2, 6, -math.pi / 2, -math.pi / 2 + 2 * math.pi * self.pct / 100)
            cr.stroke()


class ThinkTrack(Gtk.DrawingArea):
    """The thinking track: one stop per level the model offers, lit up to the chosen one."""

    def __init__(self, on_pick):
        super().__init__()
        self.levels, self.index, self.on_pick = [], 0, on_pick
        self.set_content_height(14)
        self.set_hexpand(True)
        self.set_draw_func(self._draw)
        click = Gtk.GestureClick()
        click.connect("released", self._click)
        self.add_controller(click)

    def set(self, levels, index):
        self.levels, self.index = levels, index
        self.queue_draw()

    def _x(self, i, w):
        n = len(self.levels)
        return 6 + (w - 12) * (i / (n - 1) if n > 1 else 0)

    def _click(self, _g, _n, x, _y):
        if not self.levels:
            return
        w = self.get_width()
        i = min(range(len(self.levels)), key=lambda k: abs(self._x(k, w) - x))
        self.on_pick(self.levels[i])

    def _draw(self, _a, cr, w, h):
        def rgb(hexs):
            return tuple(int(hexs[i:i + 2], 16) / 255 for i in (1, 3, 5))
        if not self.levels:
            return
        cy = h / 2
        cr.set_line_width(2)
        cr.set_source_rgb(*rgb(EDGE))
        cr.move_to(6, cy)
        cr.line_to(w - 6, cy)
        cr.stroke()
        cr.set_source_rgb(*rgb(BLUE))
        cr.move_to(6, cy)
        cr.line_to(self._x(self.index, w), cy)
        cr.stroke()
        for i in range(len(self.levels)):
            x = self._x(i, w)
            cr.set_source_rgb(*rgb(tint("#1B1E27")))
            cr.arc(x, cy, 7, 0, 2 * math.pi)
            cr.fill()
            cr.set_source_rgb(*rgb(BLUE if i <= self.index else tint("#565D75")))
            cr.arc(x, cy, 5, 0, 2 * math.pi)
            cr.fill()


def flat_button(child, on_click, tooltip=None):
    b = Gtk.Button()
    b.add_css_class("flat-dm")
    b.set_child(child)
    b.set_can_focus(False)
    if tooltip:
        b.set_tooltip_text(tooltip)
    b.connect("clicked", lambda *_: on_click())
    return b


def run_streaming(argv, done, on_err_line):
    """Run a command off the main loop like a communicate, but hand each line it
    writes to stderr to on_err_line as it arrives (demesne-providers signin
    prints the sign-in address there before it waits for the browser).
    done(ok, stdout, stderr) once it has exited."""
    try:
        proc = Gio.Subprocess.new(argv, Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_PIPE)
    except GLib.Error as e:
        done(False, "", e.message)
        return None
    out, err, left = [], [], [3]

    def finish():
        left[0] -= 1
        if not left[0]:
            done(proc.get_successful(), "".join(out), "\n".join(err).strip())

    def read(stream, sink):
        def got(s, res):
            try:
                line, _n = s.read_line_finish_utf8(res)
            except GLib.Error:
                line = None
            if line is None:
                finish()
                return
            sink(line)
            s.read_line_async(GLib.PRIORITY_DEFAULT, None, got)
        Gio.DataInputStream.new(stream).read_line_async(GLib.PRIORITY_DEFAULT, None, got)

    def err_line(line):
        err.append(line)
        try:
            on_err_line(line)
        except Exception:  # noqa: BLE001  a UI hiccup must not lose the sign-in
            pass

    def exited(p, res):
        try:
            p.wait_finish(res)
        except GLib.Error:
            pass
        finish()
    read(proc.get_stdout_pipe(), lambda line: out.append(line + "\n"))
    read(proc.get_stderr_pipe(), err_line)
    proc.wait_async(None, exited)
    return proc


def signin_url(line):
    """The address in demesne-providers' "Opening <url>" line, else None."""
    if line.startswith("Opening ") and "://" in line:
        return line[len("Opening "):].strip()
    return None


def open_uri(url):
    """Hand an address to the default browser (xdg-open when GIO can't)."""
    try:
        Gio.AppInfo.launch_default_for_uri(url, None)
        return True
    except GLib.Error:
        pass
    try:
        subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
        return True
    except OSError:
        return False


def copy_text(text):
    """Put text on the clipboard (wl-copy too, so it outlives this surface)."""
    try:
        Gdk.Display.get_default().get_clipboard().set_content(Gdk.ContentProvider.new_for_value(text))
    except Exception:  # noqa: BLE001
        pass
    try:
        p = subprocess.Popen(["wl-copy"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        p.stdin.write(text.encode())
        p.stdin.close()
    except OSError:
        pass


def short_path(path):
    path = str(path)
    home = str(HOME)
    return "~" + path[len(home):] if path == home or path.startswith(home + "/") else path


def step_miss(message):
    """A failed step in a few grey words: 'not there' for a missing file."""
    m = (message or "").lower()
    if any(k in m for k in ("no such file", "not found", "enoent", "does not exist", "doesn't exist", "not exist")):
        return "not there"
    if any(k in m for k in ("already exists", "eexist")):
        return "already there"
    if any(k in m for k in ("permission denied", "eacces", "not permitted")):
        return "not allowed"
    if "timed out" in m or "timeout" in m:
        return "took too long"
    return "didn't work"


def asked_text(content):
    """What was asked, without what Demesne wrapped round it: an errand's
    instructions become "Errand: <its task>", <tags> of context go."""
    content = content or ""
    if content.startswith("This is an errand"):
        m = re.search(r"^Errand: (.+)$", content, re.M)
        if m:
            return "Errand: " + m.group(1).strip()
    return re.sub(r"<([a-z][a-z-]*)>.*?(?:</\1>|\Z)", " ", content, flags=re.S).strip()


def chat_title(c, n):
    """A chat's name, cut to n characters."""
    t = " ".join((c.get("title") or "").split())
    if not t or t == "New session":  # the engine's default: name it by its first ask
        first = next((x.get("content") for x in c.get("turns") or [] if isinstance(x, dict) and x.get("content")), "")
        t = " ".join(asked_text(first).split()) or "New chat"
    return t if len(t) <= n else t[:n - 1].rstrip() + "\u2026"


def ago(stamp):
    """'now', '5 min', '2 h', 'yesterday', '3 days' from an ISO time."""
    import datetime as dt
    try:
        then = dt.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return ""
    if then.tzinfo is None:
        then = then.replace(tzinfo=dt.timezone.utc)
    s = (dt.datetime.now(dt.timezone.utc) - then).total_seconds()
    if s < 90:
        return "now"
    if s < 3600:
        return f"{int(s // 60)} min"
    if s < 86400:
        return f"{int(s // 3600)} h"
    if s < 2 * 86400:
        return "yesterday"
    return f"{int(s // 86400)} days"


def chat_where(c):
    """'Projects · 2 h': the chat's folder and when it last moved."""
    root = (c.get("workspace") or {}).get("root")
    folder = pathlib.Path(root).name if root else ""
    if root and short_path(root) == "~":
        folder = "Home"
    return " \u00b7 ".join(x for x in (folder, ago(c.get("updatedAt"))) if x)


def tool_target(name, arguments):
    try:
        args = json.loads(arguments or "{}")
    except ValueError:
        return ""
    if name == "move_path":
        a, b = args.get("from") or args.get("source"), args.get("to") or args.get("destination")
        if a and b:
            return f"{a} → {b}"
    for key in ("path", "command", "pattern", "query", "url", "question"):
        if isinstance(args.get(key), str):
            return args[key]
    if isinstance(args.get("argv"), list):
        return " ".join(map(str, args["argv"]))
    if isinstance(args.get("paths"), list):
        return ", ".join(map(str, args["paths"][:3])) + ("…" if len(args["paths"]) > 3 else "")
    return ""


def gtk_layer(window, layer, anchors, margins, keyboard):
    Layer.init_for_window(window)
    Layer.set_namespace(window, "demesne-composer")
    Layer.set_layer(window, layer)
    for edge in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
        Layer.set_anchor(window, edge, edge in anchors)
        Layer.set_margin(window, edge, margins.get(edge, 0))
    Layer.set_keyboard_mode(window, keyboard)
    Layer.set_exclusive_zone(window, -1 if Layer.Edge.BOTTOM in anchors else 0)


def agent_state(state):
    """Tell the compositor what the agent is doing, so the window it works in
    carries the same light (Demesne's cosmic-comp: a blue light along its
    title bar while working, an amber edge while it waits on you)."""
    word = {"work": "working", "wait": "asking"}.get(state, "idle")
    run = os.environ.get("XDG_RUNTIME_DIR")
    if not run:
        return
    try:
        d = pathlib.Path(run) / "demesne"
        d.mkdir(parents=True, exist_ok=True)
        tmp = d / ".agent.tmp"
        tmp.write_text(word + "\n")
        tmp.replace(d / "agent")
    except OSError:
        pass


class Rim(Gtk.DrawingArea):
    """The halo: the panel's edge carries the turn's state, as in the Demesne
    app (workspace.css "The rim says the state"). Working: a blue light runs
    along the edge, once round every 3.2 s. Waiting on you: a still amber arc
    on top. Failed: a short red dash at the top until the next turn."""

    PERIOD = 3.2

    def __init__(self, radius=16):
        super().__init__()
        self.radius = radius
        self.state = None
        agent_state(None)  # a turn left over from before a restart is over
        self.t0 = time.monotonic()
        self._tick = None
        self.set_can_target(False)
        self.set_draw_func(self._draw)

    def set_state(self, state):
        if state == self.state:
            return
        self.state = state
        agent_state(state)
        if state == "work" and self._tick is None:
            self._tick = animate(self)
        elif state != "work" and self._tick is not None:
            GLib.source_remove(self._tick)
            self._tick = None
        self.queue_draw()

    @staticmethod
    def _rgb(hexs):
        return tuple(int(hexs[i:i + 2], 16) / 255 for i in (1, 3, 5))

    def _points(self, w, h):
        """Points every ~3 px round the rounded rectangle, clockwise from the
        top centre, with their distance along the edge."""
        r, x0, y0, x1, y1 = self.radius - 0.75, 0.75, 0.75, w - 0.75, h - 0.75
        pts = []

        def line(ax, ay, bx, by):
            n = max(1, int(math.hypot(bx - ax, by - ay) / 3))
            pts.extend((ax + (bx - ax) * k / n, ay + (by - ay) * k / n) for k in range(n))

        def arc(cx, cy, a0):
            for k in range(12):
                a = a0 + (math.pi / 2) * k / 12
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        cx = w / 2
        line(cx, y0, x1 - r, y0)
        arc(x1 - r, y0 + r, -math.pi / 2)
        line(x1, y0 + r, x1, y1 - r)
        arc(x1 - r, y1 - r, 0)
        line(x1 - r, y1, x0 + r, y1)
        arc(x0 + r, y1 - r, math.pi / 2)
        line(x0, y1 - r, x0, y0 + r)
        arc(x0 + r, y0 + r, math.pi)
        line(x0 + r, y0, cx, y0)
        pts.append(pts[0])
        dist = [0.0]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            dist.append(dist[-1] + math.hypot(bx - ax, by - ay))
        return pts, dist

    def _draw(self, _a, cr, w, h):
        if not self.state or w < 40 or h < 20:
            return
        pts, dist = self._points(w, h)
        total = dist[-1]
        cr.set_line_cap(0)  # butt: segments meet without doubled ends

        def strokes(alpha_at, color, width):
            r, g, b = self._rgb(color)
            cr.set_line_width(width)
            for k in range(len(pts) - 1):
                a = alpha_at((dist[k] + dist[k + 1]) / 2 / total)
                if a < 0.02:
                    continue
                cr.set_source_rgba(r, g, b, a)
                cr.move_to(*pts[k])
                cr.line_to(*pts[k + 1])
                cr.stroke()

        if self.state == "work":
            head = ((time.monotonic() - self.t0) / self.PERIOD) % 1.0

            def light(f):
                d = (f - head + 0.5) % 1.0 - 0.5     # -0.5..0.5 around the head
                return math.exp(-(d / 0.06) ** 2)    # about 80 degrees wide, like the app's cone
            strokes(lambda f: 0.22 * light(f), BLUE, 6)   # the glow
            strokes(light, BLUE, 1.6)
        elif self.state == "wait":
            def arc(f):
                d = min(f, 1 - f)                    # distance from the top centre
                return 0.9 if d < 0.14 else 0.22
            strokes(arc, AMBER, 1.6)
        elif self.state == "fail":
            strokes(lambda f: 1.0 if min(f, 1 - f) < 0.025 else 0.0, RED, 2)


class Notice(Gtk.Box):
    """The one pill that shows when something needs you: a dot, a few words
    and at most one thing to do about it."""

    def __init__(self):
        super().__init__(spacing=10)
        self.add_css_class("glass")
        self.add_css_class("notice")
        self.set_size_request(300, -1)

    def set(self, text, color, action_label=None, action=None):
        while (child := self.get_first_child()):
            self.remove(child)
        self.append(dot(color, 7))
        words = label(text, "small", "paper", ellipsize=True)
        words.set_hexpand(True)
        self.append(words)
        if action:
            b = Gtk.Button(label=action_label)
            b.add_css_class("act")
            b.set_can_focus(False)
            b.connect("clicked", lambda *_: action())
            self.append(b)


class Composer(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.demesne.Composer",
                         flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        # Super calls this action over D-Bus (see demesne-composer), so a key
        # press does not start a second Python with GTK just to say "toggle".
        toggle = Gio.SimpleAction.new("toggle", None)
        toggle.connect("activate", lambda *_a: (self._first_run(), self.toggle()))
        self.add_action(toggle)
        self.window = None
        self.state = self._load_state()
        self.mode = self.state.get("mode", "ask")
        self.workspace = pathlib.Path(self.state.get("workspace") or HOME)
        self.session_id = self.state.get("sessions", {}).get(str(self.workspace))
        self.stream = None
        self.turn_id = None
        self.working = False
        self.steps = {}
        self.reply_box = None
        self.reply_text = ""
        self.response = None
        self.steps_box = None
        self.ask = None
        self.models = []
        self.model = None
        self.reasoning = None
        self.capacity = 0
        self.used = 0
        self.changes = []
        self.engine_online = False
        self.last_error = None
        self.targets = []          # pointed at, waiting to be sent
        self.origin = None         # where the ask came from: {"app": ..., "about": ...}
        self.glow_targets = []     # what the running turn is about
        self.placed = None

    # ---- lifecycle -----------------------------------------------------
    def do_command_line(self, cmdline):
        args = cmdline.get_arguments()[1:]
        first = self._first_run()
        if "--background" in args:
            # At login. If Super was pressed first, that press already started
            # the composer and showed it: this must not toggle it away again.
            self.hold()
            if "--show" in args:
                self.show()
            elif first:
                GLib.idle_add(self._warm_up)
        elif "--hide" in args:
            self.hide()
        elif "--model" in args or "--providers" in args:
            self.show()
            self.picker.set_reveal_child(True)
            if "--providers" in args and not self.setup.get_visible():
                self._toggle_providers()
        elif "--ask" in args and args.index("--ask") + 1 < len(args):
            # From an "ask" field elsewhere (app library, Monitor, the editor, the
            # terminal): the sentence typed there, sent as if typed here. --from
            # names the app it came from, --about what it was looking at.
            origin = arg_after(args, "--from")
            # Asked from another app, it is its own conversation: it must not be
            # read as the next line of whatever chat was open here last. Work
            # that is still running keeps its chat.
            if origin and self.session_id and not self.working:
                self.new_chat()
            self.set_origin(origin, arg_after(args, "--about"))
            self.input.get_buffer().set_text(args[args.index("--ask") + 1])
            self.show()
            self.submit_or_stop()
        elif arg_after(args, "--from"):
            # A doorway with nothing typed yet: open holding where it came from.
            self.set_origin(arg_after(args, "--from"), arg_after(args, "--about"))
            self.show()
            self.input.grab_focus()
        elif "--target" in args and args.index("--target") + 1 < len(args):
            # From demesne-point: the things Mike pointed at, with pictures.
            self.set_targets(args[args.index("--target") + 1])
        elif "--session" in args and args.index("--session") + 1 < len(args):
            self.open_session(args[args.index("--session") + 1])
        else:
            self.toggle()
        return 0

    def _first_run(self):
        """Build the window once. True the first time."""
        if self.window is not None:
            return False
        self._build()
        self._watch_self()
        draft = os.environ.pop("DEMESNE_COMPOSER_DRAFT", "")
        if draft:
            self.input.get_buffer().set_text(draft)
        return True

    def _warm_up(self):
        """Do the slow first-time work at login, not on the first Super press:
        realizing the window sets up its renderer (GL), styles and fonts."""
        try:
            self.window.realize()
            self.cards_window.realize()
        except (AttributeError, GLib.Error):
            pass
        self._bg(engine.sessions, self._fill_chats, fail=lambda _e: None)
        return False

    # ---- updating itself ---------------------------------------------------
    # `demesne update` replaces these files under the running composer. It
    # watches its own folder and starts again on the new code by itself: at
    # once when it is idle, otherwise as soon as the turn ends or you put it
    # away. What you were doing (chat, folder, mode) is in its state file.
    def _watch_self(self):
        here = Gio.File.new_for_path(os.path.dirname(os.path.abspath(__file__)))
        try:
            self._monitor = here.monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
        except GLib.Error:
            return
        self._monitor.connect("changed", self._self_changed)
        self._stale = False
        self._reload_timer = 0

    def _self_changed(self, _monitor, file, other, _event):
        names = [f.get_basename() for f in (file, other) if f]
        if not any(n.endswith(".py") for n in names):
            return
        # A package update writes several files: wait until they are all in.
        if self._reload_timer:
            GLib.source_remove(self._reload_timer)
        self._reload_timer = GLib.timeout_add(1500, self._updated)

    def _updated(self):
        self._reload_timer = 0
        self._stale = True
        self._reload_if_idle()
        return False

    def _theme_changed(self):
        self._stale = True
        self._reload_if_idle()

    def _reload_if_idle(self):
        if not getattr(self, "_stale", False) or self.working or self.ask:
            return
        self._save_state()
        # Whatever you had typed comes back in the new one.
        buf = self.input.get_buffer()
        os.environ["DEMESNE_COMPOSER_DRAFT"] = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
        args = [sys.executable, os.path.abspath(__file__), "--background"]
        if self.window and self.window.get_visible():
            args.append("--show")
        sys.stdout.flush()
        sys.stderr.flush()
        # The new one needs the preload back.
        env = dict(os.environ, **({"LD_PRELOAD": PRELOAD} if PRELOAD else {}))
        os.execve(sys.executable, args, env)

    def _load_state(self):
        try:
            return json.loads(STATE.read_text())
        except (OSError, ValueError):
            return {}

    def _save_state(self):
        sessions = self.state.setdefault("sessions", {})
        if self.session_id:
            sessions[str(self.workspace)] = self.session_id
        self.state.update(mode=self.mode, workspace=str(self.workspace))
        try:
            STATE.parent.mkdir(parents=True, exist_ok=True)
            STATE.write_text(json.dumps(self.state, indent=1))
        except OSError:
            pass

    def open_session(self, session_id):
        """Show one chat (from a planet in the dock): its folder, its last turn."""
        def done(state):
            root = ((state.get("session") or {}).get("workspace") or {}).get("root")
            if root:
                self.workspace = pathlib.Path(root)
                self._update_where()
            self.session_id = session_id
            self._save_state()
            self._update_cards()
            self._follow(session_id, replay=True)
            self.show()
            self._refresh_chats()
        self._bg(lambda: engine.session(session_id), done)

    def toggle(self):
        if self.window.get_visible():
            self.hide()
        else:
            self.show()

    def show(self):
        if not self.targets and not self.glow_targets:
            self._place(None)
        self.refresh_engine()
        self.window.set_visible(True)
        self.window.present()
        self.input.grab_focus()
        self._update_cards()
        self._watch_engine()
        self._refresh_chats()

    def _on_active(self, window, _pspec):
        if window.is_active():
            self._was_active = True
        elif getattr(self, "_was_active", False) and window.get_visible():
            self._was_active = False
            GLib.timeout_add(120, self._away)

    def _away(self):
        if not self.window.is_active() and self.window.get_visible():
            self.picker.set_reveal_child(False)
            self.window.set_visible(False)
            self._notice_off("engine")
            self._reload_if_idle()
        return False

    def hide(self):
        self.picker.set_reveal_child(False)
        if getattr(self, "all_chats", None):
            self.all_chats.set_active(False)
        self.window.set_visible(False)
        self._notice_off("engine")
        self._reload_if_idle()

    # ---- building ------------------------------------------------------
    def _build(self):
        provider = Gtk.CssProvider()
        provider.load_from_string(retint(CSS + md.css(MD_COLORS)))
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        if theme:
            # Another theme: start again in its colours, as after an update.
            theme.watch(self._theme_changed)
        self.window = Gtk.Window(application=self, title="Composer")
        self.window.add_css_class("dm-layer")
        self.window.set_default_size(796, -1)
        # The composer floats over your work without taking it over: it sits
        # in the top layer (under fullscreen windows and the lock screen), it
        # takes the keyboard only while you are in it (COSMIC focuses an
        # on-demand top-layer surface when it maps), and clicking any other
        # window puts it away (Super brings it back; a running turn carries on
        # and its cards stay).
        gtk_layer(self.window, Layer.Layer.TOP, {Layer.Edge.BOTTOM}, {}, Layer.KeyboardMode.ON_DEMAND)
        self.window.connect("notify::is-active", self._on_active)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.set_size_request(796, -1)
        self.window.set_child(outer)

        self.picker = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.CROSSFADE)
        self.picker.set_halign(Gtk.Align.END)
        self.picker.set_child(self._build_picker())
        outer.append(self.picker)

        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        panel.add_css_class("glass")
        halo = Gtk.Overlay()
        halo.set_child(panel)
        self.rim = Rim(16)
        # The same margins as .glass, so the rim sits on the panel's edge.
        self.rim.set_margin_start(18)
        self.rim.set_margin_end(18)
        self.rim.set_margin_bottom(18)
        halo.add_overlay(self.rim)
        outer.append(halo)

        # The last few chats, one click away; "All chats" lists the rest.
        self.strip = Gtk.Box(spacing=8, margin_top=10, margin_bottom=10, margin_start=14, margin_end=14)
        self.strip_chips = Gtk.Box(spacing=8)
        self.strip.append(self.strip_chips)
        gap = Gtk.Box()
        gap.set_hexpand(True)
        self.strip.append(gap)
        self.all_chats = Gtk.ToggleButton(label="All chats")
        self.all_chats.add_css_class("flat-dm")
        self.all_chats.set_can_focus(False)
        self.all_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin_top=6, margin_bottom=6,
                                margin_start=6, margin_end=6)
        all_scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        all_scroll.set_propagate_natural_height(True)
        all_scroll.set_kinetic_scrolling(False)
        all_scroll.set_max_content_height(360)
        all_scroll.set_child(self.all_list)
        # An inline list, not a popover: a popover takes focus from the
        # composer, which then hides itself.
        self.all_reveal = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.all_reveal.set_child(all_scroll)
        self.all_chats.connect("toggled", lambda b: self.all_reveal.set_reveal_child(b.get_active()))
        self.strip.append(self.all_chats)
        strip_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        strip_wrap.append(self.strip)
        strip_wrap.append(self.all_reveal)
        hair = Gtk.Box()
        hair.add_css_class("hair-top")
        strip_wrap.append(hair)
        self.strip_wrap = strip_wrap
        strip_wrap.set_visible(False)
        panel.append(strip_wrap)

        self.convo_reveal = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_UP)
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.set_propagate_natural_height(True)
        scroll.set_max_content_height(440)
        self.scroll = scroll
        self.convo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10,
                             margin_top=16, margin_bottom=14, margin_start=18, margin_end=18)
        scroll.set_child(self.convo)
        convo_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        convo_wrap.append(scroll)
        self.convo_reveal.set_child(convo_wrap)
        panel.append(self.convo_reveal)

        self.chips = Gtk.Box(spacing=6, margin_top=12, margin_start=16, margin_end=16)
        self.chips.set_visible(False)
        panel.append(self.chips)

        box = Gtk.Box(spacing=12, margin_top=14, margin_bottom=12, margin_start=18, margin_end=12)
        self.input_hair = box
        overlay = Gtk.Overlay()
        overlay.set_hexpand(True)
        self.input = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False)
        self.input.add_css_class("input")
        self.input.set_size_request(-1, 26)
        overlay.set_child(self.input)
        self.placeholder = label("What should Demesne do?", "placeholder")
        self.placeholder.set_can_target(False)
        self.placeholder.set_valign(Gtk.Align.START)
        overlay.add_overlay(self.placeholder)
        box.append(overlay)
        self.send = Gtk.Button()
        self.send.add_css_class("send")
        self.send.set_valign(Gtk.Align.END)
        self.send.set_child(svg_icon("up", 14, SEC, 2.4))
        self.send.connect("clicked", lambda *_: self.submit_or_stop())
        box.append(self.send)
        panel.append(box)
        self.input.get_buffer().connect("changed", lambda *_: self._input_changed())

        # "Becomes an errand": shown while what you type has a when in it.
        self.errand_preview = None
        self.errand_reveal = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.errand_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_start=16, margin_end=16,
                                  margin_bottom=12)
        self.errand_reveal.set_child(self.errand_box)
        panel.append(self.errand_reveal)

        row = Gtk.Box(spacing=16, margin_top=9, margin_bottom=9, margin_start=16, margin_end=16)
        rowwrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        rowwrap.add_css_class("hair-top")
        rowwrap.append(row)
        panel.append(rowwrap)
        row.append(flat_button(svg_icon("plus", 15, SEC, 2), self.new_chat, "New chat (Ctrl+N)"))
        row.append(flat_button(svg_icon("target", 15, SEC, 1.8), self.point, "Point at something (Super + .)"))
        self.mode_label = label("", "mode")
        row.append(flat_button(self.mode_label, self.next_mode, "Ask, Auto or Plan (Shift+Tab)"))
        self.where = label("", "row-text", "paper", ellipsize=True)
        self.where.set_max_width_chars(36)
        row.append(flat_button(self.where, self.choose_folder, "Where Demesne works"))
        row.append(label("/ commands", "row-text"))
        row.append(label("@ files", "row-text"))
        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        row.append(spacer)
        self.model_label = Gtk.Label(xalign=1)
        self.model_label.add_css_class("row-text")
        self.model_label.add_css_class("paper")
        row.append(flat_button(self.model_label, self.toggle_picker, "Model and thinking"))
        self.ring = Ring()
        row.append(self.ring)
        self.pct_label = label("0%", "row-text")
        row.append(self.pct_label)

        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._key)
        self.window.add_controller(keys)

        # No cards: the facts live in Settings, the Ledger and the middle
        # island. One pill at the top right shows only what needs you.
        self.cards_window = Gtk.Window(application=self, title="Notice")
        self.cards_window.add_css_class("dm-layer")
        gtk_layer(self.cards_window, Layer.Layer.TOP, {Layer.Edge.TOP, Layer.Edge.RIGHT},
                  {Layer.Edge.TOP: 0}, Layer.KeyboardMode.NONE)
        holder = Gtk.Box(margin_top=12, margin_bottom=24)
        self.notice = Notice()
        holder.append(self.notice)
        self.cards_window.set_child(holder)
        self.notice_key = None
        self.notice_timer = None
        self.notice_secs = 0
        self.ctx_warned = False
        hover = Gtk.EventControllerMotion()
        hover.connect("enter", lambda *_: self._notice_hold())
        hover.connect("leave", lambda *_: self._notice_fade(3))
        self.cards_window.add_controller(hover)

        self._build_glow()

        # Real glass: GTK (4.22 and later) turns a backdrop-filter blur over
        # the transparent window into the compositor's background blur
        # (ext-background-effect-v1), which COSMIC draws. GTK owns that
        # protocol object, so the composer only styles the boxes.
        if (Gtk.get_major_version(), Gtk.get_minor_version()) >= (4, 22) and not os.environ.get("DEMESNE_NO_BLUR"):
            self.window.add_css_class("blurred")
            self.cards_window.add_css_class("blurred")

        self._update_mode()
        self._update_where()
        self._update_cards()
        self._update_model_label()
        if self.session_id:
            self._follow(self.session_id, replay=True)

    def _build_picker(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10,
                      margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
        frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        frame.add_css_class("glass")
        frame.set_size_request(380, -1)
        frame.set_margin_end(18 + 120)
        frame.set_margin_bottom(10)
        frame.append(box)
        search = Gtk.Box(spacing=10)
        search.add_css_class("search")
        search.append(svg_icon("search", 15, MUTED, 2))
        self.search = Gtk.Text(placeholder_text="Search every provider")
        self.search.set_hexpand(True)
        self.search.connect("changed", lambda *_: self._fill_models())
        search.append(self.search)
        box.append(search)
        self.model_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.model_list.add_css_class("models")
        box.append(self.model_list)
        think = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_start=4, margin_end=4)
        head = Gtk.Box()
        head.append(label("THINKING", "caps"))
        head.get_last_child().set_hexpand(True)
        self.think_label = label("", "small", "paper", xalign=1)
        head.append(self.think_label)
        think.append(head)
        self.think_track = ThinkTrack(self._think)
        think.append(self.think_track)
        self.think_box = think
        box.append(think)
        # Providers: the harness's Settings › Providers (demesne-providers).
        self.setup = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_start=4, margin_end=4)
        head = Gtk.Box()
        head.append(label("PROVIDERS", "caps"))
        self.setup.append(head)
        self.provider_rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.provider_rows.add_css_class("models")
        self.setup.append(self.provider_rows)
        self.key_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.key_box.append(label("Anthropic API key. Kept in ~/.demesne/config.toml, readable only by you.",
                                  "small", "sec", wrap=True))
        self.key_entry = Gtk.Text(placeholder_text="sk-ant-…", visibility=False)
        keybox = Gtk.Box()
        keybox.add_css_class("key-entry")
        self.key_entry.set_hexpand(True)
        keybox.append(self.key_entry)
        self.key_entry.connect("activate", lambda *_: self._save_key())
        self.key_box.append(keybox)
        self.key_box.set_visible(False)
        self.setup.append(self.key_box)
        self.provider_note = label("", "small", "sec", wrap=True, xalign=0)
        self.provider_note.set_visible(False)
        self.setup.append(self.provider_note)
        # While a browser sign-in waits: the page's address, in case no
        # browser opened (or it opened somewhere you can't see).
        self.signin_link = Gtk.Box(spacing=4)
        self.signin_link.append(flat_button(label("Open the sign-in page", "small", "blue"),
                                            lambda: open_uri(self.signin_address)))
        self.signin_link.append(flat_button(label("Copy the link", "small", "blue"), self._copy_signin))
        self.signin_link.set_visible(False)
        self.signin_address = ""
        self.setup.append(self.signin_link)
        local = flat_button(label("Start the local model", "small", "blue"), self._start_local)
        local.set_halign(Gtk.Align.START)
        self.setup.append(local)
        self.setup.set_visible(False)
        box.append(self.setup)
        more = flat_button(label("Providers", "small", "blue"), self._toggle_providers)
        more.set_halign(Gtk.Align.START)
        more.set_margin_start(4)
        box.append(more)
        return frame

    # ---- engine --------------------------------------------------------
    def _bg(self, fn, done=None, fail=None):
        def work():
            try:
                result = fn()
            except engine.EngineError as e:
                GLib.idle_add(lambda err=e: (fail or self._engine_error)(err) and False)
                return
            if done:
                GLib.idle_add(lambda: done(result) and False)
        threading.Thread(target=work, daemon=True).start()

    def _engine_error(self, e):
        self.last_error = str(e)
        if e.code == "offline":
            # The live stream dropped: ask properly, so systemd's view, the
            # model label and the pill all follow.
            self.engine_online = False
            self.refresh_engine()
        self._show_error(str(e))

    def refresh_engine(self):
        """Ask the engine how it is. Only /v1/status decides whether it is up;
        the rest is best effort, so one slow or failing call can't make a
        running engine look down. While it is down, look again every 2 s."""
        def best(fn, default):
            try:
                return fn()
            except engine.EngineError:
                return default

        def fetch():
            try:
                st = engine.status()
            except engine.EngineError as e:
                return None, e
            return (st, best(engine.models, []), best(engine.heartbeat_on, False),
                    best(lambda: engine.agents(self.workspace), [])), None

        def done(result):
            got, err = result
            if got is None:
                self.engine_online = False
                self.engine_problem = None if err.code == "offline" else str(err)
                self._update_model_label()
                self._update_cards()
                self._engine_unit_state()
                self._retry_engine()
                return
            st, models, heartbeat, agents = got
            self.engine_online = True
            self.engine_problem = None
            self.models = models
            self.model = st.get("model")
            self.provider = st.get("provider")
            self.heartbeat = heartbeat
            self.housed = agents
            self._update_model_label()
            self._fill_models()
            self._update_cards()
        self._bg(fetch, done)

    def _retry_engine(self):
        if getattr(self, "_engine_retry", None) or not self.window.get_visible():
            return

        def again():
            self._engine_retry = None
            if not self.engine_online and self.window.get_visible():
                self.refresh_engine()
            return False
        self._engine_retry = GLib.timeout_add(2000, again)

    def _watch_engine(self):
        """While the composer is open and the engine looks up, look every 4 s,
        so an engine that stops now shows at once instead of on the next open."""
        if getattr(self, "_engine_watch", None):
            return

        def look():
            if not self.window.get_visible():
                self._engine_watch = None
                return False
            if not self.engine_online:
                if not getattr(self, "_engine_retry", None):
                    self.refresh_engine()
            elif not getattr(self, "_engine_looking", False):
                self._engine_looking = True

                def work():
                    try:
                        engine.status()
                        ok = True
                    except engine.EngineError:
                        ok = False
                    GLib.idle_add(lambda: done(ok) and False)

                def done(ok):
                    self._engine_looking = False
                    if not ok and self.engine_online:
                        self.refresh_engine()
                threading.Thread(target=work, daemon=True).start()
            return True
        self._engine_watch = GLib.timeout_add_seconds(4, look)

    def _engine_unit_state(self):
        """What systemd says about the engine: activating, failed, inactive..."""
        def work():
            try:
                out = Gio.Subprocess.new(["systemctl", "--user", "is-active", "demesne-engine.service"],
                                         Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
                ok, stdout, _ = out.communicate_utf8(None, None)
                return (stdout or "").strip() or "unknown"
            except GLib.Error:
                return "unknown"

        def done(state):
            if state != getattr(self, "engine_unit", None):
                self.engine_unit = state
                self._update_cards()
        threading.Thread(target=lambda: (lambda st: GLib.idle_add(lambda: done(st) and False))(work()),
                         daemon=True).start()

    def restart_engine(self):
        Gio.Subprocess.new(["systemctl", "--user", "restart", "demesne-engine.service"], Gio.SubprocessFlags.NONE)
        self.engine_unit = "activating"
        self._update_cards()
        GLib.timeout_add(1500, lambda: self.refresh_engine() and False)

    def _follow(self, session_id, replay=False):
        if self.stream:
            self.stream.stop()
        after = 0
        if not replay:
            after = self.state.get("after", {}).get(session_id, 0)
        self.stream = engine.EventStream(session_id, after,
                                         lambda ev: GLib.idle_add(self._event, ev),
                                         lambda online: GLib.idle_add(self._online, online))
        self.stream.start()

    def _online(self, online):
        if online != self.engine_online:
            self.engine_online = online
            if online:
                self.refresh_engine()
            self._update_cards()
        return False

    # ---- the turn ------------------------------------------------------
    def _input_changed(self):
        text = self._text()
        self.placeholder.set_visible(not text)
        self._update_send()
        self._update_errand(text)

    # ---- errands -------------------------------------------------------
    def _update_errand(self, text):
        p = errands.preview(text) if errands and text and not self.targets else None
        key = p and (p["when"], p["task"], tuple(p["apps"]), tuple(p["waits"]))
        if key == (self.errand_preview and self.errand_preview.get("_key")):
            return
        self.errand_preview = p
        if not p:
            self.errand_reveal.set_reveal_child(False)
            return
        p["_key"] = key
        while (child := self.errand_box.get_first_child()):
            self.errand_box.remove(child)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.add_css_class("errand")
        head = Gtk.Box(spacing=8, margin_top=10, margin_bottom=10, margin_start=14, margin_end=14)
        head.append(svg_icon("clock", 14, "#A9C4FF"))
        title = label("Becomes an errand", "strong", "semibold", "small")
        title.set_hexpand(True)
        head.append(title)
        head.append(label("runs even when you're away", "muted", "small"))
        box.append(head)

        def row(key, widgets):
            r = Gtk.Box(spacing=8)
            r.add_css_class("errand-row")
            k = label(key, "errand-key")
            k.set_size_request(110, -1)
            r.append(k)
            for w in widgets:
                r.append(w)
            box.append(r)

        def chip(text, kind=None):
            c = label(text, "errand-chip")
            if kind:
                c.add_css_class(kind)
            return c
        row("When", [label(p["when"]["label"], "strong", "small")])
        if p["apps"]:
            row("Uses", [chip(a) for a in p["apps"]])
        row("On its own", [chip(t, "ok") for t in p["allow_labels"]])
        row("Waits for you", [chip(t, "wait") for t in p["wait_labels"]])
        foot = Gtk.Box(spacing=12, margin_top=10, margin_bottom=10, margin_start=14, margin_end=10)
        foot.add_css_class("hair-top")
        hint = label("Shift+Enter for a new line", "muted", "small")
        hint.set_hexpand(True)
        foot.append(hint)
        foot.append(flat_button(label("Run once now", "sec", "small"), self._errand_run_now))
        save = Gtk.Button()
        save.add_css_class("errand-save")
        save.set_child(label("Save errand ↵"))
        save.set_can_focus(False)
        save.connect("clicked", lambda *_: self._errand_save())
        foot.append(save)
        box.append(foot)
        self.errand_box.append(box)
        self.errand_reveal.set_reveal_child(True)

    def _errand_run_now(self):
        p = self.errand_preview
        if not p:
            return
        self.input.get_buffer().set_text(p["task"])
        self.errand_preview = None
        self.errand_reveal.set_reveal_child(False)
        self.submit_or_stop(errand_ok=False)

    def _errand_save(self):
        text = self._text()
        if not self.errand_preview:
            return
        p = self.errand_preview
        self.input.get_buffer().set_text("")
        self.errand_reveal.set_reveal_child(False)
        cmd = ["demesne-errand", "add", text, "--workspace", str(self.workspace), "--json"]

        def work():
            try:
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            except (OSError, subprocess.SubprocessError) as e:
                raise engine.EngineError(f"demesne-errand didn't run ({e})") from None
            if r.returncode:
                raise engine.EngineError((r.stderr or r.stdout).strip().removeprefix("demesne-errand: "))
            return json.loads(r.stdout)

        def done(e):
            row = Gtk.Box(spacing=10)
            row.add_css_class("errand-saved")
            row.append(svg_icon("clock", 15, BLUE))
            t = label(f"Errand saved · {e['when']['label']} · {e['task']}", "paper", wrap=True)
            t.set_hexpand(True)
            row.append(t)
            row.append(label("on the agents shelf", "muted", "small"))
            self.convo.append(row)
            self.convo_reveal.set_reveal_child(True)
            self._scroll_down()

        def fail(err):
            self.input.get_buffer().set_text(text)
            self._show_error(f"Couldn't save the errand: {err}")
        self._bg(work, done, fail)
        self.errand_preview = None

    def _update_send(self):
        on = bool(self._text()) or self.working
        if on:
            self.send.add_css_class("on")
        else:
            self.send.remove_css_class("on")
        self.send.set_child(svg_icon("stop" if self.working and not self._text() else "up", 14,
                                     INK if on else SEC, 2.4))

    def _text(self):
        buf = self.input.get_buffer()
        return buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False).strip()

    def submit_or_stop(self, errand_ok=True):
        text = self._text()
        if errand_ok and text and self.errand_preview:
            self._errand_save()
            return
        if not text and self.working and self.turn_id:
            self._bg(lambda: engine.cancel(self.turn_id))
            return
        if not text:
            return
        self.input.get_buffer().set_text("")
        self.picker.set_reveal_child(False)
        if self.targets:
            text = text + target_context(self.targets, self.workspace)
            self.glow_targets = self.targets
            self.targets = []
        if self.origin:
            text = text + origin_context(self.origin)
            self.origin = None
        self._fill_chips()

        if not self.session_id:
            text = text + apps_context()

        def go():
            sid = self.session_id
            if not sid:
                sid = engine.create_session(self.workspace)["id"]
            return sid, engine.submit(sid, text, self.mode)

        def done(result):
            sid, turn = result
            if sid != self.session_id:
                self.session_id = sid
                self._save_state()
                self._follow(sid)
            self.turn_id = turn["id"]
        self._bg(go, done)

    def _event(self, ev):
        kind, p = ev.get("type", ""), ev.get("payload") or {}
        # Times come from the engine's own clock, so a replayed turn shows the
        # durations it really took.
        try:
            from datetime import datetime
            self._ev_time = datetime.fromisoformat(ev["occurredAt"].replace("Z", "+00:00")).timestamp()
        except (KeyError, ValueError, AttributeError):
            self._ev_time = time.time()
        after = self.state.setdefault("after", {})
        if ev.get("sessionId"):
            after[ev["sessionId"]] = ev.get("eventId", 0)
        if kind == "turn.created":
            self._start_turn(ev.get("turnId"), p.get("content", ""))
        elif kind == "agent.started":
            self._set_working(True)
        elif kind == "model.request_started":
            plan = p.get("contextPlan") or {}
            self.capacity = plan.get("capacityTokens") or self.capacity
            if p.get("model"):
                self.model = p["model"]
                self._update_model_label()
        elif kind == "model.usage":
            self.used = p.get("inputTokens", 0) + p.get("outputTokens", 0)
            self._update_context()
        elif kind == "message.delta":
            self._reply(p.get("delta", ""))
        elif kind == "tool.call_requested":
            self._step(p)
        elif kind in ("tool.call_completed", "tool.call_failed", "tool.call_denied", "tool.call_cancelled"):
            self._step_done(kind, p)
        elif kind == "permission.requested":
            self._ask(p)
        elif kind == "permission.resolved":
            self._clear_ask()
        elif kind in ("turn.completed", "turn.cancelled", "turn.interrupted", "turn.failed"):
            self._set_working(False)
            self._clear_ask()
            if self.reply_box:
                self._render_reply()
            if kind == "turn.failed":
                self._show_error(p.get("message") or p.get("error") or "That didn't finish")
                self.rim.set_state("fail")
                if self.response:
                    self.response.add_css_class("failed")
            elif self.turn_id:
                self._turn_foot(kind)
            # Not for an old turn replayed when a chat is reopened.
            if kind == "turn.completed" and self.changes and time.time() - self._ev_time < 120:
                n = len({t for _, t in self.changes})
                self._notice("changes", f'{n} file{"s" if n != 1 else ""} changed', BLUE, "Undo", self._undo, secs=8)
            if self._apps_done():
                self.show()  # back with the result after using apps
            elif self.window.get_visible():
                self.refresh_engine()
            GLib.idle_add(lambda: self._reload_if_idle() or False)
            self._refresh_chats()
        elif kind == "turn.reverted":
            self.changes = []
            self._notice_off("changes")
            self._update_cards()
        self._write_pulse()
        return False

    def _write_pulse(self):
        """Tell the top bar's middle island what the turn is doing:
        $XDG_RUNTIME_DIR/demesne/pulse.json, read by demesne-pulse."""
        ask = getattr(self, "pulse_ask", None)
        data = {
            "session": self.session_id,
            "state": "ask" if ask else ("work" if self.working else "idle"),
            "started": getattr(self, "turn_started", None),
            "tools": getattr(self, "pulse_tools", 0),
            "used": getattr(self, "used", 0),
            "capacity": getattr(self, "capacity", 0),
            "model": self.model,
            "ask": ask,
            "app": (getattr(self, "apps_app", None) or "apps") if getattr(self, "using_apps", False) else None,
            "step": getattr(self, "apps_step", None) if getattr(self, "using_apps", False) else None,
            "updated": time.time(),
        }
        if data == getattr(self, "_pulse_last", None):
            return
        self._pulse_last = data
        try:
            d = pathlib.Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}") / "demesne"
            d.mkdir(parents=True, exist_ok=True)
            tmp = d / "pulse.json.tmp"
            tmp.write_text(json.dumps(data))
            tmp.replace(d / "pulse.json")
        except OSError:
            pass

    def _start_turn(self, turn_id, content):
        self.turn_id = turn_id
        self.turn_started = self._now()
        self.pulse_tools = 0
        self.changes = []
        self._update_cards()
        self.reply_box = None
        self.reply_text = ""
        self.response = None
        self.steps_box = None
        self.convo_reveal.set_reveal_child(True)
        # One turn at a time in the bar: the chat's history stays in the engine.
        while (child := self.convo.get_first_child()):
            self.convo.remove(child)
        content, pointed = split_target_context(content)
        if content.startswith("This is an errand"):
            content = asked_text(content)  # not the errand runner's instructions
        bubble = label(content, "bubble", wrap=True)
        bubble.set_halign(Gtk.Align.END)
        bubble.set_max_width_chars(60)
        self.convo.append(bubble)
        if pointed:
            tline = Gtk.Box(spacing=6, halign=Gtk.Align.END)
            tline.add_css_class("bubble-targets")
            if any(not n.startswith("in ") for n in pointed):
                tline.append(svg_icon("target", 13, "#A9C4FF", 1.8))
            tline.append(label(" · ".join(pointed)))
            self.convo.append(tline)
        self._set_working(True)

    def _ensure_steps(self):
        """Tool calls sit in the response column (a 2 px rule on the left that
        turns blue while the turn runs), as in the Demesne app."""
        if self.reply_box and not self.steps_box:
            # The words before this tool call: draw them in full now, before
            # the next ones start a new reply under the call.
            self._render_reply()
        if not self.response:
            self.response = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            self.response.add_css_class("response")
            if self.working:
                self.response.add_css_class("running")
            self.convo.append(self.response)
        if not self.steps_box:
            self.steps_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            self.response.append(self.steps_box)
            self.reply_box = None
            self.reply_text = ""
        return self.steps_box

    def _step(self, p):
        self.pulse_tools = getattr(self, "pulse_tools", 0) + 1
        name = p.get("name", "")
        verb, icon, color = TOOLS.get(name, (name.replace("_", " ").capitalize(), "cube", BLUE))
        row = Gtk.Box(spacing=10, margin_top=4, margin_bottom=4)
        row.append(svg_icon(icon, 15, color))
        row.append(label(verb, "tool-verb"))
        target = label(short_path(tool_target(name, p.get("arguments"))), "tool-target", ellipsize=True)
        target.set_hexpand(True)
        row.append(target)
        result = Gtk.Label(xalign=1)
        result.add_css_class("tool-time")
        result.set_markup(f'<span foreground="{MUTED}">…</span>')
        row.append(result)
        self._ensure_steps().append(row)
        self.steps[p.get("toolCallId")] = (name, result, tool_target(name, p.get("arguments")), self._now())
        self._scroll_down()
        self._track_apps(name, p.get("arguments"))

    # ---- stepping aside while the agent uses apps ---------------------
    # Once the agent opens its own screen (demesne-computer), the composer
    # and its cards get out of the way so you can watch it work. The top
    # bar's middle island shows the app and the step; a click on it (or
    # Super) peeks at the chat, and clicking elsewhere puts it away again.
    # When the turn ends the composer comes back with the result.
    def _track_apps(self, name, args):
        cc = computer_call(name, args)
        if not cc:
            return
        sub, rest = cc
        if sub == "open" and rest:
            self.apps_app = app_title(" ".join(rest))
        self.apps_step = APP_STEPS.get(sub, getattr(self, "apps_step", None) or "Working")
        if not getattr(self, "using_apps", False) and sub not in ("stop", "status", "--help", "-h"):
            self.using_apps = True
            if pulse_running():
                self.picker.set_reveal_child(False)
                self.window.set_visible(False)
        self._write_pulse()

    def _apps_done(self):
        if not getattr(self, "using_apps", False):
            return False
        self.using_apps = False
        self.apps_app = self.apps_step = None
        return True

    def _now(self):
        return getattr(self, "_ev_time", None) or time.time()

    def _took(self, started):
        ms = max(0.0, self._now() - started) * 1000
        return f"{ms:.0f}ms" if ms < 1000 else f"{ms / 1000:.1f}s"

    def _step_done(self, kind, p):
        name, result, target, started = self.steps.get(p.get("toolCallId"), (None, None, None, 0))
        if not result:
            return
        took = self._took(started)
        if kind == "tool.call_completed":
            result.set_markup(f'<span foreground="{GREEN}">✓</span> {took}')
            if name in CHANGES:
                self.changes.append((name, target))
                self._update_cards()
        elif kind == "tool.call_failed":
            # A step that misses is normal work (the agent looks, finds nothing,
            # goes on), so it is grey; red is kept for a task that failed.
            msg = p.get("message") or p.get("error") or ""
            result.set_markup(f'<span foreground="{MUTED}">{step_miss(msg)}</span>')
            result.set_tooltip_text(msg)
        elif kind == "tool.call_denied":
            result.set_markup(f'<span foreground="{AMBER}">denied</span>')
        else:
            result.set_markup(f'<span foreground="{MUTED}">stopped</span>')

    def _reply(self, delta):
        """The answer: the d mark and the reply as Markdown, re-drawn as it
        streams (at most every 80 ms)."""
        if not self.reply_box and not delta.strip():
            self._reply_lead = getattr(self, "_reply_lead", "") + delta
            return
        if not self.reply_box:
            row = Gtk.Box(spacing=12, margin_top=6)
            mark = Gtk.Label(xalign=0, yalign=0)
            mark.set_markup(f'<span weight="700" foreground="{STRONG}">d</span><span weight="700" foreground="{BLUE}">.</span>')
            mark.add_css_class("d-mark")
            row.append(mark)
            self.reply_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            self.reply_box.set_hexpand(True)
            row.append(self.reply_box)
            self.convo.append(row)
            self.reply_text = ""
            self._reply_lead = ""
            self.steps_box = None
            if self.response:
                self.response.remove_css_class("running")
            self.response = None
        self.reply_text += delta
        if not getattr(self, "_md_pending", False):
            self._md_pending = True
            GLib.timeout_add(80, self._render_reply)

    def _render_reply(self):
        self._md_pending = False
        if not self.reply_box:
            return False
        while (child := self.reply_box.get_first_child()):
            self.reply_box.remove(child)
        self.reply_box.append(md.render(self.reply_text, MD_COLORS))
        self._scroll_down()
        return False

    def _turn_foot(self, kind):
        """Under a finished turn: model · time, and what changed."""
        took = self._took(getattr(self, "turn_started", self._now()))
        bits = [f"{pretty_model(self.model) if self.model else 'Model'} · {took}"]
        if self.changes:
            n = len({t for _, t in self.changes})
            bits.append(f'{n} file{"s" if n != 1 else ""} changed')
        if kind == "turn.cancelled":
            bits.append("stopped")
        foot = Gtk.Label(xalign=0)
        foot.add_css_class("turn-foot")
        foot.set_markup("     ".join(GLib.markup_escape_text(b) for b in bits))
        foot.set_margin_start(30)
        self.convo.append(foot)

    def _ask(self, p):
        self._clear_ask()
        row = Gtk.Box(spacing=12)
        row.add_css_class("ask-row")
        row.append(dot(AMBER, 8))
        summary = p.get("summary") or p.get("name", "")
        q = label(summary[:1].upper() + summary[1:] + "?", "paper", wrap=True)
        q.set_hexpand(True)
        row.append(q)
        pid = p.get("permissionId")
        self.pulse_ask = {"id": pid, "summary": summary}
        row.append(flat_button(label("Allow ↵", "strong", "semibold"), lambda: self._decide(pid, "allow_once")))
        row.append(flat_button(label("Always", "sec"), lambda: self._decide(pid, "allow_always")))
        row.append(flat_button(label("Deny Esc", "sec"), lambda: self._decide(pid, "deny")))
        self.ask = (pid, row)
        self.rim.set_state("wait")
        self.convo.append(row)
        self.convo_reveal.set_reveal_child(True)
        self._scroll_down()
        # With the top bar's middle island running, the ask shows there (and
        # drops its card on a click) instead of the composer taking the screen.
        if not self.window.get_visible() and not pulse_running():
            self.show()

    def _clear_ask(self):
        self.pulse_ask = None
        if self.ask:
            self.convo.remove(self.ask[1])
            self.ask = None
            self.rim.set_state("work" if self.working else None)

    def _decide(self, pid, decision):
        self._clear_ask()
        self._bg(lambda: engine.resolve_permission(pid, decision))

    def _show_error(self, text):
        row = Gtk.Box(spacing=12)
        row.add_css_class("error-row")
        row.append(dot(RED, 8))
        msg = label(text, "paper", wrap=True)
        msg.set_hexpand(True)
        row.append(msg)
        if "reachable" in text or "local" in text.lower():
            row.append(flat_button(label("Start local model", "strong", "semibold"), self._start_local))
        self.convo.append(row)
        self.convo_reveal.set_reveal_child(True)
        self._scroll_down()

    def _set_working(self, working):
        self.working = working
        self.rim.set_state("work" if working else None)
        self._update_glow()
        if self.response:
            (self.response.add_css_class if working else self.response.remove_css_class)("running")
        self._update_send()
        self._update_cards()

    def _scroll_down(self):
        def go():
            adj = self.scroll.get_vadjustment()
            adj.set_value(adj.get_upper())
            return False
        GLib.timeout_add(30, go)

    # ---- controls ------------------------------------------------------
    def _key(self, _ctl, keyval, _code, state):
        shift = state & Gdk.ModifierType.SHIFT_MASK
        if keyval in (Gdk.KEY_n, Gdk.KEY_N) and state & Gdk.ModifierType.CONTROL_MASK:
            if not self.working:
                self.new_chat()
                self.input.grab_focus()
            return True
        if keyval == Gdk.KEY_Escape:
            if self.ask:
                self._decide(self.ask[0], "deny")
            elif self.all_chats.get_active():
                self.all_chats.set_active(False)
            elif self.picker.get_reveal_child():
                self.picker.set_reveal_child(False)
            else:
                self.hide()
            return True
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and not shift:
            if self.search.has_focus() or self.key_entry.has_focus():
                return False
            if self.ask and not self._text():
                self._decide(self.ask[0], "allow_once")
            else:
                self.submit_or_stop()
            return True
        if keyval == Gdk.KEY_ISO_Left_Tab or (keyval == Gdk.KEY_Tab and shift):
            self.next_mode()
            return True
        if self.picker.get_reveal_child() and not self.search.has_focus() and not self.key_entry.has_focus() \
                and Gdk.KEY_1 <= keyval <= Gdk.KEY_9:
            shown = self._shown_models()
            i = keyval - Gdk.KEY_1
            if i < len(shown):
                self._pick(shown[i]["id"])
                return True
        return False

    def next_mode(self):
        ids = [m[0] for m in MODES]
        self.mode = ids[(ids.index(self.mode) + 1) % len(ids)] if self.mode in ids else "ask"
        self._update_mode()
        self._update_cards()
        self._save_state()

    def _update_mode(self):
        _, name, color = next(m for m in MODES if m[0] == self.mode)
        self.mode_label.set_markup(f'<span foreground="{color}">{name}</span>')

    def _update_where(self):
        self.where.set_label(f"in {short_path(self.workspace)}")

    def choose_folder(self):
        dialog = Gtk.FileDialog(title="Where should Demesne work?", initial_folder=Gio.File.new_for_path(str(self.workspace)))

        def done(d, res):
            try:
                folder = d.select_folder_finish(res)
            except GLib.Error:
                return
            self.workspace = pathlib.Path(folder.get_path())
            self.session_id = self.state.get("sessions", {}).get(str(self.workspace))
            self._save_state()
            self._update_where()
            self._update_cards()
            self.convo_reveal.set_reveal_child(False)
            if self.session_id:
                self._follow(self.session_id)
        dialog.select_folder(None, None, done)

    def new_chat(self):
        self.state.get("sessions", {}).pop(str(self.workspace), None)
        self._clear_chat()
        self._refresh_chats()
        self._update_context()

    def switch_chat(self, session_id):
        """Open an earlier chat from the strip or the list."""
        self.all_chats.set_active(False)
        if session_id == self.session_id:
            return
        self._clear_chat()
        self.open_session(session_id)

    def _refresh_chats(self):
        if not getattr(self, "strip", None):
            return
        self._bg(engine.sessions, self._fill_chats, fail=lambda _e: None)

    def _fill_chats(self, listed):
        chats = [c for c in listed if isinstance(c, dict) and c.get("id") and not c.get("archivedAt")
                 and c.get("turns", [None])]  # no empty chats
        chats.sort(key=lambda c: c.get("updatedAt") or "", reverse=True)
        for box in (self.strip_chips, self.all_list):
            while (child := box.get_first_child()):
                box.remove(child)
        for c in chats[:3]:
            b = Gtk.Button(label=chat_title(c, 28))
            b.add_css_class("chat-chip")
            if c["id"] == self.session_id:
                b.add_css_class("on")
            b.set_can_focus(False)
            b.set_tooltip_text(chat_where(c))
            b.connect("clicked", lambda *_x, sid=c["id"]: self.switch_chat(sid))
            self.strip_chips.append(b)
        for c in chats[:30]:
            row = Gtk.Box(spacing=16)
            name = label(chat_title(c, 44), "small", "paper", ellipsize=True)
            name.set_hexpand(True)
            row.append(name)
            row.append(label(chat_where(c), "small", "muted"))
            b = Gtk.Button()
            b.add_css_class("chat-row")
            if c["id"] == self.session_id:
                b.add_css_class("on")
            b.set_can_focus(False)
            b.set_child(row)
            # Act on the press: in the scrolled list the release could be
            # lost, so a first click on a row did nothing.
            press = Gtk.GestureClick()
            press.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
            press.connect("pressed", lambda *_x, sid=c["id"]: GLib.idle_add(lambda: self.switch_chat(sid) or False))
            b.add_controller(press)
            self.all_list.append(b)
        self.all_chats.set_visible(len(chats) > 3)
        if len(chats) <= 3:
            self.all_chats.set_active(False)
        self.strip_wrap.set_visible(bool(chats))

    def _clear_chat(self):
        if self.stream:
            self.stream.stop()
            self.stream = None
        self.session_id = None
        self.changes, self.used, self.turn_id = [], 0, None
        self._save_state()
        while (child := self.convo.get_first_child()):
            self.convo.remove(child)
        self.reply_box = self.response = self.steps_box = None
        self.reply_text = ""
        self.rim.set_state(None)
        self.convo_reveal.set_reveal_child(False)
        self._set_working(False)
        self._update_context()

    def toggle_picker(self):
        show = not self.picker.get_reveal_child()
        self.picker.set_reveal_child(show)
        if show:
            self.refresh_engine()

    def _shown_models(self):
        q = self.search.get_text().strip().lower() if hasattr(self, "search") else ""
        return [m for m in self.models if m.get("provider") != "placeholder"
                and (not q or q in m["id"].lower() or q in (m.get("provider") or "").lower())]

    def _fill_models(self):
        while (child := self.model_list.get_first_child()):
            self.model_list.remove(child)
        shown = self._shown_models()
        for n, m in enumerate(shown[:9], 1):
            row = Gtk.Box(spacing=12)
            row.add_css_class("model-row")
            if n > 1:
                row.add_css_class("hair-top")
            if m["id"] == self.model:
                row.add_css_class("sel")
            row.append(label(str(n), "muted", mono=True))
            name = label(pretty_model(m["id"]), "strong", "small")
            name.set_hexpand(True)
            row.append(name)
            row.append(label(provider_name(m), "muted", "small", xalign=1))
            click = Gtk.GestureClick()
            click.connect("released", lambda *_a, mid=m["id"]: self._pick(mid))
            row.add_controller(click)
            self.model_list.append(row)
        if not shown:
            self.model_list.append(label("No models yet. Sign in to a provider below.", "small", "muted",
                                         xalign=0))
            self.model_list.get_last_child().set_margin_top(10)
            self.model_list.get_last_child().set_margin_bottom(10)
            self.model_list.get_last_child().set_margin_start(14)
            if not self.setup.get_visible():
                self.setup.set_visible(True)
                self._load_providers()
        self._fill_thinking()

    def _current_model(self):
        return next((m for m in self.models if m["id"] == self.model), None)

    def _fill_thinking(self):
        m = self._current_model() or {}
        levels = m.get("reasoningLevels") or []
        self.think_box.set_visible(bool(levels))
        current = self.reasoning or m.get("defaultReasoningLevel") or (levels[0] if levels else "")
        self.think_label.set_label(current.capitalize())
        self.think_track.set(levels, levels.index(current) if current in levels else 0)

    def _pick(self, model_id):
        self.model = model_id
        self.reasoning = None
        self._update_model_label()
        self._fill_models()
        self._bg(lambda: engine.set_model(model_id))

    def _think(self, level):
        self.reasoning = level
        self._fill_thinking()
        self._update_model_label()
        self._bg(lambda: engine.set_model(self.model, level))

    def _save_key(self):
        key = self.key_entry.get_text().strip()
        if not key:
            return
        self.key_entry.set_text("")
        self.key_box.set_visible(False)
        self._provider_note("Checking the key with Anthropic…")

        def done(ok, out, err):
            if ok:
                try:
                    model = json.loads(out).get("model", "")
                except ValueError:
                    model = ""
                self._provider_note(f"Anthropic added{' · ' + pretty_model(model) if model else ''}.", GREEN)
            else:
                self._provider_note(err.splitlines()[-1] if err else "Couldn't save the key.", RED)
            self._load_providers()
            GLib.timeout_add(800, lambda: self.refresh_engine() and False)
        self._providers_run(["anthropic", "-"], done, stdin=key + "\n")

    # ---- providers -----------------------------------------------------
    def _toggle_providers(self):
        show = not self.setup.get_visible()
        self.setup.set_visible(show)
        if show:
            self._load_providers()

    def _providers_run(self, args, done, stdin=None):
        """Run demesne-providers off the main loop; done(ok, stdout, stderr)."""
        try:
            flags = Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_PIPE
            if stdin is not None:
                flags |= Gio.SubprocessFlags.STDIN_PIPE
            proc = Gio.Subprocess.new(["demesne-providers", *args], flags)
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

    def _load_providers(self):
        def done(ok, out, err):
            if not ok:
                self._provider_note(err or "Couldn't list providers.", RED)
                return
            try:
                self.providers = json.loads(out)
            except ValueError:
                self.providers = []
            self._fill_providers()
        self._providers_run(["list"], done)

    def _provider_note(self, text, color=None):
        self.provider_note.set_markup(f'<span foreground="{color or SEC}">{GLib.markup_escape_text(text)}</span>')
        self.provider_note.set_visible(bool(text))

    def _fill_providers(self):
        while (child := self.provider_rows.get_first_child()):
            self.provider_rows.remove(child)
        signing = getattr(self, "signing_in", None)
        for p in getattr(self, "providers", []):
            row = Gtk.Box(spacing=10, margin_top=7, margin_bottom=7, margin_start=10, margin_end=10)
            on = p["status"] in ("signed-in", "local", "key")
            row.append(dot(GREEN if on else EDGE, 7))
            text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            text.set_hexpand(True)
            text.append(label(p["label"], "small", "strong" if on else "paper", xalign=0, ellipsize=True))
            text.append(label(p["detail"], "small", "muted", xalign=0, ellipsize=True))
            row.append(text)
            key, kind = p["key"], p["kind"]
            if signing == key:
                row.append(flat_button(label("Waiting for browser · Cancel", "small", "amber"), self._cancel_signin))
            elif p["status"] == "signed-in" and kind in ("codex", "chatgpt", "openrouter", "anthropic", "google"):
                row.append(flat_button(label("Sign out", "small", "sec"), lambda k=key: self._provider_signout(k)))
            elif p["status"] == "signed-out" and kind in ("codex", "chatgpt", "openrouter"):
                row.append(flat_button(label("Sign in", "small", "blue"), lambda k=key: self._provider_signin(k)))
            elif p["status"] == "signed-out" and kind == "anthropic":
                row.append(flat_button(label("Add key", "small", "blue"),
                                       lambda: (self.key_box.set_visible(True), self.key_entry.grab_focus())))
            wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            if self.provider_rows.get_first_child():
                wrap.add_css_class("hair-top")
            wrap.append(row)
            self.provider_rows.append(wrap)

    def _provider_signin(self, key):
        self.signing_in = key
        self._provider_note("Finish signing in in your browser. This waits until you do.")
        self._fill_providers()

        def line(text):
            url = signin_url(text)
            if url:
                self.signin_address = url
                self.signin_link.set_visible(True)
                self._provider_note("Finish signing in in the browser here. No browser came up? "
                                    "Open the page, or copy the link into Firefox.")

        def done(ok, out, err):
            self.signing_in = None
            self.signin_proc = None
            self.signin_link.set_visible(False)
            err = "\n".join(e for e in err.splitlines() if not signin_url(e) and "open a browser" not in e)
            if ok:
                try:
                    name = json.loads(out).get("label", "Provider")
                except ValueError:
                    name = "Provider"
                self._provider_note(f"Signed in to {name}. Its models are in the list above.", GREEN)
            else:
                self._provider_note(err.splitlines()[-1] if err else "Sign-in didn't finish.", RED)
            self._load_providers()
            GLib.timeout_add(800, lambda: self.refresh_engine() and False)
        self.signin_proc = run_streaming(["demesne-providers", "signin", key], done, line)

    def _copy_signin(self):
        copy_text(self.signin_address)
        self._provider_note("Link copied. Paste it into the browser here, on this computer: "
                            "the page comes back to Demesne when you finish.")

    def _cancel_signin(self):
        proc = getattr(self, "signin_proc", None)
        if proc:
            proc.send_signal(15)

    def _provider_signout(self, key):
        def done(ok, out, err):
            self._provider_note("" if ok else (err or "Couldn't sign out."), None if ok else RED)
            self._load_providers()
            GLib.timeout_add(800, lambda: self.refresh_engine() and False)
        self._providers_run(["signout", key], done)

    def _start_local(self):
        Gio.Subprocess.new(["systemctl", "--user", "start", "demesne-model.service"], Gio.SubprocessFlags.NONE)
        GLib.timeout_add(4000, lambda: self.refresh_engine() and False)

    def _update_model_label(self):
        # The app library's "Ask Demesne" row names the model: keep it in state.
        if self.model and self.state.get("model") != self.model:
            self.state["model"] = self.model
            self._save_state()
        if not self.engine_online:
            text, cls = ("Engine starting…" if getattr(self, "engine_unit", None) == "activating"
                         else "Engine not running"), MUTED
        elif not self.model or self.model == "deterministic":
            text, cls = "Choose a model", BLUE
        else:
            m = self._current_model() or {}
            think = self.reasoning or m.get("defaultReasoningLevel")
            text = pretty_model(self.model) + (f'<span foreground="{MUTED}"> · {think.capitalize()}</span>' if think and m.get("reasoningLevels") else "")
            cls = PAPER
        self.model_label.set_markup(f'<span foreground="{cls}" weight="500">{text}</span>')

    def _update_context(self):
        pct = round(100 * self.used / self.capacity) if self.capacity else 0
        self.ring.set(pct)
        self.pct_label.set_label(f"{pct}%")
        self._update_cards()

    # ---- the one pill ----------------------------------------------------
    def _notice(self, key, text, color, action_label=None, action=None, secs=6):
        """Show the pill. secs=0 keeps it until the problem is gone."""
        if not getattr(self, "cards_window", None):
            return
        self.notice_key = key
        self.notice.set(text, color, action_label, action)
        self.cards_window.set_visible(True)
        self.notice_secs = secs
        self._notice_fade(secs)

    def _notice_hold(self):
        if self.notice_timer:
            GLib.source_remove(self.notice_timer)
            self.notice_timer = None

    def _notice_fade(self, secs):
        self._notice_hold()
        if self.notice_key and self.notice_secs and secs:
            key = self.notice_key
            self.notice_timer = GLib.timeout_add_seconds(secs, lambda: self._notice_off(key, timer=True))

    def _notice_off(self, key=None, timer=False):
        if key and self.notice_key != key:
            return False
        if timer:
            self.notice_timer = None
        else:
            self._notice_hold()
        self.notice_key = None
        if getattr(self, "cards_window", None):
            self.cards_window.set_visible(False)
        return False

    def _update_cards(self):
        """Only what needs you shows: the engine down while you use the
        composer, and context nearly full. Changes show when a task ends."""
        if not getattr(self, "cards_window", None):
            return
        unit = getattr(self, "engine_unit", None)
        problem = getattr(self, "engine_problem", None)
        if self.engine_online or unit == "activating" or not self.window.get_visible():
            self._notice_off("engine")
        elif problem:
            self._notice("engine", f"Engine: {problem}", RED, "Restart", self.restart_engine, secs=0)
        elif unit in ("failed", "inactive", "deactivating"):
            self._notice("engine", "The engine is stopped", RED, "Start it", self.restart_engine, secs=0)
        elif unit:
            self._notice("engine", "The engine is not answering", AMBER, "Restart", self.restart_engine, secs=0)

        pct = round(100 * self.used / self.capacity) if self.capacity else 0
        if pct < NEARLY_FULL:
            self.ctx_warned = False
            self._notice_off("context")
        elif self.session_id and not self.ctx_warned and self.notice_key != "engine":
            self.ctx_warned = True
            self._notice("context", f"Context is {pct}% full", AMBER, "Compact",
                         lambda: (self._notice_off("context"),
                                  self._bg(lambda: engine.compact(self.session_id))))

    # ---- point at anything ---------------------------------------------
    # demesne-point (Super + .) hands over what Mike pointed at: the composer
    # opens beside it holding it as chips, the sentence goes to the agent with
    # where each thing is and a picture of it, and while the turn runs the
    # agent light laps the targets themselves.
    def point(self):
        self.hide()
        try:
            subprocess.Popen(["demesne-point"])
        except OSError as e:
            self._show_error(f"Can't start pointing: {e}")
            self.show()

    def set_targets(self, path):
        try:
            data = json.loads(pathlib.Path(path).read_text())
            self.targets = [t for t in data.get("targets", []) if isinstance(t, dict)]
        except (OSError, ValueError):
            self.targets = []
        self._fill_chips()
        self.window.set_visible(True)
        self._place(self.targets)
        self.refresh_engine()
        self.window.present()
        self.input.grab_focus()

    def set_origin(self, app, about=""):
        """The app an ask came from, shown as a chip and told to the agent."""
        app = (app or "").strip()
        self.origin = {"app": app, "about": (about or "").strip()} if app else None
        self._fill_chips()

    def _fill_chips(self):
        while (child := self.chips.get_first_child()):
            self.chips.remove(child)
        if self.origin:
            chip = Gtk.Box(spacing=7)
            chip.add_css_class("target-chip")
            chip.add_css_class("origin-chip")
            chip.append(label(origin_label(self.origin), ellipsize=True))
            chip.get_last_child().set_max_width_chars(44)

            def forget(_b):
                self.origin = None
                self._fill_chips()
            x = Gtk.Button()
            x.add_css_class("flat-dm")
            x.set_child(svg_icon("x", 12, MUTED, 2))
            x.set_tooltip_text("Leave this out")
            x.connect("clicked", forget)
            chip.append(x)
            self.chips.append(chip)
        for t in self.targets:
            chip = Gtk.Box(spacing=7)
            chip.add_css_class("target-chip")
            num = Gtk.Box(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
            num.add_css_class("target-num")
            n = label(str(t.get("n", "")), xalign=0.5)
            n.set_halign(Gtk.Align.CENTER)
            n.set_size_request(18, 18)
            num.append(n)
            chip.append(num)
            where = f" in {t['where']}" if t.get("where") else ""
            chip.append(label(f"{t.get('title') or 'Target'}{where}", ellipsize=True))
            chip.get_last_child().set_max_width_chars(34)

            def drop(_b, t=t):
                self.targets = [x for x in self.targets if x is not t]
                self._fill_chips()
            x = Gtk.Button()
            x.add_css_class("flat-dm")
            x.set_child(svg_icon("x", 12, MUTED, 2))
            x.set_tooltip_text("Leave this out")
            x.connect("clicked", drop)
            chip.append(x)
            self.chips.append(chip)
        if self.targets:
            hint = label("Shift-click to pick more next time" if len(self.targets) == 1 else f"{len(self.targets)} things",
                         "small", "muted")
            hint.set_hexpand(True)
            hint.set_xalign(1)
            self.chips.append(hint)
        self.chips.set_visible(bool(self.targets or self.origin))

    def _place(self, targets):
        """Beside the targets when there is room, else in its usual place."""
        win = self.window
        spot = None
        if targets:
            mon = Gdk.Display.get_default().get_monitors().get_item(0)
            geo = mon.get_geometry() if mon else None
            sw, sh = (geo.width, geo.height) if geo else (1440, 900)
            boxes = [t for t in targets if t.get("kind") != "screen"]
            if boxes:
                x0 = min(t["x"] for t in boxes)
                y0 = min(t["y"] for t in boxes)
                x1 = max(t["x"] + t["width"] for t in boxes)
                width = 796       # 760 of glass + its 18 px margins
                top = max(60, min(y0 - 12, sh - 600))
                if x1 + 12 - 18 + width <= sw:
                    spot = (x1 + 12 - 18, top)
                elif x0 - 12 + 18 - width >= 0:
                    spot = (x0 - 12 + 18 - width, top)
        if spot == self.placed:
            return
        self.placed = spot
        if spot:
            Layer.set_anchor(win, Layer.Edge.BOTTOM, False)
            Layer.set_anchor(win, Layer.Edge.TOP, True)
            Layer.set_anchor(win, Layer.Edge.LEFT, True)
            Layer.set_margin(win, Layer.Edge.LEFT, int(spot[0]))
            Layer.set_margin(win, Layer.Edge.TOP, int(spot[1]))
            Layer.set_exclusive_zone(win, 0)
        else:
            Layer.set_anchor(win, Layer.Edge.TOP, False)
            Layer.set_anchor(win, Layer.Edge.LEFT, False)
            Layer.set_margin(win, Layer.Edge.LEFT, 0)
            Layer.set_margin(win, Layer.Edge.TOP, 0)
            Layer.set_anchor(win, Layer.Edge.BOTTOM, True)
            Layer.set_exclusive_zone(win, -1)

    def _build_glow(self):
        """A click-through layer over the whole screen that draws the agent
        light round whatever the running turn is about."""
        self.glow_window = Gtk.Window(application=self, title="Target light")
        self.glow_window.add_css_class("dm-layer")
        gtk_layer(self.glow_window, Layer.Layer.TOP,
                  {Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT}, {},
                  Layer.KeyboardMode.NONE)
        Layer.set_namespace(self.glow_window, "demesne-target-light")
        Layer.set_exclusive_zone(self.glow_window, -1)
        self.glow = TargetGlow()
        self.glow_window.set_child(self.glow)
        self.glow_window.set_can_target(False)

        def click_through(w):
            surface = w.get_surface()
            if surface is not None:
                surface.set_input_region(cairo.Region())
        self.glow_window.connect("realize", click_through)

    def _update_glow(self):
        on = self.working and bool(self.glow_targets)
        if not self.working:
            self.glow_targets = []
        self.glow.set_targets(self.glow_targets if on else [])
        self.glow_window.set_visible(on)

    def _undo(self):
        self._notice_off("changes")

        n = len({t for _, t in self.changes})

        def done(_r):
            self.changes = []
            if n:
                note = Gtk.Label(xalign=0)
                note.add_css_class("turn-foot")
                note.set_label(f'Undone: {n} file{"s" if n != 1 else ""} put back')
                note.set_margin_start(30)
                self.convo.append(note)
                self._scroll_down()
            self._update_cards()
        self._bg(lambda: engine.undo(self.session_id), done)


class TargetGlow(Gtk.DrawingArea):
    """The agent light lapping each target, like the composer's own rim."""

    PERIOD = 2.4

    def __init__(self):
        super().__init__()
        self.targets = []
        self.t0 = time.monotonic()
        self._tick = None
        self._rim = Rim(10)  # only for its edge points
        self.set_can_target(False)
        self.set_draw_func(self._draw)

    def set_targets(self, targets):
        self.targets = [t for t in targets if t.get("kind") != "screen"] or \
            [dict(t, x=3, y=3, width=t["width"] - 6, height=t["height"] - 6) for t in targets]
        if self.targets and self._tick is None:
            self._tick = animate(self)
        elif not self.targets and self._tick is not None:
            GLib.source_remove(self._tick)
            self._tick = None
        self.queue_draw()

    def _draw(self, _a, cr, w, h):
        head = ((time.monotonic() - self.t0) / self.PERIOD) % 1.0
        r, g, b = Rim._rgb("#A9C4FF")
        for t in self.targets:
            x, y, tw, th = t["x"] - 1, t["y"] - 1, t["width"] + 2, t["height"] + 2
            pts, dist = self._rim._points(tw, th)
            total = dist[-1] or 1
            cr.save()
            cr.translate(x, y)
            # a faint steady outline, and the light running round it
            cr.set_source_rgba(r, g, b, 0.28)
            cr.set_line_width(1)
            cr.move_to(*pts[0])
            for p in pts[1:]:
                cr.line_to(*p)
            cr.stroke()
            cr.set_line_cap(0)
            for width, mult in ((7, 0.22), (2, 1.0)):
                cr.set_line_width(width)
                for k in range(len(pts) - 1):
                    d = ((dist[k] + dist[k + 1]) / 2 / total - head + 0.5) % 1.0 - 0.5
                    a = mult * math.exp(-(d / 0.07) ** 2)
                    if a < 0.02:
                        continue
                    cr.set_source_rgba(r, g, b, a)
                    cr.move_to(*pts[k])
                    cr.line_to(*pts[k + 1])
                    cr.stroke()
            cr.restore()


TARGET_OPEN, TARGET_CLOSE = "\n\n<pointed-at>\n", "\n</pointed-at>"
ORIGIN_OPEN, ORIGIN_CLOSE = "\n\n<asked-from>\n", "\n</asked-from>"


def arg_after(args, flag):
    """The value that follows a command-line flag, or ""."""
    return args[args.index(flag) + 1] if flag in args and args.index(flag) + 1 < len(args) else ""


def origin_label(origin):
    """"in Text Editor · ~/notes.md": the chip, and the line under what was asked."""
    about = origin.get("about") or ""
    home = os.path.expanduser("~")
    if about == home or about.startswith(home + "/"):
        about = "~" + about[len(home):]
    return f"in {origin['app']}" + (f" · {about}" if about else "")


def origin_context(origin):
    """Tells the agent which app the sentence was typed in."""
    line = f"The user asked this from {origin['app']} on their Demesne desktop"
    if origin.get("about"):
        line += f", looking at {origin['about']}"
    return ORIGIN_OPEN + origin_label(origin) + "\n" + line + "." + ORIGIN_CLOSE


APP_STEPS = {"start": "Starting", "open": "Opening", "look": "Looking", "screenshot": "Looking",
             "click": "Clicking", "type": "Typing", "keys": "Pressing keys", "scroll": "Scrolling",
             "focus": "Switching windows", "do": "Working", "stop": "Finishing"}
APP_NAMES = {"CosmicEdit": "Text Editor", "CosmicFiles": "Files", "CosmicTerm": "Terminal",
             "CosmicSettings": "Settings", "CosmicStore": "Store", "firefox": "Firefox", "notes": "Notes",
             "browser": "Firefox", "web": "Firefox", "editor": "Text Editor"}


def computer_call(name, args):
    """('open', ['Text Editor']) for a demesne-computer command the agent runs, else None."""
    if name != "run_command":
        return None
    if isinstance(args, str):  # the engine sends tool arguments as JSON text
        try:
            args = json.loads(args or "{}")
        except ValueError:
            return None
    if not isinstance(args, dict):
        return None
    words = args.get("argv")
    if not isinstance(words, list):
        import shlex
        try:
            words = shlex.split(str(args.get("command") or args.get("cmd") or ""))
        except ValueError:
            return None
    words = [str(w) for w in words]
    if words[:2] in (["bash", "-c"], ["sh", "-c"]) and len(words) > 2:
        import shlex
        try:
            words = shlex.split(words[2])
        except ValueError:
            return None
    if not words or pathlib.Path(words[0]).name != "demesne-computer" or len(words) < 2:
        return None
    rest, skip = [], False
    for w in words[2:]:
        if skip:
            skip = False
        elif w == "--session":
            skip = True
        elif not w.startswith("--"):
            rest.append(w)
    return words[1], rest


def app_title(app):
    """'text editor' -> 'Text Editor', 'com.system76.CosmicEdit' -> 'Text Editor'."""
    app = app.strip().removesuffix(".desktop")
    last = app.split(".")[-1] if "." in app else app
    if last in APP_NAMES or last.lower() in APP_NAMES:
        return APP_NAMES.get(last) or APP_NAMES[last.lower()]
    return " ".join(w[:1].upper() + w[1:] for w in last.replace("-", " ").split()) or "apps"


ANIMATION_FPS = 20


def animate(widget):
    """Redraw a moving light ~20 times a second while it's on screen.

    These lights used GTK's frame clock (60+ redraws a second) for the whole
    turn. Each redraw is a large Cairo path in Python and makes the compositor
    blur and recomposite the glass behind it, which made the desktop stutter
    while the agent worked, worst without a GPU. The light moves slowly, so 20
    frames look the same. Returns a GLib source id."""
    def tick():
        if widget.get_mapped():
            widget.queue_draw()
        return True
    return GLib.timeout_add(1000 // ANIMATION_FPS, tick)


def target_context(targets, workspace=None):
    """What the agent is told about the things Mike pointed at.

    The pictures are saved under ~/.local/state, which the agent can't open
    (it works inside the chat's folder), so each one is copied into that
    folder as .demesne-pointed-N.png for view_image."""
    import shutil
    copied = []
    for t in targets:
        pic = t.get("picture")
        if pic and workspace:
            dest = pathlib.Path(workspace) / f".demesne-pointed-{t.get('n', 1)}.png"
            try:
                shutil.copyfile(pic, dest)
                t = dict(t, picture=dest.name)
            except OSError:
                pass
        copied.append(t)
    targets = copied
    lines = ["The user pointed at these on their Demesne desktop (Fedora, COSMIC) while asking. "
             "Positions are logical screen pixels from the top left. Look at each picture with view_image before "
             "acting; change things through the app's or COSMIC's own settings and config "
             "(~/.config/cosmic) where you can, and say plainly if something can't be changed."]
    for t in targets:
        bits = [f"{t.get('n', '?')}. {t.get('title') or 'Target'}"]
        if t.get("role") and t.get("kind") == "element" and t["role"] not in (t.get("title") or ""):
            bits.append(f"({t['role']})")
        if t.get("app"):
            bits.append(f"in {t['app']}")
        if t.get("window") and t.get("kind") != "window":
            bits.append(f'window "{t["window"]}"')
        bits.append(f"at x={t.get('x')} y={t.get('y')}, {t.get('width')}×{t.get('height')}" +
                    ("," if t.get("picture") else ""))
        if t.get("picture"):
            bits.append(f"picture: {t['picture']}")
        lines.append(" ".join(bits))
    return TARGET_OPEN + "\n".join(lines) + TARGET_CLOSE


APPS_OPEN, APPS_CLOSE = "\n\n<using-apps>\n", "\n</using-apps>"


def apps_context():
    """How the agent can use apps, told once at the start of each chat.

    Without this the agent only has files and commands, and asked to "open the
    Text Editor and type ..." it says it can't use apps. demesne-computer (from
    demesne-automation, the same screen errands use) gives it its own small
    desktop: a window on this one that the user can watch and take over."""
    import shutil
    if not shutil.which("demesne-computer"):
        return ""
    s = "composer"
    home = pathlib.Path.home()
    return APPS_OPEN + "\n".join([
        "You can use apps on this Demesne computer (Fedora, COSMIC), not only files and commands. "
        "When the user asks you to do something in an app, or it needs one, use your own screen: "
        "a window on their desktop they can watch (a click in it takes over).",
        f"  demesne-computer start --session {s}             once, before the first app",
        f"  demesne-computer open APP --session {s}          Firefox, Files, Text Editor, Terminal, or a .desktop id",
        f"  demesne-computer look --session {s}              windows and numbered things to click or type in",
        f"  demesne-computer click N --session {s}           thing N from the last look, or X,Y from a screenshot",
        f'  demesne-computer type "TEXT" --session {s}       into whatever has focus (click a field first)',
        f"  demesne-computer keys ctrl+s --session {s}       key presses: Return, Tab, ctrl+l, ctrl+a ...",
        f"  demesne-computer do \"click 4; type 'Hi'; keys Return\" --session {s}   several steps in one go",
        f"  demesne-computer stop --session {s}              when you are done; delete .demesne-screen.png",
        "Every action already ends with a fresh look, so don't run look after it. When an app doesn't list its "
        "buttons (COSMIC apps don't), look saves a picture as .demesne-screen.png: view_image it (read_file "
        "can't show pictures), then click by X,Y. Batch the steps you're sure of with do; it's much faster than "
        "one command per step.",
        "Apps you open there "
        f"use the user's real files: their home is {home}. Your own commands get a scratch HOME, so in an "
        f"app's file dialog type full paths like {home}/Documents/name.txt, never ~, and check the result "
        f"with ls {home}/... . If a command says \"taken over\", the user is using that screen: stop "
        "and say what is left. Say plainly if something can't be done this way.",
    ]) + APPS_CLOSE


def split_target_context(content):
    """The sentence as typed, and the names of what was pointed at."""
    if APPS_OPEN.strip() in content:
        before, _, after = content.partition(APPS_OPEN.strip())
        content = before.rstrip() + after.partition(APPS_CLOSE.strip())[2]
    names = []
    if ORIGIN_OPEN.strip() in content:
        before, _, after = content.partition(ORIGIN_OPEN.strip())
        block, _, after = after.partition(ORIGIN_CLOSE.strip())
        names.append(block.strip().split("\n")[0])
        content = before.rstrip() + after
    if TARGET_OPEN.strip() not in content:
        return content, names
    text, _, rest = content.partition(TARGET_OPEN.strip())
    for line in rest.split("\n"):
        line = line.strip()
        if line[:1].isdigit() and ". " in line:
            name = line.split(". ", 1)[1].split(" at x=")[0]
            names.append(line.split(".", 1)[0] + " " + name.split(" (")[0].split(" in ")[0])
    return text.rstrip(), names


def pretty_model(model_id):
    name = model_id.split("/")[-1].split("://")[-1]
    special = {"claude-opus-5-5": "Claude Opus 5.5", "claude-sonnet-5-5": "Claude Sonnet 5.5",
               "claude-haiku-5-5": "Claude Haiku 5.5", "claude-fable-5-2": "Claude Fable 5.2"}
    if name in special:
        return special[name]
    if name.startswith("claude-"):
        return " ".join(w.capitalize() for w in name.split("-"))
    if name.startswith("gpt-"):            # gpt-6.1-sol reads as GPT-6.1 Sol
        head, *rest = name[4:].split("-")
        return " ".join(["GPT-" + head] + [w.capitalize() for w in rest])
    return name.replace("qwen", "Qwen").replace("gemma", "Gemma").replace(":", " ")


def provider_name(m):
    p = m.get("provider") or ""
    return {"openai-compatible": "on this computer", "Codex": "Codex plan", "ChatGPT": "ChatGPT plan"}.get(p, p)


def main():
    app = Composer()
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
