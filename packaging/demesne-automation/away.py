"""While you were away: one sheet, on unlock, with what your errands did.

It hangs from the middle of the top bar like the other Demesne sheets: one
row per errand run (what it did, Undo), the slim ask pill for anything that
waited for you (Deny / Allow), and a footer with the snapshot, the Ledger and
Undo all. Esc or a click elsewhere puts it away.

Runs in the background from login (--background). It watches logind's
LockedHint: when the screen unlocks and errands ran (or wait) since it locked,
the sheet opens. `demesne-away` shows it now, for the last 12 hours.
"""
import datetime as dt
import json
import os
import subprocess
import sys
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
try:
    gi.require_version("Gtk4LayerShell", "1.0")
    from gi.repository import Gtk4LayerShell as Layer  # noqa: E402
except (ValueError, ImportError):
    Layer = None
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import errands  # noqa: E402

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

PAPER, STRONG, SEC, MUTED = "#DCDEE2", "#E8EBF4", "#B3B7BD", "#80858C"
BLUE, AMBER, GREEN, RED = "#8FB0FB", "#E7B96A", "#71C994", "#EF8B8B"
HAIR = "rgba(255,255,255,0.08)"
PLANETS = ["#8FB0FB", "#71C994", "#B9A6F2", "#E7B96A", "#7FD1D9", "#EF8B8B"]

CSS = f"""
window.away {{ background: transparent; color: {PAPER}; font-family: "Inter", "Inter Variable", sans-serif; }}
.sheet {{
  border-radius: 18px; margin: 8px 18px 24px 18px;
  background-image: radial-gradient(circle at 0% 0%, rgba(255,255,255,0.10), transparent 60%),
                    linear-gradient(180deg, rgba(52,56,68,0.90), rgba(18,20,27,0.95));
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.12), 0 0 0 1px rgba(255,255,255,0.10), 0 18px 40px -16px rgba(0,0,0,0.85);
}}
window.blurred .sheet {{ backdrop-filter: blur(24px);
  background-image: radial-gradient(circle at 0% 0%, rgba(255,255,255,0.10), transparent 60%),
                    linear-gradient(180deg, rgba(52,56,68,0.66), rgba(18,20,27,0.80)); }}
.hdr {{ padding: 13px 16px; }}
.title {{ font-weight: 600; font-size: 14px; color: {STRONG}; }}
.muted {{ color: {MUTED}; font-size: 12px; }}
.row {{ padding: 11px 16px; border-top: 1px solid {HAIR}; }}
.what {{ font-size: 13px; font-weight: 500; color: {STRONG}; }}
.detail {{ font-size: 12px; color: {MUTED}; }}
button.txt {{ background: none; border: none; box-shadow: none; padding: 2px 4px; min-height: 0; }}
button.txt label {{ color: {SEC}; font-size: 12.5px; font-weight: 500; }}
button.txt:hover label {{ color: {STRONG}; }}
.pillrow {{ padding: 10px 10px 12px 10px; border-top: 1px solid {HAIR}; }}
.askp {{ border-radius: 22px; min-height: 44px; padding: 0 6px 0 16px;
  background: rgba(30,33,42,0.72); border: 1px solid rgba(255,255,255,0.10); }}
.askp .name {{ color: {STRONG}; font-weight: 600; font-size: 13px; }}
.askp .verb {{ color: {SEC}; font-size: 13px; }}
button.allow, button.deny {{ margin: 6px 0; }}
button.allow {{ background: {BLUE}; border-radius: 999px; border: none; box-shadow: none; padding: 5px 14px; min-height: 0; }}
button.allow label {{ color: #0b1020; font-weight: 600; font-size: 13px; }}
button.deny {{ background: none; border: none; box-shadow: none; padding: 5px 10px; min-height: 0; }}
button.deny label {{ color: {SEC}; font-weight: 500; font-size: 13px; }}
.foot {{ padding: 11px 16px; border-top: 1px solid {HAIR}; }}
"""


def label(text, *classes, wrap=False, xalign=0.0):
    lab = Gtk.Label(label=text, xalign=xalign)
    for c in classes:
        lab.add_css_class(c)
    if wrap:
        lab.set_wrap(True)
        lab.set_wrap_mode(2)
    return lab


def planet(color, size=11):
    area = Gtk.DrawingArea()
    area.set_content_width(size + 8)
    area.set_content_height(size)
    area.set_valign(Gtk.Align.CENTER)
    rgba = Gdk.RGBA()
    rgba.parse(color)

    def draw(_a, cr, w, h):
        import math
        cr.set_source_rgba(rgba.red, rgba.green, rgba.blue, 1)
        cr.arc(w / 2, h / 2, size / 2, 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgba(rgba.red, rgba.green, rgba.blue, 0.55)
        cr.set_line_width(2)
        cr.move_to(1, h / 2 + 3)
        cr.line_to(w - 1, h / 2 - 3)
        cr.stroke()
    area.set_draw_func(draw)
    return area


def link(text, fn):
    b = Gtk.Button()
    b.add_css_class("txt")
    b.set_child(label(text))
    b.connect("clicked", lambda *_: fn())
    return b


def color_for(errand_id):
    return PLANETS[sum(map(ord, errand_id)) % len(PLANETS)]


def hm(iso):
    return iso[11:16] if iso and len(iso) >= 16 else ""


def first_line(text):
    lines = [x.strip(" -*#") for x in (text or "").strip().splitlines() if x.strip()]
    return lines[0][:140] if lines else ""


VERBS = {"send": "wants to send", "delete": "wants to delete", "pay": "wants to pay", "install": "wants to install",
         "commands": "wants to run", "apps": "wants to use", "edit": "wants to change", "other": "wants to"}


class Away(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.demesne.Away", flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.window = None
        self.locked_at = None

    def do_command_line(self, cmdline):
        args = cmdline.get_arguments()[1:]
        if self.window is None:
            self._build()
            self._watch_lock()
        if "--background" in args:
            self.hold()
        else:
            since = None
            if "--since" in args and args.index("--since") + 1 < len(args):
                since = args[args.index("--since") + 1]
            self.show(since, force=True)
        return 0

    def _build(self):
        css = Gtk.CssProvider()
        css.load_from_string(theme.retint(CSS) if theme else CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        if theme:
            theme.watch(lambda: css.load_from_string(theme.retint(CSS)))
        self.window = Gtk.Window(application=self, title="While you were away")
        self.window.add_css_class("away")
        self.window.set_default_size(560, -1)
        if Layer is not None and Layer.is_supported():
            Layer.init_for_window(self.window)
            Layer.set_namespace(self.window, "demesne-away")
            Layer.set_layer(self.window, Layer.Layer.TOP)
            Layer.set_anchor(self.window, Layer.Edge.TOP, True)
            Layer.set_margin(self.window, Layer.Edge.TOP, 48)  # just under the Islands bar
            Layer.set_keyboard_mode(self.window, Layer.KeyboardMode.ON_DEMAND)
        if (Gtk.get_major_version(), Gtk.get_minor_version()) >= (4, 22) and not os.environ.get("DEMESNE_NO_BLUR"):
            self.window.add_css_class("blurred")
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        self.window.add_controller(keys)
        self.window.connect("notify::is-active", lambda w, _p: (not w.is_active() and w.get_visible()
                                                                and GLib.timeout_add(150, self._maybe_hide)))
        self.sheet = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.sheet.add_css_class("sheet")
        self.sheet.set_size_request(560, -1)
        self.window.set_child(self.sheet)

    def _maybe_hide(self):
        if not self.window.is_active():
            self.window.set_visible(False)
        return False

    def _key(self, _c, keyval, _code, _state):
        if keyval == Gdk.KEY_Escape:
            self.window.set_visible(False)
            return True
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and self.first_wait:
            self._answer(self.first_wait, "allow")
            return True
        return False

    # ---- lock and unlock -------------------------------------------------
    def _watch_lock(self):
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        except GLib.Error:
            return
        sid = os.environ.get("XDG_SESSION_ID")
        path = f"/org/freedesktop/login1/session/{sid}" if sid else "/org/freedesktop/login1/session/auto"
        bus.signal_subscribe("org.freedesktop.login1", "org.freedesktop.DBus.Properties", "PropertiesChanged",
                             path, None, Gio.DBusSignalFlags.NONE, self._props, None)

    def _props(self, _conn, _sender, _path, _iface, _signal, params, _data):
        _iface_name, changed, _inv = params.unpack()
        if "LockedHint" not in changed:
            return
        if changed["LockedHint"]:
            self.locked_at = dt.datetime.now().isoformat(timespec="seconds")
        elif self.locked_at:
            since, self.locked_at = self.locked_at, None
            GLib.timeout_add(900, lambda: self.show(since) and False)  # after the unlock motion

    # ---- the sheet ---------------------------------------------------------
    def show(self, since=None, force=False):
        since = since or (dt.datetime.now() - dt.timedelta(hours=12)).isoformat(timespec="seconds")
        # Runs that started earlier but still wait for you count too.
        rs = [r for r in errands.runs() if r.get("started", "") >= since or r.get("status") == "waiting"]
        if not rs and not force:
            return False
        self._fill(rs, since)
        self.window.set_visible(True)
        self.window.present()
        return False

    def _fill(self, rs, since):
        while (c := self.sheet.get_first_child()):
            self.sheet.remove(c)
        self.first_wait = None
        hdr = Gtk.Box(spacing=10)
        hdr.add_css_class("hdr")
        t = label("While you were away", "title")
        t.set_hexpand(True)
        hdr.append(t)
        if rs:
            hdr.append(label(f"{hm(min(r['started'] for r in rs))} to {hm(max((r.get('ended') or r['started']) for r in rs))}", "muted"))
        self.sheet.append(hdr)
        if not rs:
            row = Gtk.Box()
            row.add_css_class("row")
            row.append(label("Nothing ran. Errands you give the composer show up here.", "detail"))
            self.sheet.append(row)
        steps = 0
        for r in rs:
            steps += len(r.get("steps", []))
            if r.get("status") != "waiting" or r.get("changes"):
                self.sheet.append(self._run_row(r))
            for w in r.get("waiting", []) if r.get("status") == "waiting" else []:
                self.first_wait = self.first_wait or (r, w)
                self.sheet.append(self._pill(r, w))
        foot = Gtk.Box(spacing=10)
        foot.add_css_class("foot")
        note = label(f"Snapshot before each run · {steps} steps in the Ledger", "muted")
        note.set_hexpand(True)
        foot.append(note)
        foot.append(link("Open the Ledger", lambda: self._spawn(["demesne-ledger-app"], ["demesne", "ledger"])))
        if any(r.get("changes") and not r.get("undone") for r in rs):
            foot.append(link("Undo all", lambda: self._undo([r for r in rs if r.get("changes")])))
        self.sheet.append(foot)

    def _run_row(self, r):
        row = Gtk.Box(spacing=12)
        row.add_css_class("row")
        row.append(planet(color_for(r["errand"])))
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        col.set_hexpand(True)
        status = r.get("status")
        what = first_line(r.get("summary")) if status == "done" else {
            "running": f"{r['name']} is still working",
            "waiting": f"{r['name']} is waiting for you",
            "failed": f"{r['name']} didn't finish",
            "skipped": f"{r['name']} was skipped (Pause all)",
            "paused": f"{r['name']} was stopped by Pause all",
            "stopped": f"{r['name']} was stopped"}.get(status, r["name"])
        col.append(label(what or r["name"], "what", wrap=True))
        bits = [r["name"]] if status == "done" else []
        if r.get("changes"):
            bits.append(f"{len(r['changes'])} change{'s' if len(r['changes']) != 1 else ''}")
        if r.get("screen"):
            bits.append("used apps")
        bits.append(hm(r.get("started")))
        if r.get("undone"):
            bits.append("undone")
        col.append(label(" · ".join(b for b in bits if b), "detail"))
        row.append(col)
        if r.get("changes") and not r.get("undone"):
            row.append(link("↶ Undo", lambda r=r: self._undo([r])))
        return row

    def _pill(self, r, w):
        wrap = Gtk.Box()
        wrap.add_css_class("pillrow")
        pill = Gtk.Box(spacing=9)
        pill.add_css_class("askp")
        pill.set_hexpand(True)
        pill.append(planet(color_for(r["errand"])))
        pill.append(label(r["name"], "name"))
        summary = w.get("summary") or w.get("tool") or ""
        verb = label(f"{VERBS.get(w.get('group'), 'wants to')}: {summary}" if summary else
                     VERBS.get(w.get("group"), "wants to"), "verb")
        verb.set_ellipsize(3)
        verb.set_hexpand(True)
        pill.append(verb)
        deny = Gtk.Button()
        deny.add_css_class("deny")
        deny.set_child(label("Deny"))
        deny.connect("clicked", lambda *_: self._answer((r, w), "deny"))
        allow = Gtk.Button()
        allow.add_css_class("allow")
        allow.set_child(label("Allow"))
        allow.connect("clicked", lambda *_: self._answer((r, w), "allow"))
        pill.append(deny)
        pill.append(allow)
        wrap.append(pill)
        return wrap

    # ---- doing things --------------------------------------------------------
    def _cli(self, args, then=None):
        def work():
            try:
                subprocess.run(["demesne-errand", *args], capture_output=True, timeout=30)
            except (OSError, subprocess.SubprocessError):
                pass
            GLib.timeout_add(600, lambda: (self.show(force=True), then and then()) and False)
        threading.Thread(target=work, daemon=True).start()

    def _answer(self, rw, decision):
        r, _w = rw
        self._cli(["answer", r["id"], decision])

    def _undo(self, runs):
        for r in runs:
            self._cli(["undo", r["id"]])

    def _spawn(self, *choices):
        for cmd in choices:
            try:
                subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.window.set_visible(False)
                return
            except OSError:
                continue


def main():
    sys.exit(Away().run(sys.argv))


if __name__ == "__main__":
    main()
