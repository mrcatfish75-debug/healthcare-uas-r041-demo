"""Grafik Healthcare yang bisa dipakai ulang di Plotly dan Streamlit."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
from plotly.colors import hex_to_rgb

from analyze_healthcare_data import number


ACCENT = "#175F5A"
INK = "#202928"
SECONDARY = "#4C5B58"
GRID = "#E3E9E7"
PARTIAL = "#88582B"
FONT = "Noto Sans, Arial, sans-serif"
CONDITIONS = {
    "Arthritis": "Artritis", "Asthma": "Asma", "Cancer": "Kanker",
    "Diabetes": "Diabetes", "Hypertension": "Hipertensi", "Obesity": "Obesitas",
}
CONDITION_COLORS = {
    "Arthritis": "#285E94",
    "Asthma": "#19765E",
    "Cancer": "#9D3E65",
    "Diabetes": "#67529E",
    "Hypertension": "#A64F32",
    "Obesity": "#7E681E",
}
GENDERS = {"Female": "Perempuan", "Male": "Laki-laki"}
GENDER_COLORS = {"Female": "#146D70", "Male": "#925421"}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des")
PLOT_CONFIG = {"displayModeBar": False, "responsive": True, "scrollZoom": False}


def month_label(month: str) -> str:
    year, index = month.split("-")
    return f"{MONTHS[int(index) - 1]} {year}"


def styled(figure: go.Figure, height: int, margin: dict) -> go.Figure:
    figure.update_layout(
        template="none", autosize=True, height=height, margin=margin,
        paper_bgcolor="white", plot_bgcolor="white", separators=",.",
        font={"family": FONT, "size": 13, "color": INK},
        hoverlabel={"bgcolor": "white", "bordercolor": GRID, "font_size": 14, "font_color": INK, "align": "left"},
        showlegend=False,
    )
    figure.update_xaxes(fixedrange=True, tickfont={"size": 12, "color": SECONDARY})
    figure.update_yaxes(fixedrange=True, tickfont={"size": 12, "color": SECONDARY})
    return figure


def monthly_trend(rows: pd.DataFrame, *, per_day: bool, compact: bool = False) -> go.Figure:
    compare = "medical_condition" in rows
    series = rows.groupby("medical_condition", sort=False) if compare else [(None, rows)]
    months = rows["admission_month"].drop_duplicates().tolist()
    dates = [f"{month}-01" for month in months]
    value_column = "admissions_per_day" if per_day else "admission_count"
    plot = go.Figure()
    styles = (("solid", "circle-open"), ("dash", "square-open"), ("dot", "diamond-open"))
    for index, (condition, group) in enumerate(series):
        dash, symbol = styles[index % len(styles)]
        label = CONDITIONS.get(condition, condition) if compare else "Total pilihan"
        color = CONDITION_COLORS.get(condition, ACCENT)
        full = ~group["admission_month_partial"]
        points = group[value_column]
        hover = [
            [
                month_label(row.admission_month),
                number(row.admission_count),
                number(row.covered_days),
                number(row.admissions_per_day, 2),
            ]
            for row in group.itertuples(index=False)
        ]
        template = (
            f"<b>{label} · %{{customdata[0]}}</b><br>"
            "%{customdata[1]} catatan · %{customdata[2]} hari<br>"
            "%{customdata[3]} catatan per hari"
        )
        plot.add_scatter(
            x=dates, y=[v if valid else None for v, valid in zip(points, full)],
            mode="lines+markers", connectgaps=False, line={"color": color, "width": 2.5, "dash": dash},
            marker={"size": 5, "color": color}, name=label, customdata=hover,
            hovertemplate=template + "<extra></extra>",
        )
        if not full.all():
            plot.add_scatter(
                x=[day for day, valid in zip(dates, full) if not valid],
                y=points[~full].tolist(), mode="markers", name="Cakupan sebagian", showlegend=False,
                marker={"size": 10, "symbol": symbol, "color": color if compare else PARTIAL, "line_width": 2},
                customdata=[values for values, valid in zip(hover, full) if not valid],
                hovertemplate=template + "<br>Cakupan sebagian<extra></extra>",
            )
    top = (57 if compact else 40) if compare else 12
    styled(plot, (268 if compact else 292) + top - 12, {"l": 52, "r": 28, "t": top, "b": 36})
    if compare:
        plot.update_layout(showlegend=True, legend={
            "orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0,
            "itemclick": False, "itemdoubleclick": False, "font": {"size": 12},
        })
    count = min(len(dates), 4 if compact else 12 if len(dates) <= 12 else 8)
    ticks = [round(i * (len(dates) - 1) / (count - 1)) for i in range(count)] if count > 1 else [0]
    plot.update_xaxes(type="date", tickvals=[dates[i] for i in ticks],
                      ticktext=[month_label(months[i]) for i in ticks],
                      showgrid=False, tickangle=0, ticklabelstandoff=4, automargin=True)
    if len(dates) == 1:
        # Tampilkan satu bulan di tengah area grafik.
        date = pd.Timestamp(dates[0])
        window = [date - pd.Timedelta(days=15), date + pd.Timedelta(days=15)]
        plot.update_xaxes(range=[point.date().isoformat() for point in window])
    ceiling = max(1 if per_day else 10, rows[value_column].max() * 1.12)
    plot.update_yaxes(range=[0, ceiling], gridcolor=GRID, nticks=5,
                      tickformat=".1f" if per_day else ",d", zeroline=False)
    return plot


def condition_shares(rows: pd.DataFrame) -> go.Figure:
    names = rows["medical_condition"].map(CONDITIONS).fillna(rows["medical_condition"]).tolist()
    counts = rows["admission_count"].tolist()
    total = sum(counts)
    shares = [count / total * 100 for count in counts]
    equal_share = 100 / len(counts)
    ceiling = min(100, max(shares) * 1.25)
    plot = go.Figure(go.Scatter(
        x=shares, y=names, mode="markers+text",
        marker={
            "color": [CONDITION_COLORS.get(condition, ACCENT) for condition in rows["medical_condition"]],
            "size": 11, "line": {"color": "white", "width": 1},
        },
        text=[f"{number(share, 2)}%" for share in shares],
        textposition=["middle left" if share > ceiling * .55 else "middle right" for share in shares],
        textfont={"size": 12, "color": INK}, cliponaxis=False,
        customdata=[number(count) for count in counts],
        hovertemplate="<b>%{y}</b><br>%{customdata} catatan masuk<br>%{text} dari catatan aktif<extra></extra>",
    ))
    plot.add_vline(x=equal_share, line_color=SECONDARY, line_dash="dot", line_width=1.5, layer="below")
    styled(plot, max(148, len(names) * 40 + 34), {"l": 90, "r": 18, "t": 6, "b": 34})
    plot.update_xaxes(range=[0, ceiling], nticks=5, gridcolor=GRID,
                      tickformat=",.0f", ticksuffix="%", zeroline=False)
    plot.update_yaxes(
        type="category", categoryorder="array", categoryarray=names, autorange="reversed",
        tickmode="array", tickvals=names,
        ticktext=[f"{name}<br><span style='color:{SECONDARY};font-size:11px'>"
                  f"{number(count)} catatan</span>" for name, count in zip(names, counts)],
        ticklabelstandoff=6, automargin=True, tickfont={"size": 12, "color": INK},
    )
    return plot


def billing_distribution(rows: pd.DataFrame) -> go.Figure:
    names = rows["medical_condition"].map(CONDITIONS).fillna(rows["medical_condition"]).tolist()
    plot = go.Figure()
    targets = []
    for row, label in zip(rows.itertuples(index=False), names):
        if row.billing_count == 0:
            continue
        color = CONDITION_COLORS.get(row.medical_condition, ACCENT)
        red, green, blue = hex_to_rgb(color)
        tooltip = (
            f"<b>{label}</b><br>"
            f"Median {number(row.billing_median, 2)}<br>"
            f"50% tengah {number(row.billing_q1, 2)}–{number(row.billing_q3, 2)}<br>"
            f"Ujung garis {number(row.whisker_low, 2)}–{number(row.whisker_high, 2)}<br>"
            f"{number(row.billing_count)} tagihan · {number(row.billing_outlier_count)} pencilan"
        )
        targets.append((label, row.whisker_low, row.whisker_high - row.whisker_low, tooltip))
        plot.add_box(
            y=[label], orientation="h", q1=[row.billing_q1], median=[row.billing_median],
            q3=[row.billing_q3], lowerfence=[row.whisker_low], upperfence=[row.whisker_high],
            boxpoints=False, fillcolor=f"rgba({red},{green},{blue},0.22)", line={"color": color, "width": 1.8},
            width=.46, name=label, hoverinfo="skip",
        )
        plot.add_scatter(
            x=[row.billing_median], y=[label], mode="markers",
            marker={"size": 7, "color": color, "line": {"color": "#FFFFFF", "width": 1}},
            text=[tooltip], hovertemplate="%{text}<extra></extra>",
        )
    if targets:
        # Use the full box and whisker span as a hit target for the localized tooltip.
        labels, bases, spans, tooltips = zip(*targets)
        plot.add_bar(
            y=list(labels), x=list(spans), base=list(bases), orientation="h",
            width=.66, marker_color="rgba(0,0,0,0)", hovertext=list(tooltips),
            hovertemplate="%{hovertext}<extra></extra>", showlegend=False,
        )
    styled(plot, 268, {"l": 88, "r": 20, "t": 8, "b": 36})
    plot.update_layout(barmode="overlay", hovermode="closest")
    plot.update_xaxes(rangemode="tozero", gridcolor=GRID, nticks=5, tickformat=",d", zeroline=False)
    plot.update_yaxes(type="category", categoryorder="array", categoryarray=names, autorange="reversed",
                      ticklabelstandoff=7, automargin=True, tickfont={"size": 13, "color": INK})
    return plot


def demographic_comparison(
    rows: pd.DataFrame, *, horizontal: bool = False, percent: bool = False
) -> go.Figure:
    figure = go.Figure()
    age_groups = rows["age_group"].drop_duplicates().tolist()
    value_column = "share_within_gender_pct" if percent else "admission_count"
    for gender, group in rows.groupby("gender", sort=False):
        label = GENDERS.get(gender, gender)
        age = group["age_group"].tolist()
        values = [value if pd.notna(value) else None for value in group[value_column]]
        color = GENDER_COLORS.get(gender, ACCENT)
        figure.add_bar(
            name=label, x=values if horizontal else age, y=age if horizontal else values,
            orientation="h" if horizontal else "v",
            marker={
                "color": color,
                "pattern": {"shape": "/" if gender == "Male" else "",
                            "fillmode": "overlay", "bgcolor": color,
                            "fgcolor": "#FFFFFF", "fgopacity": .48, "size": 8, "solidity": .19},
            },
            customdata=[[number(row.admission_count), f"{number(row.share_within_gender_pct, 1)}%" if pd.notna(row.share_within_gender_pct) else "—"]
                        for row in group.itertuples(index=False)],
            hovertemplate=f"{label} · %{{{'y' if horizontal else 'x'}}} tahun<br>%{{customdata[0]}} catatan<br>"
                          + "%{customdata[1]} dari kategori gender yang sama<extra></extra>",
        )
    scale = {"rangemode": "tozero", "gridcolor": GRID, "nticks": 5, "zeroline": False,
             "tickformat": ".0f" if percent else ",d", "ticksuffix": "%" if percent else ""}
    if horizontal:
        styled(figure, max(268, len(age_groups) * 39 + 44), {"l": 52, "r": 16, "t": 8, "b": 36})
        figure.update_xaxes(**scale)
        figure.update_yaxes(categoryorder="array", categoryarray=age_groups, autorange="reversed", showgrid=False)
    else:
        styled(figure, 268, {"l": 52, "r": 16, "t": 8, "b": 36})
        figure.update_xaxes(categoryorder="array", categoryarray=age_groups, tickangle=0, showgrid=False)
        figure.update_yaxes(**scale)
    figure.update_layout(barmode="group", bargap=.26, bargroupgap=.10)
    return figure
