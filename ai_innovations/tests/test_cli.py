"""End-to-end smoke tests for the ``aikd`` command line entry point.

These drive the real module the way a user would -- either through the
in-process ``main([...])`` dispatcher (capturing stdout) or by shelling out to
``python -m ai_innovations.src.main`` -- so they exercise argument parsing,
subcommand wiring, exit codes, and the printed/JSON output together. They rely
only on ``--demo`` / explicit answers, so no live host state is touched and the
results are deterministic.
"""

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

from ai_innovations.src.main import build_parser, main

REPO_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)


def run_module(*args):
    """Invoke the CLI as a real subprocess; return (returncode, stdout, stderr)."""
    proc = subprocess.run(
        [sys.executable, "-m", "ai_innovations.src.main", *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    return proc.returncode, proc.stdout, proc.stderr


def run_main(*args):
    """Invoke main([...]) in-process, capturing stdout; return (code, stdout)."""
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = main(list(args))
    return code, buf.getvalue()


class TestParser(unittest.TestCase):
    def test_monitor_defaults(self):
        args = build_parser().parse_args(["monitor"])
        self.assertEqual(args.command, "monitor")
        self.assertEqual(args.samples, 40)
        self.assertEqual(args.threshold, 3.0)

    def test_no_subcommand_parses_to_menu_default(self):
        # With the interactive launcher, no subcommand is allowed and resolves
        # to the menu (or prints help on a non-TTY) rather than erroring out.
        args = build_parser().parse_args([])
        self.assertIsNone(args.command)


class TestMonitorCLI(unittest.TestCase):
    def test_demo_run_in_process(self):
        code, out = run_main(
            "monitor", "--demo", "--samples", "15", "--no-color"
        )
        self.assertEqual(code, 0)
        self.assertIn("AI-Kernel-Driver monitor", out)
        self.assertIn("summary: 15 samples", out)
        # 15 data rows -> indices 0..14 must all be present.
        for i in range(15):
            self.assertIn(f"\n{i:>3}  ", "\n" + out)

    def test_demo_flags_at_least_one_anomaly(self):
        # The seeded synthetic stream plants spikes; the monitor should catch them.
        code, out = run_main(
            "monitor", "--demo", "--samples", "30", "--no-color", "--seed", "7"
        )
        self.assertEqual(code, 0)
        self.assertIn("anomaly window(s) flagged", out)
        self.assertIn("!!", out)

    def test_demo_is_reproducible(self):
        _, a = run_main("monitor", "--demo", "--samples", "20", "--no-color", "--seed", "7")
        _, b = run_main("monitor", "--demo", "--samples", "20", "--no-color", "--seed", "7")
        self.assertEqual(a, b)

    def test_demo_subprocess_exit_zero(self):
        code, out, _ = run_module(
            "monitor", "--demo", "--samples", "15", "--no-color"
        )
        self.assertEqual(code, 0)
        self.assertIn("summary: 15 samples", out)


class TestConsistencyCLI(unittest.TestCase):
    def test_json_output_shape(self):
        code, out = run_main(
            "consistency", "--answer", "Paris", "--answer", "paris", "--json"
        )
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["n"], 2)
        self.assertEqual(payload["unique"], 1)
        self.assertEqual(payload["agreement"], 1.0)
        self.assertEqual(payload["risk"], "low")

    def test_high_risk_disagreement(self):
        code, out = run_main(
            "consistency",
            "--answer", "alpha", "--answer", "beta",
            "--answer", "gamma", "--answer", "delta",
            "--json",
        )
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["risk"], "high")
        self.assertEqual(payload["unique"], 4)

    def test_human_output_when_not_json(self):
        code, out = run_main(
            "consistency", "--answer", "yes", "--answer", "yes", "--no-color"
        )
        self.assertEqual(code, 0)
        self.assertIn("hallucination", out)
        self.assertIn("LOW", out)

    def test_reads_answers_from_file(self):
        with tempfile.NamedTemporaryFile(
            "w", suffix=".txt", delete=False, encoding="utf-8"
        ) as fh:
            fh.write("Paris\nparis\nLondon\n")
            path = fh.name
        try:
            code, out = run_main("consistency", "--file", path, "--json")
        finally:
            os.unlink(path)
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["n"], 3)
        self.assertEqual(payload["unique"], 2)

    def test_missing_answers_returns_error_code(self):
        # No --answer / --file -> usage error exit code 2, message on stderr.
        code, out, err = run_module("consistency")
        self.assertEqual(code, 2)
        self.assertIn("provide answers", err)


if __name__ == "__main__":
    unittest.main()
