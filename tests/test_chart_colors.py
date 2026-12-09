"""Periksa warna kategori tetap konsisten setelah urutan kondisi berubah."""

from pathlib import Path
import unittest

import pandas as pd

from analyze_healthcare_data import load_clean_data, summarize
from dashboard_charts import (
    CONDITIONS, CONDITION_COLORS, GENDERS, GENDER_COLORS,
    billing_distribution, condition_shares, demographic_comparison,
)


ROOT = Path(__file__).resolve().parents[1]


class ChartColorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frame = load_clean_data(ROOT / "data" / "processed" / "healthcare_clean.csv")

    def test_condition_colors_follow_names_across_filters(self):
        self.assertEqual(set(CONDITION_COLORS), set(CONDITIONS))
        self.assertEqual(len(set(CONDITION_COLORS.values())), len(CONDITIONS))
        all_rows = summarize(self.frame)["conditions"]
        subset = summarize(self.frame, "2023-01", "2023-12", ["Asthma", "Obesity"])["conditions"]
        for rows in (all_rows, subset):
            expected = {CONDITIONS[key]: CONDITION_COLORS[key] for key in rows["medical_condition"]}
            points = condition_shares(rows).data[0]
            distribution = billing_distribution(rows).data
            self.assertEqual(dict(zip(points.y, points.marker.color)), expected)
            self.assertEqual({trace.name: trace.line.color for trace in distribution if trace.type == "box"}, expected)
            self.assertEqual(
                {trace.y[0]: trace.marker.color for trace in distribution if trace.type == "scatter"}, expected
            )

    def test_condition_share_uses_active_total_and_includes_zero_counts(self):
        rows = pd.DataFrame({"medical_condition": ["Asthma", "Diabetes", "Obesity"],
                             "admission_count": [6, 2, 0]})
        chart = condition_shares(rows)
        points = chart.data[0]
        self.assertEqual(points.mode, "markers+text")
        self.assertEqual(list(points.x), [75, 25, 0])
        self.assertEqual(list(points.text), ["75,00%", "25,00%", "0,00%"])
        self.assertEqual(list(points.customdata), ["6", "2", "0"])
        self.assertAlmostEqual(chart.layout.shapes[0].x0, 100 / 3)

    def test_gender_colors_and_patterns_match_on_both_layouts(self):
        rows = summarize(self.frame)["demographics"]
        expected = {GENDERS[key]: color for key, color in GENDER_COLORS.items()}
        self.assertNotEqual(GENDER_COLORS["Female"], GENDER_COLORS["Male"])
        for horizontal in (False, True):
            chart = demographic_comparison(rows, horizontal=horizontal)
            self.assertEqual({trace.name: trace.marker.color for trace in chart.data}, expected)
            self.assertEqual({trace.name: trace.marker.pattern.shape for trace in chart.data}, {
                "Perempuan": "", "Laki-laki": "/",
            })


if __name__ == "__main__":
    unittest.main()
