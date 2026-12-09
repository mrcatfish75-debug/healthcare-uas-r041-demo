"""Dashboard UAS Healthcare. Jalankan dengan python -m streamlit run app.py."""

from __future__ import annotations

import logging
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

from analyze_healthcare_data import calendar_coverage, load_clean_data, number, summarize, trend_observations
from dashboard_charts import (
    ACCENT, CONDITIONS, GENDERS, GENDER_COLORS, PLOT_CONFIG, billing_distribution, condition_shares,
    demographic_comparison, month_label, monthly_trend,
)


ROOT = Path(__file__).resolve().parent
SOURCE = "https://www.kaggle.com/datasets/prasad22/healthcare-dataset/data"
CSV = ROOT / "data" / "processed" / "healthcare_clean.csv"
LOGGER = logging.getLogger(__name__)
PAGE_TITLE = "Penerimaan Pasien di Rumah Sakit"
DEFAULT_TREND_MEASURE = "Catatan per hari"

st.set_page_config(page_title=f"{PAGE_TITLE} · R04.1 Final", layout="wide")


@st.cache_data(show_spinner=False)
def read_data(path: str, modified_at: int, size: int) -> pd.DataFrame:
    # File attributes are cache inputs so replacing the CSV refreshes the view.
    return load_clean_data(Path(path))


def condition_label(value: str) -> str:
    return CONDITIONS.get(value, value)


def render_update_status(start: str, end: str, conditions: list[str], chosen: list[str]) -> None:
    # Hide results while controls and the rendered scope disagree.
    choices = {"month_start": f"Selected {month_label(start)}. Bulan awal",
               "month_end": f"Selected {month_label(end)}. Bulan akhir"}
    mismatches = []
    for key, label in choices.items():
        escaped_label = "".join(f"\\{ord(character):x} " for character in label)
        mismatches.append(f'.st-key-{key} input[role="combobox"][aria-label]:not([aria-label="{escaped_label}"])')
    for condition in conditions:
        state = ':not(:checked)' if condition in chosen else ':checked'
        mismatches.append(f'.st-key-condition_{condition} input[type="checkbox"]{state}')
    all_state = ':not(:checked)' if len(chosen) == len(conditions) else ':checked'
    mismatches.append(f'.st-key-conditions_all input[type="checkbox"]{all_state}')
    updating = f'body:has({", ".join(mismatches)})'
    with st.container(key="hc-update"):
        st.html(f"""
            <style>
              {updating} .st-key-hc-update {{ display: flex; }}
              {updating} .st-key-hc-results {{ visibility: hidden; }}
            </style>
            <p class="hc-update" role="status" aria-live="polite">Sedang memperbarui hasil…</p>
        """)


def show_number(value, decimals: int = 0) -> str:
    return "—" if pd.isna(value) else number(value, decimals)


def age_range_note(kpis: dict) -> str:
    if not kpis["age_count"]:
        return "Belum ada usia untuk dihitung."
    return f"Rentang usia: {number(kpis['age_min'])}–{number(kpis['age_max'])} tahun."


def render_kpis(kpis: dict) -> None:
    admission_count = kpis["admission_count"]
    billing_count = kpis["billing_count"]
    excluded_count = admission_count - billing_count
    age = kpis["age_median"]
    age_text = show_number(age, 1 if age is not None and age % 1 else 0)
    total = kpis["billing_total"]
    exact = show_number(total, 2)
    compact = ""
    if total is not None:
        for scale, label in ((1_000_000_000, "miliar"), (1_000_000, "juta")):
            if total >= scale:
                compact = f"≈{number(total / scale, 2)} {label}"
                break
    responsive_total = (
        f'<span class="hc-bill-full">{exact}</span><span class="hc-bill-compact">{compact}</span>'
        if compact else exact
    )
    exact_details = (
        '<dd class="hc-bill-detail"><details><summary>Lihat nilai persis</summary>'
        f'<p>{exact} satuan dataset</p></details></dd>'
        if compact else ""
    )
    valid_share = f" ({number(billing_count / admission_count * 100, 2)}%)" if admission_count else ""
    st.html(f"""
      <dl class="hc-kpis">
        <div><dt>Jumlah kejadian pasien masuk</dt><dd class="hc-number" id="kpi-admissions">{number(admission_count)}</dd>
          <dd class="hc-small">Satu catatan mewakili satu kejadian masuk. Satu orang dapat tercatat lebih dari sekali.</dd></div>
        <div><dt>Total nilai tagihan</dt><dd class="hc-number hc-total-number" id="kpi-billing-total">{responsive_total}</dd>
          <dd class="hc-small">Satuan dataset. Mata uang tidak disebutkan oleh sumber.</dd>
          {exact_details}
          <dd class="hc-small"><strong id="kpi-billing-count">{number(billing_count)}</strong> tagihan valid{valid_share}.</dd>
          <dd class="hc-small"><span id="kpi-billing-excluded">{number(excluded_count)}</span> tagihan negatif dikeluarkan.</dd>
        </div>
        <div><dt>Median nilai tagihan</dt><dd class="hc-number" id="kpi-billing">{show_number(kpis['billing_median'], 2)}</dd>
          <dd class="hc-small">Nilai tengah setelah tagihan diurutkan.</dd></div>
        <div><dt>Median usia saat masuk</dt><dd class="hc-number" id="kpi-age">{age_text}{' tahun' if age is not None else ''}</dd>
          <dd class="hc-small">Nilai tengah usia saat masuk, setelah usia diurutkan.</dd>
          <dd class="hc-small" id="kpi-age-basis">Dihitung dari {number(kpis['age_count'])} catatan pada pilihan aktif.</dd>
          <dd class="hc-small">{escape(age_range_note(kpis))}</dd></div>
      </dl>
    """)


def render_table(key: str, label: str, headers, rows, *, wide: bool = False, note: str = "") -> None:
    header_cells = "".join(f'<th scope="col">{escape(col)}</th>' for col in headers)
    body_rows = []
    for item, *values in rows:
        header = f'<th scope="row">{escape(str(item))}</th>'
        cells = "".join(f"<td>{escape(str(value))}</td>" for value in values)
        body_rows.append(f"<tr>{header}{cells}</tr>")
    extra_class = " hc-table-wide" if wide else ""
    hints = {}
    if wide:
        hints["hint"] = ("hc-scroll-note", "Geser tabel ke samping untuk melihat kolom lain.")
    if note:
        hints["note"] = ("hc-small hc-table-note", note)
    paragraphs = "".join(
        f'<p id="{key}-{suffix}" class="{style}">{escape(content)}</p>'
        for suffix, (style, content) in hints.items()
    )
    hint_ids = " ".join(f"{key}-{suffix}" for suffix in hints)
    hint_ref = f' aria-describedby="{hint_ids}"' if hints else ""
    st.html(
        f'<details id="{key}" class="hc-table-details{extra_class}">'
        f'<summary id="{key}-title">{escape(label)}</summary>{paragraphs}'
        f'<div id="{key}-isi" class="hc-table-scroll" tabindex="0" role="region" aria-labelledby="{key}-title"{hint_ref}>'
        f'<table aria-labelledby="{key}-title"><thead><tr>{header_cells}</tr></thead>'
        f'<tbody>{"".join(body_rows)}</tbody></table></div></details>'
    )


def render_chart(builder, rows: pd.DataFrame, key: str, scope: str, **options) -> None:
    try:
        figure = builder(rows, **options)
        st.plotly_chart(figure, theme=None, use_container_width=True, config=PLOT_CONFIG, key=f"{key}-{scope}")
    except (ValueError, TypeError):
        LOGGER.exception("Grafik %s gagal dibuat", key)
        st.warning("Grafik belum dapat ditampilkan. Gunakan tabel angka pada bagian ini.")


def insight(text: str, *, primary: bool = False) -> None:
    style = "hc-insight hc-insight-primary" if primary else "hc-insight"
    st.html(f'<p class="{style}">{escape(text)}</p>')


def months_with_count(complete: pd.DataFrame, count: int) -> str:
    months = [month_label(month) for month in complete.loc[
        complete["admission_count"].eq(count), "admission_month"
    ]]
    if len(months) == 1:
        return f"{months[0]} ({number(count)})"
    return f"{', '.join(months[:-1])} dan {months[-1]} (masing-masing {number(count)})"


def monthly_note(totals: pd.DataFrame) -> str:
    complete = totals.loc[~totals["admission_month_partial"]]
    partial = totals.loc[totals["admission_month_partial"], "admission_month"]
    if complete.empty:
        return "Periode ini mencakup lebih sedikit hari daripada satu bulan penuh. Gunakan bulan penuh untuk membandingkan jumlah antarbulan."
    if len(complete) == 1:
        row = complete.iloc[0]
        text = f"{month_label(row['admission_month'])} mencatat {number(row['admission_count'])} catatan masuk."
    else:
        low = complete["admission_count"].min()
        high = complete["admission_count"].max()
        if low == high:
            text = f"Seluruh {len(complete)} bulan penuh mencatat {number(low)} catatan per bulan."
        else:
            text = (
                f"Dalam {len(complete)} bulan penuh, jumlah catatan berkisar antara {number(low)} dan {number(high)}. "
                f"Jumlah terendah tercatat pada {months_with_count(complete, low)}. "
                f"Jumlah tertinggi tercatat pada {months_with_count(complete, high)}."
            )
    return text + (" Titik berongga menandai jumlah dari bulan dengan cakupan sebagian." if len(partial) else "")


def trend_note(rows: pd.DataFrame, totals: pd.DataFrame, compare: bool, per_day: bool) -> str:
    if not compare and not per_day:
        return monthly_note(totals)
    full = rows.loc[~rows["admission_month_partial"]]
    if full.empty:
        return "Pilihan hanya memuat bulan dengan cakupan sebagian. Rata-rata harian memakai hari yang tercakup."
    value = "admissions_per_day" if per_day else "admission_count"
    if not compare:
        low, high = full[value].min(), full[value].max()
        if len(full) == 1:
            return f"Pada {month_label(full.iloc[0]['admission_month'])}, rata-ratanya {number(high, 2)} catatan per hari."
        return (
            f"Dalam {len(full)} bulan penuh, rata-rata bulanan berkisar antara "
            f"{number(low, 2)} dan {number(high, 2)} catatan per hari."
        )
    by_month = full.pivot(index="admission_month", columns="medical_condition", values=value)
    top = by_month.eq(by_month.max(axis=1), axis=0)
    tied = top.sum(axis=1).gt(1)
    wins = top.loc[~tied].sum()
    scores = " · ".join(f"{condition_label(name)} {number(count)} bulan" for name, count in wins.items())
    measure = "catatan per hari" if per_day else "jumlah catatan"
    tie_note = f" Posisi teratas seri pada {number(tied.sum())} bulan." if tied.any() else ""
    return f"Dalam {len(by_month)} bulan penuh, kondisi teratas menurut {measure} adalah {scores}.{tie_note}"


def comparison_note(rows: pd.DataFrame) -> str:
    if len(rows) == 1:
        row = rows.iloc[0]
        return f"{condition_label(row['medical_condition'])} memiliki {number(row['admission_count'])} catatan, yaitu 100% dari pilihan aktif."
    counts = rows["admission_count"]
    low, high = counts.min(), counts.max()
    if low == high:
        return f"Setiap kondisi terpilih memiliki {number(low)} catatan."
    gap = high - low
    return (
        f"Selisih kondisi terbanyak dan tersedikit adalah {number(gap)} catatan, "
        f"atau {number(gap / counts.sum() * 100, 2)} poin persentase."
    )


def billing_note(rows: pd.DataFrame) -> str:
    eligible = rows.loc[rows["billing_count"] > 0]
    if eligible.empty:
        return "Belum ada tagihan yang memenuhi syarat dalam pilihan ini. Catatan masuk tetap dihitung."
    if len(eligible) == 1:
        row = eligible.iloc[0]
        return (
            f"Pada {condition_label(row['medical_condition'])}, 50% tagihan tengah berada antara "
            f"{number(row['billing_q1'], 2)} dan {number(row['billing_q3'], 2)} satuan dataset."
        )
    low = eligible.loc[eligible["billing_median"].idxmin()]
    high = eligible.loc[eligible["billing_median"].idxmax()]
    overlap = eligible["billing_q1"].max() <= eligible["billing_q3"].min()
    if low["billing_median"] == high["billing_median"]:
        return f"Median setiap kondisi yang memiliki tagihan adalah {number(low['billing_median'], 2)} satuan dataset."
    text = (
        f"Median berkisar dari {number(low['billing_median'], 2)} ({condition_label(low['medical_condition'])}) "
        f"hingga {number(high['billing_median'], 2)} ({condition_label(high['medical_condition'])}) satuan dataset."
    )
    return text + (" Rentang 50% tengah pada kondisi-kondisi tersebut saling bertumpang tindih." if overlap else "")


def render_trend(result: dict, coverage: pd.DataFrame, scope: str) -> None:
    rows = result["monthly"]
    names = result["kpis"]["conditions"]
    totals = trend_observations(rows, coverage, compare=False)
    partial = totals.loc[totals["admission_month_partial"]]
    st.markdown("## Tren Penerimaan Pasien per Bulan")
    description = st.empty()
    with st.container(key="trend-controls", horizontal=True, gap="medium"):
        compare = False
        if 2 <= len(names) <= 3:
            mode = st.radio("Tampilan tren", ["Total pilihan", "Bandingkan kondisi"],
                            horizontal=True, key="trend_mode")
            compare = mode == "Bandingkan kondisi"
        measure = st.radio("Ukuran tren", [DEFAULT_TREND_MEASURE, "Jumlah catatan"],
                           horizontal=True, key="trend_measure")
    per_day = measure == DEFAULT_TREND_MEASURE
    metric = "rata-rata penerimaan per hari pada setiap bulan" if per_day else "jumlah kejadian pasien masuk setiap bulan"
    series_note = " Setiap garis mewakili satu kondisi medis." if compare else ""
    description.caption(f"Grafik garis menunjukkan {metric}.{series_note}")
    if per_day:
        st.caption("Jumlah catatan dibagi hari kalender dalam cakupan sumber.")
    partial_dates = {}
    if not partial.empty:
        items = []
        for row in partial.itertuples(index=False):
            first, last = row.coverage_start, row.coverage_end
            days = str(first.day) if first == last else f"{first.day}–{last.day}"
            dates = f"{days} {month_label(row.admission_month)}"
            partial_dates[row.admission_month] = dates
            count = number(row.admission_count)
            rate = f" · {number(row.admissions_per_day, 2)} catatan per hari" if per_day else ""
            items.append(
                f"<li><strong>{count} catatan · {escape(dates)}</strong> · {row.covered_days} hari{rate}</li>"
            )
        partial_label = "Bulan dengan cakupan sebagian · total pilihan" if compare else "Bulan dengan cakupan sebagian"
        st.html(
            '<div class="hc-partial-note"><p><span class="hc-partial" aria-hidden="true"></span> '
            f'{partial_label}</p><ul>{"".join(items)}</ul></div>'
        )
    trend = trend_observations(rows, coverage, compare=True) if compare else totals
    chart_scope = f"{scope}-{compare}-{per_day}"
    with st.container(key="trend-wide"):
        render_chart(monthly_trend, trend, "plot-trend-wide", chart_scope, per_day=per_day)
    with st.container(key="trend-compact"):
        render_chart(monthly_trend, trend, "plot-trend-compact", chart_scope, per_day=per_day, compact=True)
    insight(trend_note(trend, totals, compare, per_day), primary=True)
    headers = ["Bulan masuk", *(["Kondisi medis"] if compare else []),
               "Catatan", "Hari", "Catatan per hari", "Cakupan"]
    render_table("tabel-bulanan", "Tabel catatan bulanan", headers, [
        (
            month_label(row.admission_month),
            *([condition_label(row.medical_condition)] if compare else []),
            number(row.admission_count), number(row.covered_days), number(row.admissions_per_day, 2),
            partial_dates.get(row.admission_month, "Bulan penuh"),
        )
        for row in trend.itertuples(index=False)
    ], wide=True)


def render_comparisons(result: dict, scope: str) -> None:
    rows = result["conditions"]
    kpis = result["kpis"]
    with st.container(key="comparisons"):
        left, right = st.columns(2, gap="medium")
        with left, st.container(key="condition-panel", border=True):
            st.markdown("## Pangsa Penerimaan per Kondisi Medis")
            if len(rows) > 1:
                st.caption(
                    f"Garis titik-titik menandai pangsa merata ({number(100 / len(rows), 2)}%) "
                    f"untuk {len(rows)} kondisi yang dipilih."
                )
                render_chart(condition_shares, rows, "plot-conditions", scope)
            insight(comparison_note(rows))
            render_table("tabel-kondisi", "Tabel jumlah per kondisi", ["Kondisi medis", "Catatan", "Pangsa"], [
                (condition_label(row.medical_condition), number(row.admission_count),
                 f"{number(row.admission_count / kpis['admission_count'] * 100, 2)}%")
                for row in rows.itertuples(index=False)
            ], note="Pangsa dihitung dari seluruh catatan pada pilihan aktif.")
        with right, st.container(key="billing-panel", border=True):
            st.markdown("## Sebaran Nilai Tagihan per Kondisi Medis")
            if kpis["billing_count"]:
                st.caption(
                    f"Box plot membandingkan nilai tengah dan sebaran {number(kpis['billing_count'])} tagihan valid "
                    "menurut kondisi medis. Nilai mengikuti satuan dataset."
                )
                render_chart(billing_distribution, rows, "plot-billing", scope)
                insight(
                    "Titik menunjukkan nilai tengah (median). Kotak memuat 50% tagihan di tengah."
                )
                median_values = "".join(
                    f"<div><dt>{escape(condition_label(row.medical_condition))}</dt>"
                    f"<dd>{show_number(row.billing_median, 2)}</dd></div>"
                    for row in rows.itertuples(index=False)
                )
                st.html(
                    '<p class="hc-small hc-medians-title" id="median-label">Median tagihan per kondisi</p>'
                    f'<dl class="hc-medians" aria-labelledby="median-label">{median_values}</dl>'
                )
                insight(billing_note(rows))
                count = int(rows["billing_outlier_count"].sum())
                insight(f"{number(count)} pencilan terdeteksi dalam pilihan aktif menurut aturan 1,5 × IQR per kondisi.")
                with st.expander("Cara membaca sebaran tagihan"):
                    st.markdown(
                        "**Q1** dan **Q3** menandai posisi 25% dan 75% dalam urutan tagihan. Keduanya membatasi kotak. "
                        "**IQR** adalah jarak antara Q1 dan Q3. Ujung garis berada pada tagihan terjauh "
                        "yang masih di dalam batas Q1 − 1,5 × IQR dan Q3 + 1,5 × IQR. "
                        "**Pencilan** adalah tagihan di luar batas tersebut. Angka 0 berarti tidak ditemukan pencilan "
                        "di antara tagihan yang dihitung untuk kondisi itu."
                    )
            else:
                st.info(billing_note(rows))

    render_table("tabel-tagihan", "Tabel lengkap tagihan",
                 ["Kondisi medis", "Jumlah tagihan", "Ujung bawah", "Q1", "Median", "Q3", "Ujung atas", "Pencilan"], [
        (condition_label(row.medical_condition), number(row.billing_count),
         show_number(row.whisker_low, 2), show_number(row.billing_q1, 2),
         show_number(row.billing_median, 2), show_number(row.billing_q3, 2),
         show_number(row.whisker_high, 2), number(row.billing_outlier_count))
        for row in rows.itertuples(index=False)
    ], wide=True, note="Nilai tagihan mengikuti satuan dataset. Mata uang tidak disebutkan oleh sumber.")


def render_demographics(rows: pd.DataFrame, scope: str, dataset_age_min: int) -> None:
    totals = rows.groupby("gender")["admission_count"].sum()
    age_totals = rows.groupby("age_group", sort=False)["admission_count"].sum()
    max_count = age_totals.max()
    top_groups = ", ".join(age_totals.index[age_totals.eq(max_count)])
    st.markdown("## Profil Usia dan Gender Pasien saat Masuk")
    description = st.empty()
    measure = st.radio("Ukuran demografi", ["Jumlah catatan", "Persentase dalam gender"],
                       horizontal=True, key="demography_measure")
    percent = measure == "Persentase dalam gender"
    if percent:
        description.caption("Batang berpasangan membandingkan proporsi tiap kelompok usia di dalam masing-masing gender.")
        st.caption("Persentase memakai total catatan pada gender yang sama dalam pilihan aktif sebagai penyebut.")
    else:
        description.caption("Batang berpasangan membandingkan jumlah penerimaan perempuan dan laki-laki pada tiap kelompok usia.")
    first_group = dataset_age_min // 10 * 10
    if dataset_age_min != first_group:
        st.caption(
            f"Dalam dataset, kelompok usia {first_group}–{first_group + 9} mencakup "
            f"usia teramati {dataset_age_min}–{first_group + 9} tahun."
        )
    legend = []
    for gender, count in totals.items():
        marker = " hc-swatch-striped" if gender == "Male" else ""
        label = escape(GENDERS.get(gender, gender))
        color = GENDER_COLORS.get(gender, ACCENT)
        legend.append(
            f'<span><i class="hc-swatch{marker}" style="--hc-swatch-color:{color}" '
            f'aria-hidden="true"></i> {label} · {number(count)}</span>'
        )
    st.html(f'<p class="hc-legend">{"".join(legend)}</p>')
    with st.container(key="demo-wide"):
        render_chart(demographic_comparison, rows, "plot-demo-wide", f"{scope}-{percent}", percent=percent)
    with st.container(key="demo-compact"):
        render_chart(demographic_comparison, rows, "plot-demo-compact", f"{scope}-{percent}",
                     horizontal=True, percent=percent)
    note = f"Kelompok usia {top_groups} tahun mencatat jumlah tertinggi, {number(max_count)} catatan."
    middle_groups = [f"{lower}–{lower + 9}" for lower in range(20, 80, 10)]
    if set(middle_groups).issubset(age_totals.index):
        central = age_totals.loc[middle_groups]
        note = (
            f"Dalam pilihan aktif, kelompok usia 20–79 tahun berkisar antara "
            f"{number(central.min())} dan {number(central.max())} catatan per kelompok. {note}"
        )
    if len(totals) == 2:
        shares = totals / totals.sum() * 100
        comparison = " dan ".join(
            f"{GENDERS.get(gender, gender).lower()} {number(share, 2)}%" for gender, share in shares.items()
        )
        gap = totals.max() - totals.min()
        note += f" Pada pilihan ini, komposisi catatan {comparison}, dengan selisih {number(gap)} catatan."
    insight(note)
    render_table("tabel-usia", "Tabel usia dan gender", ["Usia (tahun)", "Gender", "Catatan", "% dalam gender"], [
        (row.age_group, GENDERS.get(row.gender, row.gender), number(row.admission_count),
         f"{number(row.share_within_gender_pct, 1)}%" if pd.notna(row.share_within_gender_pct) else "—")
        for row in rows.itertuples(index=False)
    ], note="Persentase membandingkan catatan pada satu kelompok usia dengan total catatan pada gender yang sama.")


def render_methodology() -> None:
    with st.expander("Sumber data dan cara menghitung"):
        st.markdown(
            f"""
            **Sumber.** [Healthcare Dataset v2 — Prasad Patil, Kaggle]({SOURCE}).
            Tanggal masuk tercatat dari 8 Mei 2019 sampai 7 Mei 2024. Mei 2019 dan Mei 2024
            mencakup sebagian bulan. Hasil menggambarkan pola dalam data buatan ini.

            **Unit hitung.** Satu catatan masuk adalah satu baris setelah duplikat persis dihapus.
            Dari 55.500 baris sumber, 534 duplikat dikeluarkan.

            **Usia.** Median, jumlah catatan usia, dan rentang usia dihitung dari semua catatan pada pilihan aktif, termasuk catatan yang tagihannya tidak memenuhi syarat. Median adalah nilai tengah usia setelah diurutkan.

            **Tagihan.** Statistik tagihan memakai nilai nonnegatif berstatus `eligible`.
            Jumlah tagihan menghitung banyaknya nilai yang memenuhi syarat. Total nilai tagihan
            menjumlahkan nilai tersebut untuk bulan dan kondisi terpilih.
            Sebanyak 106 catatan bertagihan negatif mempunyai nilai tagihan kosong pada CSV bersih
            dan tetap dihitung sebagai catatan masuk. Sumber tidak menyebutkan mata uang.

            **Cakupan waktu.** Catatan per hari dihitung dengan membagi jumlah catatan masuk
            dengan jumlah hari kalender dalam cakupan sumber pada bulan tersebut.
            Hari tanpa catatan untuk kondisi yang dipilih tetap masuk penyebut.

            **Komposisi.** Pangsa kondisi memakai seluruh catatan pada pilihan aktif.
            Acuan pangsa merata adalah 100% dibagi jumlah kondisi yang dipilih. Kondisi yang dipilih
            tanpa catatan tetap masuk hitungan jumlah kondisi dan memiliki pangsa 0%.
            Persentase kelompok usia memakai total catatan pada gender yang sama dalam pilihan aktif.
            """
        )


def main() -> None:
    st.html(f"<style>{(ROOT / 'assets' / 'dashboard.css').read_text(encoding='utf-8')}</style>")
    with st.container(key="hc-shell", gap="small"):
        render_dashboard()


def render_dashboard() -> None:
    st.html(f"""
        <header class="hc-header">
          <p class="hc-source"><strong>Healthcare Dataset v2</strong> · Data sintetis (data buatan untuk analisis)</p>
          <h1>{PAGE_TITLE}</h1>
          <p>Lihat kapan pasien masuk, kondisi medis yang tercatat, sebaran nilai tagihan, serta profil usia dan gender.</p>
        </header>
    """)
    try:
        stat = CSV.stat()
        frame = read_data(str(CSV), stat.st_mtime_ns, stat.st_size)
    except (OSError, ValueError) as exc:
        st.error("CSV bersih belum bisa digunakan. Periksa data/processed/healthcare_clean.csv.")
        st.caption(str(exc))
        return

    months = [str(period) for period in pd.period_range(
        frame["admission_month"].min(), frame["admission_month"].max(), freq="M"
    )]
    conditions = sorted(frame["medical_condition"].unique(), key=condition_label)
    condition_keys = {condition: f"condition_{condition}" for condition in conditions}
    defaults = {"month_start": months[0], "month_end": months[-1],
                "conditions_all": True, **{key: True for key in condition_keys.values()}}

    def reset_filters() -> None:
        for key, default in defaults.items():
            st.session_state[key] = default
        st.session_state["trend_mode"] = "Total pilihan"
        st.session_state["trend_measure"] = DEFAULT_TREND_MEASURE
        st.session_state["demography_measure"] = "Jumlah catatan"

    def toggle_all() -> None:
        for key in condition_keys.values():
            st.session_state[key] = st.session_state["conditions_all"]

    def sync_all() -> None:
        st.session_state["conditions_all"] = all(st.session_state[key] for key in condition_keys.values())

    for key, default in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = default
    chosen = [condition for condition in conditions if st.session_state[condition_keys[condition]]]
    if len(chosen) == len(conditions):
        picker_label = f"Semua kondisi ({len(conditions)})"
    elif not chosen:
        picker_label = "Pilih kondisi medis"
    elif len(chosen) == 1:
        picker_label = condition_label(chosen[0])
    else:
        picker_label = f"{len(chosen)} kondisi dipilih"

    with st.container(key="filters", horizontal=True, vertical_alignment="bottom", gap="small"):
        start = st.selectbox("Bulan awal", months, format_func=month_label, key="month_start", width=136)
        end = st.selectbox("Bulan akhir", months, format_func=month_label, key="month_end", width=136)
        with st.container(key="condition-picker", width=232, gap=None):
            st.html('<p class="hc-filter-label">Kondisi medis</p>')
            with st.popover(picker_label, use_container_width=True):
                st.checkbox(f"Semua kondisi ({len(conditions)})", key="conditions_all", on_change=toggle_all)
                st.divider()
                for condition in conditions:
                    st.checkbox(condition_label(condition), key=condition_keys[condition], on_change=sync_all)
        st.button("Reset filter", on_click=reset_filters, key="reset_filters")

    render_update_status(start, end, conditions, chosen)
    with st.container(key="hc-results"):
        if start > end:
            st.warning("Bulan awal harus sama dengan atau lebih awal dari bulan akhir.")
        else:
            render_results(frame, start, end, chosen)
    render_methodology()


def render_results(frame: pd.DataFrame, start: str, end: str, chosen: list[str]) -> None:
    result = summarize(frame, start, end, chosen)
    display_period = month_label(start) if start == end else f"{month_label(start)}–{month_label(end)}"
    selection = ", ".join(condition_label(value) for value in chosen)
    if len(chosen) == frame["medical_condition"].nunique():
        selection = f"Semua kondisi ({len(chosen)})"
    if not selection:
        selection = "Tanpa pilihan kondisi"
    st.html(f'<p class="hc-small hc-selection">Pilihan aktif · {escape(display_period)} · {escape(selection)}</p>')
    render_kpis(result["kpis"])
    if not chosen:
        st.info("Belum ada kondisi medis yang dipilih. Pilih satu atau lebih kondisi untuk melihat hasil.")
    elif not result["kpis"]["admission_count"]:
        st.info("Tidak ada catatan untuk kondisi dan rentang bulan yang dipilih. Coba ubah filter atau pilih Reset filter.")
    else:
        # A new selection gets fresh Plotly instances instead of redrawing old results in place.
        scope = "-".join([start, end, *sorted(chosen)])
        coverage = calendar_coverage(frame)
        with st.container(key="trend-panel", border=True):
            render_trend(result, coverage, scope)
        render_comparisons(result, scope)
        with st.container(key="demographics-panel", border=True):
            render_demographics(result["demographics"], scope, int(frame["age"].min()))


if __name__ == "__main__":
    main()
