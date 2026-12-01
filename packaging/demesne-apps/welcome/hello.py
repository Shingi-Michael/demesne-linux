"""Hello: Demesne's first boot, before anyone has an account.

Runs instead of COSMIC Initial Setup (greetd starts it as the
cosmic-initial-setup user inside cosmic-comp). It looks and talks like the
composer: the night wallpaper, and the composer's glass panel in the middle
asking your name, a password and whether the language, keyboard, time zone and
network it found are right. Then it makes the account and hands over to the
sign-in screen, where the tour (tour.py) carries on after you sign in.

If this program fails before the account exists, demesne-first-boot falls
back to COSMIC Initial Setup, so first boot can never be a dead end.
"""
import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as ui  # noqa: E402
import system  # noqa: E402
from common import Gdk, GLib, Gtk  # noqa: E402

WIDTH = 720


class Hello(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.demesne.Hello")
        self.full_name = ""
        self.username = ""
        self.password = ""
        self.step = None
        self.region = {}
        self.changed = set()
        self.made = False

    # ---- frame ---------------------------------------------------------------
    def do_activate(self):
        if getattr(self, "window", None):
            self.window.present()
            return
        ui.install_css()
        self.window = Gtk.ApplicationWindow(application=self, title="Welcome to Demesne")
        self.window.add_css_class("dm-full")
        over = Gtk.Overlay()
        self.window.set_child(over)
        pic = Gtk.Picture.new_for_filename(ui.WALLPAPER)
        pic.set_content_fit(Gtk.ContentFit.COVER)
        pic.set_can_shrink(True)
        over.set_child(pic)
        dim = Gtk.Box()
        dim.add_css_class("backdrop-dim")
        over.add_overlay(dim)

        column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                         halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        column.set_size_request(WIDTH + 36, -1)
        over.add_overlay(column)

        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        panel.add_css_class("glass")
        halo = Gtk.Overlay()
        halo.set_child(panel)
        self.rim = ui.Rim(16)
        for side in ("start", "end", "bottom"):
            getattr(self.rim, f"set_margin_{side}")(18)
        halo.add_overlay(self.rim)
        column.append(halo)

        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.set_propagate_natural_height(True)
        scroll.set_max_content_height(420)
        self.scroll = scroll
        self.convo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14,
                             margin_top=18, margin_bottom=14, margin_start=20, margin_end=20)
        scroll.set_child(self.convo)
        panel.append(scroll)

        self.dock = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10,
                            margin_start=20, margin_end=20, margin_top=12, margin_bottom=14)
        sep = Gtk.Box()
        sep.add_css_class("hair-top")
        panel.append(sep)
        panel.append(self.dock)

        self.hint = ui.label("", "hint", xalign=0.5, wrap=True)
        self.hint.set_margin_start(18)
        self.hint.set_margin_end(18)
        column.append(self.hint)

        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        self.window.add_controller(keys)

        self.window.fullscreen()
        self.window.present()
        self.ask_name()
        # What the machine already has, read off the main loop.
        threading.Thread(target=self._read_region, daemon=True).start()

    def _key(self, _c, keyval, _code, _state):
        if keyval == Gdk.KEY_Escape and self.step == "choose":
            self.show_summary()
            return True
        return False

    def _read_region(self):
        connected, wifi, net = system.network_state()
        region = dict(locale=system.current_locale(), keymap=system.current_keymap(),
                      timezone=system.current_timezone(), connected=connected, wifi=wifi, net=net)
        GLib.idle_add(lambda: self.region.update(region) or (self.step == "summary" and self.show_summary()))

    # ---- conversation ----------------------------------------------------------
    def say(self, text, *extra):
        row = ui.say(text, *extra)
        self.convo.append(row)
        self._scroll_down()
        return row

    def you(self, text):
        self.convo.append(ui.you(text))
        self._scroll_down()

    def _scroll_down(self):
        def go():
            adj = self.scroll.get_vadjustment()
            adj.set_value(adj.get_upper())
            return False
        GLib.timeout_add(60, go)

    def entry(self, placeholder, on_enter, secret=False, text=""):
        ui.clear(self.dock)
        row = Gtk.Box(spacing=10)
        e = Gtk.Entry(placeholder_text=placeholder, hexpand=True, text=text)
        e.add_css_class("input")
        e.set_visibility(not secret)
        if secret:
            e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        e.connect("activate", lambda *_: on_enter(e.get_text()))
        row.append(e)
        row.append(ui.label("Enter", "small", "muted"))
        self.dock.append(row)
        self.problem = ui.label("", "small", "red", xalign=0, wrap=True)
        self.problem.set_visible(False)
        self.dock.append(self.problem)
        GLib.idle_add(lambda: e.grab_focus() and False)
        return e

    def problem_says(self, text):
        self.problem.set_label(text)
        self.problem.set_visible(bool(text))

    # ---- steps -----------------------------------------------------------------
    def ask_name(self):
        self.step = "name"
        self.say("Hello. I'm **Demesne**. Before anything else, what should I call you?")
        self.entry("Your name", self.got_name)
        self.hint.set_label("This makes the first account on this computer. It can do anything, so it gets a password.")

    def got_name(self, text):
        name = " ".join(text.split())
        if not name:
            self.problem_says("Type the name you'd like to be called.")
            return
        self.full_name = name
        self.username = system.username_for(name)
        self.you(name)
        self.ask_password(first=True)

    def ask_password(self, first=False):
        self.step = "password"
        if first:
            first_word = self.full_name.split()[0]
            change = ui.link("Use a different username", self.ask_username)
            change.set_halign(Gtk.Align.START)
            self.say(f"Nice to meet you, {first_word}. You'll sign in as **{self.username}**. "
                     "Now choose a password.", change)
        self.entry("Password", self.got_password, secret=True)
        self.hint.set_label("")

    def ask_username(self):
        if self.step not in ("password", "confirm"):
            return
        self.step = "username"
        self.say("Sure. What username would you like?")
        self.entry("Username", self.got_username, text=self.username)

    def got_username(self, text):
        name = text.strip()
        problem = system.username_problem(name)
        if problem:
            self.problem_says(problem)
            return
        self.username = name
        self.you(name)
        self.say(f"You'll sign in as **{name}**. Now choose a password.")
        self.ask_password()

    def got_password(self, text):
        if not text:
            self.problem_says("Type a password. You'll use it to sign in and to unlock.")
            return
        self.password = text
        self.you("•" * min(len(text), 14))
        self.step = "confirm"
        self.say("Once more, to be sure.")
        self.entry("Password again", self.got_confirm, secret=True)

    def got_confirm(self, text):
        if text != self.password:
            self.you("•" * min(len(text), 14))
            self.password = ""
            self.say("Those didn't match. Let's try the first one again.")
            self.ask_password()
            return
        self.you("•" * min(len(text), 14))
        self.say("Last thing. This is what I found on this computer. Click anything that's wrong.")
        self.show_summary()

    # ---- what it found ---------------------------------------------------------
    def show_summary(self):
        self.step = "summary"
        ui.clear(self.dock)
        r = self.region
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.add_css_class("box")
        if not r:
            box.append(self._row("Looking", "Reading language, keyboard and time zone…", None))
        else:
            box.append(self._row("Language", system.locale_name(r["locale"]), self.choose_locale))
            names = system.keymap_names()
            box.append(self._row("Keyboard", names.get(r["keymap"], r["keymap"]), self.choose_keymap))
            box.append(self._row("Time zone", system.tz_name(r["timezone"]), self.choose_timezone))
            if r["connected"]:
                box.append(self._row("Network", f"Connected · {r['net']}", self.choose_wifi if r["wifi"] else None))
            elif r["wifi"]:
                box.append(self._row("Network", "Not connected · choose Wi-Fi", self.choose_wifi))
            else:
                box.append(self._row("Network", "Not connected", None))
        self.dock.append(box)
        foot = Gtk.Box(spacing=8)
        foot.append(ui.label("You can change all of this later in Settings.", "small", "muted", xalign=0))
        foot.get_first_child().set_hexpand(True)
        self.go = ui.button("Make my account", self.make_account, primary=True, kbd="Enter")
        self.go.set_sensitive(bool(r))
        foot.append(self.go)
        self.dock.append(foot)
        GLib.idle_add(lambda: self.go.grab_focus() and False)

    def _row(self, key, value, on_click):
        row = Gtk.Box(spacing=12)
        row.add_css_class("box-row")
        k = ui.label(key, "row-text", xalign=0)
        k.set_size_request(96, -1)
        row.append(k)
        v = ui.label(value, "strong", xalign=0, ellipsize=True)
        v.set_hexpand(True)
        row.append(v)
        if on_click:
            row.append(ui.label("Change", "small", "blue"))
            click = Gtk.GestureClick()
            click.connect("released", lambda *_: on_click())
            row.add_controller(click)
            row.set_cursor(Gdk.Cursor.new_from_name("pointer"))
        row.set_hexpand(True)
        return row

    def choose(self, title, items, current, on_pick):
        """items: [(value, label)]. A search box over a list, in place of the summary."""
        self.step = "choose"
        ui.clear(self.dock)
        head = Gtk.Box(spacing=8)
        head.append(ui.label(title, "semibold", "strong", xalign=0))
        head.get_first_child().set_hexpand(True)
        head.append(ui.link("Back", self.show_summary, "sec"))
        self.dock.append(head)
        search = Gtk.SearchEntry(placeholder_text="Search")
        search.add_css_class("field")
        self.dock.append(search)
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.set_min_content_height(220)
        scroll.set_max_content_height(220)
        listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        listbox.add_css_class("box")
        listbox.set_activate_on_single_click(True)
        selected = None
        for value, text in items:
            row = Gtk.ListBoxRow()
            row.value, row.text = value, text.lower() + " " + value.lower()
            lab = ui.label(text, "strong" if value == current else "paper", xalign=0)
            lab.add_css_class("list-row")
            row.set_child(lab)
            listbox.append(row)
            if value == current:
                selected = row
        def matches(row):
            q = search.get_text().strip().lower()
            return not q or q in row.text
        listbox.set_filter_func(matches)
        search.connect("search-changed", lambda *_: listbox.invalidate_filter())

        def first_match(*_):
            row = next((r for r in self._rows(listbox) if matches(r)), None)
            if row:
                pick(row)
        search.connect("activate", first_match)

        def pick(row):
            on_pick(row.value)
            self.show_summary()
        listbox.connect("row-activated", lambda _l, row: pick(row))
        scroll.set_child(listbox)
        self.dock.append(scroll)
        if selected:
            listbox.select_row(selected)
        GLib.idle_add(lambda: search.grab_focus() and False)

    @staticmethod
    def _rows(listbox):
        row = listbox.get_first_child()
        while row:
            yield row
            row = row.get_next_sibling()

    def _set(self, key, value):
        if self.region.get(key) != value:
            self.region[key] = value
            self.changed.add(key)

    def choose_locale(self):
        items = [(c, system.locale_name(c)) for c in system.locales()]
        self.choose("Language", items, self.region.get("locale"), lambda v: self._set("locale", v))

    def choose_keymap(self):
        self.choose("Keyboard", system.keymaps(), self.region.get("keymap"), lambda v: self._set("keymap", v))

    def choose_timezone(self):
        items = [(tz, system.tz_name(tz)) for tz in system.timezones()]
        self.choose("Time zone", items, self.region.get("timezone"), lambda v: self._set("timezone", v))

    def choose_wifi(self):
        self.step = "choose"
        ui.clear(self.dock)
        self.dock.append(ui.label("Looking for Wi-Fi…", "small", "muted", xalign=0))

        def found(nets):
            if self.step != "choose":
                return False
            items = [(ssid, f"{ssid}{'  · secured' if secure else ''}") for ssid, _sig, secure in nets]
            secure = {ssid: sec for ssid, _sig, sec in nets}
            if not items:
                self.dock.get_first_child().set_label("No Wi-Fi networks found.")
                self.dock.append(ui.link("Back", self.show_summary, "sec"))
                return False
            self.choose("Wi-Fi", items, None, lambda ssid: GLib.idle_add(self.join_wifi, ssid, secure[ssid]))
            return False
        threading.Thread(target=lambda: GLib.idle_add(found, system.wifi_networks()), daemon=True).start()

    def join_wifi(self, ssid, secure):
        if secure:
            self.say(f"What's the password for **{ssid}**?")
            self.entry("Wi-Fi password", lambda pw: self._connect(ssid, pw), secret=True)
        else:
            self._connect(ssid, None)
        return False

    def _connect(self, ssid, password):
        ui.clear(self.dock)
        self.dock.append(ui.label(f"Connecting to {ssid}…", "small", "muted", xalign=0))

        def work():
            err = system.connect_wifi(ssid, password)
            connected, wifi, net = system.network_state()

            def done():
                self.region.update(connected=connected or (err is None and system.DRY), wifi=wifi,
                                   net=net or ssid)
                if err:
                    self.say(f"I couldn't join {ssid}: {err}")
                self.show_summary()
                return False
            GLib.idle_add(done)
        threading.Thread(target=work, daemon=True).start()

    # ---- making it -------------------------------------------------------------
    def make_account(self):
        if self.step != "summary" or not self.region or self.made:
            return
        self.step = "making"
        ui.clear(self.dock)
        self.rim.set_state("work")
        self.dock.append(ui.label("Making your account…", "small", "sec", xalign=0))
        r = dict(self.region)

        def work():
            try:
                system.create_account(self.full_name, self.username, self.password)
            except Exception as e:  # noqa: BLE001
                msg = getattr(e, "message", None) or str(e)
                GLib.idle_add(self.failed, msg)
                return
            problems = system.apply_region(r["locale"], r["keymap"], r["timezone"], self.changed)
            GLib.idle_add(self.made_it, problems)
        threading.Thread(target=work, daemon=True).start()

    def failed(self, msg):
        self.rim.set_state("fail")
        self.say(f"Something went wrong making the account: {msg}")
        self.step = "summary"
        self.show_summary()
        self.go.get_child().get_first_child().set_label("Try again")
        return False

    def made_it(self, problems):
        self.made = True
        self.password = ""
        self.rim.set_state(None)
        first = self.full_name.split()[0]
        if problems:
            self.say("The account is ready, but I couldn't set the " + "; ".join(problems) +
                     ". You can fix that in Settings.")
        self.say(f"All set, {first}. Sign in with your new password and I'll show you around.")
        ui.clear(self.dock)
        row = Gtk.Box(spacing=8)
        row.append(ui.label("Opening the sign-in screen…", "small", "muted", xalign=0))
        self.dock.append(row)
        self.hint.set_label("")
        GLib.timeout_add(2600, self.finish)
        return False

    def finish(self):
        system.finish_session()
        if system.DRY:
            return False
        GLib.timeout_add(8000, lambda: self.quit() or False)
        return False


def main():
    app = Hello()
    code = app.run([sys.argv[0]])
    # 0 only once the account exists: anything else falls back to COSMIC Initial Setup.
    return 0 if app.made else (code or 1)


if __name__ == "__main__":
    sys.exit(main())
