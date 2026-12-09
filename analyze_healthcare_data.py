"""Hitung KPI dan tabel analisis Healthcare untuk dashboard UAS.

Jalankan dari proyek dengan: python analyze_healthcare_data.py
Membutuhkan Pandas. Sumber standar: data/processed/healthcare_clean.csv.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parent
REQUIRED = {
    "admission_date", "admission_month", "age", "gender", "medical_condition",
    "billing_amount", "billing_status", "admission_month_partial",
}
BILLING_FIELDS = (
    "billing_count", "billing_q1", "billing_median", "billing_q3",
    "whisker_low", "whisker_high", "billing_outlier_count",
)


def load_clean_data(path: Path) -> pd.DataFrame:
    """Baca hasil Tahap 2 dan pastikan kolom yang dipakai konsisten."""
    frame = pd.read_csv(path, dtype={"admission_month": str}, float_precision="round_trip")
    missing = REQUIRED - set(frame.columns)
    if missing or frame.empty:
        raise ValueError(f"CSV bersih kosong atau kolom belum sesuai. Kolom kurang: {sorted(missing)}.")

    dates = pd.to_datetime(frame["admission_date"], format="%Y-%m-%d", errors="raise")
    age = pd.to_numeric(frame["age"], errors="raise")
    billing = pd.to_numeric(frame["billing_amount"], errors="raise")
    status = frame["billing_status"]
    eligible = status.eq("eligible")
    partial = frame["admission_month_partial"]
    if dates.isna().any() or not dates.dt.strftime("%Y-%m").eq(frame["admission_month"]).all():
        raise ValueError("Bulan masuk harus cocok dengan tanggal masuk pada setiap catatan.")
    if age.isna().any() or not (age.ge(0) & age.mod(1).eq(0)).all():
        raise ValueError("Usia harus berupa bilangan bulat nonnegatif.")
    if frame[["gender", "medical_condition"]].isna().any().any() or not partial.isin([True, False]).all():
        raise ValueError("Kategori gender, kondisi medis, dan penanda bulan parsial harus terisi.")
    if not status.isin(["eligible", "negative"]).all():
        raise ValueError("Status tagihan harus eligible atau negative.")
    if not billing[eligible].map(lambda value: math.isfinite(value) and value >= 0).all():
        raise ValueError("Tagihan dengan status eligible harus berisi nilai nonnegatif yang valid.")
    if billing[~eligible].notna().any():
        raise ValueError("Nilai tagihan dengan status negative harus kosong pada CSV bersih.")
    if frame.groupby("admission_month")["admission_month_partial"].nunique().gt(1).any():
        raise ValueError("Penanda cakupan sebagian harus konsisten dalam satu bulan.")

    return frame.assign(admission_date=dates, age=age.astype(int), billing_amount=billing)


def billing_stats(values: pd.Series) -> dict:
    """Kuartil linear dan whisker Tukey untuk calon box plot."""
    if values.empty:
        return dict.fromkeys(BILLING_FIELDS) | {"billing_count": 0, "billing_outlier_count": 0}
    q1, median, q3 = values.quantile([0.25, 0.50, 0.75]).tolist()
    limit = 1.5 * (q3 - q1)
    within_fence = values[values.between(q1 - limit, q3 + limit)]
    return {
        "billing_count": len(values), "billing_q1": q1, "billing_median": median, "billing_q3": q3,
        "whisker_low": float(within_fence.min()), "whisker_high": float(within_fence.max()),
        "billing_outlier_count": len(values) - len(within_fence),
    }


def calendar_coverage(frame: pd.DataFrame) -> pd.DataFrame:
    """Count calendar days inside the source window before applying condition filters."""
    first = frame["admission_date"].min().normalize()
    last = frame["admission_date"].max().normalize()
    records = []
    for month in pd.period_range(first, last, freq="M"):
        start = max(first, month.start_time)
        end = min(last, month.end_time.normalize())
        days = (end - start).days + 1
        records.append({
            "admission_month": str(month),
            "coverage_start": start,
            "coverage_end": end,
            "covered_days": days,
            "admission_month_partial": days < month.days_in_month,
        })
    return pd.DataFrame.from_records(records)


def trend_observations(monthly: pd.DataFrame, coverage: pd.DataFrame, *, compare: bool) -> pd.DataFrame:
    keys = ["admission_month"]
    if compare:
        keys.append("medical_condition")
    counts = monthly.groupby(keys, as_index=False, sort=True)["admission_count"].sum()
    trend = counts.merge(coverage, on="admission_month", validate="many_to_one")
    trend["admissions_per_day"] = trend["admission_count"] / trend["covered_days"]
    return trend


def summarize(
    frame: pd.DataFrame,
    start_month: str | None = None,
    end_month: str | None = None,
    conditions: list[str] | None = None,
) -> dict:
    """KPI dan grafik memakai filter bulan masuk inklusif dan kondisi medis yang sama."""
    dataset_start = frame["admission_month"].min()
    dataset_end = frame["admission_month"].max()
    start = pd.Period(start_month or dataset_start, freq="M")
    end = pd.Period(end_month or dataset_end, freq="M")
    if not pd.Period(dataset_start, "M") <= start <= end <= pd.Period(dataset_end, "M"):
        raise ValueError("Rentang bulan harus berada di dalam cakupan data dan berurutan.")

    available_conditions = sorted(frame["medical_condition"].unique())
    selected_conditions = available_conditions if conditions is None else sorted(set(conditions))
    if not set(selected_conditions).issubset(available_conditions):
        raise ValueError("Filter berisi kondisi medis yang tidak ditemukan pada dataset.")

    month_values = pd.period_range(start, end, freq="M").astype(str)
    partial_months = set(frame.loc[frame["admission_month_partial"], "admission_month"])
    columns = ["admission_month", "medical_condition"]
    picked = frame.loc[
        frame["admission_month"].between(str(start), str(end))
        & frame["medical_condition"].isin(selected_conditions)
    ]
    billing = picked["billing_amount"].dropna()
    kpis = {
        "admission_count": len(picked),
        "billing_count": len(billing),
        "billing_total": math.fsum(billing) if not billing.empty else None,
        "billing_median": float(billing.median()) if not billing.empty else None,
        "age_median": float(picked["age"].median()) if len(picked) else None,
        "age_count": int(picked["age"].count()),
        "age_min": int(picked["age"].min()) if len(picked) else None,
        "age_max": int(picked["age"].max()) if len(picked) else None,
        "start_month": str(start),
        "end_month": str(end),
        "conditions": selected_conditions,
    }
    monthly_index = pd.MultiIndex.from_product([month_values, selected_conditions], names=columns)
    monthly = (
        picked.groupby(columns).size().reindex(monthly_index, fill_value=0)
        .rename("admission_count").reset_index()
    )
    monthly["admission_month_partial"] = monthly["admission_month"].isin(partial_months)

    condition_rows = []
    for condition in selected_conditions:
        group = picked.loc[picked["medical_condition"].eq(condition)]
        condition_rows.append({
            "medical_condition": condition,
            "admission_count": len(group),
            **billing_stats(group["billing_amount"].dropna()),
        })
    by_condition = pd.DataFrame(
        condition_rows, columns=["medical_condition", "admission_count", *BILLING_FIELDS]
    ).sort_values(["admission_count", "medical_condition"], ascending=[False, True])

    first_group = int(frame["age"].min()) // 10 * 10
    last_group = int(frame["age"].max()) // 10 * 10
    groups = range(first_group, last_group + 10, 10)
    genders = sorted(frame["gender"].unique())
    group_index = pd.MultiIndex.from_product([groups, genders], names=["age_from", "gender"])
    demographics = (
        picked.assign(age_from=picked["age"] // 10 * 10).groupby(["age_from", "gender"]).size()
        .reindex(group_index, fill_value=0).rename("admission_count").reset_index()
    )
    denominators = demographics.groupby("gender")["admission_count"].transform("sum")
    demographics["share_within_gender_pct"] = demographics["admission_count"] / denominators.where(denominators > 0) * 100
    demographics["age_group"] = demographics["age_from"].map(lambda lower: f"{lower}–{lower+9}")
    demographics = demographics[["age_group", "gender", "admission_count", "share_within_gender_pct"]]

    return {"kpis": kpis, "monthly": monthly, "conditions": by_condition, "demographics": demographics}


def number(value: float, decimals: int = 0) -> str:
    return f"{value:,.{decimals}f}".translate(str.maketrans(",.", ".,"))


def report_text(result: dict, digest: str) -> str:
    kpis = result["kpis"]
    conditions = result["conditions"]
    demographics = result["demographics"]
    monthly = result["monthly"]
    monthly_totals = monthly.groupby(["admission_month", "admission_month_partial"], as_index=False)["admission_count"].sum()
    full = monthly_totals.loc[~monthly_totals["admission_month_partial"]]
    partial = monthly_totals.loc[monthly_totals["admission_month_partial"], "admission_month"].tolist()
    low = full.loc[full["admission_count"].idxmin()]
    high = full.loc[full["admission_count"].idxmax()]
    top_states = conditions.iloc[:2]
    least_bill = conditions.loc[conditions["billing_median"].idxmin()]
    most_bill = conditions.loc[conditions["billing_median"].idxmax()]
    gender_totals = demographics.groupby("gender")["admission_count"].sum()
    age_totals = demographics.groupby("age_group")["admission_count"].sum()

    lines = [
        "# Tahap 3 — Analisis awal Healthcare Dataset",
        "",
        "Data sintetis Kaggle versi 2. Satu baris bersih mewakili satu catatan masuk.",
        "",
        "| KPI tampilan awal | Nilai |",
        "|---|---:|",
        f"| Catatan masuk | {number(kpis['admission_count'])} |",
        f"| Median tagihan | {number(kpis['billing_median'], 2)} satuan dataset |",
        f"| Catatan untuk analisis tagihan | {number(kpis['billing_count'])} |",
        f"| Total nilai tagihan | {number(kpis['billing_total'], 2)} satuan dataset |",
        f"| Median usia | {number(kpis['age_median'], 1)} tahun |",
        "",
        "## Temuan dari seluruh cakupan",
        "",
        f"1. Dalam {len(full)} bulan dengan cakupan kalender penuh, jumlah catatan bulanan berada pada "
        f"rentang {number(low['admission_count'])} ({low['admission_month']}) hingga "
        f"{number(high['admission_count'])} ({high['admission_month']}). "
        f"Bulan parsial ({', '.join(partial)}) tetap tersedia untuk grafik dan diberi penanda.",
        f"2. Dua kondisi dengan catatan terbanyak adalah {top_states.iloc[0]['medical_condition']} "
        f"({number(top_states.iloc[0]['admission_count'])}) dan {top_states.iloc[1]['medical_condition']} "
        f"({number(top_states.iloc[1]['admission_count'])}). "
        f"Selisihnya {number(top_states.iloc[0]['admission_count']-top_states.iloc[1]['admission_count'])} catatan.",
        f"3. Median tagihan per kondisi berkisar dari {number(least_bill['billing_median'], 2)} "
        f"({least_bill['medical_condition']}) hingga {number(most_bill['billing_median'], 2)} "
        f"({most_bill['medical_condition']}) dalam satuan dataset. "
        f"Box plot memakai Q1, median, Q3, dan whisker dalam pagar 1,5 × IQR per kondisi.",
        "4. Jumlah catatan menurut gender adalah "
        + " dan ".join(f"{number(count)} {gender}" for gender, count in gender_totals.items())
        + f". Kelompok umur dengan jumlah terbanyak adalah {age_totals.idxmax()} tahun "
        f"({number(age_totals.max())} catatan).",
        "",
        "## Definisi dan keterbatasan",
        "",
        "- Tabulasi waktu memakai bulan tanggal masuk. Bulan parsial ditampilkan dalam rangkaian waktu dan "
        "dikeluarkan dari perbandingan ekstrem bulanan di atas.",
        "- Jumlah, total nilai, dan median tagihan dihitung dari nilai nonnegatif yang tersedia. "
        "Jumlah tagihan per kondisi ada di `condition_summary.csv`.",
        "- Kelompok umur memakai interval sepuluh tahun. Persentase per kelompok umur menggunakan total "
        "catatan dalam kategori gender yang sama sebagai penyebut.",
        "- Temuan mendeskripsikan distribusi dalam data sintetis ini. Sumber tidak menetapkan mata uang.",
        f"- SHA-256 CSV bersih yang dianalisis — `{digest}`",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Buat angka acuan dan laporan analisis UAS Healthcare.")
    parser.add_argument("--input", type=Path, default=ROOT / "data/processed/healthcare_clean.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "data/analysis")
    args = parser.parse_args()

    try:
        frame = load_clean_data(args.input)
        result = summarize(frame)
        digest = hashlib.sha256(args.input.read_bytes()).hexdigest()
        report = report_text(result, digest)
        args.output.mkdir(parents=True, exist_ok=True)
        for table, filename in [
            ("monthly", "monthly_by_condition.csv"),
            ("conditions", "condition_summary.csv"),
            ("demographics", "demographics.csv"),
        ]:
            result[table].to_csv(args.output / filename, index=False, lineterminator="\n")
        payload = result["kpis"] | {"source_sha256": digest}
        (args.output / "kpis.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
        (args.output / "analysis_report.md").write_text(report, encoding="utf-8", newline="\n")
    except (OSError, ValueError) as exc:
        print(f"GAGAL | {exc}")
        return 1

    print("TAHAP 03 PASS | KPI dan tabel Healthcare")
    print(f"Catatan masuk: {number(payload['admission_count'])} | Tagihan layak: {number(payload['billing_count'])}")
    print(f"Median tagihan: {number(payload['billing_median'], 2)} satuan dataset | Median usia: {number(payload['age_median'], 0)} tahun")
    print(f"Hasil: {args.output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
