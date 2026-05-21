import unittest

from ai_innovations.src.forecast import (
    DEFAULT_BREACH,
    ForecastResult,
    forecast_metric,
    forecast_stream,
    linregress,
    trending_stream,
)
from ai_innovations.src.monitor import METRIC_NAMES, MetricSample


class TestLinregress(unittest.TestCase):
    def test_perfect_line(self):
        slope, intercept, r2 = linregress([0.0, 2.0, 4.0, 6.0])
        self.assertAlmostEqual(slope, 2.0)
        self.assertAlmostEqual(intercept, 0.0)
        self.assertAlmostEqual(r2, 1.0)

    def test_flat_series_is_perfect_fit_zero_slope(self):
        slope, intercept, r2 = linregress([5.0, 5.0, 5.0])
        self.assertEqual(slope, 0.0)
        self.assertAlmostEqual(intercept, 5.0)
        self.assertEqual(r2, 1.0)

    def test_single_point(self):
        slope, intercept, r2 = linregress([9.0])
        self.assertEqual(slope, 0.0)
        self.assertEqual(intercept, 9.0)
        self.assertEqual(r2, 0.0)

    def test_r2_clamped_unit_range(self):
        _, _, r2 = linregress([1.0, 0.0, 3.0, 1.0, 5.0])
        self.assertGreaterEqual(r2, 0.0)
        self.assertLessEqual(r2, 1.0)


class TestForecastMetric(unittest.TestCase):
    def test_rising_series_predicts_breach(self):
        values = [float(v) for v in range(50, 90, 4)]  # clean ramp 50..86
        r = forecast_metric(values, threshold=90.0, horizon=10, metric="cpu")
        self.assertEqual(r.trend, "rising")
        self.assertGreater(r.slope, 0)
        self.assertIsNotNone(r.eta_breach)
        self.assertTrue(r.will_breach)
        self.assertGreater(r.projected, values[-1])

    def test_flat_series_never_breaches(self):
        values = [60.0] * 12
        r = forecast_metric(values, threshold=90.0, horizon=10, metric="mem")
        self.assertEqual(r.trend, "flat")
        self.assertIsNone(r.eta_breach)
        self.assertFalse(r.will_breach)

    def test_noisy_series_is_uncertain_no_eta(self):
        values = [50.0, 51.0, 49.0, 52.0, 48.0, 51.0, 49.5, 50.5]
        r = forecast_metric(values, threshold=90.0, horizon=10, min_r2=0.5)
        self.assertEqual(r.trend, "uncertain")
        self.assertIsNone(r.eta_breach)

    def test_already_over_threshold_is_breached_now(self):
        values = [80.0, 85.0, 92.0]
        r = forecast_metric(values, threshold=90.0, horizon=10)
        self.assertEqual(r.eta_breach, 0.0)
        self.assertTrue(r.will_breach)

    def test_falling_series_away_from_threshold_no_breach(self):
        values = [80.0, 70.0, 60.0, 50.0, 40.0]
        r = forecast_metric(values, threshold=90.0, horizon=10)
        self.assertEqual(r.trend, "falling")
        self.assertIsNone(r.eta_breach)
        self.assertFalse(r.will_breach)

    def test_breach_beyond_horizon_not_imminent(self):
        # Rising slowly: will cross eventually but not within a tiny horizon.
        values = [float(v) for v in range(50, 60)]  # slope 1/sample, at 59
        r = forecast_metric(values, threshold=90.0, horizon=3)
        self.assertEqual(r.trend, "rising")
        self.assertIsNotNone(r.eta_breach)
        self.assertGreater(r.eta_breach, 3)
        self.assertFalse(r.will_breach)

    def test_empty_values_raises(self):
        with self.assertRaises(ValueError):
            forecast_metric([], threshold=90.0)


class TestForecastStream(unittest.TestCase):
    def _samples(self, series):
        return [MetricSample(cpu=c, memory=m, disk=d, load=l) for c, m, d, l in series]

    def test_covers_every_metric(self):
        samples = self._samples([(30, 60, 70, 2), (50, 60, 75, 2), (70, 60, 80, 2)])
        out = forecast_stream(samples)
        self.assertEqual(set(out), set(METRIC_NAMES))
        for r in out.values():
            self.assertIsInstance(r, ForecastResult)

    def test_window_limits_the_fit(self):
        # First half falling, second half rising; a small window sees only rising.
        series = [(v, 60, 70, 2) for v in [90, 80, 70, 60, 50, 60, 70, 80, 90]]
        samples = self._samples(series)
        full = forecast_stream(samples, window=0)["cpu"]
        recent = forecast_stream(samples, window=4)["cpu"]
        self.assertGreater(recent.slope, full.slope)

    def test_threshold_override_applies(self):
        samples = self._samples([(70, 60, 70, 2), (75, 60, 70, 2), (80, 60, 70, 2)])
        strict = forecast_stream(samples, thresholds={"cpu": 82.0}, horizon=10)["cpu"]
        loose = forecast_stream(samples, thresholds={"cpu": 200.0}, horizon=10)["cpu"]
        self.assertTrue(strict.will_breach)
        self.assertFalse(loose.will_breach)

    def test_empty_samples_raises(self):
        with self.assertRaises(ValueError):
            forecast_stream([])


class TestTrendingStream(unittest.TestCase):
    def test_deterministic_for_seed(self):
        a = trending_stream(20, seed=3)
        b = trending_stream(20, seed=3)
        self.assertEqual([s.as_dict() for s in a], [s.as_dict() for s in b])

    def test_cpu_actually_ramps(self):
        samples = trending_stream(40, seed=7)
        out = forecast_stream(samples, horizon=15)
        self.assertEqual(out["cpu"].trend, "rising")
        self.assertGreater(out["cpu"].r2, 0.5)

    def test_defaults_present_for_all_metrics(self):
        for name in METRIC_NAMES:
            self.assertIn(name, DEFAULT_BREACH)


if __name__ == "__main__":
    unittest.main()
