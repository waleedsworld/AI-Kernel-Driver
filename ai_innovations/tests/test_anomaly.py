import unittest

from ai_innovations.src.anomaly import RollingAnomalyDetector


class TestRollingAnomalyDetector(unittest.TestCase):
    def test_warmup_never_flags(self):
        det = RollingAnomalyDetector(window=10, threshold=3.0, min_samples=8)
        # First min_samples-1 updates are always in warmup.
        for _ in range(7):
            res = det.update(1000.0)
            self.assertTrue(res.warming_up)
            self.assertFalse(res.is_anomaly)

    def test_steady_stream_is_not_anomalous(self):
        det = RollingAnomalyDetector(window=20, threshold=3.0, min_samples=8)
        flagged = 0
        for _ in range(50):
            # small deterministic jitter around 50
            det_val = 50.0 + (0.1 if _ % 2 else -0.1)
            if det.update(det_val).is_anomaly:
                flagged += 1
        self.assertEqual(flagged, 0)

    def test_spike_is_flagged(self):
        det = RollingAnomalyDetector(window=20, threshold=3.0, min_samples=8)
        for _ in range(20):
            det.update(50.0 + (0.1 if _ % 2 else -0.1))
        res = det.update(500.0)
        self.assertTrue(res.is_anomaly)
        self.assertGreater(abs(res.zscore), 3.0)

    def test_zero_variance_never_divides_by_zero(self):
        det = RollingAnomalyDetector(window=10, threshold=3.0, min_samples=4)
        for _ in range(10):
            res = det.update(42.0)
        self.assertEqual(res.zscore, 0.0)
        self.assertFalse(res.is_anomaly)

    def test_window_bounds_history(self):
        det = RollingAnomalyDetector(window=5, threshold=3.0, min_samples=2)
        for i in range(100):
            det.update(float(i))
        self.assertEqual(len(det), 5)

    def test_invalid_params(self):
        with self.assertRaises(ValueError):
            RollingAnomalyDetector(window=1)
        with self.assertRaises(ValueError):
            RollingAnomalyDetector(threshold=0)
        with self.assertRaises(ValueError):
            RollingAnomalyDetector(min_samples=1)


if __name__ == "__main__":
    unittest.main()
