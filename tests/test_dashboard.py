"""Cek regresi angka dan alur filter dashboard Streamlit."""

from pathlib import Path
import hashlib
import shutil
import tempfile
import unittest

from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parents[1]


def html(app):
    return "".join(element.proto.body for element in app.get("html"))


def kpis(app):
    values = html(app)
    return tuple(values.split(f'id="kpi-{name}">', 1)[1].split("<", 1)[0]
                 for name in ("admissions", "billing-count", "billing", "age"))


def billing_total(app):
    value = html(app).split('id="kpi-billing-total">', 1)[1]
    if value.startswith('<span class="hc-bill-full">'):
        value = value.removeprefix('<span class="hc-bill-full">')
    return value.split("<", 1)[0]


class DashboardTests(unittest.TestCase):
    def open(self, path=ROOT / "app.py"):
        app = AppTest.from_file(str(path), default_timeout=30).run()
        self.assertFalse(app.exception, [error.value for error in app.exception])
        return app

    def choose(self, app, *conditions):
        # Clear the master selection, then tick the desired conditions in the same menu.
        if app.checkbox(key="conditions_all").value:
            app.checkbox(key="conditions_all").uncheck().run()
        else:
            for item in app.checkbox:
                if (item.key or "").startswith("condition_") and item.value:
                    item.uncheck().run()
        for condition in conditions:
            app.checkbox(key=f"condition_{condition}").check().run()
        self.assertFalse(app.exception)
        return app

    def test_default_snapshot_and_table(self):
        dataset = ROOT / "data" / "processed" / "healthcare_clean.csv"
        self.assertEqual(
            hashlib.sha256(dataset.read_bytes()).hexdigest(),
            "984eb486529ac3ce071273af9b121a56f200dd2e5d9f1df28e0eb966283d5456",
        )
        app = self.open()
        self.assertEqual(kpis(app), ("54.966", "54.860", "25.593,87", "52 tahun"))
        self.assertEqual(billing_total(app), "1.404.121.601,31")
        self.assertEqual(app.radio(key="trend_measure").value, "Catatan per hari")
        self.assertTrue(any("pangsa merata (16,67%)" in item.value for item in app.caption))
        self.assertIn("123 catatan, atau 0,22 poin persentase.", html(app))
        self.assertFalse(app.multiselect)
        self.assertTrue(app.checkbox(key="conditions_all").value)
        self.assertEqual(len(app.checkbox), 7)
        self.assertIn('id="kpi-billing-excluded">106<', html(app))
        self.assertIn("Satu catatan mewakili satu kejadian masuk", html(app))
        self.assertIn("Satu orang dapat tercatat lebih dari sekali", html(app))
        self.assertIn("Median usia saat masuk", html(app))
        self.assertIn("Data sintetis (data buatan untuk analisis)", html(app))
        self.assertIn("Mata uang tidak disebutkan", html(app))
        self.assertIn("Titik menunjukkan nilai tengah", html(app))
        self.assertIn("Cara membaca sebaran tagihan", [el.label for el in app.expander])
        table = next(element.proto.body for element in app.get("html") if 'id="tabel-tagihan"' in element.proto.body)
        self.assertIn("Ujung bawah", table)
        self.assertIn("Ujung atas", table)
        self.assertIn("Pencilan", table)
        self.assertEqual(html(app).count("Tabel lengkap tagihan"), 1)
        self.assertIn("99,81%", html(app))
        self.assertIn("≈1,40 miliar", html(app))
        self.assertIn("7.928 dan 8.263", html(app))
        self.assertIn("gender yang sama", next(
            element.proto.body for element in app.get("html") if 'id="tabel-usia"' in element.proto.body
        ))

    def test_diabetes_2023_then_reset(self):
        app = self.open()
        app.selectbox(key="month_start").set_value("2023-01")
        app.selectbox(key="month_end").set_value("2023-12")
        app.run()
        self.choose(app, "Diabetes")
        self.assertFalse(app.exception)
        self.assertEqual(kpis(app), ("1.838", "1.834", "25.028,04", "51 tahun"))
        self.assertEqual(billing_total(app), "46.377.648,26")
        text = html(app)
        self.assertIn('id="kpi-billing-excluded">4<', text)
        self.assertIn("Diabetes memiliki 1.838 catatan, yaitu 100% dari pilihan aktif.", text)
        self.assertFalse(any("plot-conditions" in chart.proto.id for chart in app.get("plotly_chart")))
        self.assertIn("Pada Diabetes, 50% tagihan tengah", text)
        app.button(key="reset_filters").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(kpis(app), ("54.966", "54.860", "25.593,87", "52 tahun"))
        self.assertEqual(billing_total(app), "1.404.121.601,31")
        self.assertFalse(app.multiselect)
        self.assertTrue(app.checkbox(key="conditions_all").value)

    def test_single_partial_month_and_invalid_range(self):
        app = self.open()
        app.selectbox(key="month_start").set_value("2024-05").run()
        self.assertFalse(app.exception)
        self.assertEqual(kpis(app), ("212", "212", "24.203,12", "53 tahun"))
        self.assertEqual(billing_total(app), "5.398.559,42")
        self.assertIn("212 catatan · 1–7 Mei 2024", html(app))
        app.selectbox(key="month_end").set_value("2024-04").run()
        self.assertFalse(app.exception)
        self.assertTrue(any("Bulan awal harus" in x.value for x in app.warning))
        self.assertEqual(len(app.get("plotly_chart")), 0)

    def test_first_month_filter_and_reset_use_same_period(self):
        app = self.open()
        self.assertEqual(app.selectbox(key="month_end").value, "2024-05")
        app.selectbox(key="month_end").set_value("2019-05").run()
        self.assertFalse(app.exception)
        self.assertIn("Pilihan aktif · Mei 2019 · Semua kondisi (6)", html(app))
        self.assertEqual(kpis(app), ("677", "672", "25.842,35", "50 tahun"))
        self.assertIn("677 catatan · 8–31 Mei 2019", html(app))
        self.assertNotIn("212 catatan · 1–7 Mei 2024", html(app))
        app.button(key="reset_filters").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key="month_end").value, "2024-05")
        self.assertIn("Pilihan aktif · Mei 2019–Mei 2024 · Semua kondisi (6)", html(app))
        self.assertEqual(kpis(app), ("54.966", "54.860", "25.593,87", "52 tahun"))

    def test_asthma_bill_count_and_total_follow_condition_and_period(self):
        app = self.open()
        self.choose(app, "Asthma")
        self.assertFalse(app.exception)
        self.assertIn("Pilihan aktif · Mei 2019–Mei 2024 · Asma", html(app))
        self.assertEqual(kpis(app), ("9.095", "9.077", "25.684,41", "52 tahun"))
        self.assertEqual(billing_total(app), "233.146.239,82")
        self.assertIn('id="kpi-billing-excluded">18<', html(app))
        app.selectbox(key="month_start").set_value("2023-01")
        app.selectbox(key="month_end").set_value("2023-12").run()
        self.assertFalse(app.exception)
        self.assertIn("Pilihan aktif · Jan 2023–Des 2023 · Asma", html(app))
        self.assertEqual(kpis(app), ("1.782", "1.778", "25.564,37", "51 tahun"))
        self.assertEqual(billing_total(app), "44.881.052,06")
        self.assertIn('id="kpi-billing-excluded">4<', html(app))

    def test_age_basis_and_master_toggle(self):
        app = self.open()
        self.choose(app, "Arthritis")
        self.assertEqual(kpis(app)[-1], "51 tahun")
        self.assertIn("Dihitung dari 9.218 catatan pada pilihan aktif.", html(app))
        self.assertFalse(app.checkbox(key="conditions_all").value)
        app.checkbox(key="conditions_all").check().run()
        self.assertTrue(all(box.value for box in app.checkbox))
        self.assertEqual(kpis(app)[-1], "52 tahun")
        self.assertIn("Dihitung dari 54.966 catatan pada pilihan aktif.", html(app))
        app.checkbox(key="condition_Asthma").uncheck().run()
        self.assertFalse(app.checkbox(key="conditions_all").value)
        self.assertEqual(kpis(app)[0], "45.871")
        app.checkbox(key="condition_Asthma").check().run()
        self.assertTrue(app.checkbox(key="conditions_all").value)
        self.assertEqual(kpis(app)[0], "54.966")

    def test_comparison_modes_and_reset(self):
        app = self.open()
        app.selectbox(key="month_start").set_value("2023-01")
        app.selectbox(key="month_end").set_value("2023-12").run()
        self.choose(app, "Asthma", "Diabetes")
        self.assertEqual(app.radio(key="trend_mode").value, "Total pilihan")
        self.assertTrue(any("pangsa merata (50,00%)" in item.value for item in app.caption))
        self.assertEqual(kpis(app)[:2], ("3.620", "3.612"))
        app.radio(key="trend_mode").set_value("Bandingkan kondisi").run()
        self.assertFalse(app.exception)
        self.assertIn("Asma 6 bulan · Diabetes 6 bulan", html(app))
        self.assertIn("25.564,37", html(app))
        self.assertIn("25.028,04", html(app))
        self.assertIn("0 pencilan terdeteksi", html(app))
        app.radio(key="trend_measure").set_value("Jumlah catatan").run()
        self.assertEqual(kpis(app)[:2], ("3.620", "3.612"))
        self.assertIn("Asma 6 bulan · Diabetes 6 bulan", html(app))
        app.radio(key="demography_measure").set_value("Persentase dalam gender").run()
        self.assertFalse(app.exception)
        self.assertTrue(any("sebagai penyebut" in item.value for item in app.caption))
        app.checkbox(key="condition_Cancer").check().run()
        self.assertEqual(app.radio(key="trend_mode").value, "Bandingkan kondisi")
        app.checkbox(key="condition_Arthritis").check().run()
        self.assertNotIn("trend_mode", [radio.key for radio in app.radio])
        app.button(key="reset_filters").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.radio(key="trend_measure").value, "Catatan per hari")
        self.assertEqual(app.radio(key="demography_measure").value, "Jumlah catatan")
        self.assertEqual(kpis(app)[:2], ("54.966", "54.860"))

    def test_partial_rate_uses_full_dataset_coverage(self):
        app = self.open()
        app.selectbox(key="month_start").set_value("2024-05").run()
        self.assertFalse(app.exception)
        self.assertIn("7 hari · 30,29 catatan per hari", html(app))
        self.assertEqual(kpis(app)[:2], ("212", "212"))

    def test_monthly_insight_includes_tied_minimums(self):
        app = self.open()
        app.selectbox(key="month_start").set_value("2020-01")
        app.selectbox(key="month_end").set_value("2020-12")
        app.run()
        self.choose(app, "Arthritis")
        app.radio(key="trend_measure").set_value("Jumlah catatan").run()
        self.assertFalse(app.exception)
        self.assertEqual(kpis(app), ("1.871", "1.868", "24.597,41", "50 tahun"))
        note = next(node.proto.body for node in app.get("html") if node.proto.body.startswith(
            '<p class="hc-insight hc-insight-primary">'
        ))
        self.assertIn("Sep 2020 dan Okt 2020 (masing-masing 144)", note)
        self.assertIn("Jul 2020 (179)", note)

    def test_empty_then_multiple_conditions_and_reset(self):
        app = self.open()
        app.checkbox(key="conditions_all").uncheck().run()
        self.assertFalse(app.exception)
        self.assertEqual(kpis(app), ("0", "0", "—", "—"))
        self.assertEqual(billing_total(app), "—")
        self.assertTrue(any("Belum ada kondisi medis yang dipilih" in x.value for x in app.info))
        self.assertEqual(len(app.get("plotly_chart")), 0)
        app.checkbox(key="condition_Diabetes").check().run()
        app.checkbox(key="condition_Asthma").check().run()
        self.assertFalse(app.exception)
        self.assertIn("Asma, Diabetes", html(app))
        self.assertEqual(kpis(app)[:2], ("18.311", "18.274"))
        self.assertEqual(billing_total(app), "469.640.899,25")
        self.assertEqual(len(app.get("plotly_chart")), 6)
        app.button(key="reset_filters").click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.multiselect)
        self.assertEqual(kpis(app)[:2], ("54.966", "54.860"))

    def test_selected_condition_without_records(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = Path(temp)
            shutil.copyfile(ROOT / "app.py", fixture / "app.py")
            shutil.copytree(ROOT / "assets", fixture / "assets")
            processed = fixture / "data" / "processed"
            processed.mkdir(parents=True)
            (processed / "healthcare_clean.csv").write_text(
                "admission_date,admission_month,age,gender,medical_condition,"
                "billing_amount,billing_status,admission_month_partial\n"
                "2024-04-22,2024-04,44,Female,Asthma,10,eligible,false\n"
                "2024-05-03,2024-05,48,Female,Diabetes,20,eligible,true\n",
                encoding="utf-8",
            )
            app = self.open(fixture / "app.py")
            self.choose(app, "Diabetes")
            app.selectbox(key="month_end").set_value("2024-04").run()
            self.assertFalse(app.exception)
            self.assertEqual(kpis(app), ("0", "0", "—", "—"))
            self.assertTrue(any("Tidak ada catatan untuk kondisi dan rentang bulan" in x.value for x in app.info))
            self.assertFalse(any("Belum ada kondisi" in x.value for x in app.info))

    def test_records_without_eligible_billing(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = Path(temp)
            shutil.copyfile(ROOT / "app.py", fixture / "app.py")
            shutil.copytree(ROOT / "assets", fixture / "assets")
            processed = fixture / "data" / "processed"
            processed.mkdir(parents=True)
            (processed / "healthcare_clean.csv").write_text(
                "admission_date,admission_month,age,gender,medical_condition,"
                "billing_amount,billing_status,admission_month_partial\n"
                "2024-05-03,2024-05,48,Female,Diabetes,,negative,true\n",
                encoding="utf-8",
            )
            app = self.open(fixture / "app.py")
            self.assertEqual(kpis(app), ("1", "0", "—", "48 tahun"))
            self.assertEqual(billing_total(app), "—")
            self.assertTrue(any("Belum ada tagihan yang memenuhi syarat" in x.value for x in app.info))
            self.assertEqual(len(app.get("plotly_chart")), 4)


if __name__ == "__main__":
    unittest.main()
