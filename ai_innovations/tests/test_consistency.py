import unittest

from ai_innovations.src.consistency import normalize, self_consistency


class TestConsistency(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize("  Hello, World!! "), "hello world")

    def test_unanimous_is_low_risk(self):
        res = self_consistency(["Paris", "paris", "PARIS."])
        self.assertEqual(res.agreement, 1.0)
        self.assertEqual(res.unique, 1)
        self.assertEqual(res.entropy, 0.0)
        self.assertEqual(res.risk, "low")

    def test_total_disagreement_is_high_risk(self):
        res = self_consistency(["alpha", "beta", "gamma", "delta"])
        self.assertEqual(res.unique, 4)
        self.assertAlmostEqual(res.agreement, 0.25)
        self.assertEqual(res.risk, "high")
        self.assertGreater(res.entropy, 0.9)

    def test_majority_answer_is_readable(self):
        res = self_consistency(["The capital is Paris", "the capital is paris", "London"])
        self.assertIn("Paris", res.majority_answer)
        self.assertAlmostEqual(res.agreement, 2 / 3)

    def test_jaccard_catches_paraphrase(self):
        # Same tokens, different order/case -> high overlap.
        res = self_consistency(["fast red fox", "red fox fast"])
        self.assertGreater(res.mean_jaccard, 0.9)

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            self_consistency([])
        with self.assertRaises(ValueError):
            self_consistency(["   ", ""])


if __name__ == "__main__":
    unittest.main()
