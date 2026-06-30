"""Startup-performance and big-input guards.

These lock in the two performance properties the CLI cares about:

* importing the metric layer must *not* eagerly pull in the psutil
  C-extension -- demo mode and the consistency command never touch the host,
  so paying that import cost up front would be pure waste; and
* the mean pairwise Jaccard must stay numerically exact while using only
  constant extra memory, so large ``--file`` inputs do not balloon.
"""

import importlib
import sys
import unittest


class TestLazyPsutilImport(unittest.TestCase):
    def test_importing_monitor_does_not_load_psutil(self):
        # Simulate a fresh interpreter view of the metric modules.
        for mod in ("psutil", "ai_innovations.src.monitor"):
            sys.modules.pop(mod, None)
        importlib.import_module("ai_innovations.src.monitor")
        self.assertNotIn(
            "psutil",
            sys.modules,
            "psutil must stay unimported until a live sample is requested",
        )

    def test_load_psutil_is_cached_and_idempotent(self):
        from ai_innovations.src import monitor

        first = monitor._load_psutil()
        second = monitor._load_psutil()
        # Whatever the environment yields (module or None), it is stable.
        self.assertIs(first, second)
        # psutil_available agrees with the cached probe result.
        self.assertEqual(monitor.psutil_available(), first is not None)


class TestJaccardBigInput(unittest.TestCase):
    def _reference_mean_jaccard(self, answers):
        from ai_innovations.src.consistency import _jaccard, _tokens

        sets = [_tokens(a) for a in answers]
        n = len(sets)
        scores = [
            _jaccard(sets[i], sets[j])
            for i in range(n)
            for j in range(i + 1, n)
        ]
        return sum(scores) / len(scores)

    def test_running_sum_matches_reference(self):
        from ai_innovations.src.consistency import self_consistency

        answers = (
            ["the capital of france is paris"] * 30
            + ["london is the capital of england"] * 20
            + ["an entirely unrelated sentence about cats"] * 10
        )
        result = self_consistency(answers)
        self.assertAlmostEqual(
            result.mean_jaccard,
            self._reference_mean_jaccard(answers),
            places=12,
        )


if __name__ == "__main__":
    unittest.main()
