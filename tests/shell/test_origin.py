#!/usr/bin/python3
"""The "asked from" chip: what the agent is told and what the composer shows.
Runs without GTK (the toolkit is stubbed), so it works in CI."""
import importlib.util
import os
import pathlib
import sys
import types
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]


class _Base:
    def __init__(self, *a, **k):
        pass


def load_composer():
    gi = types.ModuleType("gi")
    gi.require_version = lambda *a: None
    repo = types.ModuleType("gi.repository")
    for name in ("Gdk", "Gio", "GLib", "Gtk", "Gtk4LayerShell", "Pango", "GdkPixbuf", "Graphene", "Gsk"):
        m = mock.MagicMock()
        for cls in ("Application", "DrawingArea", "Box", "Window", "Widget", "Overlay", "Button"):
            setattr(m, cls, _Base)
        setattr(repo, name, m)
    sys.modules.update({"gi": gi, "gi.repository": repo, "cairo": mock.MagicMock(),
                        "demesne_engine": mock.MagicMock(), "markdown_gtk": mock.MagicMock(),
                        "errands": mock.MagicMock()})
    spec = importlib.util.spec_from_file_location("composer", ROOT / "packaging/demesne-shell/composer.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


c = load_composer()


class Origin(unittest.TestCase):
    def test_arg_after(self):
        args = ["demesne-composer", "--ask", "why is it slow", "--from", "System Monitor"]
        self.assertEqual(c.arg_after(args, "--from"), "System Monitor")
        self.assertEqual(c.arg_after(args, "--about"), "")
        self.assertEqual(c.arg_after(["x", "--from"], "--from"), "")

    def test_label_shortens_home(self):
        home = os.path.expanduser("~")
        self.assertEqual(c.origin_label({"app": "Terminal", "about": home + "/Work"}), "in Terminal · ~/Work")
        self.assertEqual(c.origin_label({"app": "System Monitor", "about": ""}), "in System Monitor")

    def test_round_trip(self):
        origin = {"app": "Text Editor", "about": "/srv/notes.md"}
        sent = "Fix the typo" + c.origin_context(origin)
        self.assertIn("The user asked this from Text Editor", sent)
        self.assertIn("looking at /srv/notes.md", sent)
        text, names = c.split_target_context(sent)
        self.assertEqual(text, "Fix the typo")
        self.assertEqual(names, ["in Text Editor · /srv/notes.md"])

    def test_with_pointed_targets_and_apps(self):
        targets = c.TARGET_OPEN + "intro\n1. Save button (button) in Files at x=1 y=2, 3×4" + c.TARGET_CLOSE
        sent = "Make it bigger" + targets + c.origin_context({"app": "Files", "about": ""}) + c.apps_context()
        text, names = c.split_target_context(sent)
        self.assertEqual(text, "Make it bigger")
        self.assertEqual(names, ["in Files", "1 Save button"])

    def test_plain_sentence_untouched(self):
        self.assertEqual(c.split_target_context("hello"), ("hello", []))


if __name__ == "__main__":
    unittest.main()
