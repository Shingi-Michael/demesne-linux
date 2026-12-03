"""Welcome to Demesne: the composer shows you round, once, after the first login.

It opens by itself where the composer lives (the glass panel at the bottom of
the screen) and talks you through three things on the real desktop:

1. Models: which providers you use. The chips sign in right there
   (demesne-providers, the same as the composer's model picker).
2. Trust: whether agents ask before each change, and snapshots. Then a real
   ask card drops from the top, asking to save those choices, so the first
   ask you ever see is a harmless one.
3. Keys: the keys that summon Demesne, read from COSMIC's shortcuts. Press
   each one for real; its row is ticked when the thing it opens starts.

Writes ~/.config/demesne/settings.toml, the composer's mode, and
~/.config/demesne/welcome-done. `demesne-welcome` runs it again any time.
"""
import json
import os
import pathlib
import re
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as ui  # noqa: E402
from common import C, Gdk, Gio, GLib, Gtk, Layer  # noqa: E402

DONE = ui.CONFIG / "welcome-done"
SHORTCUTS = "com.system76.CosmicSettings.Shortcuts/v1/custom"
MAX_TALL = 380  # the conversation scrolls past this
CHIPS_WIDE = 700  # room for a row of chips beside the d. mark

# What each Demesne key opens, what to call it, and how to spot it starting
# (a word in the new process's command line).
KNOWN = [
    ("demesne-composer", "Composer", "Ask anything, pick a model, see what's in context.", "composer.py"),
    ("demesne-search", "Quick search", "Apps, files, settings and windows.", "search.py"),
    ("demesne-point", "Point at anything", "Aim Demesne at a window, a panel or a button.", "point.py"),
    ("cosmic-app-library", "Apps", "Open an app, or type a sentence to ask.", "cosmic-app-library"),
    ("demesne-agents", "Agents", "What's running, and what each agent may do.", "demesne-agents"),
    ("demesne-ledger-app", "Ledger", "Everything you and your agents did, with Undo.", "demesne-ledger-app"),
]
KEY_NAMES = {"space": "Space", "period": ".", "comma": ",", "slash": "/", "Return": "Enter",
             "Escape": "Esc", "Tab": "Tab"}


def bound_keys():
    """[(keycaps, title, what, token)] for the Demesne keys COSMIC has bound, up to four."""
    paths = [pathlib.Path(os.environ.get("XDG_CONFIG_HOME", ui.HOME / ".config")) / "cosmic" / SHORTCUTS,
             pathlib.Path("/usr/share/cosmic") / SHORTCUTS]
    text = ""
    for p in paths:
        try:
            text = p.read_text()
            break
        except OSError:
            continue
    found = {}
    for m in re.finditer(r'\(modifiers:\s*\[([^\]]*)\](?:,\s*key:\s*"([^"]+)")?[^\n]*?Spawn\("([^"]+)"\)', text):
        mods = [x.strip() for x in m.group(1).split(",") if x.strip()]
        key = m.group(2)
        cmd = m.group(3).split()[0]
        caps = mods + ([KEY_NAMES.get(key, key.upper() if len(key) == 1 else key.capitalize())] if key else [])
        found.setdefault(cmd, caps)
    keys = []
    for cmd, title, what, token in KNOWN:
        if cmd in found:
            keys.append((found[cmd], title, what, token))
    return keys[:4]


def chip_rows(chips, wide, gap=8):
    """Chips packed into rows no wider than `wide`, each at its natural width."""
    rows, used = [[]], 0
    for c in chips:
        w = c.measure(Gtk.Orientation.HORIZONTAL, -1)[1]
        if rows[-1] and used + gap + w > wide:
            rows.append([])
            used = 0
        used += (gap if rows[-1] else 0) + w
        rows[-1].append(c)
    return [r for r in rows if r]


def pids():
    return {int(p) for p in os.listdir("/proc") if p.isdigit()}


def cmdline(pid):
    try:
        return pathlib.Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
    except OSError:
        return ""


class Tour(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.demesne.Welcome")
        self.providers = []
        self.signing = None
        self.signin_proc = None
        self.mode = "ask"
        self.snapshots = True
        self.keys = []
        self.tried = set()
        self.stage = None

    # ---- frame ---------------------------------------------------------------
    def do_activate(self):
        if getattr(self, "window", None):
            self.window.present()
            return
        if getattr(self, "waiting", False):
            return
        self.hold()
        if "--autostart" in sys.argv:
            # Let the desktop finish coming up first, so the tour isn't the first thing drawn.
            self.waiting = True
            GLib.timeout_add(2500, lambda: self._build() or False)
        else:
            self._build()

    def _build(self):
        ui.install_css()
        self.window = Gtk.Window(application=self, title="Welcome to Demesne")
        self.window.add_css_class("dm-layer")
        self.window.add_css_class("blurred")
        C.gtk_layer(self.window, Layer.Layer.TOP, {Layer.Edge.BOTTOM}, {}, Layer.KeyboardMode.ON_DEMAND)
        Layer.set_namespace(self.window, "demesne-welcome")
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.set_size_request(796, -1)
        self.window.set_child(outer)

        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        panel.add_css_class("glass")
        halo = Gtk.Overlay()
        halo.set_child(panel)
        self.rim = ui.Rim(16)
        for side in ("start", "end", "bottom"):
            getattr(self.rim, f"set_margin_{side}")(18)
        halo.add_overlay(self.rim)
        # Against the bottom edge whatever its height: a step with less to say
        # must not leave the sheet hanging mid-screen.
        halo.set_valign(Gtk.Align.END)
        outer.set_valign(Gtk.Align.END)
        outer.append(halo)

        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.set_propagate_natural_height(True)
        scroll.set_max_content_height(MAX_TALL)
        self.scroll = scroll
        self.convo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14,
                             margin_top=18, margin_bottom=14, margin_start=20, margin_end=20)
        scroll.set_child(self.convo)
        panel.append(scroll)
        sep = Gtk.Box()
        sep.add_css_class("hair-top")
        panel.append(sep)
        self.dock = Gtk.Box(spacing=8, margin_start=20, margin_end=20, margin_top=11, margin_bottom=12)
        panel.append(self.dock)

        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        self.window.add_controller(keys)

        self.ask_window = None
        self.window.present()
        self.rim.set_state("work")
        GLib.timeout_add(900, lambda: self.rim.set_state(None) or False)
        self.models_stage()

    def _key(self, _c, keyval, _code, _state):
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and getattr(self, "next_action", None):
            self.next_action()
            return True
        return False

    def say(self, text, *extra):
        row = ui.say(text, *extra)
        self.convo.append(row)
        self._scroll_down()
        return row

    def _fit(self):
        """Grow the sheet to fit what it says, up to MAX_TALL. Things added
        after it opened (the provider chips come a moment later) don't
        resize the surface by themselves, so without this they were left
        clipped under the footer."""
        width = self.scroll.get_width() or 756
        _min, nat, _b, _b2 = self.convo.measure(Gtk.Orientation.VERTICAL, width)
        self.scroll.set_min_content_height(min(nat, MAX_TALL))
        # A layer surface grows by itself but never shrinks; ask for the
        # smallest, and it settles on what the sheet needs now.
        self.window.set_default_size(796, 1)

    def _scroll_down(self):
        def go():
            self._fit()
            adj = self.scroll.get_vadjustment()
            adj.set_value(adj.get_upper())
            return False
        GLib.timeout_add(60, go)

    def footer(self, note, next_label, next_action, skip=True):
        ui.clear(self.dock)
        self.note = ui.label(note, "small", "muted", xalign=0, ellipsize=True)
        self.note.set_hexpand(True)
        self.dock.append(self.note)
        if skip:
            self.dock.append(ui.link("Skip the tour", self.finish, "sec"))
        self.next_action = next_action
        if next_label:
            self.next_btn = ui.button(next_label, next_action, primary=True, kbd="Enter")
            self.dock.append(self.next_btn)

    # ---- 1. models -------------------------------------------------------------
    def models_stage(self):
        self.stage = "models"
        first = ui.first_name()
        hi = f"Welcome home, {first}." if first else "Welcome home."
        self.say(f"{hi} This is your desktop, and I'm on call from anywhere: press **Super** and I come up, "
                 "right here, over whatever you're doing.")
        # Rows of chips, each as wide as its own words (a FlowBox lines them up
        # in columns, which stretched short names to the longest one's width).
        self.chips = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.key_row = Gtk.Box(spacing=8, visible=False)
        self.key_entry = Gtk.PasswordEntry(show_peek_icon=True, hexpand=True)
        self.key_entry.set_property("placeholder-text", "Anthropic API key (sk-ant-…)")
        self.key_entry.add_css_class("field")
        self.key_entry.connect("activate", lambda *_: self.save_key())
        self.key_row.append(self.key_entry)
        self.key_row.append(ui.button("Save", self.save_key))
        self.model_line = ui.label("", "small", "sec", xalign=0, wrap=True)
        self.model_line.set_visible(False)
        # While a browser sign-in waits: its address, in case no browser came up.
        self.link_row = Gtk.Box(spacing=12, visible=False)
        self.link_row.append(ui.link("Open the sign-in page", lambda: C.open_uri(self.signin_address)))
        self.link_row.append(ui.link("Copy the link", self._copy_signin))
        self.signin_address = ""
        for w in (self.key_row, self.model_line, self.link_row):
            w.connect("notify::visible", lambda *_: self._scroll_down())
        self.model_row = None       # said once the providers are known
        self.footer("Sign-ins stay on this computer.", "Next", self.trust_stage)
        self.load_providers()

    def load_providers(self):
        def done(ok, out, err):
            try:
                self.providers = json.loads(out) if ok else []
            except ValueError:
                self.providers = []
            if not ok and not self.providers:
                self.model_line.set_label("I couldn't list the providers just now. You can sign in later from "
                                          "the model name in the composer.")
                self.model_line.set_visible(True)
            self.fill_chips()
        ui.run_async(["demesne-providers", "list"], done)

    def fill_chips(self):
        if self.stage != "models":
            return
        signed = [p for p in self.providers if p.get("status") in ("signed-in", "local", "key")]
        if self.model_row is None:
            # Asked only now, when I know whether there is anything to ask.
            ask = ("To think with you I need a model. You're already signed in, so we can go on; "
                   "add another here if you use one." if signed
                   else "To think with you I need a model. Which of these do you use?")
            self.model_row = self.say(ask, self.chips, self.key_row, self.model_line, self.link_row)
        ui.clear(self.chips)
        chips = []
        for p in self.providers:
            on = p.get("status") in ("signed-in", "local", "key")
            key, kind = p.get("key", ""), p.get("kind", "")
            if self.signing == key:
                c = ui.chip(f"{p.get('label', key)} · waiting for the browser", self._cancel_signin, "wait")
            elif on:
                c = ui.chip(p.get("label", key), None, "on", ui.dot(ui.GREEN, 7))
            else:
                c = ui.chip(p.get("label", key), lambda k=key, kd=kind: self.provider_click(k, kd))
            c.set_tooltip_text(p.get("detail") or None)
            chips.append(c)
        chips.append(ui.chip("More in the composer", lambda: ui.run_async(
            ["demesne-composer", "--providers"], lambda *_: None)))
        for line in chip_rows(chips, CHIPS_WIDE):
            row = Gtk.Box(spacing=8)
            for c in line:
                row.append(c)
            self.chips.append(row)
        self.update_model_line()
        self._scroll_down()

    def provider_click(self, key, kind):
        if kind == "anthropic":
            self.key_row.set_visible(True)
            self.key_entry.grab_focus()
        elif kind in ("codex", "chatgpt", "openrouter"):
            self.signing = key
            self.fill_chips()
            self.model_line.set_label("Finish signing in in the browser. I'll wait here.")
            self.model_line.set_visible(True)
            # Under the windows while the browser has the sign-in page, so the
            # sheet can't cover its buttons; back on top when it's done.
            Layer.set_layer(self.window, Layer.Layer.BOTTOM)

            def line(text):
                url = C.signin_url(text)
                if url:
                    self.signin_address = url
                    self.model_line.set_label("Finish signing in in the browser here. No browser came up? "
                                              "Open the page, or copy the link into Firefox.")
                    self.link_row.set_visible(True)

            def done(ok, out, err):
                self.signing = None
                self.signin_proc = None
                self.link_row.set_visible(False)
                Layer.set_layer(self.window, Layer.Layer.TOP)
                err = [e for e in err.splitlines() if not C.signin_url(e) and "open a browser" not in e]
                if not ok:
                    self.model_line.set_label(err[-1] if err else "Sign-in didn't finish.")
                else:
                    self.model_line.set_visible(False)
                self.load_providers()
            self.signin_proc = C.run_streaming(["demesne-providers", "signin", key], done, line)
        elif kind in ("local", "openai-compatible"):
            ui.run_async(["systemctl", "--user", "start", "demesne-model.service"], lambda *_: self.load_providers())
        else:
            ui.run_async(["demesne-composer", "--providers"], lambda *_: None)

    def _cancel_signin(self):
        if self.signin_proc:
            self.signin_proc.send_signal(15)

    def _copy_signin(self):
        C.copy_text(self.signin_address)
        self.model_line.set_label("Link copied. Paste it into the browser here, on this computer: "
                                  "the page comes back to me when you finish.")

    def save_key(self):
        key = self.key_entry.get_text().strip()
        if not key:
            return
        self.key_entry.set_text("")
        self.key_row.set_visible(False)
        self.model_line.set_label("Checking the key with Anthropic…")
        self.model_line.set_visible(True)

        def done(ok, out, err):
            if not ok:
                self.model_line.set_label(err.splitlines()[-1] if err else "Couldn't save the key.")
            self.load_providers()
        ui.run_async(["demesne-providers", "anthropic", "-"], done, stdin=key + "\n")

    def update_model_line(self):
        signed = [p.get("label", "") for p in self.providers if p.get("status") in ("signed-in", "local", "key")]
        if not signed:
            return

        def work():
            try:
                import demesne_engine as engine
                model = engine.status().get("model") or ""
            except Exception:  # noqa: BLE001  the engine may still be starting
                model = ""
            GLib.idle_add(show, model)

        def show(model):
            if self.signing:  # the sign-in's own line stays until it ends
                return False
            names = ", ".join(signed)
            text = f"Signed in to {names}."
            if model:
                text += f" I'll use {C.pretty_model(model)} unless you pick another."
            self.model_line.set_markup(ui.markup(text.replace(C.pretty_model(model), f"**{C.pretty_model(model)}**")
                                                 if model else text))
            self.model_line.set_visible(True)
            self._scroll_down()
            return False
        threading.Thread(target=work, daemon=True).start()

    # ---- 2. trust --------------------------------------------------------------
    def trust_stage(self):
        if self.stage != "models":
            return
        self.stage = "trust"
        ui.clear(self.convo)  # one step at a time, so nothing scrolls out of sight
        self.trust_chips = Gtk.Box(spacing=8)
        for mode, text in (("ask", "Ask before each change"), ("auto", "Work, then I'll review and undo")):
            c = ui.chip(text, lambda m=mode: self.pick_mode(m))
            c.mode = mode
            self.trust_chips.append(c)
        snap = Gtk.Box(spacing=10)
        self.snap_switch = Gtk.Switch(active=self.snapshots, valign=Gtk.Align.CENTER)
        self.snap_switch.connect("notify::active", lambda s, _p: setattr(self, "snapshots", s.get_active()))
        snap.append(self.snap_switch)
        snap.append(ui.label("Snapshot my home folder before each agent session, so anything can be undone",
                             "row-text", xalign=0, wrap=True))
        ledger = Gtk.Box(spacing=10)
        ledger.append(ui.label("Every action, yours or an agent's, is written in the ledger. That's always on.",
                               "small", "muted", xalign=0, wrap=True))
        self.say("Agents can run commands and change your files. How should they work?",
                 self.trust_chips, snap, ledger)
        self.pick_mode(self.mode)
        self.footer("You can change this per chat with the composer's Ask / Auto switch.", "Next", self.show_ask)

    def pick_mode(self, mode):
        self.mode = mode
        c = self.trust_chips.get_first_child()
        while c:
            (c.add_css_class if c.mode == mode else c.remove_css_class)("pick")
            c = c.get_next_sibling()

    def show_ask(self):
        if self.stage != "trust":
            return
        self.stage = "ask"
        self.rim.set_state("wait")
        ui.clear(self.convo)
        self.say("When an agent wants to do something, a slim pill like the one at the top drops down and "
                 "waits for you. Here's a real one, and a safe one: **Allow** saves your choices, "
                 "**Deny** leaves things as they are.")
        self.footer("Enter allows, Esc denies.", None, None, skip=False)
        self.ask_window = AskCard(self, "Demesne", "wants to write", "~/.config/demesne/settings.toml",
                                  self.allowed, self.denied)

    def allowed(self):
        save_choices(self.mode, self.snapshots)
        self.after_ask("Saved. You'll find these in Settings, under Trust.")

    def denied(self):
        self.after_ask("Nothing saved, which is exactly what Deny is for. Agents start out asking you first.")

    def after_ask(self, text):
        self.rim.set_state(None)
        self.ask_window = None
        self.keys_stage(text)

    # ---- 3. keys ---------------------------------------------------------------
    def keys_stage(self, outcome=""):
        self.stage = "keys"
        ui.clear(self.convo)
        if outcome:
            self.say(outcome)
        self.keys = bound_keys()
        if not self.keys:
            self.say("That's everything. Press **Super** whenever you want me.")
            self.footer("", "Start using Demesne", self.finish, skip=False)
            return
        self.key_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.key_box.add_css_class("box")
        self.key_rows = {}
        caps_col = Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL)
        for i, (caps, title, what, token) in enumerate(self.keys):
            row = Gtk.Box(spacing=12)
            row.add_css_class("box-row")
            if i:
                row.add_css_class("hair-top")
            capbox = ui.keycaps(caps)
            caps_col.add_widget(capbox)
            row.append(capbox)
            text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
            text.append(ui.label(title, "strong", "semibold", xalign=0))
            text.append(ui.label(what, "small", "muted", xalign=0, ellipsize=True))
            row.append(text)
            state = ui.label("Try it", "small", "blue")
            row.append(state)
            self.key_rows[token] = state
            self.key_box.append(row)
        n = len(self.keys)
        self.say(f"Last thing: {'these ' + str(n) + ' keys' if n > 1 else 'this key'} and you know the whole place. "
                 "Try each one now; Esc puts things away again.", self.key_box)
        self.footer("Each row is ticked when its key works.", "Done", self.finish, skip=False)
        self.seen = pids()
        self.watch = GLib.timeout_add(120, self._watch_keys)

    def _watch_keys(self):
        if self.stage != "keys":
            return False
        now = pids()
        for pid in now - self.seen:
            line = cmdline(pid)
            for _caps, _t, _w, token in self.keys:
                if token in line and token not in self.tried:
                    self.tried.add(token)
                    lab = self.key_rows[token]
                    lab.set_label("✓ Tried")
                    lab.remove_css_class("blue")
                    lab.add_css_class("green")
        self.seen = now
        if len(self.tried) == len(self.keys) and self.next_btn.get_child().get_first_child().get_label() == "Done":
            self.next_btn.get_child().get_first_child().set_label("Start using Demesne")
            self.note.set_label("That's all of them.")
        return True

    # ---- the end ----------------------------------------------------------------
    def finish(self):
        self.stage = "done"
        if self.ask_window:
            self.ask_window.close()
        ui.CONFIG.mkdir(parents=True, exist_ok=True)
        DONE.write_text("1\n")
        self.window.close()
        self.release()
        self.quit()


def save_choices(mode, snapshots):
    """Trust choices: settings.toml for the Keep and Settings, and the composer's mode."""
    ui.save_settings({"ledger": True, "snapshots": snapshots, "agent_mode": mode})
    state = {}
    try:
        state = json.loads(C.STATE.read_text())
    except (OSError, ValueError):
        pass
    if state.get("mode") == mode:
        return
    state["mode"] = mode
    try:
        C.STATE.parent.mkdir(parents=True, exist_ok=True)
        C.STATE.write_text(json.dumps(state, indent=1))
    except OSError:
        return
    # The running composer keeps its mode in memory and would write the old one
    # back; start it again so it reads the new one (nothing is running yet on a
    # first login, and a chat's history lives in the engine, not the composer).
    running = [p for p in pids() if "/usr/share/demesne/shell/composer.py" in cmdline(p)
               and "--background" in cmdline(p)]
    if running:
        for p in running:
            try:
                os.kill(p, 15)
            except OSError:
                pass
        GLib.timeout_add(600, lambda: Gio.Subprocess.new(["demesne-composer", "--background"],
                                                         Gio.SubprocessFlags.NONE) and False)


class AskCard:
    """Demesne's shared ask, the slim pill (design/ask/README.md): one glass
    line, planet, who, what it wants, the target in mono, Deny (Esc) and
    Allow (Enter, meaning once). It drops from the top centre, under the top
    bar's middle island, where asks live."""

    def __init__(self, app, who, verb, target, on_allow, on_deny):
        self.on_allow, self.on_deny = on_allow, on_deny
        self.done = False
        w = Gtk.Window(application=app, title="Demesne asks")
        w.add_css_class("dm-layer")
        w.add_css_class("blurred")
        C.gtk_layer(w, Layer.Layer.OVERLAY, {Layer.Edge.TOP}, {Layer.Edge.TOP: 52}, Layer.KeyboardMode.EXCLUSIVE)
        Layer.set_namespace(w, "demesne-ask")
        pill = Gtk.Box(spacing=9)
        pill.add_css_class("askpill")
        pill.set_size_request(500, -1)
        pill.set_margin_top(4)
        planet = ui.dot(ui.BLUE, 11)
        pill.append(planet)
        pill.append(ui.label(who, "ask-name"))
        pill.append(ui.label(verb, "ask-verb"))
        tgt = ui.label(target, "ask-target", xalign=0, ellipsize=True)
        tgt.set_hexpand(True)
        pill.append(tgt)
        deny = Gtk.Button(label="Deny")
        deny.add_css_class("deny")
        deny.set_valign(Gtk.Align.CENTER)
        deny.connect("clicked", lambda *_: self.deny())
        deny.set_tooltip_text("Esc")
        pill.append(deny)
        allow = Gtk.Button(label="Allow")
        allow.add_css_class("allow")
        allow.set_valign(Gtk.Align.CENTER)
        allow.connect("clicked", lambda *_: self.allow())
        allow.set_tooltip_text("Allow once (Enter)")
        pill.append(allow)
        w.set_child(pill)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        w.add_controller(keys)
        self.window = w
        w.present()
        GLib.idle_add(lambda: allow.grab_focus() and False)

    def _key(self, _c, keyval, _code, _state):
        if keyval == Gdk.KEY_Escape:
            self.deny()
            return True
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.allow()
            return True
        return False

    def allow(self):
        if not self.done:
            self.done = True
            self.window.close()
            self.on_allow()

    def deny(self):
        if not self.done:
            self.done = True
            self.window.close()
            self.on_deny()

    def close(self):
        self.done = True
        self.window.close()


def main():
    if "--autostart" in sys.argv and DONE.exists():
        return 0
    return Tour().run([sys.argv[0]])


if __name__ == "__main__":
    sys.exit(main())
