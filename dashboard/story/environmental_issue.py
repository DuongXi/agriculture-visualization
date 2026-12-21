"""Environmental Issues Charts"""

import math
from typing import Any
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from dashboard.story.chart_utils import *
from dashboard.story.config import *


CHART_REGION_LABELS = {"Mekong": "MD", "Red river": "RRD"}
CHART_SEASON_LABELS = {**SEASON_NAMES, "s2": "SA/AW"}


def build_01_yield_overview(annual: pd.DataFrame) -> go.Figure:
    figure = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.075,
        subplot_titles=(
            "Mean Provincial Yield (quintals/ha)",
            "Total Rice Area (thousand ha)",
            "Total Rice Production (thousand tonnes)",
        ),
    )
    metrics = [
        ("yield_qt_ha", "yield_observations", "Yield (quintals/ha)"),
        ("area_kha", None, "Area (thousand ha)"),
        ("production_kt", None, "Production (thousand tonnes)"),
    ]
    dashes = {"s1": "solid", "s2": "dash", "s3": "solid", "s4": "dash"}
    for row, (metric, count_col, label) in enumerate(metrics, start=1):
        for (region, season_id), group in annual.groupby(["region", "season_id"], sort=True):
            group = group.sort_values("year")
            add_line(
                figure,
                group,
                x="year",
                y=metric,
                name=f"{CHART_REGION_LABELS[region]} · {CHART_SEASON_LABELS[season_id]}",
                color=REGION_COLORS[region],
                dash=dashes.get(season_id, "solid"),
                row=row,
                col=1,
                customdata=group[count_col] if count_col else None,
                showlegend=row == 1,
                y_label=label,
            )
    figure.update_yaxes(title_text="quintals/ha", row=1, col=1)
    figure.update_yaxes(title_text="thousand ha", row=2, col=1)
    figure.update_yaxes(title_text="thousand tonnes", row=3, col=1)
    figure.update_xaxes(title_text="Year", row=3, col=1)
    base_layout(figure, height=850, title="Rice Production in the Two Deltas by Region and Season")
    figure.update_layout(
        legend={"orientation": "h", "y": 1.06, "x": 0, "yanchor": "bottom"},
        margin={"l": 80, "r": 35, "t": 165, "b": 60},
    )
    return figure


def build_02_province_quadrant(df: pd.DataFrame) -> go.Figure:
    early = (
        df[df["year"].between(1995, 2004)]
        .groupby(["region", "province_name"], as_index=False)
        .agg(area_e=("area_kha", "sum"), prod_e=("production_kt", "sum"), y_e=("yield_qt_ha", "mean"))
    )
    late = (
        df[df["year"].between(2015, 2024)]
        .groupby(["region", "province_name"], as_index=False)
        .agg(area_l=("area_kha", "sum"), prod_l=("production_kt", "sum"), y_l=("yield_qt_ha", "mean"))
    )
    comp = early.merge(late, on=["region", "province_name"], how="inner")
    comp = comp[(comp["area_e"] > 0) & (comp["y_e"].notna()) & (comp["y_l"].notna())].copy()
    comp["area_pct"] = (comp["area_l"] / comp["area_e"] - 1) * 100
    comp["yield_diff"] = comp["y_l"] - comp["y_e"]
    comp["region_label"] = comp["region"].map(CHART_REGION_LABELS)

    # Exclude the provincial-split artifact
    note_hg = False
    if "Hậu Giang" in set(comp["province_name"]):
        hg_row = comp[comp["province_name"].eq("Hậu Giang")]
        if not hg_row.empty and float(hg_row["area_pct"].iloc[0]) > 200:
            comp = comp[~comp["province_name"].eq("Hậu Giang")]
            note_hg = True

    fig = px.scatter(
        comp,
        x="area_pct",
        y="yield_diff",
        size="prod_l",
        color="region_label",
        text="province_name",
        color_discrete_map={
            CHART_REGION_LABELS["Mekong"]: REGION_COLORS["Mekong"],
            CHART_REGION_LABELS["Red river"]: REGION_COLORS["Red river"],
        },
        hover_data={
            "area_pct": ":.1f",
            "yield_diff": ":.2f",
            "prod_l": ":,.0f",
            "province_name": True,
        },
        labels={
            "area_pct": "Rice area change: 2015-2024 vs. 1995-2004 (%)",
            "yield_diff": "Change in mean yield (quintals/ha)",
            "region_label": "Region",
            "prod_l": "Production in 2015-2024 (thousand tonnes)",
        },
    )
    fig.update_traces(
        marker={"opacity": 0.85, "line": {"width": 1, "color": "white"}},
        textposition="top center",
        textfont={"size": 8, "color": "#334155"},
        cliponaxis=False,
    )
    fig.add_vline(x=0, line_dash="dash", line_color="#64748b", line_width=1)
    y_med = float(comp["yield_diff"].median()) if not comp.empty else 10.0
    fig.add_hline(y=y_med, line_dash="dot", line_color="#64748b", line_width=1)

    title = "Provincial Divergence: Rice-Area Change vs. Yield (1995-2004 to 2015-2024)"
    base_layout(fig, height=540, title=title)
    fig.update_layout(legend={"orientation": "h", "y": 1.02, "x": 0}, margin={"l": 75, "r": 35, "t": 105, "b": 65})
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    return fig


def build_03_climate_shift(df: pd.DataFrame) -> go.Figure:
    sub = df[df["year"].between(1995, 2004) | df["year"].between(2015, 2024)].copy()
    sub["period"] = np.where(sub["year"] <= 2004, "1995-2004", "2015-2024")
    sub["rs_label"] = sub["region"].map(CHART_REGION_LABELS) + " · " + sub["season_id"].map(CHART_SEASON_LABELS)

    metrics = [
        ("heat_stress_days", "Heat-Stress Days"),
        ("vpd_max", "Maximum VPD (kPa)"),
        ("climatic_water_deficit", "Climatic Water Deficit (mm)"),
        ("consecutive_dry_days", "Consecutive Dry Days"),
    ]
    fig = make_subplots(
        rows=2,
        cols=2,
        subplot_titles=[label for _, label in metrics],
        horizontal_spacing=0.12,
        vertical_spacing=0.18,
    )
    order = [
        "MD · Winter-Spring",
        "MD · SA/AW",
        "RRD · Spring",
        "RRD · Summer",
    ]
    for idx, (col, unit_label) in enumerate(metrics):
        row, c = idx // 2 + 1, idx % 2 + 1
        agg = sub.groupby(["rs_label", "period"], as_index=False)[col].mean()
        present_order = [o for o in order if o in set(agg["rs_label"])]
        for period, pcolor in [("1995-2004", "#94a3b8"), ("2015-2024", "#dc2626")]:
            p_df = agg[agg["period"] == period].set_index("rs_label").reindex(present_order).reset_index()
            fig.add_trace(
                go.Bar(
                    x=p_df["rs_label"],
                    y=p_df[col],
                    name=period,
                    legendgroup=period,
                    showlegend=idx == 0,
                    marker_color=pcolor,
                    hovertemplate=f"<b>%{{x}}</b> ({period})<br>{unit_label}: %{{y:.2f}}<extra></extra>",
                ),
                row=row,
                col=c,
            )
    base_layout(fig, height=700, title="Climate Pressures: 1995-2004 vs. 2015-2024")
    fig.update_layout(barmode="group", legend={"orientation": "h", "y": 1.1, "x": 0}, margin={"l": 70, "r": 35, "t": 120, "b": 105})
    fig.update_xaxes(tickangle=-25, automargin=True)
    return fig


def build_04_env_heatmap(
    df: pd.DataFrame,
    metric_label: str = "Climatic Water Deficit (CWD)",
    season_filter: str = "All seasons",
) -> go.Figure:
    col, unit, colorscale = ENV_HEATMAP_OPTIONS[metric_label]
    sub = df.copy()
    if season_filter != "All seasons":
        sub = sub[sub["season_id"] == season_filter]
    piv = (
        sub.assign(prov_label=sub["region"].map(CHART_REGION_LABELS) + " | " + sub["province_name"])
        .groupby(["prov_label", "year"], as_index=False)[col]
        .mean()
        .pivot(index="prov_label", columns="year", values=col)
    )
    piv = piv.sort_index(ascending=False)
    fig = go.Figure(
        go.Heatmap(
            z=piv.values,
            x=piv.columns.tolist(),
            y=piv.index.tolist(),
            colorscale=colorscale,
            colorbar={"title": unit, "thickness": 14},
            hovertemplate="Province: %{y}<br>Year: %{x}<br>" + f"{metric_label}: %{{z:.2f}} {unit}<extra></extra>",
        )
    )
    s_txt = CHART_SEASON_LABELS.get(season_filter, "All-season mean") if season_filter != "All seasons" else "All-season mean"
    base_layout(fig, height=max(620, len(piv) * 24), title=f"{metric_label} by Province and Year ({s_txt})")
    fig.update_xaxes(title_text="Year")
    return fig


def build_05_detrended_correlation(df: pd.DataFrame) -> go.Figure:
    env_cols = {
        "climatic_water_deficit": "Water deficit (CWD)",
        "consecutive_dry_days": "Consecutive dry days",
        "heat_stress_days": "Heat-stress days",
        "vpd_max": "Maximum VPD",
        "reference_et0": "Reference ET0",
        "root_zone_soil_wetness": "Root-zone soil wetness",
        "t2m_mean_c": "Mean temperature",
        "t2m_max_c": "Maximum temperature",
        "rainfall_mm": "Rainfall",
    }
    work = df.dropna(subset=["yield_qt_ha"]).copy()
    for c in ["yield_qt_ha", *env_cols.keys()]:
        if c in work.columns:
            work[f"{c}_dm"] = work[c] - work.groupby(["province_id", "season_id"])[c].transform("mean")

    groups = [
        ("Mekong", "s1", "MD · Winter-Spring"),
        ("Mekong", "s2", "MD · SA/AW"),
        ("Red river", "s3", "RRD · Spring"),
        ("Red river", "s4", "RRD · Summer"),
    ]
    z_rows, y_labels, text_rows = [], [], []
    for reg, sid, lbl in groups:
        sub = work[(work["region"] == reg) & (work["season_id"] == sid)]
        if len(sub) < 10:
            continue
        row_vals, row_txt = [], []
        for c in env_cols:
            r = sub["yield_qt_ha_dm"].corr(sub[f"{c}_dm"]) if f"{c}_dm" in sub.columns else np.nan
            row_vals.append(round(float(r), 3) if pd.notna(r) else None)
            row_txt.append(f"{r:+.2f}" if pd.notna(r) else "-")
        z_rows.append(row_vals)
        text_rows.append(row_txt)
        y_labels.append(f"{lbl} (n={len(sub)})")

    fig = go.Figure(
        go.Heatmap(
            z=z_rows,
            x=list(env_cols.values()),
            y=y_labels,
            text=text_rows,
            texttemplate="%{text}",
            zmin=-0.5,
            zmax=0.5,
            colorscale="RdBu_r",
            colorbar={"title": "Correlation (r)", "thickness": 14},
            hovertemplate="Region-season: %{y}<br>Variable: %{x}<br>Correlation (r) = %{z:+.3f}<extra></extra>",
        )
    )
    base_layout(
        fig,
        height=470,
        title="Within-Province, Within-Season Correlation: Yield vs. Climate",
    )
    fig.update_layout(margin={"l": 205, "r": 35, "t": 105, "b": 125})
    fig.update_xaxes(tickangle=-32, automargin=True)
    return fig


def build_06_mekong_season_comparison(df: pd.DataFrame) -> go.Figure:
    mekong = df[df["region"].eq("Mekong") & df["season_id"].isin(["s1", "s2"])]
    annual = mekong.groupby(["season_id", "year"], as_index=False).agg(
        yield_qt_ha=("yield_qt_ha", "mean"),
        consecutive_dry_days=("consecutive_dry_days", "mean"),
        climatic_water_deficit=("climatic_water_deficit", "mean"),
    )
    figure = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.08,
        subplot_titles=(
            "Mean Yield (quintals/ha)",
            "Consecutive Dry Days",
            "Climatic Water Deficit (mm)",
        ),
    )
    metrics = [
        ("yield_qt_ha", "Yield (quintals/ha)"),
        ("consecutive_dry_days", "Consecutive dry days"),
        ("climatic_water_deficit", "Climatic water deficit"),
    ]
    for row, (metric, label) in enumerate(metrics, start=1):
        for season_id, group in annual.groupby("season_id", sort=True):
            group = group.sort_values("year")
            add_line(
                figure,
                group,
                x="year",
                y=metric,
                name=CHART_SEASON_LABELS[season_id],
                color="#0f766e" if season_id == "s1" else "#ea580c",
                row=row,
                col=1,
                showlegend=row == 1,
                y_label=label,
            )
    figure.update_yaxes(title_text="quintals/ha", row=1, col=1)
    figure.update_yaxes(title_text="days", row=2, col=1)
    figure.update_yaxes(title_text="mm", row=3, col=1)
    figure.update_xaxes(title_text="Year", row=3, col=1)
    base_layout(figure, height=730, title="MD: Winter-Spring vs. SA/AW")
    figure.update_layout(legend={"orientation": "h", "y": 1, "x": 0}, margin={"l": 75, "r": 35, "t": 125, "b": 60})
    return figure


def build_07_event_timeline(
    event_facts: pd.DataFrame,
    event_dimensions: pd.DataFrame,
    provinces: pd.DataFrame,
    year_range: tuple[int, int] = (1995, 2025),
) -> go.Figure:
    m_ids = set(provinces.loc[provinces["region"].eq("Mekong"), "province_id"])
    r_ids = set(provinces.loc[provinces["region"].eq("Red river"), "province_id"])
    all_ids = m_ids | r_ids

    ev = event_facts[event_facts["affected_id"].isin(all_ids)].merge(
        event_dimensions, on="event_id", how="left"
    )
    ev["domain_group"] = ev["domain"].astype(str).str.split(" - ").str[0]
    summary = (
        ev.groupby(["event_id", "event_name", "domain_group"], as_index=False)
        .agg(
            y0=("issue_year", "min"),
            y1=("end_year", "max"),
            mekong_n=("affected_id", lambda s: len(set(s) & m_ids)),
            rrd_n=("affected_id", lambda s: len(set(s) & r_ids)),
        )
    )
    summary = summary[(summary["y1"] >= year_range[0]) & (summary["y0"] <= max(year_range[1], 2025))].copy()
    summary = summary[~summary["domain_group"].eq("Admin & Provincial Changes")]
    summary["scope"] = summary.apply(
        lambda r: "Both deltas" if (r["mekong_n"] > 0 and r["rrd_n"] > 0) else ("MD" if r["mekong_n"] > 0 else "RRD"),
        axis=1,
    )
    summary["short_name"] = summary["event_id"]
    summary["x_end"] = summary.apply(lambda r: max(r["y1"], r["y0"] + 0.65), axis=1)
    summary["duration"] = summary["x_end"] - summary["y0"]
    summary = summary.sort_values(["domain_group", "y0"], ascending=[True, True])

    fig = go.Figure()
    shown_domains = set()
    for _, r in summary.iterrows():
        dg = r["domain_group"]
        dlabel = DOMAIN_LABELS.get(dg, dg)
        color = DOMAIN_COLORS.get(dg, "#475569")
        fig.add_trace(
            go.Bar(
                base=r["y0"],
                x=[r["duration"]],
                y=[r["short_name"]],
                orientation="h",
                name=dlabel,
                legendgroup=dlabel,
                showlegend=dg not in shown_domains,
                marker_color=color,
                marker_line_color="white",
                marker_line_width=0.6,
                hovertemplate=(
                    f"<b>{r['event_name']}</b><br>"
                    f"Category: {dlabel}<br>"
                    f"Period: {int(r['y0'])}-{int(r['y1'])}<br>"
                    f"Scope: {r['scope']} (MD: {int(r['mekong_n'])} provinces, RRD: {int(r['rrd_n'])} provinces)<extra></extra>"
                ),
            )
        )
        shown_domains.add(dg)

    fig.update_layout(
        barmode="overlay",
        xaxis={"title": "Year", "range": [max(1994, year_range[0] - 0.5), 2026.5]},
        yaxis={"autorange": "reversed", "tickfont": {"size": 10}},
        legend={"orientation": "h", "y": 1.07, "x": 0},
    )
    base_layout(
        fig,
        height=max(650, len(summary) * 30 + 150),
        title="Events Affecting Rice in MD and RRD (excluding administrative mergers)",
    )
    fig.update_layout(margin={"l": 140, "r": 35, "t": 110, "b": 65}, yaxis={"autorange": "reversed", "tickfont": {"size": 9}, "automargin": True})
    return fig


def build_08_dual_shocks(df: pd.DataFrame) -> go.Figure:
    mk1 = (
        df[df["region"].eq("Mekong") & df["season_id"].eq("s1")]
        .groupby("year", as_index=False)
        .agg(
            yield_qt_ha=("yield_qt_ha", "mean"),
            cdd=("consecutive_dry_days", "mean"),
        )
        .sort_values("year")
    )
    rr4 = (
        df[df["region"].eq("Red river") & df["season_id"].eq("s4")]
        .groupby("year", as_index=False)
        .agg(
            yield_qt_ha=("yield_qt_ha", "mean"),
            heat=("heat_stress_days", "mean"),
        )
        .sort_values("year")
    )

    fig = make_subplots(
        rows=2,
        cols=2,
        shared_xaxes="columns",
        vertical_spacing=0.11,
        horizontal_spacing=0.09,
        subplot_titles=(
            "MD · Winter-Spring - Yield (quintals/ha)",
            "RRD · Summer - Yield (quintals/ha)",
            "MD · Winter-Spring - Consecutive dry days",
            "RRD · Summer - Heat-stress days",
        ),
    )

    add_line(fig, mk1, x="year", y="yield_qt_ha", name="MD yield (s1)", color=REGION_COLORS["Mekong"], row=1, col=1, showlegend=False)
    add_line(fig, rr4, x="year", y="yield_qt_ha", name="RRD yield (s4)", color=REGION_COLORS["Red river"], row=1, col=2, showlegend=False)
    add_line(fig, mk1, x="year", y="cdd", name="MD dry days (s1)", color="#ea580c", row=2, col=1, showlegend=False)
    add_line(fig, rr4, x="year", y="heat", name="RRD heat stress (s4)", color="#dc2626", row=2, col=2, showlegend=False)

    for x0, x1 in [(2015, 2017), (2019, 2020.6)]:
        for r in (1, 2):
            fig.add_vrect(x0=x0, x1=x1, fillcolor="#f59e0b", opacity=0.16, line_width=0, layer="below", row=r, col=1)

    for r in (1, 2):
        fig.add_vrect(x0=2023.6, x1=2024.4, fillcolor="#ef4444", opacity=0.18, line_width=0, layer="below", row=r, col=2)

    base_layout(fig, height=620, title="Two Extreme Shocks: Prolonged MD Drought-Salinity vs. RRD Typhoon Flooding")
    return fig


def build_09_salinity_chart(salinity: pd.DataFrame) -> go.Figure:
    columns = {
        "Max. salinity at TraVinh (g/l)": ("Tra Vinh", "#0f766e"),
        "Max. salinity at CauQuan (g/l)": ("Cau Quan", "#dc2626"),
    }
    figure = go.Figure()
    data = salinity[["Year", *columns]].copy()
    for column, (name, color) in columns.items():
        data[column] = pd.to_numeric(data[column], errors="coerce")
        figure.add_trace(
            go.Scatter(
                x=data["Year"],
                y=data[column],
                mode="lines+markers",
                name=name,
                line={"color": color, "width": 2.4},
                marker={"size": 6},
                connectgaps=False,
                hovertemplate=f"Year: %{{x}}<br>{name}: %{{y:.1f}} g/L<extra></extra>",
            )
        )
    figure.add_hline(y=4.0, line_dash="dash", line_color="#b91c1c", line_width=1.2, annotation_text="4 g/L: high-risk threshold", annotation_position="top left")
    figure.add_hline(y=2.0, line_dash="dot", line_color="#d97706", line_width=1.1, annotation_text="2 g/L: initial impact threshold", annotation_position="bottom left")
    figure.add_vline(x=2016, line_dash="dash", line_color="#475569")
    base_layout(figure, height=470, title="Annual Maximum Salinity at Two MD Stations")
    figure.update_layout(xaxis_title="Year", yaxis_title="Maximum salinity (g/L)", legend={"orientation": "h", "y": 1.02, "x": 0}, margin={"l": 75, "r": 35, "t": 110, "b": 70})
    return figure


def build_10_soil_area_comparison(soil_features: list[dict[str, Any]]) -> go.Figure:
    rows = [
        {
            "region": f["properties"]["region"],
            "domsoil": f["properties"].get("domsoil", "Other"),
            "type_short": str(f["properties"].get("Type", "")).split(" within ")[0],
            "area_km2": float(f["properties"]["area_km2"]),
        }
        for f in soil_features
    ]
    df_s = pd.DataFrame(rows)
    agg = df_s.groupby(["region", "domsoil", "type_short"], as_index=False)["area_km2"].sum()
    agg["share_pct"] = agg["area_km2"] / agg.groupby("region")["area_km2"].transform("sum") * 100
    agg["region_label"] = agg["region"].map(CHART_REGION_LABELS)

    fig = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=("Soil-Area Share (%)", "Approximate Area (km²)"),
        horizontal_spacing=0.14,
    )
    codes = sorted(agg["domsoil"].unique())
    palette = px.colors.qualitative.Safe + px.colors.qualitative.Dark24
    color_map = {code: palette[i % len(palette)] for i, code in enumerate(codes)}
    for k, c in {"Jt": "#d97706", "Ge": "#0f766e", "Je": "#2563eb"}.items():
        if k in color_map:
            color_map[k] = c

    for code in codes:
        sub = agg[agg["domsoil"] == code].groupby("region_label", as_index=False).agg(
            area_km2=("area_km2", "sum"),
            share_pct=("share_pct", "sum"),
            type_short=("type_short", "first"),
        )
        fig.add_trace(
            go.Bar(
                x=sub["region_label"],
                y=sub["share_pct"],
                name=code,
                legendgroup=code,
                marker_color=color_map[code],
                hovertemplate=f"<b>{code}</b> ({sub['type_short'].iloc[0]})<br>%{{x}}: %{{y:.1f}}%<extra></extra>",
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Bar(
                x=sub["region_label"],
                y=sub["area_km2"],
                name=code,
                legendgroup=code,
                showlegend=False,
                marker_color=color_map[code],
                hovertemplate=f"<b>{code}</b><br>%{{x}}: %{{y:,.0f}} km²<extra></extra>",
            ),
            row=1,
            col=2,
        )

    base_layout(fig, height=540, title="Soil-Area Composition: Acid-Sulfate Soils in MD vs. RRD")
    fig.update_layout(barmode="stack", legend={"orientation": "h", "y": -0.22, "font": {"size": 10}}, margin={"l": 75, "r": 35, "t": 115, "b": 130})
    fig.update_yaxes(title_text="Regional area share (%)", row=1, col=1)
    fig.update_yaxes(title_text="Area (km²)", row=1, col=2)
    fig.update_xaxes(tickangle=-15, automargin=True)
    return fig


def build_11_soil_map(
    soil_features: list[dict[str, Any]],
    selected_regions: list[str] | None = None,
) -> go.Figure:
    feats = soil_features
    if selected_regions:
        feats = [f for f in soil_features if f["properties"]["region"] in selected_regions]
    codes = sorted({str(f["properties"]["domsoil"]) for f in feats})
    palette = px.colors.qualitative.Safe + px.colors.qualitative.Dark24
    color_by_code = {code: palette[i % len(palette)] for i, code in enumerate(codes)}
    for k, c in {"Jt": "#d97706", "Ge": "#0f766e", "Je": "#2563eb"}.items():
        if k in color_by_code:
            color_by_code[k] = c

    code_index = {code: i for i, code in enumerate(codes)}
    colorscale = []
    for i, code in enumerate(codes):
        colorscale.extend([[i / len(codes), color_by_code[code]], [(i + 1) / len(codes), color_by_code[code]]])

    fig = go.Figure(
        go.Choroplethmap(
            geojson={"type": "FeatureCollection", "features": feats},
            featureidkey="properties.uid",
            locations=[f["properties"]["uid"] for f in feats],
            z=[code_index[str(f["properties"]["domsoil"])] + 0.5 for f in feats],
            zmin=0,
            zmax=len(codes),
            colorscale=colorscale,
            marker={"opacity": 0.85, "line": {"width": 0.35, "color": "#ffffff"}},
            colorbar={
                "title": "Soil code",
                "tickmode": "array",
                "tickvals": [code_index[c] + 0.5 for c in codes],
                "ticktext": codes,
                "len": 0.82,
            },
            hovertext=[
                f"<b>{f['properties'].get('domsoil')} - {CHART_REGION_LABELS.get(f['properties'].get('region'), f['properties'].get('region_label'))}</b><br>"
                f"{f['properties'].get('Type', 'Unknown')}<br>"
                f"Approx. area: {f['properties'].get('area_km2', 0):,.1f} km²"
                for f in feats
            ],
            hoverinfo="text",
        )
    )
    if selected_regions == ["Mekong"]:
        center, zoom = {"lat": 9.85, "lon": 105.6}, 6.3
    elif selected_regions == ["Red river"]:
        center, zoom = {"lat": 20.85, "lon": 106.1}, 6.6
    else:
        center, zoom = {"lat": 15.1, "lon": 106.0}, 4.3

    fig.update_layout(
        height=600,
        title="Soil-Type Distribution in MD and RRD",
        map={
            "style": "white-bg",
            "layers": ESRI_LIGHT_GRAY_LAYER,
            "center": center,
            "zoom": zoom,
        },
        margin={"l": 0, "r": 50, "t": 55, "b": 0},
    )
    return fig


def build_12_soil_depth_profile(soil: pd.DataFrame) -> go.Figure:
    """Unified soil horizon profile: Y = depth (cm, inverted 0→30), X = soil factors by region"""
    specs = [
        ("pH", "phh2o_{d}_cropland_pH", "pH", "{:.2f}", "#fde68a", "#92400e"),
        ("SOC", "soc_{d}_cropland_g_kg", "g/kg", "{:.1f}", "#e7e5e4", "#44403c"),
        ("Nitrogen", "nitrogen_{d}_cropland_g_kg", "g/kg", "{:.2f}", "#dbeafe", "#1e3a8a"),
        ("Clay", "clay_{d}_cropland_pct", "%", "{:.1f}", "#fed7aa", "#9a3412"),
        ("Sand", "sand_{d}_cropland_pct", "%", "{:.1f}", "#fef9c3", "#a16207"),
        ("CEC", "cec_{d}_cropland_cmol_kg", "cmol/kg", "{:.1f}", "#ccfbf1", "#115e59"),
    ]
    horizons = [
        ("0_5cm", 0.0, 5.0),
        ("5_15cm", 5.0, 15.0),
        ("15_30cm", 15.0, 30.0),
    ]
    present_regions = [r for r in ["Mekong", "Red river"] if r in set(soil["region"])] or ["Mekong", "Red river"]

    n_factors = len(specs)
    n_reg = len(present_regions)
    group_gap = 0.28
    col_w = 0.92 if n_reg == 2 else 1.2
    group_w = n_reg * col_w

    fig = go.Figure()
    x_tick_vals, x_tick_text = [], []

    for f_idx, (fname, tmpl, unit, fmt, c_lo, c_hi) in enumerate(specs):
        vals_grid: dict[tuple[str, str], float] = {
            (dk, reg): float(soil[soil["region"].eq(reg)][tmpl.format(d=dk)].mean())
            for dk, _, _ in horizons
            for reg in present_regions
        }
        all_v = [v for v in vals_grid.values() if not math.isnan(v)]
        v_min = min(all_v) if all_v else 0.0
        v_max = max(all_v) if all_v else 1.0
        v_span = (v_max - v_min) if (v_max - v_min) > 1e-9 else 1.0

        gx0 = f_idx * (group_w + group_gap)
        x_tick_vals.append(gx0 + group_w / 2.0)
        x_tick_text.append(f"<b>{fname}</b><br>({unit})")

        for r_idx, reg in enumerate(present_regions):
            fig.add_annotation(
                x=gx0 + (r_idx + 0.5) * col_w,
                y=-1.4,
                text=f"<b>{CHART_REGION_LABELS[reg]}</b>",
                showarrow=False,
                font={"size": 10.5, "color": REGION_COLORS[reg]},
                xanchor="center",
                yanchor="middle",
            )

        for dk, y0, y1 in horizons:
            ymid = (y0 + y1) / 2.0
            for r_idx, reg in enumerate(present_regions):
                x0 = gx0 + r_idx * col_w
                x1 = x0 + col_w
                val = vals_grid[(dk, reg)]
                norm = (val - v_min) / v_span if not math.isnan(val) else 0.0
                fill_hex = lerp_hex(c_lo, c_hi, 0.15 + 0.78 * norm) if not math.isnan(val) else "#f1f5f9"
                txt_color = "#ffffff" if norm >= 0.58 else "#0f172a"

                fig.add_shape(
                    type="rect",
                    x0=x0,
                    x1=x1,
                    y0=y0,
                    y1=y1,
                    fillcolor=fill_hex,
                    line={"color": "#ffffff", "width": 1.6},
                    layer="below",
                )
                fig.add_annotation(
                    x=(x0 + x1) / 2.0,
                    y=ymid,
                    text=f"<b>{fmt.format(val) if not math.isnan(val) else '-'}</b>",
                    showarrow=False,
                    font={"size": 12.5 if (y1 - y0) >= 10 else 11.5, "color": txt_color},
                    xanchor="center",
                    yanchor="middle",
                )

    total_w = n_factors * group_w + (n_factors - 1) * group_gap
    fig.add_shape(type="line", x0=-0.12, x1=total_w + 0.12, y0=0, y1=0, line={"color": "#3f2e1f", "width": 2.6})
    for bound_y in (5.0, 15.0, 30.0):
        fig.add_shape(
            type="line",
            x0=-0.12,
            x1=total_w + 0.12,
            y0=bound_y,
            y1=bound_y,
            line={"color": "#64748b", "width": 0.9, "dash": "dot"},
        )
    for f_idx in range(1, n_factors):
        dx = f_idx * (group_w + group_gap) - group_gap / 2.0
        fig.add_shape(
            type="line",
            x0=dx,
            x1=dx,
            y0=-2.6,
            y1=30.3,
            line={"color": "#cbd5e1", "width": 1.0, "dash": "dash"},
        )

    fig.update_xaxes(
        tickmode="array",
        tickvals=x_tick_vals,
        ticktext=x_tick_text,
        range=[-0.18, total_w + 0.18],
        side="top",
        showgrid=False,
        zeroline=False,
        tickfont={"size": 12, "color": "#0f172a"},
    )
    fig.update_yaxes(
        title_text="Soil depth (cm)",
        tickmode="array",
        tickvals=[0, 2.5, 5, 10, 15, 22.5, 30],
        ticktext=["0", "0-5 cm", "5", "5-15 cm", "15", "15-30 cm", "30"],
        range=[31.2, -3.2],
        showgrid=False,
        zeroline=False,
        tickfont={"size": 11, "color": "#1e293b"},
    )
    fig.update_layout(
        template="plotly_white",
        height=560,
        title={
            "text": (
                "Cropland Soil Properties by Depth (0-30 cm)"
                "<br><sup>0 cm = soil surface; 30 cm = root zone · Darker color = higher value within each factor · Layer heights are proportional (5 / 10 / 15 cm)</sup>"
            ),
            "font": {"size": 15.5},
        },
        margin={"l": 90, "r": 30, "t": 122, "b": 40},
        plot_bgcolor="#fafaf9",
        showlegend=False,
    )
    return fig


def build_13_inputs_national(env_national: pd.DataFrame) -> go.Figure:
    ann = env_national[env_national["period"].eq("annual")].copy().sort_values("year")
    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.085,
        row_heights=[0.27, 0.28, 0.45],
        specs=[
            [{"secondary_y": False}],
            [{"secondary_y": False}],
            [{"secondary_y": True}],
        ],
        subplot_titles=(
            "National Pesticide Use (kg/ha)",
            "National Fertilizer Use and N-P-K Composition (kg/ha)",
            "Agricultural Water Withdrawal (billion m³) and Groundwater-Stress Events",
        ),
    )

    pest = ann.dropna(subset=["pesticide_usage"])
    fig.add_trace(
        go.Scatter(
            x=pest["year"],
            y=pest["pesticide_usage"],
            mode="lines+markers",
            name="Pesticide use (kg/ha)",
            line={"color": "#be123c", "width": 2.4},
            fill="tozeroy",
            fillcolor="rgba(190,18,60,0.09)",
            hovertemplate="Year: %{x}<br>Pesticide use: %{y:.2f} kg/ha<extra></extra>",
        ),
        row=1,
        col=1,
    )

    fert = ann.dropna(subset=["fertilizer_usage"])
    for col, name, color in [
        ("fertilizer_usage", "Total fertilizer", "#0f172a"),
        ("nitrogen_usage", "Nitrogen (N)", "#2563eb"),
        ("phosphorus_usage", "Phosphorus (P)", "#d97706"),
        ("potassium_usage", "Potassium (K)", "#16a34a"),
    ]:
        fig.add_trace(
            go.Scatter(
                x=fert["year"],
                y=fert[col],
                mode="lines+markers",
                name=name,
                line={"color": color, "width": 2.2 if col == "fertilizer_usage" else 1.7},
                hovertemplate=f"Year: %{{x}}<br>{name}: %{{y:.1f}} kg/ha<extra></extra>",
            ),
            row=2,
            col=1,
        )

    water = ann.dropna(subset=["agri_water_withdrawal"]).copy()
    water["bm3"] = pd.to_numeric(water["agri_water_withdrawal"], errors="coerce") / 1e9
    fig.add_trace(
        go.Bar(
            x=water["year"],
            y=water["bm3"],
            name="Agricultural water (billion m³)",
            marker_color="#0891b2",
            opacity=0.84,
            hovertemplate="Year: %{x}<br>Agricultural withdrawal: %{y:.2f} billion m³<extra></extra>",
        ),
        row=3,
        col=1,
        secondary_y=False,
    )

    share = ann.dropna(subset=["agri_water_withdrawal_share"]).copy()
    fig.add_trace(
        go.Scatter(
            x=share["year"],
            y=share["agri_water_withdrawal_share"],
            mode="lines+markers",
            name="Agriculture share (%)",
            line={"color": "#0f172a", "width": 2.0, "dash": "dash"},
            marker={"size": 4},
            hovertemplate="Year: %{x}<br>Agriculture share: %{y:.1f}%<extra></extra>",
        ),
        row=3,
        col=1,
        secondary_y=True,
    )

    crisis_bands = [
        (2000, 2005.4, "rgba(245,158,11,0.16)", "Groundwater<br>pumping rise", 88.0, "#92400e"),
        (2014.6, 2016.4, "rgba(220,38,38,0.16)", "HAZ-2015-01<br>Drought & subsidence", 89.2, "#991b1b"),
        (2018.6, 2020.4, "rgba(220,38,38,0.14)", "HAZ-2019-01<br>Salinity & subsidence", 82.0, "#991b1b"),
        (2022.6, 2023.8, "rgba(15,118,110,0.16)", "CROP-2023-01<br>AWD adoption", 89.2, "#0f766e"),
    ]
    for x0, x1, fillc, txt, ytxt, tcolor in crisis_bands:
        fig.add_vrect(x0=x0, x1=x1, fillcolor=fillc, line_width=0, layer="below", row=3, col=1)
        fig.add_annotation(
            x=(x0 + x1) / 2.0,
            y=ytxt,
            text=f"<b>{txt}</b>",
            showarrow=False,
            font={"size": 8.6, "color": tcolor},
            bgcolor="rgba(255,255,255,0.88)",
            borderpad=2,
            row=3,
            col=1,
        )

    fig.add_vline(x=2017, line_dash="dot", line_color="#1d4ed8", line_width=1.5, row=3, col=1)
    fig.add_annotation(
        x=2017,
        y=62.0,
        text="POL-2017-01 (Resolution 120)<br>Limit groundwater extraction",
        showarrow=True,
        arrowhead=2,
        ax=-25,
        ay=30,
        font={"size": 8.4, "color": "#1e3a8a"},
        bgcolor="rgba(239,246,255,0.94)",
        bordercolor="#93c5fd",
        borderpad=2,
        row=3,
        col=1,
    )

    fig.update_yaxes(title_text="kg/ha", row=1, col=1)
    fig.update_yaxes(title_text="kg/ha", row=2, col=1)
    fig.update_yaxes(title_text="billion m³", range=[45, 95], row=3, col=1, secondary_y=False)
    fig.update_yaxes(title_text="Agriculture share (%)", range=[91.5, 96.8], row=3, col=1, secondary_y=True)
    fig.update_xaxes(title_text="Year", row=3, col=1)

    base_layout(
        fig,
        height=890,
        title="National Chemical Inputs and Agricultural Water Use Amid MD Groundwater Stress (1995-2024)",
    )
    fig.update_layout(
        legend={"orientation": "h", "y": 1.03, "x": 0},
        margin={"l": 75, "r": 75, "t": 140, "b": 65},
    )
    return fig


def build_14_econ_margin_fob(econ_year: pd.DataFrame) -> go.Figure:
    ey = econ_year[econ_year["year"].between(1995, 2025)].copy().sort_values("year")
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.10,
        subplot_titles=(
            "Fertilizer Cost Pressure: Global Urea Price / Farm-Gate Paddy Price",
            "FOB Price of 5% Broken Rice: Vietnam vs. Thailand (USD/tonne)",
        ),
    )

    up = ey.dropna(subset=["urea_paddy_ratio"])
    fig.add_trace(
        go.Bar(
            x=up["year"],
            y=up["urea_paddy_ratio"],
            name="Urea-to-paddy price ratio",
            marker_color=[
                "#dc2626" if v >= 1.4 else ("#f59e0b" if v >= 1.1 else "#0f766e")
                for v in up["urea_paddy_ratio"]
            ],
            hovertemplate="Year: %{x}<br>Urea-to-paddy ratio: %{y:.2f}<extra></extra>",
        ),
        row=1,
        col=1,
    )
    fig.add_hline(y=1.0, line_dash="dash", line_color="#475569", row=1, col=1, annotation_text="Parity (1.0)")

    fob_vn = ey.dropna(subset=["rice5_viet_fob_usd_t"])
    fob_th = ey.dropna(subset=["rice5_thai_fob_usd_t"])
    add_line(fig, fob_vn, x="year", y="rice5_viet_fob_usd_t", name="Vietnam 5% broken rice (FOB)", color="#0f766e", row=2, col=1, y_label="USD/tonne")
    add_line(fig, fob_th, x="year", y="rice5_thai_fob_usd_t", name="Thailand 5% broken rice (FOB)", color="#2563eb", dash="dash", row=2, col=1, y_label="USD/tonne")

    fig.add_annotation(x=2022, y=2.25, text="2022: 2.25×", showarrow=True, arrowhead=2, ay=-22, font={"size": 9, "color": "#b91c1c"}, row=1, col=1)
    fig.add_annotation(x=2008, y=1.80, text="2008: 1.80×", showarrow=True, arrowhead=2, ay=-18, font={"size": 9, "color": "#b91c1c"}, row=1, col=1)

    base_layout(fig, height=660, title="Farm-Gate Margins and Export Prices Under Input-Cost Pressure")
    fig.update_layout(legend={"orientation": "h", "y": 1.03, "x": 0}, margin={"l": 75, "r": 35, "t": 125, "b": 65})
    fig.update_xaxes(title_text="Year", row=2, col=1)
    return fig


def build_15_decision_matrix(
    df: pd.DataFrame,
    econ_province: pd.DataFrame,
) -> go.Figure:
    recent_env = df[df["year"].between(2015, 2024)].copy()
    prov_env = recent_env.groupby(["region", "province_id", "province_name"], as_index=False).agg(
        cwd=("climatic_water_deficit", "mean"),
        cdd=("consecutive_dry_days", "mean"),
        heat=("heat_stress_days", "mean"),
        vpd=("vpd_max", "mean"),
        yield_cv=("yield_qt_ha", lambda s: float(s.std() / s.mean() * 100) if s.notna().sum() >= 3 and s.mean() > 0 else np.nan),
        area_total=("area_kha", "sum"),
    )
    stress_cols = ["cwd", "cdd", "heat", "vpd", "yield_cv"]
    z_parts = [
        (prov_env[c] - prov_env[c].mean()) / (prov_env[c].std() if prov_env[c].std() > 1e-9 else 1.0)
        for c in stress_cols
    ]
    prov_env["risk_index"] = sum(z_parts) / len(z_parts)

    recent_econ = econ_province[econ_province["year"].between(2020, 2024)].groupby(
        "province_id", as_index=False
    ).agg(
        income_agri_share_pct=("income_agri_share_pct", "mean"),
        rice_revenue_mvnd_ha=("rice_revenue_mvnd_ha", "mean"),
        grdp_per_capita_mvnd=("grdp_per_capita_mvnd", "mean"),
    )

    m = prov_env.merge(recent_econ, on="province_id", how="inner")
    m["region_label"] = m["region"].map(CHART_REGION_LABELS)

    fig = px.scatter(
        m,
        x="income_agri_share_pct",
        y="risk_index",
        size="area_total",
        color="region_label",
        text="province_name",
        color_discrete_map={
            CHART_REGION_LABELS["Mekong"]: REGION_COLORS["Mekong"],
            CHART_REGION_LABELS["Red river"]: REGION_COLORS["Red river"],
        },
        hover_data={
            "income_agri_share_pct": ":.1f",
            "risk_index": ":.2f",
            "rice_revenue_mvnd_ha": ":.1f",
            "grdp_per_capita_mvnd": ":.1f",
            "area_total": ":,.0f",
            "province_name": True,
        },
        labels={
            "income_agri_share_pct": "Mean agricultural income share, 2020-2024 (%)",
            "risk_index": "Environmental and yield-variability risk (z-score)",
            "region_label": "Region",
            "area_total": "Total rice area, 2015-2024 (thousand ha)",
            "rice_revenue_mvnd_ha": "Rice revenue (million VND/ha)",
            "grdp_per_capita_mvnd": "GRDP per capita (million VND)",
        },
    )
    fig.update_traces(
        marker={"opacity": 0.88, "line": {"width": 1, "color": "white"}},
        textposition="top center",
        textfont={"size": 8, "color": "#334155"},
        cliponaxis=False,
    )
    x_mid = float(m["income_agri_share_pct"].median()) if not m.empty else 15.0
    fig.add_vline(x=x_mid, line_dash="dash", line_color="#64748b", line_width=1)
    fig.add_hline(y=0.0, line_dash="dash", line_color="#64748b", line_width=1)

    base_layout(fig, height=650, title="Policy Priorities: Environmental Risk vs. Agricultural Income Dependence")
    fig.update_layout(legend={"orientation": "h", "y": 1.03, "x": 0}, margin={"l": 85, "r": 45, "t": 115, "b": 90})
    return fig
