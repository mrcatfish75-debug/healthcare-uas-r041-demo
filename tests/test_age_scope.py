"""Regression of filter scope, independent of Streamlit."""
from itertools import combinations
from pathlib import Path
import hashlib
import unittest
import pandas as pd
from analyze_healthcare_data import load_clean_data, summarize

ROOT = Path(__file__).resolve().parents[1]

class FilterScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = ROOT / 'data/processed/healthcare_clean.csv'
        cls.frame = load_clean_data(cls.path)
        cls.conditions = sorted(cls.frame.medical_condition.unique())

    def test_dataset_unchanged(self):
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), '984eb486529ac3ce071273af9b121a56f200dd2e5d9f1df28e0eb966283d5456')

    def test_all_128_filter_scopes(self):
        for start, end in [('2019-05','2024-05'),('2023-01','2023-12')]:
            for n in range(len(self.conditions)+1):
                for choice in combinations(self.conditions,n):
                    with self.subTest(start=start,end=end,choice=choice):
                        f = self.frame
                        picked = f[f.admission_month.between(start,end) & f.medical_condition.isin(choice)]
                        result = summarize(f,start,end,list(choice))
                        k = result['kpis']
                        age = sorted(picked.age.tolist())
                        median = None if not age else (age[(len(age)-1)//2] + age[len(age)//2])/2
                        self.assertEqual(k['age_median'], median)
                        self.assertEqual(k['age_count'],len(age))
                        self.assertEqual(k['age_min'],min(age) if age else None)
                        self.assertEqual(k['age_max'],max(age) if age else None)
                        self.assertEqual(k['admission_count'],len(picked))
                        self.assertEqual(k['billing_count'],int(picked.billing_amount.notna().sum()))
                        self.assertEqual(result['demographics'].admission_count.sum(),len(picked))
                        self.assertEqual(result['monthly'].admission_count.sum(),len(picked))
                        self.assertEqual(result['conditions'].admission_count.sum(),len(picked))

    def test_age_includes_negative_billing_and_preserves_half_year(self):
        fixture = pd.DataFrame({'admission_month':['2024-04']*2,'age':[40,41], 'medical_condition':['Asthma']*2,'gender':['Female','Male'],'admission_month_partial':[False]*2,'billing_amount':[10.0,float('nan')]})
        k = summarize(fixture,conditions=['Asthma'])['kpis']
        self.assertEqual(k['age_median'],40.5)
        self.assertEqual(k['age_count'],2)
        self.assertEqual(k['billing_count'],1)
