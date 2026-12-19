import json
import math
import unicodedata
import zipfile
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from temporal_heatmap import build_temporal_heatmap_html
from harvest_classification import (
    HARVEST_TOLERANCE,
    calculate_trailing_yield_baselines,
    classify_yield,
)

st.set_page_config(page_title="Bản đồ Việt Nam theo tỉnh", layout="wide")

GEO_PATH = Path(__file__).parent / "geo/Provinces_included_Paracel_SpratlyIslands_combine.geojson"
TWO_REGIONS_PATH = Path(__file__).parent / "geo/vietnam_two_regions.geojson"
RICE_PATH = Path(__file__).parent / "rice_yield/Silver/mekong_rice.csv"
RICE_GEO_PATH = Path(__file__).parent / "rice_yield/Silver/mekong_rice.geojson"
GADM_PATH = Path(__file__).parent / "gadm41_VNM_1.json.zip"
GOLD_RICE_PATH = Path(__file__).parent / "rice_yield/Gold/fact_rice_production.csv"
GOLD_AGROCLIMATE_PATH = Path(__file__).parent / "rice_yield/Gold/fact_agroclimate_season.csv"
GOLD_COORDINATES_PATH = Path(__file__).parent / "rice_yield/Gold/dim_province.csv"
    
# Vùng của 34 tỉnh/thành (theo cơ cấu hành chính từ 2025)
REGIONS = {
    "Trung du & miền núi phía Bắc": ["Lạng Sơn", "Cao Bằng", "Thái Nguyên", "Tuyên Quang", "Phú Thọ",
                                      "Lào Cai", "Lai Châu", "Điện Biên", "Sơn La"],
    "Đồng bằng sông Hồng": ["Hà Nội", "Hải Phòng", "Quảng Ninh", "Bắc Ninh", "Hưng Yên", "Ninh Bình"],
    "Bắc Trung Bộ": ["Thanh Hóa", "Nghệ An", "Hà Tĩnh", "Quảng Trị", "Huế"],
    "Nam Trung Bộ": ["Đà Nẵng", "Quảng Ngãi", "Khánh Hòa"],
    "Tây Nguyên": ["Gia Lai", "Đắk Lắk", "Lâm Đồng"],
    "Đông Nam Bộ": ["TP. Hồ Chí Minh", "Đồng Nai", "Tây Ninh"],
    "Đồng bằng sông Cửu Long": ["Cần Thơ", "Vĩnh Long", "Đồng Tháp", "An Giang", "Cà Mau"],
}

@st.cache_data
def load_geo():
    """Đọc GeoJSON, tính tâm + mức zoom cho từng tỉnh (chỉ tính trên phần đất liền lớn nhất)"""
    with zipfile.ZipFile(GADM_PATH) as archive:
        gadm = json.loads(archive.read("gadm41_VNM_1.json"))

    old_mekong = {
        "LongAn": "Long An",
        "TienGiang": "Tiền Giang",
        "BenTre": "Bến Tre",
        "TraVinh": "Trà Vinh",
        "VinhLong": "Vĩnh Long",
        "DongThap": "Đồng Tháp",
        "AnGiang": "An Giang",
        "KienGiang": "Kiên Giang",
        "HauGiang": "Hậu Giang",
        "SocTrang": "Sóc Trăng",
        "CanTho": "Cần Thơ",
        "BacLieu": "Bạc Liêu",
        "CaMau": "Cà Mau",
    }

    gadm_by_key = {}
    for feature in gadm["features"]:
        gadm_by_key[normalize_ascii(feature["properties"]["NAME_1"])] = feature

    province_features = []
    for source_key, display_name in old_mekong.items():
        lookup_key = normalize_ascii(source_key)
        feature = gadm_by_key.get(lookup_key)
        if feature is None:
            raise RuntimeError(f"Không tìm thấy ranh giới GADM cho {display_name}")

        province_features.append({
            "type": "Feature",
            "properties": {
                "Name": display_name,
                "tinh": display_name,
            },
            "geometry": feature["geometry"],
        })

    geo = {
        "type": "FeatureCollection",
        "name": "Old_Mekong_Rice_Provinces",
        "features": province_features,
    }
    view = {}
    for f in geo["features"]:
        best = None
        for poly in f["geometry"]["coordinates"]:
            xs = [p[0] for p in poly[0]]
            ys = [p[1] for p in poly[0]]
            box = (min(xs), max(xs), min(ys), max(ys))
            area = (box[1] - box[0]) * (box[3] - box[2])
            if best is None or area > best[0]:
                best = (area, box)
        x0, x1, y0, y1 = best[1]
        span = max(x1 - x0, y1 - y0, 0.3)
        view[f["properties"]["Name"]] = {
            "lat": (y0 + y1) / 2,
            "lon": (x0 + x1) / 2,
            "zoom": 7,
        }
    return geo, view


@st.cache_data
def subset_geo(names: tuple):
    """GeoJSON chỉ gồm các tỉnh được yêu cầu, để mỗi lớp không phải gửi toàn bộ ranh giới"""
    keep = set(names)
    return {"type": "FeatureCollection",
            "features": [f for f in GEO["features"] if f["properties"]["Name"] in keep]}


@st.cache_data
def load_two_regions():
    """Đọc GeoJSON gộp hai vùng Mekong và Đồng bằng sông Hồng."""
    return json.loads(TWO_REGIONS_PATH.read_text(encoding="utf-8"))


@st.cache_data
def normalize_ascii(value: str) -> str:
    text = str(value).replace("đ", "d").replace("Đ", "D")
    normalized = unicodedata.normalize("NFKD", text)
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii").lower()
    return "".join(char for char in ascii_value if char.isalnum())


def _safe_float(value):
    if pd.isna(value):
        return None
    val = float(value)
    return None if math.isnan(val) else val


def _point_in_ring(x: float, y: float, ring: list) -> bool:
    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def _point_in_geometry(x: float, y: float, geometry: dict) -> bool:
    polys = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
    for poly in polys:
        if _point_in_ring(x, y, poly[0]) and not any(_point_in_ring(x, y, hole) for hole in poly[1:]):
            return True
    return False


@st.cache_data
def build_temporal_map_assets():
    """Tạo GeoJSON gắn pid (0..12) và lưới điểm đều 0.07° cho heatmap WebGL."""
    prov_features = []
    prov_meta = []
    for pid, feat in enumerate(GEO["features"]):
        name = feat["properties"]["Name"]
        v = view[name]
        prov_features.append({
            "type": "Feature",
            "id": pid,
            "properties": {"pid": pid, "Name": name},
            "geometry": feat["geometry"],
        })
        prov_meta.append({
            "pid": pid,
            "name": name,
            "lon": round(v["lon"], 5),
            "lat": round(v["lat"], 5),
        })

    step = 0.07
    grid_features = []
    lon = 104.3
    while lon <= 106.9:
        lat = 8.5
        while lat <= 11.1:
            for pid, feat in enumerate(GEO["features"]):
                if _point_in_geometry(lon, lat, feat["geometry"]):
                    grid_features.append({
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [round(lon, 4), round(lat, 4)]},
                        "properties": {"pid": pid},
                    })
                    break
            lat += step
        lon += step

    return (
        {"type": "FeatureCollection", "features": prov_features},
        {"type": "FeatureCollection", "features": grid_features},
        prov_meta,
    )


def _normalize_gold_rows(selected: pd.DataFrame) -> pd.DataFrame:
    geo_names = {
        normalize_ascii(feature["properties"]["Name"]): feature["properties"]["Name"]
        for feature in GEO["features"]
    }

    rows = []
    for _, record in selected.iterrows():
        province = str(record["province_name"])
        province_key = normalize_ascii(province)
        if province_key not in geo_names:
            continue

        area = _safe_float(record["area_kha"])
        prod = _safe_float(record["production_kt"])
        yield_val = _safe_float(record["yield_qt_ha"])
        if yield_val is not None:
            yield_val = round(yield_val / 10.0, 2)

        rows.append({
            "Name": geo_names[province_key],
            "tinh": province,
            "vung": "Đồng bằng sông Cửu Long",
            "nam": int(record["year"]),
            "dien_tich": area,
            "san_luong": prod,
            "gio_nang": _safe_float(record["sunshine_hours"]),
            "luong_mua": _safe_float(record["rainfall_mm_silver"]),
            "do_am": _safe_float(record["rh_pct_silver"]),
            "nhiet_do": _safe_float(record["t2m_mean_c_silver"]),
            "nang_suat": yield_val,
        })

    return pd.DataFrame(rows)


@st.cache_data
def load_rice_data(year: int, season: str) -> pd.DataFrame:
    season_id = "s1" if season == "dong_xuan" else "s2"
    rice = pd.read_csv(GOLD_RICE_PATH)
    climate = pd.read_csv(GOLD_AGROCLIMATE_PATH)
    coordinates = pd.read_csv(GOLD_COORDINATES_PATH)

    selected = rice[
        (rice["year"] == year)
        & (rice["season_id"] == season_id)
        & (rice["region"] == "Mekong")
    ].copy()
    climate = climate[
        (climate["province_id"].isin(selected["province_id"]))
        & (climate["year"] == year)
        & (climate["season_id"] == season_id)
    ]

    joined = selected.merge(
        climate,
        on=["province_id", "year", "season_id"],
        how="left",
    ).merge(
        coordinates[["province_id", "province_name", "latitude", "longitude"]],
        on="province_id",
        how="left",
    )
    return _normalize_gold_rows(joined)


@st.cache_data
def load_all_rice_data(season: str) -> pd.DataFrame:
    season_id = "s1" if season == "dong_xuan" else "s2"
    rice = pd.read_csv(GOLD_RICE_PATH)
    climate = pd.read_csv(GOLD_AGROCLIMATE_PATH)
    coordinates = pd.read_csv(GOLD_COORDINATES_PATH)

    selected = rice[
        (rice["season_id"] == season_id)
        & (rice["region"] == "Mekong")
    ].copy()
    joined = selected.merge(
        climate[
            ["province_id", "year", "season_id", "sunshine_hours",
             "rainfall_mm_silver", "rh_pct_silver", "t2m_mean_c_silver"]
        ],
        on=["province_id", "year", "season_id"],
        how="left",
    ).merge(
        coordinates[["province_id", "province_name", "latitude", "longitude"]],
        on="province_id",
        how="left",
    )
    return _normalize_gold_rows(joined)


geo, view = load_geo()
GEO = geo

# ---------------------------- SIDEBAR ----------------------------
st.sidebar.header("Bộ lọc")
view_mode = st.sidebar.radio(
    "Chế độ bản đồ",
    ["Dịch chuyển theo thời gian (60fps)", "Phân tích tĩnh theo năm"],
    index=0,
)
is_temporal = view_mode == "Dịch chuyển theo thời gian (60fps)"

rice_source = pd.read_csv(GOLD_RICE_PATH)
years = sorted(rice_source["year"].unique().tolist())
year = st.sidebar.selectbox(
    "Năm",
    years,
    index=len(years) - 1,
    disabled=is_temporal,
    help="Ở chế độ dịch chuyển theo thời gian, thanh phát chạy liên tục từ 1995 đến 2024.",
)

seasons = {
    "Đồng xuân": "dong_xuan",
    "Hè thu - Thu đông": "he_thu-thu_dong",
}
season_label = st.sidebar.selectbox("Mùa vụ", list(seasons))
season = seasons[season_label]

METRICS = {
    "Diện tích lúa (nghìn ha)": "dien_tich",
    "Sản lượng lúa (nghìn tấn)": "san_luong",
    "Năng suất (tấn/ha)": "nang_suat",
    "Tổng giờ nắng": "gio_nang",
    "Tổng lượng mưa": "luong_mua",
    "Độ ẩm trung bình (%)": "do_am",
    "Nhiệt độ trung bình (°C)": "nhiet_do",
}

METRIC_META = {
    "dien_tich": {"unit": "nghìn ha", "decimals": 1, "agg_mode": "sum"},
    "san_luong": {"unit": "nghìn tấn", "decimals": 1, "agg_mode": "sum"},
    "nang_suat": {"unit": "tấn/ha", "decimals": 2, "agg_mode": "mean"},
    "gio_nang": {"unit": "giờ", "decimals": 0, "agg_mode": "mean"},
    "luong_mua": {"unit": "mm", "decimals": 0, "agg_mode": "mean"},
    "do_am": {"unit": "%", "decimals": 1, "agg_mode": "mean"},
    "nhiet_do": {"unit": "°C", "decimals": 1, "agg_mode": "mean"},
}

metric_label = st.sidebar.selectbox(
    "Chỉ tiêu hiển thị",
    list(METRICS),
    index=list(METRICS).index("Năng suất (tấn/ha)"),
)
metric = METRICS[metric_label]

df = load_rice_data(year, season)
all_df = load_all_rice_data(season)
harvest_classification = metric == "nang_suat"
baseline_window_years = (
    st.sidebar.slider(
        "Số năm lịch sử để so sánh",
        min_value=1,
        max_value=5,
        value=3,
        help="So sánh năng suất với các năm trước của cùng tỉnh và cùng mùa vụ.",
    )
    if harvest_classification else 3
)
yield_baselines = calculate_trailing_yield_baselines(all_df, baseline_window_years)
range_source = all_df if is_temporal else df
valid_series = range_source[metric].dropna()
lo = float(valid_series.min()) if not valid_series.empty else 0.0
hi = float(valid_series.max()) if not valid_series.empty else 1.0
if lo >= hi:
    hi = lo + 1.0
if harvest_classification:
    value_range = (lo, hi)
else:
    value_range = st.sidebar.slider("Khoảng giá trị", lo, hi, (lo, hi))

palette = "YlOrRd"
opacity = 0.85
use_log = False

fdf = df[df[metric].between(*value_range)].reset_index(drop=True)
others = df[~df["Name"].isin(fdf["Name"])]

# ----------------------------- MAIN -----------------------------
tab_map, tab_regions, tab_powerbi = st.tabs(["Bản đồ", "Hai vùng", "Dashboard"])


def render_temporal_map():
    st.title("🇻🇳 Dịch chuyển Heatmap Đồng bằng sông Cửu Long (1995–2024)")
    if harvest_classification:
        st.caption(
            f"Mùa vụ: **{season_label}** · Năng suất: **tấn/ha**. "
            f"Màu tỉnh so với trung bình của tối đa {baseline_window_years} năm trước "
            "của cùng tỉnh và mùa vụ: đỏ dưới −10%, vàng trong ±10%, xanh trên +10%. "
            "Khi chưa đủ số năm, dùng các năm có sẵn."
        )
    else:
        st.caption(
            f"Mùa vụ: **{season_label}** · Chỉ tiêu: **{metric_label}**. "
            "Dữ liệu Gold được nối với tọa độ tỉnh qua province_id; "
            "nội suy mượt bậc 3 (60fps) trên nền WebGL MapLibre."
        )

    provinces_geo, heat_grid_geo, prov_meta = build_temporal_map_assets()
    timeline_years = sorted(all_df["nam"].unique().tolist())

    pivoted = all_df.pivot_table(index="Name", columns="nam", values=metric, aggfunc="first")
    provinces_payload = []
    for meta in prov_meta:
        name = meta["name"]
        province_baselines = yield_baselines.get(name, {})
        vals = []
        for yr in timeline_years:
            val = pivoted.loc[name, yr] if (name in pivoted.index and yr in pivoted.columns) else None
            vals.append(None if pd.isna(val) else round(float(val), 3))
        provinces_payload.append({
            **meta,
            "values": vals,
            "yield_baselines": [
                {
                    "average": province_baselines[int(yr)][0],
                    "years": province_baselines[int(yr)][1],
                } if int(yr) in province_baselines else {"average": None, "years": 0}
                for yr in timeline_years
            ],
        })

    meta_info = METRIC_META[metric]
    payload = {
        "years": timeline_years,
        "metric_label": metric_label,
        "unit": meta_info["unit"],
        "decimals": meta_info["decimals"],
        "agg_mode": meta_info["agg_mode"],
        "palette": palette,
        "opacity": float(opacity),
        "use_log": bool(use_log),
        "global_min": lo,
        "global_max": hi,
        "filter_min": float(value_range[0]),
        "filter_max": float(value_range[1]),
        "harvest_classification": harvest_classification,
        "baseline_window_years": baseline_window_years,
        "harvest_tolerance_percent": HARVEST_TOLERANCE * 100,
        "provinces": provinces_payload,
        "provinces_geo": provinces_geo,
        "heat_grid_geo": heat_grid_geo,
    }

    html_str = build_temporal_heatmap_html(payload)
    components.html(html_str, height=720, scrolling=False)

    with st.expander("Xem bảng dữ liệu theo thời gian (1995–2024)"):
        display_pivot = pivoted.reindex(columns=timeline_years)
        display_pivot.index.name = "Tỉnh/thành"
        st.dataframe(display_pivot, use_container_width=True)

def render_map():
    st.title("🇻🇳 Bản đồ lúa Đồng bằng sông Cửu Long")
    st.caption(
        f"Dữ liệu Gold Mekong Rice: năm {year}, {season_label}. "
        "Năng suất và khí hậu được nối theo province_id, năm và mùa vụ."
    )

    if fdf.empty:
        st.warning("Không có tỉnh/thành nào khớp bộ lọc.")
        return

    c1, c2, c3 = st.columns(3)
    top = fdf.loc[fdf[metric].idxmax()]
    c1.metric("Số tỉnh/thành đang hiển thị", len(fdf))
    c2.metric(f"Cao nhất: {top['tinh']}", f"{top[metric]:,.0f}")
    c3.metric("Trung bình", f"{fdf[metric].mean():,.0f}")

    left, right = st.columns([3, 2])

    with left:
        if "selected" not in st.session_state:
            st.session_state.selected = None
        if "map_key" not in st.session_state:
            st.session_state.map_key = 0

        map_key = f"map_{st.session_state.map_key}"
        state = st.session_state.get(map_key)
        prev = state["selection"]["points"] if state and state.get("selection") else []
        prev = [p for p in prev if p.get("curve_number") == 1]
        if prev:
            st.session_state.selected = prev[0].get("location") or fdf.iloc[prev[0]["point_index"]]["Name"]

        sel = st.session_state.selected
        if sel is not None and sel not in set(fdf["Name"]):
            sel = st.session_state.selected = None

        if sel is not None:
            v = view[sel]
            center, zoom = {"lat": v["lat"], "lon": v["lon"]}, v["zoom"]
        else:
            center, zoom = {"lat": 10.1, "lon": 105.8}, 6.3

        fig = go.Figure()

        # Lớp nền: phủ kín vùng Đồng bằng sông Cửu Long để không để lộ khoảng trắng
        mekong_feature = next(
            feature for feature in load_two_regions()["features"]
            if feature["properties"]["Name"] == "Mekong Delta"
        )
        fig.add_trace(go.Choroplethmap(
            geojson={"type": "FeatureCollection", "features": [mekong_feature]},
            featureidkey="properties.Name",
            locations=["Mekong Delta"],
            z=[1],
            colorscale=[[0, "#dbeafe"], [1, "#dbeafe"]],
            marker=dict(line=dict(width=0.5, color="white")),
            showscale=False,
            hoverinfo="skip",
        ))

        # Lớp 0: các tỉnh bị lọc ra -> tô xám
        fig.add_trace(go.Choroplethmap(
            geojson=subset_geo(tuple(others["Name"])), featureidkey="properties.Name",
            locations=others["Name"], z=[0] * len(others),
            colorscale=[[0, "#e5e7eb"], [1, "#e5e7eb"]], showscale=False,
            marker=dict(line=dict(width=0.5, color="white")), hoverinfo="skip",
        ))

        # Lớp 1: tỉnh/thành tô màu theo chỉ tiêu (mỗi tỉnh một màu)
        z = fdf[metric].astype(float)
        if harvest_classification:
            statuses = fdf.apply(
                lambda row: classify_yield(
                    row["nang_suat"],
                    (
                        yield_baselines.get(row["Name"], {}).get(year, (None, 0))[0]
                    ),
                ),
                axis=1,
            )
            z_plot = statuses.map({"poor": 0, "average": 1, "bountiful": 2}).fillna(3)
            colorscale = [
                [0.0, "#dc2626"], [0.1666, "#dc2626"],
                [0.1667, "#facc15"], [0.4999, "#facc15"],
                [0.5, "#16a34a"], [0.8332, "#16a34a"],
                [0.8333, "#e2e8f0"], [1.0, "#e2e8f0"],
            ]
            colorbar = dict(
                title="Mức thu hoạch",
                tickmode="array",
                tickvals=[0, 1, 2, 3],
                ticktext=["Kém", "Trung bình", "Bội thu", "Không có dữ liệu"],
                thickness=12,
            )
            hovertext = []
            for province, region, yield_value, status in zip(
                fdf["Name"], fdf["vung"], z, statuses
            ):
                baseline, baseline_count = yield_baselines.get(
                    province, {}
                ).get(year, (None, 0))
                status_label = {
                    "poor": "Kém",
                    "average": "Trung bình",
                    "bountiful": "Bội thu",
                }.get(status, "Không có dữ liệu")
                baseline_text = (
                    f"<br>Trung bình {baseline_count} năm trước: {baseline:,.2f} tấn/ha"
                    if baseline is not None else "<br>Chưa có dữ liệu các năm trước"
                )
                hovertext.append(
                    f"<b>{province}</b><br>{region}<br>"
                    f"{metric_label}: {yield_value:,.2f} tấn/ha<br>"
                    f"Mức thu hoạch: {status_label}{baseline_text}"
                )
        else:
            z_plot = z.apply(lambda x: math.log10(max(x, 1))) if use_log else z
            colorscale = palette
            colorbar = dict(
                title=("log10 " if use_log else "") + metric_label,
                thickness=12,
            )
            hovertext = [
                f"<b>{province}</b><br>{region}<br>{metric_label}: {value:,.0f}"
                for province, region, value in zip(fdf["Name"], fdf["vung"], z)
            ]
        fig.add_trace(go.Choroplethmap(
            geojson=subset_geo(tuple(fdf["Name"])), featureidkey="properties.Name",
            locations=fdf["Name"], z=z_plot,
            colorscale=colorscale,
            zmin=0 if harvest_classification else None,
            zmax=3 if harvest_classification else None,
            marker_opacity=opacity,
            marker=dict(line=dict(width=0.6, color="white")),
            colorbar=colorbar,
            hovertext=hovertext,
            hoverinfo="text",
            selected=dict(marker=dict(opacity=opacity)),
            unselected=dict(marker=dict(opacity=opacity)),
        ))

        # Lớp 2: viền đậm quanh tỉnh đang chọn
        if sel is not None:
            fig.add_trace(go.Choroplethmap(
                geojson=subset_geo((sel,)), featureidkey="properties.Name",
                locations=[sel], z=[0],
                colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]], showscale=False,
                marker=dict(line=dict(width=3, color="#111827")), hoverinfo="skip",
            ))

        # Lớp 3: nhãn quần đảo Hoàng Sa (Đà Nẵng) và Trường Sa (Khánh Hòa)
        fig.add_trace(go.Scattermap(
            lat=[16.5, 9.5], lon=[112.0, 114.0], mode="markers+text",
            text=["Quần đảo Hoàng Sa", "Quần đảo Trường Sa"], textposition="bottom center",
            textfont=dict(size=12, color="#b71c1c"), marker=dict(size=9, color="#d32f2f"),
            hovertext=["Quần đảo Hoàng Sa (Đà Nẵng)", "Quần đảo Trường Sa (Khánh Hòa)"],
            hoverinfo="text", showlegend=False,
        ))

        fig.update_layout(
            map=dict(style="carto-positron", center=center, zoom=zoom),
            margin=dict(l=0, r=0, t=0, b=0), height=650,
            uirevision=str(sel),
        )

        st.plotly_chart(
            fig, use_container_width=True,
            on_select="rerun", selection_mode="points",
            key=map_key,
        )

        if sel is not None:
            info = fdf[fdf["Name"] == sel].iloc[0]
            st.success(
                f"**{info['tinh']}** ({info['vung']}): "
                f"diện tích {info['dien_tich']:,.1f} nghìn ha · "
                f"sản lượng {info['san_luong']:,.1f} nghìn tấn · "
                f"năng suất {info['nang_suat']:,.2f} tấn/ha"
            )
            if st.button("↩ Thu nhỏ về toàn quốc"):
                st.session_state.selected = None
                st.session_state.map_key += 1  # tạo biểu đồ mới để xóa vùng chọn cũ
                st.rerun()
        else:
            st.info("Nhấn vào một tỉnh/thành trên bản đồ để phóng to tới đó.")

    with right:
        st.subheader("Xếp hạng")
        bar = px.bar(
            fdf.sort_values(metric), x=metric, y="Name", color=metric,
            color_continuous_scale=palette, orientation="h", height=650,
            labels={metric: metric_label, "Name": ""},
        )
        bar.update_layout(margin=dict(l=0, r=0, t=0, b=0), coloraxis_showscale=False)
        st.plotly_chart(bar, use_container_width=True)

    with st.expander("Xem bảng dữ liệu"):
        st.dataframe(
            fdf.rename(columns={
                "Name": "Tên GeoJSON", "tinh": "Tỉnh/thành", "vung": "Vùng",
                "dien_tich": "Diện tích (nghìn ha)",
                "san_luong": "Sản lượng (nghìn tấn)",
                "nang_suat": "Năng suất (tấn/ha)",
                "gio_nang": "Tổng giờ nắng",
                "luong_mua": "Tổng lượng mưa",
                "do_am": "Độ ẩm (%)",
                "nhiet_do": "Nhiệt độ (°C)",
            }),
            use_container_width=True, hide_index=True,
        )


def render_two_regions():
    st.title("Hai vùng Đồng bằng")
    st.caption(
        "Hiển thị địa giới cũ trước 2025: Đồng bằng sông Cửu Long gồm 13 tỉnh/thành "
        "và Đồng bằng sông Hồng gồm 11 tỉnh/thành."
    )

    regions_geo = load_two_regions()
    region_features = regions_geo["features"]
    region_names = [feature["properties"]["Name"] for feature in region_features]

    selected_region = st.radio(
        "Chọn vùng hiển thị",
        options=["Tất cả"] + region_names,
        horizontal=True,
    )

    visible_features = region_features
    if selected_region != "Tất cả":
        visible_features = [
            feature for feature in region_features
            if feature["properties"]["Name"] == selected_region
        ]

    colors = {
        "Mekong Delta": "#16a34a",
        "Red River Delta": "#2563eb",
    }

    fig = go.Figure()
    for feature in visible_features:
        region_name = feature["properties"]["Name"]
        fig.add_trace(go.Choroplethmap(
            geojson={"type": "FeatureCollection", "features": [feature]},
            featureidkey="properties.Name",
            locations=[region_name],
            z=[1],
            colorscale=[[0, colors[region_name]], [1, colors[region_name]]],
            zmin=0,
            zmax=1,
            marker_opacity=0.72,
            marker=dict(line=dict(width=2, color="#ffffff")),
            showscale=False,
            hovertext=[
                f"<b>{feature['properties']['name_vi']}</b><br>"
                f"{feature['properties']['province_count']} tỉnh/thành"
            ],
            hoverinfo="text",
        ))

    labels = [
        ("Mekong Delta", "Đồng bằng sông Cửu Long", 9.65, 105.55),
        ("Red River Delta", "Đồng bằng sông Hồng", 20.95, 106.05),
    ]
    for region_name, region_label, lat, lon in labels:
        if selected_region != "Tất cả" and selected_region != region_name:
            continue
        fig.add_trace(go.Scattermap(
            lat=[lat],
            lon=[lon],
            mode="markers+text",
            text=[region_label],
            textposition="middle center",
            textfont=dict(size=13, color="#111827"),
            marker=dict(size=1, color=colors[region_name]),
            hoverinfo="skip",
            showlegend=False,
        ))

    if selected_region == "Mekong Delta":
        center, zoom = {"lat": 9.8, "lon": 105.5}, 7
    elif selected_region == "Red River Delta":
        center, zoom = {"lat": 21.0, "lon": 106.1}, 7
    else:
        center, zoom = {"lat": 15.5, "lon": 108.1}, 5

    fig.update_layout(
        map=dict(style="carto-positron", center=center, zoom=zoom),
        margin=dict(l=0, r=0, t=0, b=0),
        height=650,
    )

    left, right = st.columns([3, 2])
    with left:
        st.plotly_chart(fig, use_container_width=True)

    with right:
        st.subheader("Thông tin vùng")
        for feature in visible_features:
            props = feature["properties"]
            provinces = ", ".join(props["provinces"])
            color = colors[props["Name"]]
            st.markdown(
                f"<div style='border-left:6px solid {color};padding:10px 12px;"
                f"margin-bottom:12px;background:#f8fafc;border-radius:6px'>"
                f"<b>{props['name_vi']}</b><br>"
                f"{props['province_count']} tỉnh/thành: {provinces}</div>",
                unsafe_allow_html=True,
            )

        st.subheader("Danh sách GeoJSON")
        st.dataframe(
            [
                {
                    "Vùng": feature["properties"]["name_vi"],
                    "Tên lớp": feature["properties"]["Name"],
                    "Số tỉnh/thành": feature["properties"]["province_count"],
                }
                for feature in visible_features
            ],
            use_container_width=True,
            hide_index=True,
        )


with tab_map:
    if is_temporal:
        render_temporal_map()
    else:
        render_map()

with tab_regions:
    render_two_regions()

# with tab_powerbi:
#     st.subheader("Báo cáo")
#     st.caption("Tab tạm thời để nhúng báo cáo Power BI. Dán URL nhúng (embed URL) của báo cáo bên dưới.")
#     powerbi_url = st.text_input(
#         "URL báo cáo Power BI",
#         placeholder="https://app.powerbi.com/reportEmbed?...",
#         help="Dùng URL nhúng từ Power BI. Báo cáo phải được chia sẻ phù hợp để người xem có quyền truy cập.",
#     ).strip()

#     if powerbi_url:
#         parsed_url = urlparse(powerbi_url)
#         if parsed_url.scheme != "https" or parsed_url.hostname != "app.powerbi.com":
#             st.error("URL không hợp lệ. Vui lòng nhập URL HTTPS từ app.powerbi.com.")
#         else:
#             st.info("Lưu ý: nếu dùng liên kết Publish to web, bất kỳ ai có liên kết đều có thể xem báo cáo.")
#             components.iframe(powerbi_url, height=800, scrolling=True)
#     else:
#         st.info("Nhập URL nhúng Power BI để hiển thị báo cáo tại đây.")
