import unittest

from ai_innovations.src.sparkline import (
    build_series_chart,
    sparkline,
)


class TestSparkline(unittest.TestCase):
    def test_empty_is_empty(self):
        self.assertEqual(sparkline([]), "")

    def test_length_matches_input(self):
        self.assertEqual(len(sparkline([1, 2, 3, 4, 5])), 5)

    def test_ascending_uses_full_range(self):
        spark = sparkline([0, 1, 2, 3, 4, 5, 6, 7])
        # Lowest value maps to the lowest block, highest to the tallest.
        self.assertEqual(spark[0], "▁")
        self.assertEqual(spark[-1], "█")

    def test_flat_series_is_mid_height(self):
        spark = sparkline([5, 5, 5, 5])
        self.assertEqual(len(spark), 4)
        self.assertEqual(len(set(spark)), 1)  # all identical
        self.assertNotEqual(spark[0], "▁")  # not pinned to the floor

    def test_ascii_mode_avoids_unicode_blocks(self):
        spark = sparkline([0, 4, 8], ascii_only=True)
        self.assertTrue(all(ch.isascii() for ch in spark))
        self.assertEqual(len(spark), 3)


class TestSeriesChart(unittest.TestCase):
    def test_stats_are_correct(self):
        chart = build_series_chart("cpu", [10.0, 20.0, 30.0])
        self.assertEqual(chart.name, "cpu")
        self.assertEqual(chart.minimum, 10.0)
        self.assertEqual(chart.maximum, 30.0)
        self.assertEqual(chart.mean, 20.0)
        self.assertEqual(chart.last, 30.0)
        self.assertEqual(chart.anomalies, 0)

    def test_anomaly_flags_are_counted(self):
        chart = build_series_chart(
            "load", [1, 2, 99], anomaly_flags=[False, False, True]
        )
        self.assertEqual(chart.anomalies, 1)

    def test_format_line_includes_spark_and_stats(self):
        chart = build_series_chart("mem", [50.0, 60.0, 70.0])
        line = chart.format_line(unit="%")
        self.assertIn("mem", line)
        self.assertIn(chart.spark, line)
        self.assertIn("min 50.0%", line)
        self.assertIn("max 70.0%", line)

    def test_empty_values_produce_zeroed_chart(self):
        chart = build_series_chart("disk", [])
        self.assertEqual(chart.spark, "")
        self.assertEqual(chart.anomalies, 0)


if __name__ == "__main__":
    unittest.main()
