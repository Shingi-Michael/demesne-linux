#!/usr/bin/python3
"""Graphite and the theme Demesne's own windows wear (demesne_theme.py).
Needs Python 3.11 or later (tomllib) or tomli; no GTK."""
import os
import pathlib
import re
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
THEMES = ROOT / "packaging/demesne-themes"
sys.path.insert(0, str(THEMES))

try:
    import tomllib
except ImportError:  # pragma: no cover
    try:
        import tomli as tomllib
    except ImportError:
        print("skipped: needs Python 3.11 (tomllib) or tomli")
        sys.exit(0)


class ThemeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        cfg = pathlib.Path(self.tmp.name)
        os.environ["XDG_CONFIG_HOME"] = str(cfg)
        os.environ["DEMESNE_THEMES"] = str(THEMES / "themes")
        sys.modules.pop("demesne_theme", None)
        import demesne_theme
        self.t = demesne_theme
        self.cfg = cfg

    def tearDown(self):
        self.tmp.cleanup()

    def pick(self, name=None, dark_bg=None):
        if name:
            (self.cfg / "demesne").mkdir(parents=True, exist_ok=True)
            (self.cfg / "demesne/theme").write_text(name + "\n")
        if dark_bg:
            d = self.cfg / "cosmic/com.system76.CosmicTheme.Dark.Builder/v2"
            d.mkdir(parents=True, exist_ok=True)
            (d / "bg_color").write_text(dark_bg)
        self.t._cache.clear()

    def test_three_themes(self):
        self.assertEqual(sorted(self.t.themes()), ["graphite", "milky-way-dawn", "milky-way-night"])

    def test_night_is_unchanged(self):
        self.assertEqual(self.t.current(), "milky-way-night")
        css = ".a { background: #0E1016; color: rgba(44,47,58,0.86); }"
        self.assertEqual(self.t.retint(css), css)
        self.assertEqual(self.t.tint("#08090D"), "#08090D")

    def test_graphite_swaps_greys_and_keeps_blue(self):
        self.pick("graphite")
        self.assertEqual(self.t.current(), "graphite")
        css = ".a { background: #0e1016; color: #8FB0FB; box: rgba(44,47,58,0.86), rgba(255,255,255,0.1); }"
        self.assertEqual(self.t.retint(css),
                         ".a { background: #1F1F1F; color: #8FB0FB; box: rgba(46,46,46,0.86), rgba(255,255,255,0.1); }")
        self.assertEqual(self.t.tint("#08090D", "#E7B96A"), ("#181818", "#E7B96A"))

    def test_dawn_leaves_shell_in_night(self):
        self.pick("milky-way-dawn")
        self.assertEqual(self.t.mapping(), {})

    def test_settings_choice_wins(self):
        # Picked Graphite in Settings > Appearance; the CLI's file still says Night.
        self.pick("milky-way-night", 'Some("#181818FF")')
        self.assertEqual(self.t.current(), "graphite")
        self.pick(None, "Some((red: 0.0941, green: 0.0941, blue: 0.0941, alpha: 1.0))")
        self.assertEqual(self.t.current(), "graphite")
        self.pick(None, 'Some("#08090DFF")')
        self.assertEqual(self.t.current(), "milky-way-night")

    def test_graphite_contrast(self):
        with open(THEMES / "themes/graphite/theme.toml", "rb") as f:
            c = tomllib.load(f)["colors"]

        def lum(h):
            v = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            v = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
            return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]

        def ratio(a, b):
            la, lb = sorted((lum(a), lum(b)), reverse=True)
            return (la + 0.05) / (lb + 0.05)
        for bg in ("background", "surface", "raised"):
            for fg in ("foreground", "secondary", "muted", "accent"):
                self.assertGreaterEqual(ratio(c[fg], c[bg]), 4.5, f"{fg} on {bg}")

    def test_cosmic_bundle_matches_theme(self):
        g = THEMES / "cosmic-graphite"
        self.assertEqual((g / "com.system76.CosmicTheme.Dark/v2/name").read_text(), '"Graphite"')
        self.assertIn("#181818", (g / "com.system76.CosmicTheme.Dark.Builder/v2/bg_color").read_text())
        night = sorted(p.name for p in (THEMES / "cosmic/com.system76.CosmicTheme.Dark/v2").iterdir())
        self.assertEqual(sorted(p.name for p in (g / "com.system76.CosmicTheme.Dark/v2").iterdir()), night)
        accent = (g / "com.system76.CosmicTheme.Dark/v2/accent").read_text()
        self.assertIn("#8FB0FBFF", accent)
        # No blue-tinted grey left in the computed theme (palette aside).
        for f in (g / "com.system76.CosmicTheme.Dark/v2").iterdir():
            if f.name == "palette":
                continue
            for h in re.findall(r"#([0-9A-F]{6})", f.read_text()):
                r, gg, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
                if max(r, gg, b) - min(r, gg, b) <= 12:
                    self.assertTrue(r == gg == b, f"{f.name}: #{h}")


if __name__ == "__main__":
    unittest.main()
