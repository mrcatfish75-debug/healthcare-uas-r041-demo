"""Periksa ukuran R04 dengan hitungan dari baris CSV dan kalender."""

import csv
from collections import Counter
from pathlib import Path
import unittest

from analyze_healthcare_data import calendar_coverage, load_clean_data, summarize, trend_observations
from dashboard_charts import CONDITION_COLORS, demographic_comparison, monthly_trend


class R04Measurements(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = Path(__file__).resolve().parents[1] / "data/processed/healthcare_clean.csv"
        cls.frame = load_clean_data(source)
        cls.coverage = calendar_coverage(cls.frame)
        with source.open(encoding="utf-8", newline="") as file:
            cls.csv_rows = list(csv.DictReader(file))

    def test_calendar_covers_partial_edges_and_leap_day(self):
        months = self.coverage.set_index("admission_month")
        expected = {"2019-05": 24, "2020-02": 29, "2022-02": 28, "2024-02": 29, "2024-05": 7}
        self.assertEqual(sum(months["admission_month_partial"]), 2)
        for month, days in expected.items():
            with self.subTest(month=month):
                self.assertEqual(months.loc[month, "covered_days"], days)
        self.assertEqual(str(months.loc["2019-05", "coverage_start"].date()), "2019-05-08")
        self.assertEqual(str(months.loc["2024-05", "coverage_end"].date()), "2024-05-07")
        partial = summarize(self.frame, "2024-05", "2024-05", ["Asthma"])
        trend = trend_observations(partial["monthly"], self.coverage, compare=False)
        raw_count = sum(row["admission_month"] == "2024-05" and row["medical_condition"] == "Asthma"
                        for row in self.csv_rows)
        self.assertAlmostEqual(trend.iloc[0]["admissions_per_day"], raw_count / 7)
        self.assertEqual(monthly_trend(trend, per_day=True).data[1].marker.symbol, "circle-open")

    def test_comparison_traces_and_aggregate_reconcile(self):
        conditions = ["Asthma", "Diabetes"]
        result = summarize(self.frame, "2023-01", "2023-12", conditions)
        trend = trend_observations(result["monthly"], self.coverage, compare=True)
        totals = trend_observations(result["monthly"], self.coverage, compare=False)
        grouped = trend.groupby("admission_month")["admission_count"].sum()
        self.assertEqual(grouped.tolist(), totals["admission_count"].tolist())
        counts = {
            condition: sum(row["admission_month"] == "2023-11" and row["medical_condition"] == condition
                           for row in self.csv_rows)
            for condition in conditions
        }
        self.assertEqual(counts, {"Asthma": 119, "Diabetes": 164})
        chart = monthly_trend(trend, per_day=False)
        self.assertEqual([trace.line.color for trace in chart.data], [CONDITION_COLORS[key] for key in conditions])
        self.assertEqual(len({trace.line.dash for trace in chart.data}), 2)
        self.assertEqual([trace.y[10] for trace in chart.data], list(counts.values()))
        rates = monthly_trend(trend, per_day=True)
        for trace, count in zip(rates.data, counts.values()):
            self.assertAlmostEqual(trace.y[10], count / 30)

    def test_demography_uses_each_gender_denominator(self):
        scoped = [row for row in self.csv_rows if row["admission_month"].startswith("2023")
                  and row["medical_condition"] == "Diabetes"]
        gender_totals = Counter(row["gender"] for row in scoped)
        group_totals = Counter((row["gender"], int(row["age"]) // 10 * 10) for row in scoped)
        result = summarize(self.frame, "2023-01", "2023-12", ["Diabetes"])
        for row in result["demographics"].itertuples():
            lower = int(row.age_group.split("–")[0])
            expected = group_totals[row.gender, lower] / gender_totals[row.gender] * 100
            self.assertAlmostEqual(row.share_within_gender_pct, expected)
        for horizontal in (False, True):
            chart = demographic_comparison(result["demographics"], horizontal=horizontal, percent=True)
            for trace in chart.data:
                self.assertAlmostEqual(sum(trace.x if horizontal else trace.y), 100)
            axis = chart.layout.xaxis if horizontal else chart.layout.yaxis
            self.assertEqual(axis.ticksuffix, "%")


if __name__ == "__main__":
    unittest.main()
