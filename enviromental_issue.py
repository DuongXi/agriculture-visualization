"""Build analytical storytelling charts and HTML report for Mekong & Red River Delta rice."""

from __future__ import annotations

import argparse
import html
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
from plotly.subplots import make_subplots
from shapely.geometry import GeometryCollection, MultiPolygon, Polygon, mapping, shape
from shapely.ops import transform as shapely_transform
from shapely.ops import unary_union


ROOT = Path(__file__).resolve().parent
GOLD = ROOT / "rice_yield" / "Data" / "Gold"

SEASON_NAMES = {
    "s1": "Đông Xuân",
    "s2": "Hè Thu – Thu Đông",
    "s3": "Vụ Xuân",
    "s4": "Vụ Mùa",
}
REGION_NAMES = {
    "Mekong": "Đồng bằng sông Cửu Long",
    "Red river": "Đồng bằng sông Hồng",
}
REGION_SHORT = {
    "Mekong": "ĐBSCL",
    "Red river": "ĐBSH",
}
REGION_COLORS = {
    "Mekong": "#0f766e",
    "Red river": "#2563eb",
}
GEO_REGION_TO_KEY = {
    "Mekong Delta": "Mekong",
    "Red River Delta": "Red river",
}

SOIL_METRICS = {
    "pH (0–30 cm)": ("phh2o_0_30cm_cropland_pH", "pH"),
    "SOC (g/kg)": ("soc_0_30cm_cropland_g_kg", "g/kg"),
    "Sét (%)": ("clay_0_30cm_cropland_pct", "%"),
    "Cát (%)": ("sand_0_30cm_cropland_pct", "%"),
    "Nitơ (g/kg)": ("nitrogen_0_30cm_cropland_g_kg", "g/kg"),
    "CEC (cmol/kg)": ("cec_0_30cm_cropland_cmol_kg", "cmol/kg"),
}

ENV_HEATMAP_OPTIONS = {
    "Thiếu hụt nước khí hậu (CWD)": ("climatic_water_deficit", "mm", "RdYlBu_r"),
    "Ngày khô liên tiếp (CDD)": ("consecutive_dry_days", "ngày", "YlOrRd"),
    "Ngày stress nhiệt": ("heat_stress_days", "ngày", "OrRd"),
    "VPD cực đại (kPa)": ("vpd_max", "kPa", "YlOrRd"),
    "Bốc thoát hơi tham chiếu (ET0)": ("reference_et0", "mm", "YlOrBr"),
    "Độ ẩm đất vùng rễ": ("root_zone_soil_wetness", "tỷ lệ", "YlGnBu"),
}

DOMAIN_LABELS = {
    "Hazards & Disasters": "Thiên tai & cực đoan",
    "Epidemics": "Dịch bệnh",
    "Crop Changes": "Chuyển đổi cây trồng",
    "Policy Changes": "Chính sách & đất đai",
    "Trade Changes": "Thương mại",
    "Admin & Provincial Changes": "Hành chính",
}

DOMAIN_COLORS = {
    "Hazards & Disasters": "#dc2626",
    "Epidemics": "#9333ea",
    "Crop Changes": "#16a34a",
    "Policy Changes": "#2563eb",
    "Trade Changes": "#ea580c",
    "Admin & Provincial Changes": "#64748b",
}

ESRI_LIGHT_GRAY_LAYER = [
    {
        "below": "traces",
        "sourcetype": "raster",
        "sourceattribution": "&copy; Esri, HERE, Garmin, OpenStreetMap",
        "source": [
            "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"
        ],
    }
]


def read_csv(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(f"Không tìm thấy dữ liệu cần thiết: {path}")
    return pd.read_csv(path)


def load_story_data() -> dict[str, Any]:
    rice = read_csv(GOLD / "fact_rice_production.csv")
    environment = read_csv(GOLD / "fact_environmental.csv")
    agro = read_csv(GOLD / "fact_agroclimate_season.csv")
    provinces = read_csv(GOLD / "dim_province.csv")
    soil = read_csv(GOLD / "fact_soilgrid.csv")
    soil.columns = soil.columns.str.strip()

    join_keys = ["province_id", "year", "season_id"]
    rice_environment = (
        rice.merge(environment, on=join_keys, how="left", validate="one_to_one", suffixes=("", "_env"))
        .merge(
            agro[
                [
                    "province_id",
                    "year",
                    "season_id",
                    "t2m_mean_c",
                    "t2m_max_c",
                    "t2m_min_c",
                    "rainfall_mm",
                    "solar_mj_m2_day",
                    "rh_pct",
                ]
            ],
            on=join_keys,
            how="left",
            validate="one_to_one",
        )
        .merge(
            provinces[["province_id", "province_name"]],
            on="province_id",
            how="left",
            validate="many_to_one",
        )
    )
    rice_environment["province_name"] = rice_environment["province_name"].fillna(
        rice_environment["province_id"]
    )

    soil_by_province = soil.merge(
        provinces[["province_id", "region", "province_name"]],
        on="province_id",
        how="left",
        validate="one_to_one",
    )

    # Deduplicate exact duplicate rows in fact_economic_province_year (796 -> 398)
    econ_province = (
        read_csv(GOLD / "fact_economic_province_year.csv")
        .drop_duplicates(subset=["province_id", "year"])
        .merge(
            provinces[["province_id", "province_name"]],
            on="province_id",
            how="left",
            validate="many_to_one",
        )
    )
    econ_province["province_name"] = econ_province["province_name"].fillna(
        econ_province["province_id"]
    )
    econ_year = read_csv(GOLD / "fact_economic_year.csv")

    salinity = read_csv(
        ROOT / "rice_yield" / "Data" / "Bronze" / "MekongSalinity" / "Max. salinity.csv"
    )
    event_facts = read_csv(GOLD / "fact_events.csv")
    event_dimensions = read_csv(GOLD / "dim_events.csv")
    env_national = read_csv(
        ROOT / "rice_yield" / "Data" / "Silver" / "Environment" / "env_national_silver.csv"
    )

    return {
        "rice_environment": rice_environment,
        "provinces": provinces,
        "soil_by_province": soil_by_province,
        "econ_province": econ_province,
        "econ_year": econ_year,
        "salinity": salinity,
        "event_facts": event_facts,
        "event_dimensions": event_dimensions,
        "pesticide": env_national,
        "env_national": env_national,
    }


def polygonal_geometry(geometry: Any) -> Polygon | MultiPolygon | None:
    if isinstance(geometry, (Polygon, MultiPolygon)):
        return geometry
    if isinstance(geometry, GeometryCollection):
        parts = [
            part
            for part in geometry.geoms
            if isinstance(part, (Polygon, MultiPolygon))
        ]
        return unary_union(parts) if parts else None
    return None


def _approx_area_km2(geometry: Polygon | MultiPolygon) -> float:
    lat0 = geometry.centroid.y
    kx = 111.320 * math.cos(math.radians(lat0))
    ky = 110.574
    projected = shapely_transform(lambda x, y: (x * kx, y * ky), geometry)
    return float(projected.area)


def load_two_region_soil_features() -> list[dict[str, Any]]:
    soil_path = ROOT / "geo" / "soilmap.geojson"
    region_path = ROOT / "geo" / "vietnam_two_regions.geojson"
    soil_geo = json.loads(soil_path.read_text(encoding="utf-8"))
    regions_geo = json.loads(region_path.read_text(encoding="utf-8"))

    clipped_features: list[dict[str, Any]] = []
    for region_feature in regions_geo["features"]:
        geo_name = region_feature["properties"]["Name"]
        region_key = GEO_REGION_TO_KEY.get(geo_name, geo_name)
        region_geom = shape(region_feature["geometry"])
        for idx, feature in enumerate(soil_geo["features"]):
            clipped = polygonal_geometry(shape(feature["geometry"]).intersection(region_geom))
            if clipped is None or clipped.is_empty:
                continue
            area_km2 = _approx_area_km2(clipped)
            if area_km2 < 1.0:
                continue
            props = dict(feature["properties"])
            props["region"] = region_key
            props["region_label"] = REGION_NAMES.get(region_key, geo_name)
            props["area_km2"] = round(area_km2, 1)
            props["uid"] = f"{region_key}_{props.get('gid', idx)}"
            clipped_features.append({
                "type": "Feature",
                "properties": props,
                "geometry": json.loads(json.dumps(mapping(clipped))),
            })
    return clipped_features


def _filter_region_years(
    df: pd.DataFrame,
    selected_regions: list[str],
    year_range: tuple[int, int],
) -> pd.DataFrame:
    out = df.copy()
    if "region" in out.columns and selected_regions:
        out = out[out["region"].isin(selected_regions)]
    if "year" in out.columns:
        out = out[out["year"].between(year_range[0], year_range[1])]
    return out


def aggregate_annual(data: pd.DataFrame) -> pd.DataFrame:
    grouped = data.groupby(["region", "season_id", "year"], as_index=False, observed=True)
    return grouped.agg(
        yield_qt_ha=("yield_qt_ha", "mean"),
        yield_observations=("yield_qt_ha", "count"),
        area_kha=("area_kha", lambda values: values.sum(min_count=1)),
        production_kt=("production_kt", lambda values: values.sum(min_count=1)),
    )


def _base_layout(fig: go.Figure, *, height: int, title: str) -> go.Figure:
    fig.update_layout(
        template="plotly_white",
        height=height,
        title={"text": title, "font": {"size": 16}},
        margin={"l": 50, "r": 25, "t": 72, "b": 48},
        hovermode="x unified" if any(t.type == "scatter" and getattr(t, "mode", "") != "markers" for t in fig.data) else "closest",
    )
    return fig


def _add_line(
    figure: go.Figure,
    data: pd.DataFrame,
    *,
    x: str,
    y: str,
    name: str,
    color: str,
    row: int | None = None,
    col: int | None = None,
    dash: str = "solid",
    customdata: Any = None,
    showlegend: bool = True,
    y_label: str | None = None,
) -> None:
    trace = go.Scatter(
        x=data[x],
        y=data[y],
        mode="lines+markers",
        name=name,
        legendgroup=name,
        showlegend=showlegend,
        line={"color": color, "dash": dash, "width": 2.2},
        marker={"size": 4.5},
        customdata=customdata,
        hovertemplate=(
            f"<b>{name}</b><br>Năm: %{{x}}<br>{y_label or name}: %{{y:,.2f}}"
            + ("<br>Số tỉnh có dữ liệu: %{customdata}" if customdata is not None else "")
            + "<extra></extra>"
        ),
    )
    if row is not None and col is not None:
        figure.add_trace(trace, row=row, col=col)
    else:
        figure.add_trace(trace)


# ==================== ACT I: PRODUCTION FOUNDATIONS ====================

def build_01_yield_overview(annual: pd.DataFrame) -> go.Figure:
    figure = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.075,
        subplot_titles=(
            "Năng suất trung bình tỉnh có dữ liệu (tạ/ha)",
            "Tổng diện tích gieo trồng (nghìn ha)",
            "Tổng sản lượng thu hoạch (nghìn tấn)",
        ),
    )
    metrics = [
        ("yield_qt_ha", "yield_observations", "Năng suất (tạ/ha)"),
        ("area_kha", None, "Diện tích (nghìn ha)"),
        ("production_kt", None, "Sản lượng (nghìn tấn)"),
    ]
    dashes = {"s1": "solid", "s2": "dash", "s3": "solid", "s4": "dash"}
    for row, (metric, count_col, label) in enumerate(metrics, start=1):
        for (region, season_id), group in annual.groupby(["region", "season_id"], sort=True):
            group = group.sort_values("year")
            _add_line(
                figure,
                group,
                x="year",
                y=metric,
                name=f"{REGION_SHORT[region]} · {SEASON_NAMES[season_id]}",
                color=REGION_COLORS[region],
                dash=dashes.get(season_id, "solid"),
                row=row,
                col=1,
                customdata=group[count_col] if count_col else None,
                showlegend=row == 1,
                y_label=label,
            )
    figure.update_yaxes(title_text="tạ/ha", row=1, col=1)
    figure.update_yaxes(title_text="nghìn ha", row=2, col=1)
    figure.update_yaxes(title_text="nghìn tấn", row=3, col=1)
    figure.update_xaxes(title_text="Năm", row=3, col=1)
    _base_layout(figure, height=780, title="Lúa hai đồng bằng (tách riêng vùng & mùa vụ)")
    figure.update_layout(legend={"orientation": "h", "y": 1.07, "x": 0})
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
    comp["region_label"] = comp["region"].map(REGION_NAMES)

    # Exclude extreme Hậu Giang split artifact (+748% because only 2004 exists in 1995-2004)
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
            REGION_NAMES["Mekong"]: REGION_COLORS["Mekong"],
            REGION_NAMES["Red river"]: REGION_COLORS["Red river"],
        },
        hover_data={
            "area_pct": ":.1f",
            "yield_diff": ":.2f",
            "prod_l": ":,.0f",
            "region_label": False,
            "province_name": False,
        },
        labels={
            "area_pct": "Thay đổi tổng diện tích lúa (%): 2015–2024 vs 1995–2004",
            "yield_diff": "Thay đổi năng suất trung bình (tạ/ha)",
            "region_label": "Vùng",
            "prod_l": "Sản lượng 2015–2024 (nghìn tấn)",
        },
    )
    fig.update_traces(textposition="top center", textfont={"size": 10}, marker={"opacity": 0.85, "line": {"width": 1, "color": "white"}})
    fig.add_vline(x=0, line_dash="dash", line_color="#64748b", line_width=1)
    y_med = float(comp["yield_diff"].median()) if not comp.empty else 10.0
    fig.add_hline(y=y_med, line_dash="dot", line_color="#64748b", line_width=1)

    fig.add_annotation(xref="paper", yref="paper", x=0.98, y=0.96, text="<b>Mở rộng & Bứt phá</b><br>(Kiên Giang, An Giang, Bạc Liêu...)", showarrow=False, font={"size": 11, "color": "#0f766e"}, align="right")
    fig.add_annotation(xref="paper", yref="paper", x=0.02, y=0.96, text="<b>Thu hẹp nhưng Thâm canh</b><br>(ĐBSH, Cần Thơ, Tiền Giang...)", showarrow=False, font={"size": 11, "color": "#2563eb"}, align="left")
    fig.add_annotation(xref="paper", yref="paper", x=0.02, y=0.05, text="<b>Áp lực / Chuyển đổi mạnh</b><br>(giảm diện tích & tăng chậm)", showarrow=False, font={"size": 11, "color": "#b45309"}, align="left")

    title = "Phân hóa cấp tỉnh: Thay đổi diện tích vs Năng suất (1995–2004 → 2015–2024)"
    if note_hg:
        title += " · đã loại Hậu Giang (mới tách tỉnh 2004)"
    _base_layout(fig, height=540, title=title)
    fig.update_layout(legend={"orientation": "h", "y": 1.08, "x": 0})
    return fig


# ==================== ACT II: CLIMATE & ENVIRONMENT STRESS ====================

def build_03_climate_shift(df: pd.DataFrame) -> go.Figure:
    sub = df[df["year"].between(1995, 2004) | df["year"].between(2015, 2024)].copy()
    sub["period"] = np.where(sub["year"] <= 2004, "1995–2004", "2015–2024")
    sub["rs_label"] = sub["region"].map(REGION_SHORT) + " · " + sub["season_id"].map(SEASON_NAMES)

    metrics = [
        ("heat_stress_days", "Ngày stress nhiệt (ngày)"),
        ("vpd_max", "VPD cực đại (kPa)"),
        ("climatic_water_deficit", "Thiếu hụt nước khí hậu (mm)"),
        ("consecutive_dry_days", "Ngày khô liên tiếp (ngày)"),
    ]
    fig = make_subplots(
        rows=2,
        cols=2,
        subplot_titles=[label for _, label in metrics],
        horizontal_spacing=0.12,
        vertical_spacing=0.18,
    )
    order = [
        "ĐBSCL · Đông Xuân",
        "ĐBSCL · Hè Thu – Thu Đông",
        "ĐBSH · Vụ Xuân",
        "ĐBSH · Vụ Mùa",
    ]
    for idx, (col, unit_label) in enumerate(metrics):
        row, c = idx // 2 + 1, idx % 2 + 1
        agg = sub.groupby(["rs_label", "period"], as_index=False)[col].mean()
        present_order = [o for o in order if o in set(agg["rs_label"])]
        for period, pcolor in [("1995–2004", "#94a3b8"), ("2015–2024", "#dc2626")]:
            p_df = agg[agg["period"] == period].set_index("rs_label").reindex(present_order).reset_index()
            fig.add_trace(
                go.Bar(
                    x=p_df["rs_label"],
                    y=p_df[col],
                    name=period,
                    legendgroup=period,
                    showlegend=idx == 0,
                    marker_color=pcolor,
                    text=[f"{v:.1f}" if pd.notna(v) else "" for v in p_df[col]],
                    textposition="outside",
                    hovertemplate=f"<b>%{{x}}</b> ({period})<br>{unit_label}: %{{y:.2f}}<extra></extra>",
                ),
                row=row,
                col=c,
            )
    _base_layout(fig, height=620, title="Dịch chuyển áp lực khí hậu giữa 1995–2004 và 2015–2024")
    fig.update_layout(barmode="group", legend={"orientation": "h", "y": 1.09, "x": 0})
    return fig


def build_04_env_heatmap(
    df: pd.DataFrame,
    metric_label: str = "Thiếu hụt nước khí hậu (CWD)",
    season_filter: str = "Tất cả",
) -> go.Figure:
    col, unit, colorscale = ENV_HEATMAP_OPTIONS[metric_label]
    sub = df.copy()
    if season_filter != "Tất cả":
        sub = sub[sub["season_id"] == season_filter]
    piv = (
        sub.assign(prov_label=sub["region"].map(REGION_SHORT) + " | " + sub["province_name"])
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
            hovertemplate="Tỉnh: %{y}<br>Năm: %{x}<br>" + f"{metric_label}: %{{z:.2f}} {unit}<extra></extra>",
        )
    )
    s_txt = SEASON_NAMES.get(season_filter, "Trung bình các vụ") if season_filter != "Tất cả" else "Trung bình các vụ"
    _base_layout(fig, height=620, title=f"Điểm nóng {metric_label} theo tỉnh × năm ({s_txt})")
    fig.update_xaxes(title_text="Năm")
    return fig


def build_05_detrended_correlation(df: pd.DataFrame) -> go.Figure:
    env_cols = {
        "climatic_water_deficit": "Thiếu hụt nước (CWD)",
        "consecutive_dry_days": "Ngày khô liên tiếp",
        "heat_stress_days": "Ngày stress nhiệt",
        "vpd_max": "VPD cực đại",
        "reference_et0": "ET0 tham chiếu",
        "root_zone_soil_wetness": "Ẩm đất vùng rễ",
        "t2m_mean_c": "Nhiệt độ TB",
        "t2m_max_c": "Nhiệt độ tối đa",
        "rainfall_mm": "Lượng mưa",
    }
    work = df.dropna(subset=["yield_qt_ha"]).copy()
    for c in ["yield_qt_ha", *env_cols.keys()]:
        if c in work.columns:
            work[f"{c}_dm"] = work[c] - work.groupby(["province_id", "season_id"])[c].transform("mean")

    groups = [
        ("Mekong", "s1", "ĐBSCL · Đông Xuân"),
        ("Mekong", "s2", "ĐBSCL · Hè Thu–Thu Đông"),
        ("Red river", "s3", "ĐBSH · Vụ Xuân"),
        ("Red river", "s4", "ĐBSH · Vụ Mùa"),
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
            row_txt.append(f"{r:+.2f}" if pd.notna(r) else "—")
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
            colorbar={"title": "r (khử TB tỉnh)", "thickness": 14},
            hovertemplate="Vùng–vụ: %{y}<br>Chỉ số: %{x}<br>Tương quan r = %{z:+.3f}<extra></extra>",
        )
    )
    _base_layout(
        fig,
        height=390,
        title="Tương quan khử trung bình tỉnh–vụ giữa biến động năng suất và khí hậu",
    )
    fig.update_layout(margin={"l": 180, "r": 25, "t": 72, "b": 70})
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
            "Năng suất trung bình (tạ/ha)",
            "Ngày khô liên tiếp (ngày)",
            "Thiếu hụt nước khí hậu (mm)",
        ),
    )
    metrics = [
        ("yield_qt_ha", "Năng suất (tạ/ha)"),
        ("consecutive_dry_days", "Ngày khô liên tiếp"),
        ("climatic_water_deficit", "Thiếu hụt nước khí hậu"),
    ]
    for row, (metric, label) in enumerate(metrics, start=1):
        for season_id, group in annual.groupby("season_id", sort=True):
            group = group.sort_values("year")
            _add_line(
                figure,
                group,
                x="year",
                y=metric,
                name=SEASON_NAMES[season_id],
                color="#0f766e" if season_id == "s1" else "#ea580c",
                row=row,
                col=1,
                showlegend=row == 1,
                y_label=label,
            )
    figure.update_yaxes(title_text="tạ/ha", row=1, col=1)
    figure.update_yaxes(title_text="ngày", row=2, col=1)
    figure.update_yaxes(title_text="mm", row=3, col=1)
    figure.update_xaxes(title_text="Năm", row=3, col=1)
    _base_layout(figure, height=700, title="ĐBSCL: Đối chiếu mùa khô (Đông Xuân) và mùa mưa (Hè Thu–Thu Đông)")
    figure.update_layout(legend={"orientation": "h", "y": 1.07, "x": 0})
    return figure


# ==================== ACT III: EVENTS, SHOCKS & SALINITY ====================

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
        lambda r: "Cả hai vùng" if (r["mekong_n"] > 0 and r["rrd_n"] > 0) else ("ĐBSCL" if r["mekong_n"] > 0 else "ĐBSH"),
        axis=1,
    )
    summary["short_name"] = summary["event_id"] + " · " + summary["event_name"].str.slice(0, 44)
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
                    f"Nhóm: {dlabel}<br>"
                    f"Thời gian: {int(r['y0'])}–{int(r['y1'])}<br>"
                    f"Phạm vi: {r['scope']} (ĐBSCL: {int(r['mekong_n'])} tỉnh, ĐBSH: {int(r['rrd_n'])} tỉnh)<extra></extra>"
                ),
            )
        )
        shown_domains.add(dg)

    fig.update_layout(
        barmode="overlay",
        xaxis={"title": "Năm", "range": [max(1994, year_range[0] - 0.5), 2026.5]},
        yaxis={"autorange": "reversed", "tickfont": {"size": 10}},
        legend={"orientation": "h", "y": 1.07, "x": 0},
    )
    _base_layout(
        fig,
        height=max(560, min(920, len(summary) * 24 + 130)),
        title="Dòng thời gian sự kiện tác động lúa gạo ĐBSCL & ĐBSH (loại trừ sáp nhập hành chính)",
    )
    fig.update_layout(margin={"l": 280, "r": 25, "t": 85, "b": 48})
    return fig


def build_08_dual_shocks(df: pd.DataFrame) -> go.Figure:
    mk1 = (
        df[df["region"].eq("Mekong") & df["season_id"].eq("s1")]
        .groupby("year", as_index=False)
        .agg(
            yield_qt_ha=("yield_qt_ha", "mean"),
            cwd=("climatic_water_deficit", "mean"),
            cdd=("consecutive_dry_days", "mean"),
        )
        .sort_values("year")
    )
    rr4 = (
        df[df["region"].eq("Red river") & df["season_id"].eq("s4")]
        .groupby("year", as_index=False)
        .agg(
            yield_qt_ha=("yield_qt_ha", "mean"),
            rain=("rainfall_mm", "mean"),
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
            "ĐBSCL · Đông Xuân — Năng suất (tạ/ha)",
            "ĐBSH · Vụ Mùa — Năng suất (tạ/ha)",
            "ĐBSCL · Đông Xuân — Ngày khô liên tiếp (ngày)",
            "ĐBSH · Vụ Mùa — Ngày stress nhiệt (ngày)",
        ),
    )

    _add_line(fig, mk1, x="year", y="yield_qt_ha", name="Năng suất ĐBSCL s1", color=REGION_COLORS["Mekong"], row=1, col=1, showlegend=False)
    _add_line(fig, rr4, x="year", y="yield_qt_ha", name="Năng suất ĐBSH s4", color=REGION_COLORS["Red river"], row=1, col=2, showlegend=False)
    _add_line(fig, mk1, x="year", y="cdd", name="Ngày khô ĐBSCL s1", color="#ea580c", row=2, col=1, showlegend=False)
    _add_line(fig, rr4, x="year", y="heat", name="Stress nhiệt ĐBSH s4", color="#dc2626", row=2, col=2, showlegend=False)

    # Highlight El Niño 2015-2016 and 2019-2020 on Mekong
    for x0, x1, txt in [(2015, 2017, "HAZ-2015-01 (−16,1%)"), (2019, 2020.6, "HAZ-2019-01")]:
        for r in (1, 2):
            fig.add_vrect(x0=x0, x1=x1, fillcolor="#f59e0b", opacity=0.16, line_width=0, layer="below", row=r, col=1)
        fig.add_annotation(x=(x0 + x1) / 2, y=73, text=txt, showarrow=False, font={"size": 10, "color": "#b45309"}, row=1, col=1)

    # Highlight Super Typhoon Yagi 2024 on Red River Delta
    for r in (1, 2):
        fig.add_vrect(x0=2023.6, x1=2024.4, fillcolor="#ef4444", opacity=0.18, line_width=0, layer="below", row=r, col=2)
    fig.add_annotation(x=2024, y=44.5, text="Yagi 2024 (−17,3%)", showarrow=True, arrowhead=2, ax=-45, ay=22, font={"size": 10, "color": "#b91c1c"}, row=1, col=2)

    _base_layout(fig, height=580, title="Đối chiếu hai dạng cú sốc: Hạn–mặn kéo dài (ĐBSCL) vs Bão ngập cấp tính (ĐBSH)")
    return fig


def build_09_salinity_chart(salinity: pd.DataFrame) -> go.Figure:
    columns = {
        "Max. salinity at TraVinh (g/l)": ("Trà Vinh", "#0f766e"),
        "Max. salinity at CauQuan (g/l)": ("Cầu Quan", "#dc2626"),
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
                hovertemplate=f"Năm: %{{x}}<br>{name}: %{{y:.1f}} g/l<extra></extra>",
            )
        )
    figure.add_hline(y=4.0, line_dash="dash", line_color="#b91c1c", line_width=1.2, annotation_text="Ngưỡng 4 g/l (cảnh báo mặn cao cho lúa)", annotation_position="top left")
    figure.add_hline(y=2.0, line_dash="dot", line_color="#d97706", line_width=1.1, annotation_text="Ngưỡng 2 g/l (bắt đầu ảnh hưởng)", annotation_position="bottom left")
    figure.add_vline(x=2016, line_dash="dash", line_color="#475569", annotation_text="2016", annotation_position="top")
    _base_layout(figure, height=430, title="Độ mặn cực đại theo năm tại hai trạm ĐBSCL (Trà Vinh & Cầu Quan)")
    figure.update_layout(xaxis_title="Năm", yaxis_title="Độ mặn cực đại (g/l)", legend={"orientation": "h", "y": 1.09, "x": 0})
    return figure


# ==================== ACT IV: SOIL, CHEMICALS & WATER ====================

def build_10_soil_area_comparison(soil_features: list[dict[str, Any]]) -> go.Figure:
    rows = [
        {
            "region": f["properties"]["region"],
            "domsoil": f["properties"].get("domsoil", "Khác"),
            "type_short": str(f["properties"].get("Type", "")).split(" within ")[0],
            "area_km2": float(f["properties"]["area_km2"]),
        }
        for f in soil_features
    ]
    df_s = pd.DataFrame(rows)
    agg = df_s.groupby(["region", "domsoil", "type_short"], as_index=False)["area_km2"].sum()
    agg["share_pct"] = agg["area_km2"] / agg.groupby("region")["area_km2"].transform("sum") * 100
    agg["region_label"] = agg["region"].map(REGION_NAMES)
    agg["soil_label"] = agg["domsoil"] + " (" + agg["type_short"].str.slice(0, 26) + ")"

    fig = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=("Tỷ trọng diện tích loại đất (%)", "Diện tích thực tế xấp xỉ (km²)"),
        horizontal_spacing=0.14,
    )
    codes = sorted(agg["domsoil"].unique())
    palette = px.colors.qualitative.Safe + px.colors.qualitative.Dark24
    color_map = {code: palette[i % len(palette)] for i, code in enumerate(codes)}
    # Make Jt (Thionic Fluvisols / acid sulfate) stand out in warm amber-red
    if "Jt" in color_map:
        color_map["Jt"] = "#d97706"
    if "Ge" in color_map:
        color_map["Ge"] = "#0f766e"
    if "Je" in color_map:
        color_map["Je"] = "#2563eb"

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
                name=f"{code} · {sub['type_short'].iloc[0]}",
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

    _base_layout(fig, height=480, title="Cơ cấu diện tích loại đất thực tế: ĐBSCL chiếm 35,9% đất phèn (Jt) vs ĐBSH 2,0%")
    fig.update_layout(barmode="stack", legend={"orientation": "h", "y": -0.18, "font": {"size": 10}})
    fig.update_yaxes(title_text="% diện tích vùng", row=1, col=1)
    fig.update_yaxes(title_text="km²", row=1, col=2)
    return fig


def build_11_soil_map(soil_features: list[dict[str, Any]], selected_regions: list[str] | None = None) -> go.Figure:
    feats = soil_features
    if selected_regions:
        feats = [f for f in soil_features if f["properties"]["region"] in selected_regions]
    codes = sorted({str(f["properties"]["domsoil"]) for f in feats})
    palette = px.colors.qualitative.Safe + px.colors.qualitative.Dark24
    color_by_code = {code: palette[i % len(palette)] for i, code in enumerate(codes)}
    if "Jt" in color_by_code:
        color_by_code["Jt"] = "#d97706"
    if "Ge" in color_by_code:
        color_by_code["Ge"] = "#0f766e"
    if "Je" in color_by_code:
        color_by_code["Je"] = "#2563eb"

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
                "title": "Mã đất",
                "tickmode": "array",
                "tickvals": [code_index[c] + 0.5 for c in codes],
                "ticktext": codes,
                "len": 0.82,
            },
            hovertext=[
                f"<b>{f['properties'].get('domsoil')} — {f['properties'].get('region_label')}</b><br>"
                f"{f['properties'].get('Type', 'Không rõ')}<br>"
                f"Diện tích xấp xỉ: {f['properties'].get('area_km2', 0):,.1f} km²"
                for f in feats
            ],
            hoverinfo="text",
        )
    )
    if selected_regions == ["Mekong"]:
        center, zoom = {"lat": 9.9, "lon": 105.6}, 6.6
    elif selected_regions == ["Red river"]:
        center, zoom = {"lat": 20.9, "lon": 106.1}, 6.9
    else:
        center, zoom = {"lat": 15.3, "lon": 106.3}, 4.8

    fig.update_layout(
        height=580,
        title="Bản đồ phân bố loại đất hai vùng (nền Esri miễn phí, không cần API key)",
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
    specs = [
        ("pH cropland", "phh2o_{d}_cropland_pH", "pH"),
        ("SOC (g/kg)", "soc_{d}_cropland_g_kg", "g/kg"),
        ("Nitơ (g/kg)", "nitrogen_{d}_cropland_g_kg", "g/kg"),
        ("Sét (%)", "clay_{d}_cropland_pct", "%"),
        ("CEC (cmol/kg)", "cec_{d}_cropland_cmol_kg", "cmol/kg"),
        ("Cát (%)", "sand_{d}_cropland_pct", "%"),
    ]
    depths = [("0_5cm", "0–5 cm"), ("5_15cm", "5–15 cm"), ("15_30cm", "15–30 cm")]
    fig = make_subplots(
        rows=2,
        cols=3,
        subplot_titles=[t for t, _, _ in specs],
        horizontal_spacing=0.10,
        vertical_spacing=0.22,
    )
    for idx, (label, tmpl, unit) in enumerate(specs):
        row, col = idx // 3 + 1, idx % 3 + 1
        for region in ["Mekong", "Red river"]:
            sub = soil[soil["region"].eq(region)]
            means = [sub[tmpl.format(d=dk)].mean() for dk, _ in depths]
            fig.add_trace(
                go.Scatter(
                    x=[dl for _, dl in depths],
                    y=means,
                    mode="lines+markers",
                    name=REGION_NAMES[region],
                    legendgroup=region,
                    showlegend=idx == 0,
                    line={"color": REGION_COLORS[region], "width": 2.5},
                    marker={"size": 8},
                    hovertemplate=f"{REGION_NAMES[region]}<br>Tầng %{{x}}: %{{y:.2f}} {unit}<extra></extra>",
                ),
                row=row,
                col=col,
            )
        fig.update_yaxes(title_text=unit, row=row, col=col)
    _base_layout(fig, height=580, title="Hồ sơ đất cropland theo độ sâu (tầng mặt → tầng rễ, trung bình tỉnh)")
    fig.update_layout(legend={"orientation": "h", "y": 1.11, "x": 0})
    return fig


def build_13_inputs_national(env_national: pd.DataFrame) -> go.Figure:
    ann = env_national[env_national["period"].eq("annual")].copy().sort_values("year")
    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.08,
        subplot_titles=(
            "Thuốc bảo vệ thực vật (kg/ha)",
            "Phân bón vô cơ & cơ cấu N–P–K (kg/ha)",
            "Lượng nước rút cho nông nghiệp (tỷ m³)",
        ),
    )

    pest = ann.dropna(subset=["pesticide_usage"])
    fig.add_trace(
        go.Scatter(
            x=pest["year"],
            y=pest["pesticide_usage"],
            mode="lines+markers",
            name="Thuốc BVTV (kg/ha)",
            line={"color": "#be123c", "width": 2.5},
            fill="tozeroy",
            fillcolor="rgba(190,18,60,0.08)",
            hovertemplate="Năm: %{x}<br>Thuốc BVTV: %{y:.2f} kg/ha<extra></extra>",
        ),
        row=1,
        col=1,
    )

    fert = ann.dropna(subset=["fertilizer_usage"])
    for col, name, color in [
        ("fertilizer_usage", "Tổng phân bón", "#0f172a"),
        ("nitrogen_usage", "Đạm (N)", "#2563eb"),
        ("phosphorus_usage", "Lân (P)", "#d97706"),
        ("potassium_usage", "Kali (K)", "#16a34a"),
    ]:
        fig.add_trace(
            go.Scatter(
                x=fert["year"],
                y=fert[col],
                mode="lines+markers",
                name=name,
                line={"color": color, "width": 2.2 if col == "fertilizer_usage" else 1.8},
                hovertemplate=f"Năm: %{{x}}<br>{name}: %{{y:.1f}} kg/ha<extra></extra>",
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
            name="Nước nông nghiệp (tỷ m³)",
            marker_color="#0891b2",
            hovertemplate="Năm: %{x}<br>Rút nước NN: %{y:.1f} tỷ m³<extra></extra>",
        ),
        row=3,
        col=1,
    )

    _base_layout(fig, height=740, title="Dấu chân hóa chất & nước nông nghiệp cấp quốc gia (1995–2024)")
    fig.update_layout(legend={"orientation": "h", "y": 1.07, "x": 0})
    fig.update_xaxes(title_text="Năm", row=3, col=1)
    return fig


# ==================== ACT V: ECONOMICS & DECISION-MAKING ====================

def build_14_econ_margin_fob(econ_year: pd.DataFrame) -> go.Figure:
    ey = econ_year[econ_year["year"].between(1995, 2025)].copy().sort_values("year")
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.10,
        subplot_titles=(
            "Áp lực chi phí phân bón: Tỷ số giá Urê thế giới / giá Lúa tại ruộng",
            "Giá xuất khẩu FOB gạo 5% tấm: Việt Nam vs Thái Lan (USD/tấn)",
        ),
    )

    up = ey.dropna(subset=["urea_paddy_ratio"])
    fig.add_trace(
        go.Bar(
            x=up["year"],
            y=up["urea_paddy_ratio"],
            name="Tỷ số Urea / Lúa",
            marker_color=[
                "#dc2626" if v >= 1.4 else ("#f59e0b" if v >= 1.1 else "#0f766e")
                for v in up["urea_paddy_ratio"]
            ],
            hovertemplate="Năm: %{x}<br>Urea/Lúa: %{y:.2f}<extra></extra>",
        ),
        row=1,
        col=1,
    )
    fig.add_hline(y=1.0, line_dash="dash", line_color="#475569", row=1, col=1, annotation_text="Ngưỡng 1,0")

    fob_vn = ey.dropna(subset=["rice5_viet_fob_usd_t"])
    fob_th = ey.dropna(subset=["rice5_thai_fob_usd_t"])
    _add_line(fig, fob_vn, x="year", y="rice5_viet_fob_usd_t", name="Gạo 5% Việt Nam (FOB)", color="#0f766e", row=2, col=1, y_label="USD/tấn")
    _add_line(fig, fob_th, x="year", y="rice5_thai_fob_usd_t", name="Gạo 5% Thái Lan (FOB)", color="#2563eb", dash="dash", row=2, col=1, y_label="USD/tấn")

    fig.add_annotation(x=2022, y=2.25, text="2022: 2,25× (cú sốc phân bón)", showarrow=True, arrowhead=2, ay=-22, font={"size": 10, "color": "#b91c1c"}, row=1, col=1)
    fig.add_annotation(x=2008, y=1.80, text="2008: 1,80×", showarrow=True, arrowhead=2, ay=-18, font={"size": 10, "color": "#b91c1c"}, row=1, col=1)

    _base_layout(fig, height=620, title="Biên lợi nhuận & giá xuất khẩu: Khi chi phí đầu vào bóp nghẹt nông dân")
    fig.update_layout(legend={"orientation": "h", "y": 1.08, "x": 0})
    fig.update_xaxes(title_text="Năm", row=2, col=1)
    return fig


def build_15_decision_matrix(
    df: pd.DataFrame,
    econ_province: pd.DataFrame,
) -> go.Figure:
    # Environmental stress composite z-score per province (2015–2024)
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
    z_parts = []
    for c in stress_cols:
        std = prov_env[c].std()
        z_parts.append((prov_env[c] - prov_env[c].mean()) / (std if std > 1e-9 else 1.0))
    prov_env["risk_index"] = sum(z_parts) / len(z_parts)

    recent_econ = econ_province[econ_province["year"].between(2020, 2024)].groupby(
        "province_id", as_index=False
    ).agg(
        income_agri_share_pct=("income_agri_share_pct", "mean"),
        rice_revenue_mvnd_ha=("rice_revenue_mvnd_ha", "mean"),
        grdp_per_capita_mvnd=("grdp_per_capita_mvnd", "mean"),
        poverty_rate_pct=("poverty_rate_pct", "mean"),
    )

    m = prov_env.merge(recent_econ, on="province_id", how="inner")
    m["region_label"] = m["region"].map(REGION_NAMES)

    fig = px.scatter(
        m,
        x="income_agri_share_pct",
        y="risk_index",
        size="area_total",
        color="region_label",
        text="province_name",
        color_discrete_map={
            REGION_NAMES["Mekong"]: REGION_COLORS["Mekong"],
            REGION_NAMES["Red river"]: REGION_COLORS["Red river"],
        },
        hover_data={
            "income_agri_share_pct": ":.1f",
            "risk_index": ":.2f",
            "rice_revenue_mvnd_ha": ":.1f",
            "grdp_per_capita_mvnd": ":.1f",
            "area_total": ":,.0f",
            "region_label": False,
            "province_name": False,
        },
        labels={
            "income_agri_share_pct": "Tỷ trọng thu nhập nông nghiệp TB 2020–2024 (%)",
            "risk_index": "Chỉ số rủi ro môi trường & biến động năng suất (z-score)",
            "region_label": "Vùng",
            "area_total": "Tổng diện tích lúa 2015–2024 (nghìn ha)",
            "rice_revenue_mvnd_ha": "Doanh thu lúa (triệu đ/ha)",
            "grdp_per_capita_mvnd": "GRDP/người (triệu đ)",
        },
    )
    fig.update_traces(textposition="top center", textfont={"size": 10}, marker={"opacity": 0.88, "line": {"width": 1, "color": "white"}})
    x_mid = float(m["income_agri_share_pct"].median()) if not m.empty else 15.0
    fig.add_vline(x=x_mid, line_dash="dash", line_color="#64748b", line_width=1)
    fig.add_hline(y=0.0, line_dash="dash", line_color="#64748b", line_width=1)

    fig.add_annotation(xref="paper", yref="paper", x=0.98, y=0.97, text="<b>Ưu tiên 1: Thích ứng & Chuyển đổi</b><br>(Phụ thuộc NN cao + Rủi ro cao)", showarrow=False, font={"size": 11, "color": "#b91c1c"}, align="right", bgcolor="rgba(254,242,242,0.8)", borderpad=4)
    fig.add_annotation(xref="paper", yref="paper", x=0.02, y=0.97, text="<b>Ưu tiên 2: Bảo vệ hạ tầng chống cực đoan</b><br>(Phụ thuộc NN thấp + Rủi ro cao)", showarrow=False, font={"size": 11, "color": "#b45309"}, align="left", bgcolor="rgba(255,251,235,0.8)", borderpad=4)
    fig.add_annotation(xref="paper", yref="paper", x=0.98, y=0.04, text="<b>Ưu tiên 3: Tăng giá trị & Giảm hóa chất</b><br>(Phụ thuộc NN cao + Rủi ro thấp/TB)", showarrow=False, font={"size": 11, "color": "#0f766e"}, align="right", bgcolor="rgba(240,253,250,0.8)", borderpad=4)
    fig.add_annotation(xref="paper", yref="paper", x=0.02, y=0.04, text="<b>Ưu tiên 4: Giữ đất lúa lõi & Đô thị hóa</b><br>(Phụ thuộc NN thấp + Rủi ro thấp/TB)", showarrow=False, font={"size": 11, "color": "#2563eb"}, align="left", bgcolor="rgba(239,246,255,0.8)", borderpad=4)

    _base_layout(fig, height=580, title="Ma trận ưu tiên ra quyết định: Rủi ro môi trường vs Phụ thuộc thu nhập nông nghiệp")
    fig.update_layout(legend={"orientation": "h", "y": 1.08, "x": 0})
    return fig


def build_story_dashboard_catalog(
    data: dict[str, Any],
    *,
    selected_regions: list[str] | None = None,
    year_range: tuple[int, int] = (1995, 2024),
    env_heatmap_metric: str = "Thiếu hụt nước khí hậu (CWD)",
    env_heatmap_season: str = "Tất cả",
) -> list[dict[str, Any]]:
    """Build the full 15-chart analytical story catalog for the Streamlit Dashboard tab."""
    regions = selected_regions if selected_regions else ["Mekong", "Red river"]
    joined = _filter_region_years(data["rice_environment"], regions, year_range)
    annual = aggregate_annual(joined)
    soil = data["soil_by_province"][data["soil_by_province"]["region"].isin(regions)]
    soil_features = load_two_region_soil_features()
    econ_p = data["econ_province"][data["econ_province"]["region"].isin(regions)]
    econ_y = data["econ_year"]
    env_nat = data["env_national"]
    salinity = data["salinity"]

    # Dynamic key stats for narrative accuracy
    mk_s1 = data["rice_environment"][
        data["rice_environment"]["region"].eq("Mekong") & data["rice_environment"]["season_id"].eq("s1")
    ].groupby("year")["yield_qt_ha"].mean()
    rr_s4 = data["rice_environment"][
        data["rice_environment"]["region"].eq("Red river") & data["rice_environment"]["season_id"].eq("s4")
    ].groupby("year")["yield_qt_ha"].mean()
    mk_drop_16 = ((mk_s1.loc[2016] / mk_s1.loc[2015]) - 1) * 100
    rr_drop_24 = ((rr_s4.loc[2024] / rr_s4.loc[2023]) - 1) * 100
    sal_16 = salinity.loc[salinity["Year"].eq(2016)].iloc[0]

    return [
        {
            "id": "01_overview",
            "act": "Hồi 1 · Bức tranh nền",
            "category": "Sản xuất & Đất lúa",
            "title": "1. Năng suất, diện tích và sản lượng lúa (1995–2024)",
            "question": "Hai đồng bằng tăng sản lượng bằng cách mở rộng diện tích hay tăng năng suất?",
            "insight": (
                "Cả hai vùng đều tăng mạnh năng suất theo mùa vụ riêng biệt, nhưng quỹ đạo diện tích đối lập: "
                "ĐBSH giảm diện tích ở cả 11/11 tỉnh song vẫn giữ sản lượng nhờ thâm canh; ĐBSCL duy trì vai trò vựa lúa "
                "với vụ Đông Xuân (s1) có năng suất cao hơn hẳn Hè Thu–Thu Đông (s2)."
            ),
            "decision": "Không gộp mùa vụ khi lập kế hoạch an ninh lương thực; theo dõi song song năng suất và xu hướng co hẹp đất lúa.",
            "caveat": "Năng suất là trung bình không gia quyền các tỉnh có dữ liệu; số tỉnh khuyết thay đổi ở các năm đầu.",
            "figure": build_01_yield_overview(annual),
        },
        {
            "id": "02_province_quadrant",
            "act": "Hồi 1 · Bức tranh nền",
            "category": "Sản xuất & Đất lúa",
            "title": "2. Phân hóa cấp tỉnh: Thay đổi diện tích vs Năng suất",
            "question": "Tỉnh nào đang mở rộng lúa, tỉnh nào thâm canh trên quỹ đất giảm, tỉnh nào chững lại?",
            "insight": (
                "Bến Tre nổi bật ở nhóm dễ tổn thương (−41,9% diện tích, năng suất gần đi ngang +0,94 tạ/ha). "
                "Ngược lại Kiên Giang, An Giang, Đồng Tháp, Long An mở rộng cả diện tích lẫn năng suất; toàn bộ 11 tỉnh ĐBSH "
                "thu hẹp diện tích nhưng vẫn nâng năng suất rõ rệt."
            ),
            "decision": "Phân bổ nguồn lực khác nhau: không ép giữ nguyên diện tích lúa ở tỉnh ven biển năng suất thấp như Bến Tre, mà hỗ trợ chuyển đổi sinh kế thích ứng.",
            "caveat": "Hậu Giang bị loại khỏi biểu đồ phân tán vì mới tách năm 2004 (làm lệch % thay đổi so với 1995–2004).",
            "figure": build_02_province_quadrant(data["rice_environment"]),
        },
        {
            "id": "03_climate_shift",
            "act": "Hồi 2 · Áp lực khí hậu",
            "category": "Môi trường & Khí hậu",
            "title": "3. Dịch chuyển áp lực khí hậu giữa 1995–2004 và 2015–2024",
            "question": "Áp lực nhiệt và thiếu nước đang thay đổi nhanh hơn ở vùng nào?",
            "insight": (
                "ĐBSCL có nền VPD cực đại (~2,7 kPa) và ET0 cao hơn, nhưng ĐBSH chứng kiến mức tăng số ngày stress nhiệt "
                "nhanh gấp 2,7–3,2 lần (Vụ Xuân: 0,78 → 2,09 ngày; Vụ Mùa: 0,81 → 2,56 ngày)."
            ),
            "decision": "Đừng chỉ tập trung dự án thích ứng nhiệt/nước vào ĐBSCL — ĐBSH cần sớm chuẩn bị giống chịu nhiệt và lịch gieo né cao điểm nắng nóng.",
            "caveat": "So sánh trung bình hai thập kỷ giúp giảm nhiễu thời tiết từng năm nhưng làm mờ các năm cực đoan đơn lẻ.",
            "figure": build_03_climate_shift(joined),
        },
        {
            "id": "04_env_heatmap",
            "act": "Hồi 2 · Áp lực khí hậu",
            "category": "Môi trường & Khí hậu",
            "title": "4. Heatmap điểm nóng môi trường theo tỉnh × năm",
            "question": "Điểm nóng hạn khô, stress nhiệt hoặc VPD tập trung ở tỉnh nào và năm nào?",
            "insight": (
                "Cho phép quét nhanh toàn bộ 24 tỉnh × 30 năm để nhận diện cụm năm cực đoan liên vùng "
                "(như 2015–2016, 2019–2020 ở ĐBSCL và các đợt nắng nóng gia tăng giai đoạn sau 2015 ở ĐBSH)."
            ),
            "decision": "Dùng bản đồ nhiệt để khoanh vùng tỉnh ưu tiên đặt trạm quan trắc tự động, cảnh báo sớm và bảo hiểm nông nghiệp.",
            "caveat": "Có thể đổi chỉ số và mùa vụ ngay ở thanh điều khiển phía trên để soi riêng từng khía cạnh rủi ro.",
            "figure": build_04_env_heatmap(joined, env_heatmap_metric, env_heatmap_season),
        },
        {
            "id": "05_detrended_corr",
            "act": "Hồi 2 · Áp lực khí hậu",
            "category": "Môi trường & Khí hậu",
            "title": "5. Tương quan khử trung bình tỉnh–vụ: Năng suất vs Khí hậu",
            "question": "Khi loại bỏ khác biệt địa lý, biến khí hậu nào thực sự đồng biến với năng suất?",
            "insight": (
                "Ở ĐBSCL vụ Hè Thu–Thu Đông (s2), thiếu hụt nước khí hậu (CWD) tương quan âm rõ nhất với năng suất (r = −0,29). "
                "Ở ĐBSH, biến động nhiệt độ tối đa/VPD lại đi kèm tương quan dương nhẹ — phản ánh giai đoạn đầu tư giống/phân bón song hành hoặc đủ nước tưới."
            ),
            "decision": "Không dùng một mô hình cảnh báo khí hậu chung cho cả hai vùng; phải xây dựng ngưỡng rủi ro riêng theo từng vùng–mùa vụ.",
            "caveat": "Tương quan không chứng minh quan hệ nhân quả và chưa kiểm soát sâu bệnh, giống mới, phân bón hay thủy lợi.",
            "figure": build_05_detrended_correlation(joined),
        },
        {
            "id": "06_mekong_season",
            "act": "Hồi 2 · Áp lực khí hậu",
            "category": "Môi trường & Khí hậu",
            "title": "6. Hai mùa vụ ĐBSCL: Khô (Đông Xuân) vs Mưa (Hè Thu–Thu Đông)",
            "question": "Tại sao vụ Đông Xuân khô hơn nhưng năng suất lại cao hơn vụ Hè Thu–Thu Đông?",
            "insight": (
                "Vụ Đông Xuân (s1) có ngày khô liên tiếp cao hơn nhiều (13,8 vs 2,9 ngày) và CWD dương (+58,7 vs −119,4 mm), "
                "nhưng năng suất TB đạt 60,1 tạ/ha so với 46,5 tạ/ha của s2 — do lịch mùa vụ có bức xạ nắng tốt hơn, ít ngập úng và được ưu tiên thủy lợi."
            ),
            "decision": "Bảo vệ nguồn nước ngọt cho vụ Đông Xuân (mùa giá trị cao nhất) và áp dụng tưới ướt–khô xen kẽ (AWD) để tiết kiệm nước.",
            "caveat": "Khác biệt phản ánh cả yếu tố lịch gieo, bức xạ, sâu bệnh và đầu tư canh tác chứ không chỉ lượng mưa.",
            "figure": build_06_mekong_season_comparison(data["rice_environment"]),
        },
        {
            "id": "07_event_timeline",
            "act": "Hồi 3 · Cú sốc & Sự kiện",
            "category": "Sự kiện & Thiên tai",
            "title": "7. Dòng thời gian sự kiện tác động hai vùng (1995–2025)",
            "question": "Những cú sốc thiên tai, dịch bệnh, chính sách và thương mại nào chồng lấp nhau?",
            "insight": (
                "Các sự kiện môi trường không diễn ra đơn lẻ: sau hạn mặn HAZ-2015-01 là Nghị quyết 120 (POL-2017-01), "
                "tiếp theo là hạn mặn 2019–2020 trùng COVID-19 (EPI-2020-01), rồi Đề án 1 triệu ha lúa phát thải thấp (CROP-2023-01) "
                "và bão Yagi 2024 (HAZ-2024-01) ở ĐBSH."
            ),
            "decision": "Thiết kế chính sách ứng phó đa rủi ro (kết hợp bảo hiểm thiên tai + tín dụng + quỹ bình ổn đầu vào) thay vì phản ứng từng sự kiện rời rạc.",
            "caveat": "Thời gian hiển thị dựa trên khoảng issue_year–end_year của từng sự kiện trong dim/fact_events; cần đối chiếu phạm vi tỉnh chịu tác động thực tế.",
            "figure": build_07_event_timeline(
                data["event_facts"], data["event_dimensions"], data["provinces"], (year_range[0], max(year_range[1], 2025))
            ),
        },
        {
            "id": "08_dual_shocks",
            "act": "Hồi 3 · Cú sốc & Sự kiện",
            "category": "Sự kiện & Thiên tai",
            "title": "8. Hai dạng cú sốc cực đoan: Hạn mặn ĐBSCL vs Bão Yagi ĐBSH",
            "question": "Mức sụt giảm năng suất thực tế trong các cú sốc lớn nhất lớn đến đâu?",
            "insight": (
                f"ĐBSCL Đông Xuân giảm {mk_drop_16:.1f}% năm 2016 ({mk_s1.loc[2015]:.1f} → {mk_s1.loc[2016]:.1f} tạ/ha) "
                f"và sụt tiếp năm 2020 (hạn mặn kéo dài). ĐBSH Vụ Mùa vốn rất ổn định suốt 2019–2023 nhưng giảm đột ngột "
                f"{rr_drop_24:.1f}% năm 2024 ({rr_s4.loc[2023]:.1f} → {rr_s4.loc[2024]:.1f} tạ/ha) khi siêu bão Yagi đổ bộ cả 11 tỉnh."
            ),
            "decision": "Đầu tư thích ứng khác nhau: ĐBSCL cần tích trữ nước ngọt, cống ngăn mặn & luân canh lúa–tôm; ĐBSH cần giống lúa cứng cây, tiêu úng nhanh & thu hoạch sớm né bão cuối vụ Mùa.",
            "caveat": "Sự trùng khớp thời gian gợi mở mạnh giả thuyết nhưng vẫn cần tách ảnh hưởng dịch bệnh/giống/điều hành thủy lợi.",
            "figure": build_08_dual_shocks(data["rice_environment"]),
        },
        {
            "id": "09_salinity",
            "act": "Hồi 3 · Cú sốc & Sự kiện",
            "category": "Sự kiện & Thiên tai",
            "title": "9. Độ mặn cực đại theo năm tại hai trạm ĐBSCL",
            "question": "Cú sốc xâm nhập mặn 2016 vượt ngưỡng chịu đựng của cây lúa bao nhiêu lần?",
            "insight": (
                f"Năm 2016, độ mặn cực đại đạt {sal_16['Max. salinity at TraVinh (g/l)']:.1f} g/l tại Trà Vinh "
                f"và {sal_16['Max. salinity at CauQuan (g/l)']:.1f} g/l tại Cầu Quan — vượt gấp 3,6–4,1 lần ngưỡng cảnh báo cao 4 g/l."
            ),
            "decision": "Mở rộng mạng lưới đo mặn công khai thời gian thực và đặt lịch xuống giống sớm hơn tại dải ven biển Trà Vinh, Sóc Trăng, Bến Tre, Bạc Liêu.",
            "caveat": "Dữ liệu chỉ gồm 2 trạm đo (1991–2016), chưa có số đo sau 2016 và không đại diện cho toàn vùng ĐBSCL.",
            "figure": build_09_salinity_chart(salinity),
        },
        {
            "id": "10_soil_area_compare",
            "act": "Hồi 4 · Đất, Hóa chất & Nước",
            "category": "Đất đai & Tài nguyên",
            "title": "10. Cơ cấu diện tích loại đất thực tế: Đất phèn ĐBSCL vs ĐBSH",
            "question": "Tính theo diện tích km² thực tế (không phải đếm polygon), nền đất hai vùng khác nhau ở điểm cốt lõi nào?",
            "insight": (
                "ĐBSCL có tới ~35,9% diện tích là đất phèn/tiềm ẩn phèn (Jt — Thionic Fluvisols, ~14.383 km²), "
                "trong khi ĐBSH chỉ có 2,0% Jt và chiếm ưu thế bởi đất phù sa/gley (Ge 39,5%, Je 17,5%) và đất đồi vùng rìa (Ao 26,0%)."
            ),
            "decision": "Khô hạn ở ĐBSCL không chỉ là thiếu nước mà còn kéo theo rủi ro xì phèn–mặn trên diện tích đất Jt rất lớn — cần quản lý mực nước ngầm và rửa phèn thận trọng.",
            "caveat": "Diện tích được tính xấp xỉ theo phép chiếu cục bộ WGS84 từ bản đồ loại đất tĩnh (không phản ánh suy thoái đất theo năm).",
            "figure": build_10_soil_area_comparison(soil_features),
        },
        {
            "id": "11_soil_map",
            "act": "Hồi 4 · Đất, Hóa chất & Nước",
            "category": "Đất đai & Tài nguyên",
            "title": "11. Bản đồ không gian các loại đất hai đồng bằng",
            "question": "Các dải đất phèn (Jt) và đất phù sa (Ge/Je) phân bố không gian ra sao?",
            "insight": (
                "Lớp đất Jt tập trung dày đặc ở vùng bán đảo Cà Mau, Đồng Tháp Mười và Tứ giác Long Xuyên — trùng khớp với "
                "vành đai dễ tổn thương hạn mặn và các địa bàn trọng điểm trong Nghị quyết 120 / Đề án 1 triệu ha."
            ),
            "decision": "Quy hoạch vùng trồng lúa lõi và vùng chuyển đổi lúa–tôm/cây ăn trái phải bám sát ranh giới mã đất Jt/Od thay vì chỉ theo địa giới hành chính.",
            "caveat": "Bản đồ dùng nền Esri miễn phí (không cần API key); mã đất phản ánh lớp tổng hợp quy mô vùng, không thay thế khảo sát thổ nhưỡng cấp xã/thửa.",
            "figure": build_11_soil_map(soil_features, regions),
        },
        {
            "id": "12_soil_depth_profile",
            "act": "Hồi 4 · Đất, Hóa chất & Nước",
            "category": "Đất đai & Tài nguyên",
            "title": "12. Hồ sơ hóa lý đất cropland theo độ sâu (0–5, 5–15, 15–30 cm)",
            "question": "Sự khác biệt giữa tầng đất mặt và tầng rễ gợi ý gì cho canh tác và bón phân?",
            "insight": (
                "Đất ĐBSCL giàu carbon hữu cơ (SOC tầng mặt ~40,6 g/kg vs 29,1 ở ĐBSH), giàu nitơ và CEC cao hơn "
                "(giữ dinh dưỡng tốt hơn) nhưng pH thấp hơn (hơi chua: 5,88–5,94 vs 6,01–6,08). Ở ĐBSH, SOC giảm mạnh xuống 16,9 g/kg ở tầng 15–30 cm."
            ),
            "decision": "Tăng cường bổ sung hữu cơ/trả rơm rạ tại chỗ (tránh đốt rơm) ở ĐBSH; ở ĐBSCL theo dõi độ chua pH đất và tránh lạm dụng đạm gây chua hóa thêm.",
            "caveat": "Dữ liệu SoilGrids tổng hợp cấp tỉnh (24 tỉnh), không phản ánh biến động theo thời gian hoặc khác biệt giữa các ruộng.",
            "figure": build_12_soil_depth_profile(soil),
        },
        {
            "id": "13_inputs_national",
            "act": "Hồi 4 · Đất, Hóa chất & Nước",
            "category": "Đất đai & Tài nguyên",
            "title": "13. Dấu chân hóa chất & nước nông nghiệp cấp quốc gia (1995–2024)",
            "question": "Để giữ năng suất cao trước áp lực môi trường, ngành nông nghiệp đang phải đánh đổi bao nhiêu hóa chất và nước?",
            "insight": (
                "Thuốc BVTV tăng gần 3,8 lần (3,69 kg/ha năm 1995 → 13,90 kg/ha năm 2023–2024, đặc biệt vọt lên sau 2020). "
                "Phân bón vô cơ tăng lên đỉnh ~460 kg/ha (2021) rồi giảm nhẹ về ~420 kg/ha (2024); lượng nước rút NN tăng từ ~57 lên ~76 tỷ m³/năm."
            ),
            "decision": "Tăng sản lượng dựa vào hóa chất không còn bền vững cả về sinh thái lẫn chi phí — cần nhân rộng gói kỹ thuật IPM, '3 giảm 3 tăng', '1 phải 5 giảm' và AWD.",
            "caveat": "Đây là số liệu cấp quốc gia (env_national_silver), KHÔNG tách riêng ĐBSCL/ĐBSH hay riêng cây lúa — chỉ dùng làm bối cảnh cảnh báo vĩ mô.",
            "figure": build_13_inputs_national(env_nat),
        },
        {
            "id": "14_econ_margin_fob",
            "act": "Hồi 5 · Kinh tế & Ra quyết định",
            "category": "Kinh tế & Chính sách",
            "title": "14. Cú sốc chi phí phân bón (Urea/Lúa) & Giá xuất khẩu FOB",
            "question": "Rủi ro môi trường có phải áp lực duy nhất lên thu nhập nông dân trồng lúa?",
            "insight": (
                "Không! Năm 2022, tỷ số giá Urê thế giới / giá Lúa tại ruộng vọt lên 2,25 (gấp đôi mức bình thường), "
                "vượt cả đỉnh khủng hoảng 2008 (1,80). Trong khi đó gạo 5% Việt Nam thường bán thấp hơn Thái Lan 20–70 USD/tấn, "
                "làm biên lợi nhuận nông dân dễ tổn thương ngay cả trong năm được mùa."
            ),
            "decision": "Giảm phụ thuộc phân đạm vô cơ (bón cân đối/hữu cơ) là chiến lược kép: vừa giảm phát thải & ô nhiễm nước, vừa bảo vệ nông dân trước cú sốc giá phân bón toàn cầu.",
            "caveat": "Dữ liệu giá là giá tham chiếu quốc gia/thế giới; chi phí vận chuyển và giá thực mua tại từng địa phương có thể chênh lệch.",
            "figure": build_14_econ_margin_fob(econ_y),
        },
        {
            "id": "15_decision_matrix",
            "act": "Hồi 5 · Kinh tế & Ra quyết định",
            "category": "Kinh tế & Chính sách",
            "title": "15. Ma trận ưu tiên ra quyết định: Rủi ro môi trường vs Phụ thuộc nông nghiệp",
            "question": "Với nguồn lực có hạn, nên ưu tiên can thiệp trước vào nhóm tỉnh nào và bằng giải pháp gì?",
            "insight": (
                "Ghép chỉ số rủi ro môi trường tổng hợp (z-score từ CWD, CDD, stress nhiệt, VPD và độ biến động năng suất 2015–2024) "
                "với tỷ trọng thu nhập nông nghiệp (2020–2024) giúp chia rõ 24 tỉnh thành 4 nhóm hành động chính sách cụ thể."
            ),
            "decision": (
                "• Góc trên phải (Rủi ro cao + Phụ thuộc NN cao): Ưu tiên số 1 cho thủy lợi thích ứng, bảo hiểm cây trồng & Đề án 1 triệu ha (CROP-2023-01).\n"
                "• Góc trên trái (Rủi ro cao + Đã đa dạng hóa): Đầu tư hạ tầng chống cực đoan/tiêu úng & chuẩn bị giống chống sốc.\n"
                "• Góc dưới phải (Rủi ro TB/thấp + Phụ thuộc NN cao): Tăng giá trị thương hiệu gạo chất lượng cao, giảm phân bón/thuốc BVTV.\n"
                "• Góc dưới trái (Đô thị hóa/thu nhập cao): Khóa chặt vùng lúa lõi năng suất cao (POL-2024-01) và chuyển đổi có hạn mức."
            ),
            "caveat": "Chỉ số rủi ro tổng hợp lấy trọng số đều 5 biến (CWD, CDD, stress nhiệt, VPD, CV năng suất) để thăm dò — khi hoạch định chính thức cần hiệu chỉnh trọng số theo mục tiêu từng tỉnh.",
            "figure": build_15_decision_matrix(data["rice_environment"], econ_p),
        },
    ]


def build_environmental_dashboard_items(
    data: dict[str, Any],
) -> list[tuple[str, str, go.Figure]]:
    """Backwards-compatible helper returning (title, description, figure) tuples."""
    catalog = build_story_dashboard_catalog(data)
    return [
        (
            item["title"],
            f"{item['insight']} → Quyết định: {item['decision']}",
            item["figure"],
        )
        for item in catalog
    ]


def chart_section(
    item: dict[str, Any],
    *,
    include_plotlyjs: bool | str,
) -> str:
    chart_html = pio.to_html(
        item["figure"],
        full_html=False,
        include_plotlyjs=include_plotlyjs,
        config={"responsive": True, "displaylogo": False},
    )
    return (
        '<section class="story-card">'
        f'<div class="act-badge">{html.escape(item["act"])} · {html.escape(item["category"])}</div>'
        f"<h2>{html.escape(item['title'])}</h2>"
        f'<p class="story-note"><b>Câu hỏi:</b> {html.escape(item["question"])}</p>'
        f'<p class="story-note"><b>Phân tích:</b> {html.escape(item["insight"])}</p>'
        f'<p class="decision-box"><b>Gợi ý quyết định:</b> {html.escape(item["decision"])}</p>'
        f"{chart_html}"
        f'<p class="caveat">Lưu ý dữ liệu: {html.escape(item["caveat"])}</p>'
        "</section>"
    )


def build_report(data: dict[str, Any]) -> str:
    catalog = build_story_dashboard_catalog(data)
    sections = [
        chart_section(item, include_plotlyjs="cdn" if idx == 0 else False)
        for idx, item in enumerate(catalog)
    ]
    return """<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Câu chuyện môi trường, kinh tế & lúa gạo: ĐBSCL và ĐBSH</title>
  <style>
    :root { color-scheme: light; font-family: Inter, "Segoe UI", sans-serif; }
    body { margin: 0; background: #f1f5f9; color: #172033; }
    header { padding: 34px max(22px, calc((100% - 1220px) / 2)); color: white;
      background: linear-gradient(120deg, #064e3b, #0f766e 55%, #1d4ed8); }
    header h1 { margin: 0 0 8px; font-size: clamp(1.6rem, 3.8vw, 2.4rem); }
    header p { max-width: 920px; margin: 0; line-height: 1.6; color: #e2f5ee; }
    main { max-width: 1220px; margin: 24px auto; padding: 0 16px 40px; }
    .story-card { margin: 20px 0; padding: 22px 22px 14px; background: white;
      border: 1px solid #dbe3ec; border-radius: 14px; box-shadow: 0 5px 16px #0f172a0b; }
    .act-badge { display: inline-block; padding: 3px 10px; border-radius: 999px;
      background: #ccfbf1; color: #0f766e; font-size: .78rem; font-weight: 700; margin-bottom: 8px; }
    .story-card h2 { margin: 0 0 8px; font-size: 1.25rem; }
    .story-note { max-width: 1050px; margin: 6px 0; color: #334155; line-height: 1.55; }
    .decision-box { margin: 10px 0 14px; padding: 10px 14px; background: #eff6ff;
      border-left: 4px solid #2563eb; border-radius: 6px; color: #1e3a8a; line-height: 1.5; white-space: pre-line; }
    .caveat { margin: 8px 0 0; font-size: .86rem; color: #64748b; font-style: italic; }
    footer { padding: 10px 0 30px; text-align: center; color: #64748b; font-size: .9rem; }
  </style>
</head>
<body>
  <header>
    <h1>Hai đồng bằng, hai bài toán môi trường – kinh tế (1995–2024)</h1>
    <p>Bộ 15 biểu đồ phân tích từ dữ liệu Gold/Silver/Bronze hiện có (sản xuất, khí hậu, sự kiện, đất đai,
    độ mặn, thuốc BVTV, phân bón và kinh tế) phục vụ thảo luận và ra quyết định chính sách.</p>
  </header>
  <main>
""" + "\n".join(sections) + """
  </main>
  <footer>Nguồn: các bảng trong rice_yield/Data và lớp ranh giới GeoJSON trong geo/.</footer>
</body>
</html>
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Tạo báo cáo HTML tương tác 15 biểu đồ cho câu chuyện môi trường, đất, kinh tế và lúa gạo."
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=ROOT / "environmental_stories.html",
        help="Đường dẫn lưu HTML.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    report = build_report(load_story_data())
    output = args.output.expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report, encoding="utf-8")
    print(f"Report created: {output}")


if __name__ == "__main__":
    main()
