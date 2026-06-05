"""Tests for the selectable color themes."""

import unittest

from ai_innovations.src.themes import RESET, THEME_NAMES, Theme, get_theme


class ThemeTests(unittest.TestCase):
    def test_known_themes_present(self):
        for name in ("default", "neon", "mono"):
            self.assertIn(name, THEME_NAMES)

    def test_disabled_theme_is_a_noop(self):
        t = get_theme("neon", enabled=False)
        self.assertEqual(t.paint("hello", "alert"), "hello")

    def test_enabled_theme_wraps_with_reset(self):
        t = get_theme("default", enabled=True)
        painted = t.paint("hello", "alert")
        self.assertTrue(painted.startswith("\033["))
        self.assertTrue(painted.endswith(RESET))
        self.assertIn("hello", painted)

    def test_mono_uses_no_color_for_ok(self):
        # mono deliberately leaves color-only roles bare.
        t = get_theme("mono", enabled=True)
        self.assertEqual(t.paint("ok", "ok"), "ok")

    def test_unknown_name_falls_back_to_default(self):
        t = get_theme("does-not-exist", enabled=True)
        self.assertEqual(t.name, "default")

    def test_unknown_role_is_bare(self):
        t = get_theme("default", enabled=True)
        self.assertEqual(t.paint("x", "no-such-role"), "x")

    def test_theme_is_dataclass_instance(self):
        self.assertIsInstance(get_theme("default"), Theme)


if __name__ == "__main__":
    unittest.main()
