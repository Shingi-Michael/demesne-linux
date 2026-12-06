"""Screenshots and screen recordings for Demesne: the Lens.

Print (or Super + Shift + S) dims the screen and lights the window under the
pointer with its name and size. Drag anywhere for an area. One slim glass pill
at the bottom holds every choice: Area, Window or Screen, and Photo or Record.
Click (or Enter) captures; Esc cancels.

A photo is saved to ~/Pictures/Screenshots and copied at once; a small card
in the corner shows it for a few seconds with Copy, Show in Files and Ask
(the composer opens holding the picture, like point-at-anything).

A recording keeps a dashed red hairline round the area while it runs, and a
"Recording 0:12 Stop" pill sits over the clock island. Stop (or the shortcut
again) saves it to ~/Videos/Screencasts as WebM and shows the same card.

    demesne-capture            pick a window (or drag an area)
    demesne-capture --area     start by dragging an area   (Shift + Print)
    demesne-capture --screen   start with the whole screen
    demesne-capture --record   pick what to record         (Super + Shift + R)
    demesne-capture --stop     stop a recording

The shortcut again while picking captures what is lit (or the whole screen);
again while recording stops it.

Pictures come from `demesne-look shot`; recordings from `demesne-look stream`
(raw frames from COSMIC's screen copy) piped into GStreamer.
"""
import json
import math
import os
import pathlib
import shutil
import subprocess
import sys
import time

os.environ.setdefault("DEMESNE_POINT_NO_A11Y", "1")  # windows are enough here
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402
from gi.repository import Gtk4LayerShell as Layer  # noqa: E402

import point  # noqa: E402
from point import BAR_HEIGHT, BLUE, BRIGHT, DRAG_MIN, MUTED, SEC, STRONG, Look, Target, esc, rgb  # noqa: E402

LOOK = point.LOOK
RED = "#EF8B8B"
TARGETS = point.TARGETS
CARD_SECONDS = 6
FPS = 30

CSS = point.CSS + f"""
.cp-pill {{ min-height: 44px; border-radius: 22px; padding: 0 6px; font-size: 13px; }}
.cp-btn {{ min-height: 32px; border-radius: 16px; padding: 0 12px; color: {SEC}; font-weight: 500;
           background: none; border: none; box-shadow: none; }}
.cp-btn:hover {{ color: {STRONG}; background: rgba(255,255,255,0.05); }}
.cp-btn.on {{ color: {STRONG}; background: rgba(255,255,255,0.10); }}
.cp-btn.icon {{ padding: 0 8px; min-width: 32px; }}
.cp-btn.ask {{ color: {BRIGHT}; }}
.cp-btn.stop {{ color: {RED}; background: rgba(239,139,139,0.16); min-height: 26px; border-radius: 13px; padding: 0 10px; }}
.cp-vr {{ min-width: 1px; min-height: 20px; background: rgba(255,255,255,0.12); margin: 0 4px; }}
.cp-card {{ border-radius: 16px; padding: 8px; }}
.cp-thumb {{ border-radius: 9px; background: #0E1016; }}
.cp-saved {{ color: {SEC}; font-size: 12.5px; margin-left: 6px; }}
.cp-rec {{ min-height: 36px; border-radius: 18px; padding: 0 5px 0 14px; font-size: 13px; font-weight: 500; }}
.cp-time {{ font-family: "JetBrains Mono", monospace; font-size: 12.5px; color: {MUTED}; }}
"""

ICONS = {
    "area": '<path d="M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3"/>',
    "window": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 9h18"/>',
    "screen": '<rect x="2.5" y="4" width="19" height="13" rx="2"/><path d="M9 21h6M12 17v4"/>',
    "photo": '<path d="M4 8h3l2-2.5h6L17 8h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>',
    "record": '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="3.5" fill="COLOR" stroke="none"/>',
    "copy": '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "check": '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
}


def icon(name, color=SEC, size=18):
    body = ICONS[name].replace("COLOR", color)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size * 2}" height="{size * 2}" viewBox="0 0 24 24" '
           f'fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')
    img = Gtk.Image.new_from_paintable(Gdk.Texture.new_from_bytes(GLib.Bytes.new(svg.encode())))
    img.set_pixel_size(size)
    img.set_valign(Gtk.Align.CENTER)
    return img


def mark(size=13):
    lab = Gtk.Label()
    lab.set_markup(f'<span weight="bold" size="{size * 1024}" foreground="{STRONG}">d<span foreground="{BRIGHT}">.</span></span>')
    return lab


def button(label="", icon_name=None, classes=(), tip=None, color=SEC):
    b = Gtk.Button()
    b.add_css_class("cp-btn")
    for c in classes:
        b.add_css_class(c)
    box = Gtk.Box(spacing=6)
    if icon_name:
        box.append(icon(icon_name, color))
    if label:
        box.append(Gtk.Label(label=label))
    b.set_child(box)
    if tip:
        b.set_tooltip_text(tip)
    b.set_focus_on_click(False)
    return b


def special_dir(kind, fallback, sub):
    base = GLib.get_user_special_dir(kind) or str(pathlib.Path.home() / fallback)
    path = pathlib.Path(base) / sub
    path.mkdir(parents=True, exist_ok=True)
    return path


def layer_window(app, namespace, layer=Layer.Layer.OVERLAY):
    win = Gtk.Window(application=app, title=namespace)
    win.add_css_class("dm-point")
    Layer.init_for_window(win)
    Layer.set_namespace(win, namespace)
    Layer.set_layer(win, layer)
    return win


def click_through(win):
    """Let every click pass to the windows below."""
    def realized(w):
        import cairo
        w.get_surface().set_input_region(cairo.Region())
    win.connect("realize", realized)


def round_rect(cr, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


class Capture(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.demesne.Capture",
                         flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.state = "idle"        # idle | pick | shoot | rec | card
        self.mode, self.kind = "window", "photo"
        self.look, self.overlay, self.card = None, None, None
        self.rec = None
        self.held = False
        self.connect("command-line", self._command_line)

    # ---- entry -------------------------------------------------------------
    def _command_line(self, _app, cmd):
        args = cmd.get_arguments()[1:]
        if self.state == "rec":
            self.stop_recording()          # the shortcut again stops it
            return 0
        if "--stop" in args:
            return 0
        if self.state == "pick":
            # The shortcut again while picking takes what is lit (or the screen).
            self.take(self.current() or self.screen)
            return 0
        if not self.held:
            self.hold()
            self.held = True
            provider = Gtk.CssProvider()
            provider.load_from_string(point.retint(CSS))
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        if self.card:
            self.card.close()
            self.card = None
        self.mode = "area" if "--area" in args else "screen" if "--screen" in args else "window"
        self.kind = "video" if "--record" in args else "photo"
        self.start_pick()
        return 0

    def done(self):
        if self.held:
            self.held = False
            self.release()

    # ---- picking -----------------------------------------------------------
    def start_pick(self):
        self.state = "pick"
        self.look = Look()
        out = self.look.outputs[0] if self.look.outputs else {}
        self.ox, self.oy = out.get("x", 0), out.get("y", 0)
        mon = Gdk.Display.get_default().get_monitors().get_item(0)
        geo = mon.get_geometry() if mon else None
        sw = out.get("width") or (geo.width if geo else 1440)
        sh = out.get("height") or (geo.height if geo else 900)
        self.screen = Target("screen", self.ox, self.oy, sw, sh, role="Screen")
        self.hover, self.drag, self.area = None, None, None

        win = layer_window(self, "demesne-capture")
        for edge in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_anchor(win, edge, True)
        Layer.set_exclusive_zone(win, -1)
        Layer.set_keyboard_mode(win, Layer.KeyboardMode.EXCLUSIVE)
        self.overlay = win

        ov = Gtk.Overlay()
        win.set_child(ov)
        self.canvas = Gtk.DrawingArea(hexpand=True, vexpand=True)
        self.canvas.set_draw_func(self._draw)
        self.canvas.set_cursor(Gdk.Cursor.new_from_name("crosshair"))
        ov.set_child(self.canvas)

        self.fixed = Gtk.Fixed(can_target=False)
        ov.add_overlay(self.fixed)
        self.tag = Gtk.Box(spacing=8)
        self.tag.add_css_class("pt-glass")
        self.tag.add_css_class("pt-tag")
        self.tag_label = Gtk.Label()
        self.tag.append(self.tag_label)
        self.tag.set_visible(False)
        self.fixed.put(self.tag, 0, 0)

        pill = Gtk.Box(spacing=2, halign=Gtk.Align.CENTER, valign=Gtk.Align.END, margin_bottom=28)
        pill.add_css_class("pt-glass")
        pill.add_css_class("cp-pill")
        self.mode_btns, self.kind_btns = {}, {}
        for key, label in (("area", "Area"), ("window", "Window"), ("screen", "Screen")):
            b = button(label, key, tip={"area": "Drag for an area  (A)", "window": "Click a window  (W)",
                                        "screen": "The whole screen  (S)"}[key])
            b.connect("clicked", lambda _b, k=key: self.set_mode(k))
            self.mode_btns[key] = b
            pill.append(b)
        pill.append(self._vr())
        for key, label in (("photo", "Photo"), ("video", "Record")):
            b = button(label, "photo" if key == "photo" else "record",
                       tip="Take a picture  (P)" if key == "photo" else "Record a video  (R)")
            b.connect("clicked", lambda _b, k=key: self.set_kind(k))
            self.kind_btns[key] = b
            pill.append(b)
        pill.append(self._vr())
        esc_b = button("Esc", tip="Cancel")
        esc_b.connect("clicked", lambda _b: self.cancel())
        pill.append(esc_b)
        ov.add_overlay(pill)

        hint = Gtk.Label(halign=Gtk.Align.CENTER, valign=Gtk.Align.END, margin_bottom=84, can_target=False)
        hint.add_css_class("pt-glass")
        hint.add_css_class("pt-hint")
        ov.add_overlay(hint)
        self.hint = hint

        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self._motion)
        self.canvas.add_controller(motion)
        drag = Gtk.GestureDrag(button=1)
        drag.connect("drag-begin", self._drag_begin)
        drag.connect("drag-update", self._drag_update)
        drag.connect("drag-end", self._drag_end)
        self.canvas.add_controller(drag)
        right = Gtk.GestureClick(button=3)
        right.connect("pressed", lambda *_: self.cancel())
        self.canvas.add_controller(right)
        keys = Gtk.EventControllerKey()
        # Before the pill's buttons see them: one of those buttons holds the
        # keyboard focus, and Enter or Space pressed it (switching to Area)
        # instead of taking the picture.
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._key)
        win.add_controller(keys)
        self._sync_pill()
        win.present()
        if os.environ.get("DEMESNE_CAPTURE_POINTER"):  # tests: no pointer device
            px, py = (float(v) for v in os.environ["DEMESNE_CAPTURE_POINTER"].split(","))
            GLib.timeout_add(300, lambda: self._motion(None, px, py) and False)

    @staticmethod
    def _vr():
        v = Gtk.Box(valign=Gtk.Align.CENTER)
        v.add_css_class("cp-vr")
        return v

    def set_mode(self, mode):
        self.mode = mode
        self.area = None
        self._sync_pill()

    def set_kind(self, kind):
        self.kind = kind
        self._sync_pill()

    def _sync_pill(self):
        for k, b in self.mode_btns.items():
            (b.add_css_class if k == self.mode else b.remove_css_class)("on")
        for k, b in self.kind_btns.items():
            (b.add_css_class if k == self.kind else b.remove_css_class)("on")
        verb = "record" if self.kind == "video" else "capture"
        text = {"area": f'<span foreground="{STRONG}">Drag</span> for an area to {verb}',
                "window": f'<span foreground="{STRONG}">Click</span> a window to {verb}, or '
                          f'<span foreground="{STRONG}">drag</span> for an area',
                "screen": f'<span foreground="{STRONG}">Click</span> or '
                          f'<span foreground="{STRONG}">Enter</span> to {verb} the whole screen'}[self.mode]
        self.hint.set_markup(text)
        self._refresh()

    def current(self):
        if self.drag and self.drag.get("area"):
            return self.drag["area"]
        if self.mode == "screen":
            return self.screen
        if self.mode == "window":
            return self.hover
        return None

    def _motion(self, _c, x, y):
        if self.mode != "window" or self.drag:
            return
        X, Y = x + self.ox, y + self.oy
        w = self.look.window_at(X, Y)
        t = None
        if w:
            t = Target("window", w["x"], w["y"], w["width"], w["height"], name=w.get("title", ""),
                       role="Window", app=point.app_name(w.get("app_id")), window=w.get("title", ""))
        if (t is None) != (self.hover is None) or (t and not t.same_box(self.hover)):
            self.hover = t
            self._refresh()

    def _drag_begin(self, _g, x, y):
        self.drag = {"x": x, "y": y, "area": None}

    def _drag_update(self, _g, dx, dy):
        if not self.drag:
            return
        if abs(dx) >= DRAG_MIN or abs(dy) >= DRAG_MIN:
            x0, y0 = self.drag["x"] + min(0, dx), self.drag["y"] + min(0, dy)
            self.drag["area"] = Target("area", x0 + self.ox, y0 + self.oy, abs(dx), abs(dy), role="Area")
            self._refresh()

    def _drag_end(self, _g, _dx, _dy):
        drag, self.drag = self.drag, None
        if drag and drag.get("area"):
            self.take(drag["area"])
            return
        if drag and self.mode == "window":
            self._motion(None, drag["x"], drag["y"])
        t = self.current()
        if t:
            self.take(t)

    def _key(self, _c, keyval, _code, _state):
        k = Gdk.keyval_to_lower(keyval)
        if keyval == Gdk.KEY_Escape:
            self.cancel()
        elif keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space):
            self.take(self.current() or self.screen)
        elif k in (Gdk.KEY_a, Gdk.KEY_w, Gdk.KEY_s):
            self.set_mode({Gdk.KEY_a: "area", Gdk.KEY_w: "window", Gdk.KEY_s: "screen"}[k])
        elif k in (Gdk.KEY_p, Gdk.KEY_r):
            self.set_kind("photo" if k == Gdk.KEY_p else "video")
        return True

    def _refresh(self):
        t = self.current()
        if t and t.kind != "screen":
            app = t.app if t.app and not t.app.isdigit() else ""
            name = (app or t.name or "Window") if t.kind == "window" else "Area"
            self.tag_label.set_markup(f'{esc(name)}  <span font_family="JetBrains Mono" size="11776" '
                                      f'foreground="{SEC}">{t.w} × {t.h}</span>')
            self.tag.set_visible(True)
            tx, ty = t.x - self.ox + 12, t.y - self.oy - 34
            if ty < BAR_HEIGHT:
                ty = t.y - self.oy + 10
            self.fixed.move(self.tag, max(8, tx), max(8, ty))
        else:
            self.tag.set_visible(False)
        self.canvas.queue_draw()

    def _draw(self, _a, cr, w, h):
        t = self.current()
        cr.set_fill_rule(1)  # even-odd: the dim with the target cut out
        cr.rectangle(0, 0, w, h)
        if t and t.kind != "screen":
            round_rect(cr, t.x - self.ox, t.y - self.oy, t.w, t.h, 12 if t.kind == "window" else 3)
        cr.set_source_rgba(0.016, 0.02, 0.031, 0.18 if (t and t.kind == "screen") else 0.62)
        cr.fill()
        cr.set_fill_rule(0)
        if not t:
            return
        if t.kind == "screen":
            x, y, tw, th, r = 2, 2, w - 4, h - 4, 10
        else:
            x, y, tw, th = t.x - self.ox, t.y - self.oy, t.w, t.h
            r = 12 if t.kind == "window" else 3
        round_rect(cr, x, y, tw, th, r)
        cr.set_source_rgba(*rgb(BLUE), 1)
        cr.set_line_width(1.5)
        cr.stroke()

    def cancel(self):
        if self.overlay:
            self.overlay.close()
            self.overlay = None
        self.state = "idle"
        self.done()

    # ---- taking it -----------------------------------------------------------
    def take(self, target):
        if self.state != "pick":
            return
        self.state = "shoot"
        self.target = target
        # Step aside so the picture shows the screen, not the dim.
        self.overlay.set_visible(False)
        GLib.timeout_add(180, self._after_hide)

    def _after_hide(self):
        if self.overlay:
            self.overlay.close()
            self.overlay = None
        if self.kind == "video":
            self.start_recording(self.target)
        else:
            self.photo(self.target)
        return False

    def _grab(self, target, path):
        """A PNG of the target, cropped from a picture of the screen."""
        tmp = TARGETS / f".shot-{os.getpid()}.png"
        TARGETS.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.run([LOOK, "shot", str(tmp)], timeout=5, check=True)
            pix = GdkPixbuf.Pixbuf.new_from_file(str(tmp))
        except (OSError, subprocess.SubprocessError, GLib.Error) as e:
            print(f"demesne-capture: no picture: {e}", file=sys.stderr)
            return False
        finally:
            for extra in TARGETS.glob(f".shot-{os.getpid()}.png*"):
                try:
                    extra.unlink()
                except OSError:
                    pass
        scale = pix.get_width() / max(1, self.screen.w)
        x0 = max(0, int((target.x - self.ox) * scale))
        y0 = max(0, int((target.y - self.oy) * scale))
        x1 = min(pix.get_width(), int((target.x - self.ox + target.w) * scale))
        y1 = min(pix.get_height(), int((target.y - self.oy + target.h) * scale))
        if x1 - x0 < 2 or y1 - y0 < 2:
            return False
        try:
            pix.new_subpixbuf(x0, y0, x1 - x0, y1 - y0).savev(str(path), "png", [], [])
        except GLib.Error as e:
            print(f"demesne-capture: {e}", file=sys.stderr)
            return False
        return True

    def photo(self, target):
        stamp = time.strftime("%Y-%m-%d %H-%M-%S")
        path = special_dir(GLib.UserDirectory.DIRECTORY_PICTURES, "Pictures", "Screenshots") / f"Screenshot {stamp}.png"
        if not self._grab(target, path):
            self.state = "idle"
            self.done()
            return
        copy_file(path, "image/png")
        self.show_card(path, path, "Saved to Screenshots", copied=True)

    # ---- recording -------------------------------------------------------------
    def start_recording(self, target):
        stamp = time.strftime("%Y-%m-%d %H-%M-%S")
        out = special_dir(GLib.UserDirectory.DIRECTORY_VIDEOS, "Videos", "Screencasts") / f"Screencast {stamp}.webm"
        still = TARGETS / f"rec-{int(time.time())}.png"
        TARGETS.mkdir(parents=True, exist_ok=True)
        if not self._grab(target, still):
            still = None
        if not shutil.which("gst-launch-1.0"):
            print("demesne-capture: gst-launch-1.0 is missing", file=sys.stderr)
            self.state = "idle"
            self.done()
            return
        area = [] if target.kind == "screen" else [str(target.x - self.ox), str(target.y - self.oy), str(target.w), str(target.h)]
        try:
            look = subprocess.Popen([LOOK, "stream", "--fps", str(FPS), *area], stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            first = look.stderr.readline().decode(errors="replace").split()
            if len(first) != 3 or first[0] != "size":
                raise OSError(f"demesne-look stream said {' '.join(first) or 'nothing'}")
            w, h = int(first[1]), int(first[2])
            enc = subprocess.Popen(
                ["gst-launch-1.0", "-q", "fdsrc", "fd=0", "!",
                 "rawvideoparse", f"width={w}", f"height={h}", "format=rgba", f"framerate={FPS}/1", "!",
                 "videoconvert", "!", "queue", "!",
                 "vp8enc", "deadline=1", "cpu-used=8", "threads=4", "target-bitrate=6000000", "!",
                 "webmmux", "!", "filesink", f"location={out}"],
                stdin=look.stdout)
            look.stdout.close()
        except (OSError, ValueError) as e:
            print(f"demesne-capture: can't record: {e}", file=sys.stderr)
            self.state = "idle"
            self.done()
            return
        self.state = "rec"
        self.rec = {"look": look, "enc": enc, "out": out, "still": still, "target": target,
                    "start": time.monotonic()}
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, enc.pid, self._encoder_done)
        self._rec_frame(target)
        self._rec_pill()

    def _rec_frame(self, target):
        """A dashed red hairline just outside what is being recorded."""
        if target.kind == "screen":
            self.rec["frame"] = None
            return
        win = layer_window(self, "demesne-capture-frame")
        for edge in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_anchor(win, edge, True)
        Layer.set_exclusive_zone(win, -1)
        Layer.set_keyboard_mode(win, Layer.KeyboardMode.NONE)
        click_through(win)
        area = Gtk.DrawingArea(hexpand=True, vexpand=True, can_target=False)
        r = 12 if target.kind == "window" else 3

        def draw(_a, cr, _w, _h):
            round_rect(cr, target.x - self.ox - 3, target.y - self.oy - 3, target.w + 6, target.h + 6, r + 3)
            cr.set_source_rgba(*rgb(RED), 0.75)
            cr.set_line_width(1.5)
            cr.set_dash([6, 4])
            cr.stroke()
        area.set_draw_func(draw)
        win.set_child(area)
        win.present()
        self.rec["frame"] = win

    def _rec_pill(self):
        win = layer_window(self, "demesne-capture-recording")
        Layer.set_anchor(win, Layer.Edge.TOP, True)
        Layer.set_margin(win, Layer.Edge.TOP, 8)
        Layer.set_exclusive_zone(win, -1)
        Layer.set_keyboard_mode(win, Layer.KeyboardMode.NONE)
        box = Gtk.Box(spacing=10)
        box.add_css_class("pt-glass")
        box.add_css_class("cp-rec")
        dot = Gtk.DrawingArea(content_width=8, content_height=8, valign=Gtk.Align.CENTER)

        def draw_dot(_a, cr, w, h):
            on = int(time.monotonic() / 0.7) % 2 == 0
            cr.arc(w / 2, h / 2, 4, 0, 2 * math.pi)
            cr.set_source_rgba(*rgb(RED), 1 if on else 0.4)
            cr.fill()
        dot.set_draw_func(draw_dot)
        box.append(dot)
        box.append(Gtk.Label(label="Recording"))
        clock = Gtk.Label(label="0:00")
        clock.add_css_class("cp-time")
        box.append(clock)
        stop = button("Stop", classes=("stop",), tip="Stop recording (Super + Shift + R)")
        stop.connect("clicked", lambda _b: self.stop_recording())
        box.append(stop)
        win.set_child(box)
        win.present()
        self.rec["pill"] = win

        def tick():
            if not self.rec or self.rec.get("stopping"):
                return False
            s = int(time.monotonic() - self.rec["start"])
            clock.set_label(f"{s // 60}:{s % 60:02d}")
            dot.queue_draw()
            return True
        GLib.timeout_add(350, tick)

    def stop_recording(self):
        rec = self.rec
        if not rec or rec.get("stopping"):
            return
        rec["stopping"] = True
        rec["stopped"] = time.monotonic()
        for key in ("pill", "frame"):
            if rec.get(key):
                rec[key].close()
        # Closing its stdin tells demesne-look to finish the frame and stop;
        # GStreamer then sees the end of the stream and closes the file.
        try:
            rec["look"].stdin.close()
        except OSError:
            pass
        GLib.timeout_add_seconds(5, lambda: rec["look"].poll() is None and rec["look"].terminate() and False)

    def _encoder_done(self, _pid, status):
        rec, self.rec = self.rec, None
        if rec is None:
            return
        for key in ("pill", "frame"):
            if rec.get(key) and not rec.get("stopping"):
                rec[key].close()
        try:
            rec["look"].wait(timeout=2)
        except subprocess.TimeoutExpired:
            rec["look"].kill()
        err = rec["look"].stderr.read().decode(errors="replace").strip()
        if err:
            print(err, file=sys.stderr)
        out = rec["out"]
        if not out.exists() or out.stat().st_size == 0:
            print(f"demesne-capture: the recording failed (status {status})", file=sys.stderr)
            self.state = "idle"
            self.done()
            return
        secs = int(rec.get("stopped", time.monotonic()) - rec["start"])
        self.show_card(out, rec["still"], f"Saved to Videos · {secs // 60}:{secs % 60:02d}", copied=False)

    # ---- the card ------------------------------------------------------------
    def show_card(self, path, picture, saved, copied):
        self.state = "card"
        self.last = {"path": pathlib.Path(path), "picture": picture}
        win = layer_window(self, "demesne-capture-card", Layer.Layer.TOP)
        Layer.set_anchor(win, Layer.Edge.BOTTOM, True)
        Layer.set_anchor(win, Layer.Edge.RIGHT, True)
        Layer.set_margin(win, Layer.Edge.BOTTOM, 22)
        Layer.set_margin(win, Layer.Edge.RIGHT, 22)
        Layer.set_keyboard_mode(win, Layer.KeyboardMode.NONE)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("pt-glass")
        card.add_css_class("cp-card")
        card.set_size_request(300, -1)

        # Drawn, not a Gtk.Picture: a picture asks for its full size.
        thumb = Gtk.DrawingArea(content_width=284, content_height=150)
        pix = None
        if picture:
            try:
                pix = GdkPixbuf.Pixbuf.new_from_file(str(picture))
            except GLib.Error:
                pix = None

        def draw_thumb(_a, cr, w, h):
            round_rect(cr, 0, 0, w, h, 9)
            cr.clip()
            cr.set_source_rgba(*rgb(point.tint("#0E1016")), 1)
            cr.paint()
            if pix is None:
                return
            # Fit the whole capture, letterboxed on the card's own dark.
            s = min(w / pix.get_width(), h / pix.get_height())
            cr.translate((w - pix.get_width() * s) / 2, (h - pix.get_height() * s) / 2)
            cr.scale(s, s)
            Gdk.cairo_set_source_pixbuf(cr, pix, 0, 0)
            cr.get_source().set_filter(1)  # cairo.FILTER_GOOD
            cr.paint()
        thumb.set_draw_func(draw_thumb)
        thumb.set_cursor(Gdk.Cursor.new_from_name("pointer"))
        open_it = Gtk.GestureClick()
        open_it.connect("released", lambda *_: (self._open(path), self.close_card()))
        thumb.add_controller(open_it)
        card.append(thumb)

        row = Gtk.Box(spacing=2)
        lab = Gtk.Label(label=saved, xalign=0, hexpand=True)
        lab.add_css_class("cp-saved")
        row.append(lab)
        self.copy_btn = button(icon_name="check" if copied else "copy", classes=("icon",),
                               tip="Copied" if copied else "Copy", color=BRIGHT if copied else SEC)
        self.copy_btn.connect("clicked", lambda _b: self._copy())
        row.append(self.copy_btn)
        show = button(icon_name="folder", classes=("icon",), tip="Show in Files")
        show.connect("clicked", lambda _b: (self._show(path), self.close_card()))
        row.append(show)
        ask = Gtk.Button()
        ask.add_css_class("cp-btn")
        ask.add_css_class("ask")
        ab = Gtk.Box(spacing=5)
        ab.append(mark())
        ab.append(Gtk.Label(label="Ask"))
        ask.set_child(ab)
        ask.set_tooltip_text("Ask Demesne about it")
        ask.connect("clicked", lambda _b: (self._ask(), self.close_card()))
        row.append(ask)
        card.append(row)
        win.set_child(card)

        hover = Gtk.EventControllerMotion()
        hover.connect("enter", lambda *_: setattr(self, "card_hover", True))
        hover.connect("leave", lambda *_: (setattr(self, "card_hover", False), self._arm_card()))
        card.add_controller(hover)
        self.card_hover = False
        self.card = win
        win.present()
        self._arm_card()

    def _arm_card(self):
        self.card_due = time.monotonic() + CARD_SECONDS

        def check():
            if not self.card:
                return False
            if self.card_hover or time.monotonic() < self.card_due:
                return True
            self.close_card()
            return False
        GLib.timeout_add(500, check)

    def close_card(self):
        if self.card:
            self.card.close()
            self.card = None
        if self.state == "card":
            self.state = "idle"
            self.done()

    def _copy(self):
        p = self.last["path"]
        copy_file(p, "image/png" if p.suffix == ".png" else None)
        self.copy_btn.set_child(icon("check", BRIGHT))
        self.copy_btn.set_tooltip_text("Copied")

    @staticmethod
    def _open(path):
        subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    @staticmethod
    def _show(path):
        uri = pathlib.Path(path).as_uri()
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            bus.call_sync("org.freedesktop.FileManager1", "/org/freedesktop/FileManager1",
                          "org.freedesktop.FileManager1", "ShowItems", GLib.Variant("(ass)", ([uri], "")),
                          None, Gio.DBusCallFlags.NONE, 1500, None)
        except GLib.Error:
            subprocess.Popen(["xdg-open", str(pathlib.Path(path).parent)],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _ask(self):
        """Open the composer holding the capture, like point-at-anything."""
        t, p = self.target, self.last["path"]
        item = t.as_json()
        item["n"] = 1
        video = p.suffix == ".webm"
        what = t.app or "window" if t.kind == "window" else "area" if t.kind == "area" else "screen"
        item["title"] = f"{'Recording' if video else 'Screenshot'} of the {what}" if t.kind != "window" \
            else f"{'Recording' if video else 'Screenshot'} of {what}"
        item["file"] = str(p)
        if self.last["picture"]:
            item["picture"] = str(self.last["picture"])
        TARGETS.mkdir(parents=True, exist_ok=True)
        doc = TARGETS / f"capture-{time.strftime('%Y%m%d-%H%M%S')}.json"
        doc.write_text(json.dumps({"targets": [item], "screen": self.screen.as_json(), "at": time.time()}, indent=1))
        try:
            subprocess.Popen(["demesne-composer", "--target", str(doc)])
        except OSError as e:
            print(f"demesne-capture: can't open the composer: {e}", file=sys.stderr)


def copy_file(path, mime):
    """Onto the clipboard: the picture itself, or the file for a video."""
    if not shutil.which("wl-copy"):
        print("demesne-capture: wl-copy is missing, not copied", file=sys.stderr)
        return
    try:
        if mime:
            with open(path, "rb") as f:
                subprocess.Popen(["wl-copy", "--type", mime], stdin=f,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            subprocess.Popen(["wl-copy", "--type", "text/uri-list", pathlib.Path(path).as_uri()],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e:
        print(f"demesne-capture: {e}", file=sys.stderr)


def main():
    if "--help" in sys.argv:
        print(__doc__)
        return 0
    return Capture().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
