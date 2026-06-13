import io
import os
import unittest
from unittest import mock

from ai_innovations.src.terminal import rule, should_colorize, terminal_width


class _FakeStream:
    def __init__(self, tty: bool):
        self._tty = tty

    def isatty(self) -> bool:
        return self._tty


class TestShouldColorize(unittest.TestCase):
    def setUp(self):
        # Start each test from a clean color-related environment.
        self._saved = {k: os.environ.pop(k, None) for k in ("NO_COLOR", "FORCE_COLOR")}

    def tearDown(self):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_tty_gets_color(self):
        self.assertTrue(should_colorize(_FakeStream(True)))

    def test_non_tty_no_color(self):
        self.assertFalse(should_colorize(_FakeStream(False)))

    def test_no_color_flag_wins(self):
        self.assertFalse(should_colorize(_FakeStream(True), no_color_flag=True))

    def test_no_color_env_wins(self):
        os.environ["NO_COLOR"] = "1"
        self.assertFalse(should_colorize(_FakeStream(True)))

    def test_force_color_over_pipe(self):
        os.environ["FORCE_COLOR"] = "1"
        self.assertTrue(should_colorize(_FakeStream(False)))

    def test_no_color_beats_force_color(self):
        os.environ["NO_COLOR"] = "1"
        os.environ["FORCE_COLOR"] = "1"
        self.assertFalse(should_colorize(_FakeStream(True)))

    def test_closed_stream_does_not_raise(self):
        stream = io.StringIO()
        stream.close()
        self.assertFalse(should_colorize(stream))


class TestTerminalWidth(unittest.TestCase):
    def test_returns_default_without_tty(self):
        # In CI/pipes there is no terminal; a sane default must come back.
        with mock.patch("os.get_terminal_size", side_effect=OSError):
            self.assertGreaterEqual(terminal_width(default=80), 20)

    def test_rule_never_overflows_narrow(self):
        self.assertLessEqual(len(rule(width=10)), 10)

    def test_rule_capped_on_wide(self):
        self.assertEqual(len(rule(width=500, cap=48)), 48)

    def test_rule_always_at_least_one_char(self):
        self.assertGreaterEqual(len(rule(width=0)), 1)


if __name__ == "__main__":
    unittest.main()
