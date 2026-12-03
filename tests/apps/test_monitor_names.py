#!/usr/bin/env python3
"""System Monitor names apps the way a person would, and keeps the desktop's
own background pieces out of the Apps list. Runs without GTK."""
import importlib.machinery
import importlib.util
import pathlib
import sys
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]


def load():
    gi, repo = mock.MagicMock(), mock.MagicMock()
    gi.repository = repo
    for base in ("Application", "DrawingArea", "Box", "ApplicationWindow"):
        setattr(repo.Gtk, base, type(base, (), {}))
    sys.modules.update({"gi": gi, "gi.repository": repo})
    path = str(ROOT / "packaging/demesne-apps/demesne-monitor")
    loader = importlib.machinery.SourceFileLoader("demesne_monitor", path)
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("demesne_monitor", loader))
    loader.exec_module(mod)
    return mod


M = load()
APP = "/user.slice/user-1000.slice/user@1000.service/app.slice/"


def proc(unit, cmd=(), comm="x", cpu=0.0, rss=10 << 20):
    return dict(ppid=1, state="S", comm=comm, cmd=list(cmd), ticks=0, rss=rss, cgroup=APP + unit, cpu=cpu)


class Keys(unittest.TestCase):
    def test_cosmic_launch_drops_the_random_tail(self):
        self.assertEqual(M.app_key(proc("app-cosmic-com.system76.CosmicTerm@9enPvVTs.service")),
                         "com.system76.CosmicTerm")

    def test_escaped_dash_and_autostart(self):
        self.assertEqual(M.app_key(proc(r"app-demesne\x2daway@autostart.service")), "demesne-away")

    def test_old_scope_names_still_work(self):
        self.assertEqual(M.app_key(proc("app-gnome-org.mozilla.firefox-4242.scope")), "org.mozilla.firefox")
        self.assertEqual(M.app_key(proc("app-flatpak-org.gimp.GIMP-99.scope")), "org.gimp.GIMP")

    def test_dbus_started_unit(self):
        self.assertEqual(M.app_key(proc("dbus-:1.2-org.freedesktop.portal.Desktop@0.service")),
                         "org.freedesktop.portal.Desktop")

    def test_full_program_name_not_the_15_letter_one(self):
        p = proc("xdg-desktop-portal-cosmic.service", ["/usr/libexec/xdg-desktop-portal-cosmic"], "xdg-desktop-por")
        self.assertEqual(M.app_key(p), "xdg-desktop-portal-cosmic")

    def test_script_named_by_its_file(self):
        p = proc("demesned.service", ["/usr/bin/node", "/usr/lib/demesne/demesned"], "node")
        self.assertEqual(M.app_key(p), "demesned")


class Names(unittest.TestCase):
    def test_plain_names(self):
        self.assertEqual(M.plain_name("demesned"), "Demesne engine")
        self.assertEqual(M.plain_name("com.system76.CosmicAppLibrary"), "Cosmic App Library")
        self.assertEqual(M.plain_name("cosmic-osd"), "cosmic-osd")
        self.assertEqual(M.plain_name("notes.txt"), "notes.txt")


class Folding(unittest.TestCase):
    def group(self, procs, listed, entries={}):
        with mock.patch.object(M, "lookup", lambda k: (k, None, k in listed, entries.get(k))), \
                mock.patch.object(M.os, "getpid", lambda: 1):
            return M.group(procs, [])

    def test_background_pieces_fold_away(self):
        procs = {10: proc("app-cosmic-com.system76.CosmicTerm@a.service"),
                 11: proc("app-cosmic-com.system76.CosmicTerm@a.service"),
                 20: proc("app-cosmic\\x2dosd@autostart.service"),
                 21: proc("dbus-:1.2-org.freedesktop.portal.Desktop@0.service")}
        _agents, apps, system = self.group(procs, {"com.system76.CosmicTerm"})
        self.assertEqual([a["key"] for a in apps], ["com.system76.CosmicTerm"])
        self.assertEqual(len(apps[0]["pids"]), 2)
        self.assertEqual(system["n"], 2)
        self.assertEqual(system["rss"], 20 << 20)

    def test_busy_background_piece_stays_visible(self):
        procs = {20: proc("app-cosmic\\x2dosd@autostart.service", cpu=40.0),
                 21: proc("app-tracker@autostart.service", rss=900 << 20)}
        _agents, apps, system = self.group(procs, set())
        self.assertEqual({a["key"] for a in apps}, {"cosmic-osd", "tracker"})
        self.assertEqual(system["n"], 0)

    def test_a_starter_and_its_app_are_one_row(self):
        procs = {30: proc("app-claude_desktop@Zd9I.service"), 31: proc("app-com.example.Claude-268.scope")}
        both = {"claude_desktop": "claude.desktop", "com.example.Claude": "claude.desktop"}
        _agents, apps, _system = self.group(procs, set(both), both)
        self.assertEqual(len(apps), 1)
        self.assertEqual(sorted(apps[0]["pids"]), [30, 31])
        self.assertEqual(len(apps[0]["units"]), 2)

    def test_rows_stay_put_while_the_pointer_moves(self):
        apps = [dict(key="b"), dict(key="new"), dict(key="a")]
        self.assertEqual([a["key"] for a in M.settle(apps, ["a", "b"], True)], ["a", "b", "new"])
        self.assertEqual([a["key"] for a in M.settle(apps, ["a", "b"], False)], ["b", "new", "a"])


class Opened(unittest.TestCase):
    def test_an_app_opened_from_the_dock_is_listed_even_with_no_entry(self):
        M.Gio.DesktopAppInfo.new = lambda _n: None
        M.Gio.AppInfo.get_all = lambda: []
        M._names.clear()
        M.app_key(proc("app-some_tool@Zd9Iet8Y.service"))
        M.app_key(proc("app-cosmic\\x2didle@autostart.service"))
        self.assertTrue(M.lookup("some_tool")[2])
        self.assertFalse(M.lookup("cosmic-idle")[2])


if __name__ == "__main__":
    unittest.main()
