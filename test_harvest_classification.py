import unittest

import pandas as pd

from harvest_classification import calculate_trailing_yield_baselines, classify_yield


class HarvestClassificationTests(unittest.TestCase):
    def test_baselines_use_only_the_previous_calendar_years_per_province(self):
        data = pd.DataFrame({
            "Name": ["A"] * 4 + ["B"] * 4,
            "nam": [1995, 1996, 1997, 1998] * 2,
            "nang_suat": [4, 5, 6, 10, 10, 20, 30, 40],
        })

        baselines = calculate_trailing_yield_baselines(data, window_years=2)

        self.assertEqual(baselines["A"][1995], (None, 0))
        self.assertEqual(baselines["A"][1996], (4.0, 1))
        self.assertEqual(baselines["A"][1997], (4.5, 2))
        self.assertEqual(baselines["A"][1998], (5.5, 2))
        self.assertEqual(baselines["B"][1998], (25.0, 2))

    def test_missing_values_do_not_extend_the_calendar_window(self):
        data = pd.DataFrame({
            "Name": ["A"] * 4,
            "nam": [1995, 1996, 1997, 1998],
            "nang_suat": [4, None, 6, 10],
        })

        baselines = calculate_trailing_yield_baselines(data, window_years=2)

        self.assertEqual(baselines["A"][1998], (6.0, 1))

    def test_classification_uses_strict_ten_percent_bands(self):
        baseline = 5.0

        self.assertEqual(classify_yield(4.49, baseline), "poor")
        self.assertEqual(classify_yield(4.5, baseline), "average")
        self.assertEqual(classify_yield(5.5, baseline), "average")
        self.assertEqual(classify_yield(5.51, baseline), "bountiful")
        self.assertIsNone(classify_yield(None, baseline))
        self.assertIsNone(classify_yield(5.0, None))


if __name__ == "__main__":
    unittest.main()
