"""Tests for the metric-sampling layer (:mod:`ai_innovations.src.monitor`).

Covers the deterministic synthetic stream (the backbone of ``--demo`` mode and
every reproducible test/screenshot), the :class:`MetricSample` container, and
the ``psutil`` availability gate. No live host sampling is exercised here so the
suite is fully deterministic and CI-safe.
"""

import unittest

from ai_innovations.src.monitor import (
    METRIC_NAMES,
    MetricSample,
    psutil_available,
    synthetic_stream,
)


class TestMetricSample(unittest.TestCase):
    def test_as_dict_round_trips_every_metric(self):
        sample = MetricSample(cpu=12.0, memory=34.0, disk=56.0, load=0.75)
        d = sample.as_dict()
        self.assertEqual(set(d), set(METRIC_NAMES))
        self.assertEqual(d["cpu"], 12.0)
        self.assertEqual(d["memory"], 34.0)
        self.assertEqual(d["disk"], 56.0)
        self.assertEqual(d["load"], 0.75)


class TestSyntheticStream(unittest.TestCase):
    def test_yields_requested_count(self):
        samples = list(synthetic_stream(15, seed=7))
        self.assertEqual(len(samples), 15)
        self.assertTrue(all(isinstance(s, MetricSample) for s in samples))

    def test_is_deterministic_for_a_seed(self):
        a = [s.as_dict() for s in synthetic_stream(30, seed=7)]
        b = [s.as_dict() for s in synthetic_stream(30, seed=7)]
        self.assertEqual(a, b)

    def test_different_seeds_diverge(self):
        a = [s.as_dict() for s in synthetic_stream(30, seed=7)]
        b = [s.as_dict() for s in synthetic_stream(30, seed=8)]
        self.assertNotEqual(a, b)

    def test_values_stay_within_physical_bounds(self):
        for s in synthetic_stream(200, seed=3):
            for pct in (s.cpu, s.memory, s.disk):
                self.assertGreaterEqual(pct, 0.0)
                self.assertLessEqual(pct, 100.0)
            self.assertGreaterEqual(s.load, 0.0)

    def test_injects_detectable_spikes_when_long_enough(self):
        # With injection on and enough samples, the max CPU should tower over
        # the ~22 baseline mean, giving the anomaly detector something to catch.
        cpus = [s.cpu for s in synthetic_stream(30, seed=7, inject_anomalies=True)]
        self.assertGreater(max(cpus), 60.0)

    def test_no_spikes_when_injection_disabled(self):
        cpus = [s.cpu for s in synthetic_stream(30, seed=7, inject_anomalies=False)]
        # Baseline is gauss(22, 4); without planted spikes nothing should reach
        # anywhere near the injected 45-60 spike band.
        self.assertLess(max(cpus), 45.0)

    def test_short_stream_has_no_planted_spikes(self):
        # Spikes are only planted for count >= 10; a short stream must stay calm.
        cpus = [s.cpu for s in synthetic_stream(5, seed=7)]
        self.assertLess(max(cpus), 45.0)


class TestPsutilGate(unittest.TestCase):
    def test_psutil_available_returns_bool(self):
        self.assertIsInstance(psutil_available(), bool)


if __name__ == "__main__":
    unittest.main()
