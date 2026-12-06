"""Point at anything: show Demesne what you mean instead of describing it.

Super + . (or the target button in the composer) dims the screen. Whatever is
under the pointer stays lit, outlined in blue light, with its name beside it:
a button, a sidebar, a field, a whole window, the top bar. Scroll (or the
arrow keys) widens the pick from the element to the panel it sits in, to the
window, to the whole screen. Click to pick it, drag for any area, Shift-click
to pick several; Enter finishes, Esc cancels.

When you pick, the overlay steps aside, takes a picture of each target, and
opens the composer already holding them (`demesne-composer --target FILE`).

Where things are: COSMIC shares window positions (`demesne-look windows`,
cosmic-toplevel-info), and inside a window the accessibility tree (AT-SPI)
names the element under the pointer and its bounds. Apps with poor
accessibility still work at window level, and the picture always rides along.
"""
import json
import math
import os
import pathlib
import re
import subprocess
import sys
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402
from gi.repository import Gtk4LayerShell as Layer  # noqa: E402

# The wrapper preloads gtk4-layer-shell for this process, and it is loaded by
# now. Anything started from here must not inherit it: it pulls GTK 4 into
# GTK 3 apps (Claude, ChatGPT), which then abort as they start.
PRELOAD = os.environ.pop("LD_PRELOAD", None)
_others = [p for p in re.split(r"[ :]+", PRELOAD or "") if p and "libgtk4-layer-shell" not in p]
if _others:
    os.environ["LD_PRELOAD"] = ":".join(_others)

try:
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi  # noqa: E402
except (ValueError, ImportError):
    Atspi = None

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
TARGETS = STATE_DIR / "targets"
LOOK = os.environ.get("DEMESNE_LOOK", "demesne-look")

INK, STRONG, SEC, MUTED = "#08090D", "#E8EBF4", "#B3B7BD", "#80858C"
BLUE, BRIGHT = "#8FB0FB", "#A9C4FF"
BAR_HEIGHT = 52          # the Islands bar: 8 px gap + 36 px islands + 8 px
DRAG_MIN = 6

ROLES = {
    "push button": "Button", "toggle button": "Toggle", "check box": "Checkbox",
    "radio button": "Option", "page tab": "Tab", "page tab list": "Tabs",
    "list item": "Row", "list": "List", "list box": "List", "table cell": "Cell",
    "table": "Table", "tree": "Tree", "tree table": "Tree", "tree item": "Row",
    "scroll pane": "Scrolling area", "panel": "Panel", "filler": "Panel",
    "grouping": "Group", "section": "Section", "text": "Text", "entry": "Field",
    "password text": "Field", "spin button": "Number field", "label": "Text",
    "static": "Text", "heading": "Heading", "paragraph": "Paragraph", "link": "Link",
    "image": "Image", "icon": "Icon", "menu item": "Menu item", "menu": "Menu",
    "menu bar": "Menu bar", "tool bar": "Toolbar", "status bar": "Status bar",
    "combo box": "Drop-down", "slider": "Slider", "progress bar": "Progress bar",
    "separator": "Divider", "document web": "Page", "document frame": "Document",
    "frame": "Window", "dialog": "Dialog", "terminal": "Terminal", "canvas": "Canvas",
    "header": "Header", "footer": "Footer", "landmark": "Area", "form": "Form",
    "invalid": "Text", "unknown": "",
}
LEAFY = {"Text", "Icon", "Image", "Divider"}

CSS = f"""
window.dm-point {{ background: transparent; font-family: "Inter", "Inter Variable", sans-serif; }}
.pt-glass {{
  border-radius: 18px; color: {STRONG};
  background-image: linear-gradient(180deg, rgba(70,75,88,0.82), rgba(28,31,40,0.9));
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.10), 0 0 0 1px rgba(255,255,255,0.10),
              0 8px 24px rgba(0,0,0,0.35);
}}
.pt-island {{ min-height: 36px; padding: 0 8px 0 14px; font-size: 13px; font-weight: 500; }}
.pt-tag {{ min-height: 26px; border-radius: 13px; padding: 0 10px; font-size: 13px; font-weight: 500; }}
.pt-hint {{ min-height: 28px; border-radius: 14px; padding: 0 14px; font-size: 13px; color: {SEC}; }}
.pt-sub {{ color: {MUTED}; font-weight: 400; }}
.pt-key {{ font-size: 11.5px; color: {SEC}; border: 1px solid rgba(255,255,255,0.16);
           border-radius: 6px; padding: 1px 6px; font-weight: 500; }}
"""
INK, STRONG, SEC, MUTED = tint(INK, STRONG, SEC, MUTED)


def rgb(hexs):
    return tuple(int(hexs[i:i + 2], 16) / 255 for i in (1, 3, 5))


def esc(text):
    return GLib.markup_escape_text(text or "")


def target_icon(size=16):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size * 2}" height="{size * 2}" viewBox="0 0 24 24" '
           f'fill="none" stroke="{BRIGHT}" stroke-width="1.7" stroke-linecap="round">'
           '<circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="1.6" fill="' + BRIGHT + '" stroke="none"/>'
           '<path d="M12 2v3M12 19v3M2 12h3M19 12h3"/></svg>')
    tex = Gdk.Texture.new_from_bytes(GLib.Bytes.new(svg.encode()))
    pic = Gtk.Picture.new_for_paintable(tex)
    pic.set_size_request(size, size)
    pic.set_can_shrink(True)
    return pic


class Target:
    """Something you can point at, in screen (logical) coordinates."""

    def __init__(self, kind, x, y, w, h, name="", role="", app="", window=""):
        self.kind, self.role, self.name, self.app, self.window = kind, role, name, app, window
        self.x, self.y, self.w, self.h = int(x), int(y), max(1, int(w)), max(1, int(h))

    def same_box(self, other):
        return other and abs(self.x - other.x) < 2 and abs(self.y - other.y) < 2 \
            and abs(self.w - other.w) < 2 and abs(self.h - other.h) < 2

    def title(self):
        """What the tag and the composer chip say: 'Sidebar', 'Button "Save"'."""
        if self.kind == "screen":
            return "The whole screen"
        if self.kind == "area":
            return f"Area {self.w} × {self.h}"
        if self.kind == "window":
            return f"{self.app or 'Window'} window" if not self.name else self.name
        if self.kind == "bar":
            return "Top bar"
        if self.name and self.role in ("", "Text", "Heading", "Paragraph"):
            return f'"{self.name}"' if self.role else self.name
        if self.name:
            return f'{self.role} "{self.name}"'
        return self.role or "Element"

    def where(self):
        if self.kind == "element":
            return self.app or self.window
        if self.kind == "window" and self.name and self.app:
            return self.app
        return ""

    def as_json(self):
        return dict(kind=self.kind, role=self.role, name=self.name, app=self.app,
                    window=self.window, title=self.title(), where=self.where(),
                    x=self.x, y=self.y, width=self.w, height=self.h)


def app_name(app_id):
    if not app_id:
        return ""
    last = app_id.split(".")[-1]
    names = {"CosmicFiles": "Files", "CosmicTerm": "Terminal", "CosmicSettings": "Settings",
             "CosmicEdit": "Text Editor", "CosmicStore": "Store", "firefox": "Firefox",
             "Composer": "Composer", "Nautilus": "Files", "Ptyxis": "Terminal"}
    return names.get(last, last.replace("-", " ").title() if last.islower() else last)


class Look:
    """Windows from COSMIC, elements inside them from AT-SPI."""

    def __init__(self):
        self.outputs, self.windows = [], []
        try:
            out = subprocess.run([LOOK, "windows"], capture_output=True, text=True, timeout=3)
            data = json.loads(out.stdout or "{}")
            self.outputs = data.get("outputs") or []
            self.windows = data.get("windows") or []
            if out.stderr.strip():
                print(out.stderr.strip(), file=sys.stderr)
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            print(f"demesne-point: can't see windows: {e}", file=sys.stderr)
        # Topmost first: the focused window, then smaller over larger (Wayland
        # shares no stacking order; small windows are usually the ones on top).
        self.windows.sort(key=lambda w: (not w.get("active"), w["width"] * w["height"]))
        self.frames = {}
        self.a11y = False
        if Atspi is not None and not os.environ.get("DEMESNE_POINT_NO_A11Y"):
            try:
                self._enable_a11y()
                Atspi.init()
                Atspi.set_timeout(250, 1500)
                self.desktop = Atspi.get_desktop(0)
                self.a11y = True
            except Exception as e:  # noqa: BLE001 - no bus, no a11y: windows only
                print(f"demesne-point: no accessibility: {e}", file=sys.stderr)

    @staticmethod
    def _enable_a11y():
        """Apps like Firefox only fill in their tree once someone asks."""
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        bus.call_sync("org.a11y.Bus", "/org/a11y/bus", "org.freedesktop.DBus.Properties", "Set",
                      GLib.Variant("(ssv)", ("org.a11y.Status", "IsEnabled", GLib.Variant("b", True))),
                      None, Gio.DBusCallFlags.NONE, 500, None)

    def window_at(self, x, y):
        for w in self.windows:
            if w["x"] <= x < w["x"] + w["width"] and w["y"] <= y < w["y"] + w["height"]:
                return w
        return None

    def frame_for(self, win):
        """The accessible frame of a window, matched by its title."""
        key = (win.get("title"), win.get("app_id"))
        if key in self.frames:
            return self.frames[key]
        found = None
        title = (win.get("title") or "").strip()
        app_hint = app_name(win.get("app_id")).lower()
        try:
            loose = None
            for i in range(self.desktop.get_child_count()):
                app = self.desktop.get_child_at_index(i)
                if app is None:
                    continue
                aname = (app.get_name() or "").lower()
                for j in range(min(app.get_child_count(), 40)):
                    fr = app.get_child_at_index(j)
                    if fr is None:
                        continue
                    name = (fr.get_name() or "").strip()
                    if title and name == title:
                        found = fr
                        break
                    if loose is None and app_hint and app_hint in aname and \
                            fr.get_state_set().contains(Atspi.StateType.ACTIVE):
                        loose = fr
                if found:
                    break
            found = found or loose
        except Exception as e:  # noqa: BLE001
            print(f"demesne-point: a11y: {e}", file=sys.stderr)
        self.frames[key] = found
        return found

    @staticmethod
    def _extents(acc):
        try:
            r = Atspi.Component.get_extents(acc, Atspi.CoordType.WINDOW)
            return r.x, r.y, r.width, r.height
        except Exception:  # noqa: BLE001
            return None

    def levels_at(self, x, y, screen):
        """Everything under (x, y), widest first: screen, window, panels, element."""
        levels = [screen]
        if y < BAR_HEIGHT and not self.window_at(x, y):
            levels.append(Target("bar", 0, 0, screen.w, BAR_HEIGHT, role="Top bar"))
            return levels
        win = self.window_at(x, y)
        if not win:
            return levels
        app = app_name(win.get("app_id"))
        wt = Target("window", win["x"], win["y"], win["width"], win["height"],
                    name=win.get("title", ""), role="Window", app=app, window=win.get("title", ""))
        levels.append(wt)
        if not self.a11y:
            return levels
        frame = self.frame_for(win)
        if frame is None:
            return levels
        ext = self._extents(frame)
        if not ext or ext[2] <= 0 or ext[3] <= 0:
            return levels
        # Line the frame up with the window: server-drawn title bars sit above
        # the app's own tree; client shadows spill round it evenly.
        dx, dy = win["width"] - ext[2], win["height"] - ext[3]
        ox = win["x"] + dx / 2 - ext[0]
        oy = win["y"] + (dy if dy > 0 else dy / 2) - ext[1]
        # Down to the deepest thing under the pointer (some toolkits answer
        # with it at once, others one level at a time) ...
        acc = frame
        for _ in range(40):
            try:
                child = Atspi.Component.get_accessible_at_point(acc, int(x - ox), int(y - oy), Atspi.CoordType.WINDOW)
            except Exception:  # noqa: BLE001
                child = None
            if child is None or child == acc:
                break
            acc = child
        # ... then back up to the frame, so every panel in between is a level.
        chain = []
        node = acc
        for _ in range(40):
            if node is None or node == frame:
                break
            chain.append(node)
            try:
                node = node.get_parent()
            except Exception:  # noqa: BLE001
                break
        found = []
        for node in reversed(chain):
            e = self._extents(node)
            if not e or e[2] < 4 or e[3] < 4:
                continue
            # Clip to the window: scrolled content can reach far beyond it.
            x0, y0 = max(e[0] + ox, wt.x), max(e[1] + oy, wt.y)
            x1, y1 = min(e[0] + ox + e[2], wt.x + wt.w), min(e[1] + oy + e[3], wt.y + wt.h)
            if x1 - x0 < 4 or y1 - y0 < 4 or not (x0 <= x < x1 and y0 <= y < y1):
                continue
            try:
                role = ROLES.get(node.get_role_name(), (node.get_role_name() or "").capitalize())
                name = (node.get_name() or "").strip()[:60]
            except Exception:  # noqa: BLE001
                role, name = "", ""
            found.append(Target("element", x0, y0, x1 - x0, y1 - y0, name=name, role=role, app=app, window=wt.name))
        # A row or button without a name of its own is called by its text.
        for i, parent in enumerate(found):
            if parent.name or parent.role in LEAFY:
                continue
            for child in found[i + 1:]:
                if child.name and child.role in LEAFY and parent.w * parent.h <= 3 * child.w * child.h:
                    parent.name = child.name
                    break
        for t in found:
            if t.same_box(levels[-1]):
                # Same box one level down: keep whichever has a name.
                if levels[-1].kind == "element" and t.name and not levels[-1].name:
                    levels[-1] = t
                elif levels[-1].kind == "window":
                    continue
                continue
            levels.append(t)
        return levels


class Point(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.demesne.Point", flags=Gio.ApplicationFlags.NON_UNIQUE)
        self.look = None
        self.levels, self.level = [], 0
        self.picked = []
        self.pointer = None
        self.drag = None
        self.pending = 0
        self.connect("activate", self._activate)

    # ---- set up ----------------------------------------------------------
    def _activate(self, _app):
        provider = Gtk.CssProvider()
        provider.load_from_string(retint(CSS))
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.look = Look()
        out = self.look.outputs[0] if self.look.outputs else {}
        self.ox, self.oy = out.get("x", 0), out.get("y", 0)
        mon = Gdk.Display.get_default().get_monitors().get_item(0)
        geo = mon.get_geometry() if mon else None
        sw = out.get("width") or (geo.width if geo else 1440)
        sh = out.get("height") or (geo.height if geo else 900)
        self.screen = Target("screen", 0, 0, sw, sh, role="Screen")

        self.win = Gtk.Window(application=self, title="Point")
        self.win.add_css_class("dm-point")
        Layer.init_for_window(self.win)
        Layer.set_namespace(self.win, "demesne-point")
        Layer.set_layer(self.win, Layer.Layer.OVERLAY)
        for edge in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_anchor(self.win, edge, True)
        Layer.set_exclusive_zone(self.win, -1)
        Layer.set_keyboard_mode(self.win, Layer.KeyboardMode.EXCLUSIVE)

        overlay = Gtk.Overlay()
        self.win.set_child(overlay)
        self.canvas = Gtk.DrawingArea()
        self.canvas.set_hexpand(True)
        self.canvas.set_vexpand(True)
        self.canvas.set_draw_func(self._draw)
        self.canvas.set_cursor(Gdk.Cursor.new_from_name("crosshair"))
        overlay.set_child(self.canvas)

        self.fixed = Gtk.Fixed()
        self.fixed.set_can_target(False)
        overlay.add_overlay(self.fixed)
        self.tag = Gtk.Box(spacing=8)
        self.tag.add_css_class("pt-glass")
        self.tag.add_css_class("pt-tag")
        self.tag_label = Gtk.Label()
        self.tag.append(self.tag_label)
        self.tag.set_visible(False)
        self.fixed.put(self.tag, 0, 0)

        island = Gtk.Box(spacing=10, halign=Gtk.Align.CENTER, valign=Gtk.Align.START, margin_top=8)
        island.add_css_class("pt-glass")
        island.add_css_class("pt-island")
        island.set_can_target(False)
        island.append(target_icon())
        self.island_label = Gtk.Label()
        island.append(self.island_label)
        keyl = Gtk.Label(label="Esc")
        keyl.add_css_class("pt-key")
        self.island_key = keyl
        island.append(keyl)
        overlay.add_overlay(island)

        hint = Gtk.Label(halign=Gtk.Align.CENTER, valign=Gtk.Align.END, margin_bottom=88)
        hint.add_css_class("pt-glass")
        hint.add_css_class("pt-hint")
        hint.set_can_target(False)
        hint.set_markup(f'<span foreground="{STRONG}">Click</span> to pick    '
                        f'<span foreground="{STRONG}">Drag</span> for an area    '
                        f'<span foreground="{STRONG}">Shift</span> adds more    '
                        f'<span foreground="{STRONG}">Scroll</span> widens to panel, window, screen')
        overlay.add_overlay(hint)
        self.hint = hint
        self._update_island()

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
        scroll = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.VERTICAL |
                                           Gtk.EventControllerScrollFlags.DISCRETE)
        scroll.connect("scroll", self._scroll)
        self.canvas.add_controller(scroll)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        self.win.add_controller(keys)
        self.win.present()

    # ---- what is under the pointer --------------------------------------
    def _motion(self, _c, x, y):
        self.pointer = (x + self.ox, y + self.oy)
        if not self.pending:
            # AT-SPI asks each app over D-Bus: at most every 40 ms.
            self.pending = GLib.timeout_add(40, self._hover)

    def _hover(self):
        self.pending = 0
        if not self.pointer or self.drag:
            return False
        x, y = self.pointer
        levels = self.look.levels_at(x, y, self.screen)
        old = self.current()
        self.levels = levels
        self.level = len(levels) - 1
        if self.level >= 2 and levels[self.level].role in LEAFY and levels[self.level - 1].kind == "element":
            self.level -= 1  # the button, not the label inside it
        if old and old.kind == "element":
            # Keep a widened pick wide while moving within it.
            for i, t in enumerate(levels):
                if t.same_box(old):
                    self.level = i
                    break
        self._refresh()
        return False

    def current(self):
        if self.drag and self.drag.get("area"):
            return self.drag["area"]
        if 0 <= self.level < len(self.levels):
            return self.levels[self.level]
        return None

    def _scroll(self, _c, _dx, dy):
        if not self.levels:
            return True
        self.level = max(0, min(len(self.levels) - 1, self.level + (-1 if dy < 0 else 1)))
        self._refresh()
        return True

    def _drag_begin(self, _g, x, y):
        self.drag = {"x": x, "y": y, "area": None}

    def _drag_update(self, _g, dx, dy):
        if not self.drag:
            return
        if abs(dx) >= DRAG_MIN or abs(dy) >= DRAG_MIN:
            x0, y0 = self.drag["x"] + min(0, dx), self.drag["y"] + min(0, dy)
            self.drag["area"] = Target("area", x0 + self.ox, y0 + self.oy, abs(dx), abs(dy), role="Area")
            self._refresh()

    def _drag_end(self, gesture, dx, dy):
        drag, self.drag = self.drag, None
        shift = bool(gesture.get_current_event_state() & Gdk.ModifierType.SHIFT_MASK)
        if drag and drag.get("area"):
            t = drag["area"]
        else:
            if drag:
                self.pointer = (drag["x"] + self.ox, drag["y"] + self.oy)
                self._hover()
            t = self.current()
        if t is None:
            return
        if any(t.same_box(p) for p in self.picked):
            self.picked = [p for p in self.picked if not t.same_box(p)]
        else:
            self.picked.append(t)
        self._refresh()
        if not shift and self.picked:
            self.finish()

    def _key(self, _c, keyval, _code, state):
        if keyval == Gdk.KEY_Escape:
            self.cancel()
        elif keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            if not self.picked and self.current():
                self.picked.append(self.current())
            self.finish()
        elif keyval in (Gdk.KEY_Up, Gdk.KEY_Down):
            self._scroll(None, 0, -1 if keyval == Gdk.KEY_Up else 1)
        return True

    # ---- drawing ----------------------------------------------------------
    def _refresh(self):
        self._update_island()
        t = self.current()
        if t and not any(t.same_box(p) for p in self.picked):
            where = t.where()
            more = ""
            if self.level > 0 and not self.drag:
                more = f'   <span foreground="{MUTED}">scroll to widen</span>'
            self.tag_label.set_markup(
                f"{esc(t.title())}" + (f'  <span foreground="{MUTED}">in {esc(where)}</span>' if where else "") + more)
            self.tag.set_visible(True)
            tx, ty = t.x - self.ox, t.y - self.oy - 34
            if ty < BAR_HEIGHT:
                ty = t.y - self.oy + 8 if t.h > 80 else t.y - self.oy + t.h + 8
            self.fixed.move(self.tag, max(8, tx), max(8, ty))
        else:
            self.tag.set_visible(False)
        self.canvas.queue_draw()

    def _update_island(self):
        n = len(self.picked)
        if n:
            self.island_label.set_markup(f"{n} {'thing' if n == 1 else 'things'} picked"
                                         f'  <span foreground="{MUTED}">Enter to ask</span>')
        else:
            self.island_label.set_label("Point at what to change")

    def _round_rect(self, cr, x, y, w, h, r):
        r = min(r, w / 2, h / 2)
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
        cr.close_path()

    def _draw(self, _a, cr, w, h):
        cur = self.current()
        holes = list(self.picked) + ([cur] if cur and not any(cur.same_box(p) for p in self.picked) else [])
        # The dim, with every target cut out of it.
        cr.set_fill_rule(1)  # even-odd
        cr.rectangle(0, 0, w, h)
        for t in holes:
            if t.kind != "screen":
                self._round_rect(cr, t.x - self.ox, t.y - self.oy, t.w, t.h, 8)
        cr.set_source_rgba(0.02, 0.024, 0.04, 0.40 if self.picked else 0.52)
        cr.fill()
        cr.set_fill_rule(0)
        br = rgb(BRIGHT)
        for t in holes:
            x, y = t.x - self.ox, t.y - self.oy
            set_ = t in self.picked
            if t.kind == "screen":
                x, y, t_w, t_h = 3, 3, t.w - 6, t.h - 6
            else:
                t_w, t_h = t.w, t.h
            if t.kind == "area" and not set_:
                cr.set_dash([6, 4])
            if not set_:  # the glow
                for width, alpha in ((10, 0.08), (6, 0.14), (3, 0.25)):
                    self._round_rect(cr, x, y, t_w, t_h, 8)
                    cr.set_source_rgba(*br, alpha)
                    cr.set_line_width(width)
                    cr.stroke()
            self._round_rect(cr, x, y, t_w, t_h, 8)
            cr.set_source_rgba(*br, 1)
            cr.set_line_width(2 if set_ else 1.5)
            cr.stroke()
            cr.set_dash([])
        # Numbers on picked targets once there is more than one.
        if len(self.picked) > 1 or (self.picked and cur and not any(cur.same_box(p) for p in self.picked)):
            for i, t in enumerate(self.picked, 1):
                cx, cy = t.x - self.ox - 4, t.y - self.oy - 4
                cr.arc(cx, cy, 14, 0, 2 * math.pi)
                cr.set_source_rgba(0.03, 0.035, 0.05, 0.6)
                cr.fill()
                cr.arc(cx, cy, 11, 0, 2 * math.pi)
                cr.set_source_rgba(*rgb(BLUE), 1)
                cr.fill()
                cr.select_font_face("Inter", 0, 1)
                cr.set_font_size(12)
                ext = cr.text_extents(str(i))
                cr.move_to(cx - ext.width / 2 - ext.x_bearing, cy - ext.height / 2 - ext.y_bearing)
                cr.set_source_rgba(*rgb("#0b1020"), 1)
                cr.show_text(str(i))

    # ---- done ---------------------------------------------------------------
    def cancel(self):
        self.quit()

    def finish(self):
        if not self.picked:
            return
        # Step aside so the pictures show the screen, not the dim.
        self.win.set_visible(False)
        GLib.timeout_add(160, self._capture)

    def _capture(self):
        stamp = time.strftime("%Y%m%d-%H%M%S")
        TARGETS.mkdir(parents=True, exist_ok=True)
        for old in sorted(TARGETS.glob("*.png"))[:-60]:  # keep the last few dozen
            try:
                old.unlink()
            except OSError:
                pass
        shot = TARGETS / f"{stamp}-screen.png"
        pix = None
        try:
            subprocess.run([LOOK, "shot", str(shot)], timeout=5, check=True)
            pix = GdkPixbuf.Pixbuf.new_from_file(str(shot))
        except (OSError, subprocess.SubprocessError, GLib.Error) as e:
            print(f"demesne-point: no picture: {e}", file=sys.stderr)
        targets = []
        for i, t in enumerate(self.picked, 1):
            item = t.as_json()
            item["n"] = i
            if pix is not None:
                scale = pix.get_width() / max(1, self.screen.w)
                x0 = max(0, int((t.x - self.ox) * scale))
                y0 = max(0, int((t.y - self.oy) * scale))
                x1 = min(pix.get_width(), int((t.x - self.ox + t.w) * scale))
                y1 = min(pix.get_height(), int((t.y - self.oy + t.h) * scale))
                if x1 - x0 > 2 and y1 - y0 > 2:
                    path = TARGETS / f"{stamp}-{i}.png"
                    try:
                        pix.new_subpixbuf(x0, y0, x1 - x0, y1 - y0).savev(str(path), "png", [], [])
                        item["picture"] = str(path)
                    except GLib.Error as e:
                        print(f"demesne-point: {e}", file=sys.stderr)
            targets.append(item)
        if pix is not None and not any(t.kind == "screen" for t in self.picked):
            try:
                shot.unlink()
            except OSError:
                pass
        elif pix is not None:
            for item in targets:
                if item["kind"] == "screen":
                    item["picture"] = str(shot)
        doc = TARGETS / f"{stamp}.json"
        doc.write_text(json.dumps({"targets": targets, "screen": self.screen.as_json(),
                                   "at": time.time()}, indent=1))
        try:
            subprocess.Popen(["demesne-composer", "--target", str(doc)])
        except OSError as e:
            print(f"demesne-point: can't open the composer: {e}", file=sys.stderr)
        self.quit()
        return False


def main():
    if "--help" in sys.argv:
        print(__doc__)
        return 0
    return Point().run([sys.argv[0]])


if __name__ == "__main__":
    sys.exit(main())
