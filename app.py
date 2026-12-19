import json
import math
import unicodedata
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components
from shapely.geometry import GeometryCollection, MultiPolygon, Polygon, mapping, shape
from shapely.ops import unary_union

from enviromental_issue import (
    ENV_HEATMAP_OPTIONS,
    REGION_NAMES,
    SEASON_NAMES,
    build_report,
    build_story_dashboard_catalog,
    load_story_data,
)
from temporal_heatmap import build_temporal_heatmap_html

st.set_page_config(page_title="Bản đồ Việt Nam theo tỉnh", layout="wide")

GEO_PATH = Path(__file__).parent / "geo/Provinces_included_Paracel_SpratlyIslands.geojson"
TWO_REGIONS_PATH = Path(__file__).parent / "geo/vietnam_two_regions.geojson"
SOIL_MAP_PATH = Path(__file__).parent / "geo/soilmap.geojson"
RICE_PATH = Path(__file__).parent / "rice_yield/Data/Silver/mekong_rice.csv"
RICE_GEO_PATH = Path(__file__).parent / "rice_yield/Data/Silver/mekong_rice.geojson"
GOLD_RICE_PATH = Path(__file__).parent / "rice_yield/Data/Gold/fact_rice_production.csv"
GOLD_AGROCLIMATE_PATH = Path(__file__).parent / "rice_yield/Data/Gold/fact_agroclimate_season.csv"
GOLD_COORDINATES_PATH = Path(__file__).parent / "rice_yield/Data/Gold/dim_province.csv"
GOLD_FACT_EVENTS_PATH = Path(__file__).parent / "rice_yield/Data/Gold/fact_events.csv"
GOLD_DIM_EVENTS_PATH = Path(__file__).parent / "rice_yield/Data/Gold/dim_events.csv"
    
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
    """Load province boundaries for all provinces represented in Gold rice data."""
    province_geo = json.loads(GEO_PATH.read_text(encoding="utf-8"))
    province_dimensions = pd.read_csv(GOLD_COORDINATES_PATH)
    provinces_by_key = {
        normalize_ascii(feature["properties"]["ID"]): feature
        for feature in province_geo["features"]
    }

    province_features = []
    view = {}
    for province in province_dimensions.itertuples(index=False):
        display_name = province.province_name
        feature = provinces_by_key.get(normalize_ascii(province.province_id))
        if feature is None:
            raise RuntimeError(f"Không tìm thấy ranh giới GeoJSON cho {display_name}")

        province_features.append({
            "type": "Feature",
            "properties": {
                "Name": display_name,
                "tinh": display_name,
                "province_id": province.province_id,
                "region": province.region,
            },
            "geometry": feature["geometry"],
        })
        view[display_name] = {
            "lat": float(province.latitude),
            "lon": float(province.longitude),
            "zoom": 7,
        }

    geo = {
        "type": "FeatureCollection",
        "name": "Gold_Rice_Provinces",
        "features": province_features,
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
def load_clipped_soil_map():
    """Cắt các polygon loại đất theo ranh giới hai vùng đồng bằng."""
    soil_geo = json.loads(SOIL_MAP_PATH.read_text(encoding="utf-8"))
    regions_geo = load_two_regions()
    clipped_features = []

    for region in regions_geo["features"]:
        region_geometry = shape(region["geometry"])
        region_name = region["properties"]["Name"]
        for feature in soil_geo["features"]:
            clipped_geometry = shape(feature["geometry"]).intersection(region_geometry)
            if clipped_geometry.is_empty:
                continue

            if isinstance(clipped_geometry, GeometryCollection):
                polygon_parts = [
                    part for part in clipped_geometry.geoms
                    if isinstance(part, (Polygon, MultiPolygon))
                ]
                if not polygon_parts:
                    continue
                clipped_geometry = unary_union(polygon_parts)

            if not isinstance(clipped_geometry, (Polygon, MultiPolygon)):
                continue

            clipped_features.append({
                "type": "Feature",
                "properties": {
                    **feature["properties"],
                    "region_name": region_name,
                },
                "geometry": json.loads(json.dumps(mapping(clipped_geometry))),
            })

    return {"type": "FeatureCollection", "features": clipped_features}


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
def build_temporal_map_assets(region: str):
    """Build province GeoJSON and a 0.07-degree heat grid for the selected region."""
    region_features = [
        feature for feature in GEO["features"]
        if feature["properties"]["region"] == region
    ]
    prov_features = []
    prov_meta = []
    for pid, feat in enumerate(region_features):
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

    bounds = unary_union([shape(feature["geometry"]) for feature in region_features]).bounds
    min_lon, min_lat, max_lon, max_lat = bounds
    step = 0.07
    grid_features = []
    lon = min_lon
    while lon <= max_lon:
        lat = min_lat
        while lat <= max_lat:
            for pid, feat in enumerate(region_features):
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
            "vung": (
                "Đồng bằng sông Cửu Long"
                if record["region"] == "Mekong"
                else "Đồng bằng sông Hồng"
            ),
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
def load_rice_data(year: int, season_id: str, region: str) -> pd.DataFrame:
    rice = pd.read_csv(GOLD_RICE_PATH)
    climate = pd.read_csv(GOLD_AGROCLIMATE_PATH)
    coordinates = pd.read_csv(GOLD_COORDINATES_PATH)

    selected = rice[
        (rice["year"] == year)
        & (rice["season_id"] == season_id)
        & (rice["region"] == region)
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
def load_all_rice_data(season_id: str, region: str) -> pd.DataFrame:
    rice = pd.read_csv(GOLD_RICE_PATH)
    climate = pd.read_csv(GOLD_AGROCLIMATE_PATH)
    coordinates = pd.read_csv(GOLD_COORDINATES_PATH)

    selected = rice[
        (rice["season_id"] == season_id)
        & (rice["region"] == region)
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


EVENT_METRIC_RULES = {
    "dien_tich": {
        "impact_field": "impact_rice_prod",
        "domain_scores": {"Admin": 4, "Crop": 4, "Hazards": 3, "Policy": 2},
        "keywords": (
            "area", "acreage", "paddy", "land", "crop", "province",
            "administrative", "conversion", "shift", "dike", "flood",
            "storm", "drought", "salinity",
        ),
    },
    "san_luong": {
        "impact_field": "impact_rice_prod",
        "domain_scores": {
            "Hazards": 4, "Epidemics": 4, "Crop": 3,
            "Trade": 2, "Policy": 2,
        },
        "keywords": (
            "production", "yield", "rice", "paddy", "harvest", "crop",
            "export", "food", "supply", "flood", "storm", "drought",
            "salinity", "pest", "virus",
        ),
    },
    "nang_suat": {
        "impact_field": "impact_rice_prod",
        "domain_scores": {
            "Hazards": 4, "Epidemics": 4, "Crop": 3, "Policy": 2,
        },
        "keywords": (
            "yield", "rice", "paddy", "harvest", "crop", "drought",
            "salinity", "pest", "virus", "storm", "flood", "sowing",
        ),
    },
    "climate": {
        "impact_field": "impact_environment",
        "domain_scores": {"Hazards": 5, "Policy": 3, "Crop": 2},
        "keywords": (
            "drought", "salinity", "flood", "storm", "rain", "water",
            "climate", "soil", "environment", "irrigation", "chemical",
            "canal", "dyke",
        ),
    },
}


@st.cache_data
def build_temporal_event_checkpoints(
    metric: str,
    timeline_years: tuple,
    region: str,
) -> list:
    """Chọn checkpoint sự kiện phù hợp với chỉ tiêu và vùng đang xem."""
    metric_rule_key = "climate" if metric in {
        "gio_nang", "luong_mua", "do_am", "nhiet_do"
    } else metric
    rule = EVENT_METRIC_RULES[metric_rule_key]

    fact_events = pd.read_csv(GOLD_FACT_EVENTS_PATH)
    dim_events = pd.read_csv(GOLD_DIM_EVENTS_PATH)
    provinces = pd.read_csv(GOLD_COORDINATES_PATH)
    region_province_ids = set(
        provinces.loc[provinces["region"] == region, "province_id"]
    )

    facts = fact_events[fact_events["affected_id"].isin(region_province_ids)]
    joined = facts.merge(dim_events, on="event_id", how="inner")
    min_year, max_year = timeline_years[0], timeline_years[-1]
    joined = joined[
        (joined["issue_year"] >= min_year)
        & (joined["issue_year"] <= max_year)
        & (joined["end_year"] >= min_year)
    ]

    event_rows = []
    for event_id, event_group in joined.groupby("event_id", sort=False):
        event = event_group.iloc[0]
        domain = str(event["domain"])
        domain_group = next(
            (
                prefix
                for prefix in rule["domain_scores"]
                if domain.startswith(prefix)
            ),
            None,
        )
        if domain_group is None:
            continue

        impact_text = event[rule["impact_field"]]
        if pd.isna(impact_text) or not str(impact_text).strip():
            continue

        searchable = " ".join([
            str(event["event_name"]),
            str(event["domain"]),
            str(impact_text),
        ]).lower()
        score = rule["domain_scores"][domain_group]
        score += sum(keyword in searchable for keyword in rule["keywords"])
        event_rows.append({
            "event_id": event_id,
            "issue_year": int(event_group["issue_year"].min()),
            "end_year": int(event_group["end_year"].max()),
            "name": str(event["event_name"]),
            "domain": str(event["domain"]),
            "impact": str(impact_text),
            "score": score,
        })

    event_rows.sort(key=lambda row: (-row["score"], row["issue_year"], row["event_id"]))
    selected = event_rows[:8]
    selected.sort(key=lambda row: (row["issue_year"], row["event_id"]))

    for event in selected:
        event.pop("score")
        event["impact"] = event["impact"][:240] + (
            "…" if len(event["impact"]) > 240 else ""
        )
    return selected


geo, view = load_geo()
GEO = geo

# ---------------------------- SIDEBAR ----------------------------
st.sidebar.header("Bộ lọc")
region_labels = {
    "Đồng bằng sông Cửu Long": "Mekong",
    "Đồng bằng sông Hồng": "Red river",
}
region_geo_names = {
    "Mekong": "Mekong Delta",
    "Red river": "Red River Delta",
}
region_map_views = {
    "Mekong": {"center": {"lat": 10.1, "lon": 105.5}, "zoom": 6.2},
    "Red river": {"center": {"lat": 20.85, "lon": 106.1}, "zoom": 6.4},
}
region_label = st.sidebar.selectbox(
    "Vùng dữ liệu",
    list(region_labels),
)
region = region_labels[region_label]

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

seasons_by_region = {
    "Mekong": {
        "Đông Xuân": "s1",
        "Hè Thu - Thu Đông": "s2",
    },
    "Red river": {
        "Vụ Xuân": "s3",
        "Vụ Mùa": "s4",
    },
}
seasons = seasons_by_region[region]
season_label = st.sidebar.selectbox("Mùa vụ", list(seasons))
season_id = seasons[season_label]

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

metric_label = st.sidebar.selectbox("Chỉ tiêu hiển thị", list(METRICS))
metric = METRICS[metric_label]

df = load_rice_data(year, season_id, region)
all_df = load_all_rice_data(season_id, region)
range_source = all_df if is_temporal else df
valid_series = range_source[metric].dropna()
lo = float(valid_series.min()) if not valid_series.empty else 0.0
hi = float(valid_series.max()) if not valid_series.empty else 1.0
if lo >= hi:
    hi = lo + 1.0
value_range = st.sidebar.slider("Khoảng giá trị", lo, hi, (lo, hi))

palette = "YlOrRd"
opacity = 0.85
use_log = False

fdf = df[df[metric].between(*value_range)].reset_index(drop=True)
others = df[~df["Name"].isin(fdf["Name"])]

# ----------------------------- MAIN -----------------------------
tab_map, tab_regions, tab_dashboard = st.tabs(["Bản đồ", "Hai vùng", "Dashboard"])


@st.cache_data(show_spinner=False)
def get_story_data():
    return load_story_data()


@st.cache_data(show_spinner=False)
def get_story_catalog(
    selected_regions: tuple[str, ...],
    year_range: tuple[int, int],
    env_heatmap_metric: str,
    env_heatmap_season: str,
):
    return build_story_dashboard_catalog(
        get_story_data(),
        selected_regions=list(selected_regions),
        year_range=year_range,
        env_heatmap_metric=env_heatmap_metric,
        env_heatmap_season=env_heatmap_season,
    )


def render_dashboard():
    st.title("Câu chuyện môi trường & kinh tế lúa gạo (ĐBSCL vs ĐBSH)")
    st.caption(
        "Phân tích tích hợp 5 tầng dữ liệu: **Sản xuất** · **Khí hậu & môi trường** · "
        "**Sự kiện & thiên tai** · **Đất đai, thuốc BVTV, phân bón & nước** · **Kinh tế**. "
        "Gồm **15 biểu đồ** phục vụ giải thích và hỗ trợ ra quyết định — có thể lọc trực tiếp bên dưới."
    )

    data = get_story_data()
    re_df = data["rice_environment"]

    # Executive KPI summary (computed from actual data)
    mk_s1 = re_df[re_df["region"].eq("Mekong") & re_df["season_id"].eq("s1")].groupby("year")["yield_qt_ha"].mean()
    rr_s4 = re_df[re_df["region"].eq("Red river") & re_df["season_id"].eq("s4")].groupby("year")["yield_qt_ha"].mean()
    mk_drop_16 = ((mk_s1.loc[2016] / mk_s1.loc[2015]) - 1) * 100
    rr_drop_24 = ((rr_s4.loc[2024] / rr_s4.loc[2023]) - 1) * 100
    env_nat = data["env_national"]
    pest_ann = env_nat[env_nat["period"].eq("annual") & env_nat["pesticide_usage"].notna()].sort_values("year")
    pest_ratio = pest_ann.iloc[-1]["pesticide_usage"] / pest_ann.iloc[0]["pesticide_usage"]
    ey = data["econ_year"].dropna(subset=["urea_paddy_ratio"])
    urea_peak = ey.loc[ey["urea_paddy_ratio"].idxmax()]

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Sốc hạn mặn ĐBSCL s1 (2016)", f"{mk_s1.loc[2016]:.1f} tạ/ha", f"{mk_drop_16:.1f}% vs 2015")
    k2.metric("Sốc bão Yagi ĐBSH s4 (2024)", f"{rr_s4.loc[2024]:.1f} tạ/ha", f"{rr_drop_24:.1f}% vs 2023")
    k3.metric("Thuốc BVTV quốc gia (2024)", f"{pest_ann.iloc[-1]['pesticide_usage']:.2f} kg/ha", f"×{pest_ratio:.1f} so với 1995", delta_color="inverse")
    k4.metric(f"Đỉnh áp lực Urê/Lúa ({int(urea_peak['year'])})", f"{urea_peak['urea_paddy_ratio']:.2f}×", "chi phí phân đạm tăng vọt", delta_color="inverse")

    st.divider()

    # Interactive Story View & Filter Controls
    view_tab = st.radio(
        "Chế độ xem",
        ["Toàn bộ câu chuyện (15 biểu đồ)", "Environmental", "Event", "Economic"],
        horizontal=True,
        label_visibility="collapsed",
    )

    with st.expander("Bộ lọc câu chuyện & chọn biểu đồ (để rà soát / lọc lại)", expanded=True):
        f1, f2, f3 = st.columns([1.1, 1.3, 1.2])
        with f1:
            selected_region_labels = st.multiselect(
                "Vùng phân tích",
                options=list(REGION_NAMES.values()),
                default=list(REGION_NAMES.values()),
                key="dash_regions",
            )
            region_keys = [
                k for k, v in REGION_NAMES.items() if v in selected_region_labels
            ] or ["Mekong", "Red river"]
        with f2:
            dash_year_range = st.slider(
                "Khoảng năm hiển thị",
                min_value=1995,
                max_value=2024,
                value=(1995, 2024),
                key="dash_years",
            )
        with f3:
            act_options = [
                "Tất cả các hồi",
                "Hồi 1 · Bức tranh nền",
                "Hồi 2 · Áp lực khí hậu",
                "Hồi 3 · Cú sốc & Sự kiện",
                "Hồi 4 · Đất, Hóa chất & Nước",
                "Hồi 5 · Kinh tế & Ra quyết định",
            ]
            selected_act = st.selectbox("Lọc theo Hồi", act_options, key="dash_act")

        h1, h2, h3 = st.columns([1.3, 1.1, 1.2])
        with h1:
            hm_metric = st.selectbox(
                "Chỉ số cho Biểu đồ 4 (Heatmap điểm nóng)",
                options=list(ENV_HEATMAP_OPTIONS.keys()),
                key="dash_hm_metric",
            )
        with h2:
            season_opts = {"Tất cả": "Tất cả", **{f"{v} ({k})": k for k, v in SEASON_NAMES.items()}}
            hm_season_label = st.selectbox(
                "Mùa vụ cho Biểu đồ 4",
                options=list(season_opts.keys()),
                key="dash_hm_season",
            )
            hm_season = season_opts[hm_season_label]
        with h3:
            st.write("")
            st.download_button(
                "Tải báo cáo HTML (15 biểu đồ)",
                data=build_report(data).encode("utf-8"),
                file_name="environmental_stories.html",
                mime="text/html",
                width="stretch",
            )

    catalog = get_story_catalog(
        tuple(region_keys),
        dash_year_range,
        hm_metric,
        hm_season,
    )

    if view_tab == "Environmental":
        catalog = [
            item for item in catalog
            if item["category"] in {"Môi trường & Khí hậu", "Đất đai & Tài nguyên", "Sản xuất & Đất lúa"}
        ]
    elif view_tab == "Event":
        catalog = [item for item in catalog if item["category"] == "Sự kiện & Thiên tai"]
    elif view_tab == "Economic":
        catalog = [item for item in catalog if item["category"] == "Kinh tế & Chính sách"]

    if selected_act != "Tất cả các hồi":
        catalog = [item for item in catalog if item["act"] == selected_act]

    chart_titles = [item["title"] for item in catalog]
    chosen_titles = st.multiselect(
        f"Đang hiển thị {len(catalog)} biểu đồ — bỏ chọn để lọc nhanh:",
        options=chart_titles,
        default=chart_titles,
        key=f"dash_keep_{view_tab}_{selected_act}",
    )
    visible_items = [item for item in catalog if item["title"] in set(chosen_titles)]

    if not visible_items:
        st.warning("Chưa có biểu đồ nào khớp bộ lọc hiện tại. Hãy nới rộng bộ lọc hoặc chọn lại biểu đồ.")
        return

    current_act = None
    for item in visible_items:
        if item["act"] != current_act:
            current_act = item["act"]
            st.markdown(f"### {current_act}")

        with st.container(border=True):
            st.markdown(f"**{item['title']}**  \n*Nhóm: {item['category']}*")
            st.markdown(f"🔎 **Câu hỏi:** {item['question']}")
            st.plotly_chart(
                item["figure"],
                width="stretch",
                key=f"story_chart_{item['id']}_{hm_metric}_{hm_season}",
            )
            c_ins, c_dec = st.columns(2)
            with c_ins:
                st.info(f"**Phát hiện chính:** {item['insight']}")
            with c_dec:
                st.success(f"**Gợi ý ra quyết định:** {item['decision']}")
            st.caption(f"⚠️ *Giới hạn dữ liệu:* {item['caveat']}")

    st.divider()
    with st.expander("Tóm tắt khung ra quyết định cho 2 vùng đồng bằng", expanded=False):
        st.markdown(
            """
| Khía cạnh | Đồng bằng sông Cửu Long (ĐBSCL) | Đồng bằng sông Hồng (ĐBSH) |
|---|---|---|
| **Rủi ro cực đoan nổi bật** | Hạn hán & xâm nhập mặn kéo dài (`HAZ-2015-01`: −16,1% s1; `HAZ-2019-01`), độ mặn trạm vượt 14–16 g/l | Siêu bão & ngập úng cấp tính (`HAZ-2024-01` Yagi: −17,3% Vụ Mùa s4) + stress nhiệt tăng nhanh ×2,7–3,2 |
| **Đặc điểm nền đất** | **~35,9% đất phèn (`Jt`)**, giàu SOC & CEC nhưng pH hơi chua → rủi ro xì phèn khi khô hạn | Chỉ ~2,0% `Jt`; đất phù sa/gley (`Ge`, `Je`) & đất đồi rìa (`Ao`); SOC giảm sâu ở tầng 15–30 cm |
| **Xu hướng quỹ đất lúa** | Phân hóa mạnh: nội địa mở rộng (An Giang, Kiên Giang, Đồng Tháp), ven biển giảm (Bến Tre −41,9%) | Toàn bộ 11/11 tỉnh thu hẹp diện tích do đô thị hóa, giữ sản lượng nhờ thâm canh |
| **Áp lực đầu vào & kinh tế** | Phụ thuộc thu nhập NN cao (~20,9% năm 2024); biên lợi nhuận nhạy cảm với cú sốc giá Urê (2,25× năm 2022) | Phụ thuộc thu nhập NN thấp (~6,5%); chi phí cơ hội đất lúa cao trước công nghiệp hóa |
| **Ưu tiên hành động** | Thủy lợi tích trữ nước ngọt, cảnh báo mặn sớm, AWD, luân canh lúa–tôm & Đề án 1 triệu ha (`CROP-2023-01`) | Giống chịu nhiệt/cứng cây, tiêu úng nhanh, trả rơm rạ bổ sung SOC & khóa chặt đất lúa lõi (`POL-2024-01`) |
            """
        )
        st.caption(
            "Lưu ý: Bảng dữ liệu `fact_economic_province_year.csv` có bản ghi trùng theo `(province_id, year)` "
            "nên đã được khử trùng trước khi tính toán; cột `rice_revenue_total_bn_vnd` thực tế tính theo đơn vị nghìn tỷ đồng. "
            "Số liệu thuốc BVTV, phân bón và nước nông nghiệp là chuỗi cấp quốc gia."
        )


def render_temporal_map():
    st.title(f"Dịch chuyển {region_label} (1995–2024)")
    st.caption(
        f"Vùng: **{region_label}** · Mùa vụ: **{season_label}** · "
        f"Chỉ tiêu: **{metric_label}**."
    )

    provinces_geo, heat_grid_geo, prov_meta = build_temporal_map_assets(region)
    timeline_years = sorted(all_df["nam"].unique().tolist())

    pivoted = all_df.pivot_table(index="Name", columns="nam", values=metric, aggfunc="first")
    provinces_payload = []
    for meta in prov_meta:
        name = meta["name"]
        vals = []
        for yr in timeline_years:
            val = pivoted.loc[name, yr] if (name in pivoted.index and yr in pivoted.columns) else None
            vals.append(None if pd.isna(val) else round(float(val), 3))
        provinces_payload.append({
            **meta,
            "values": vals,
        })

    meta_info = METRIC_META[metric]
    event_checkpoints = build_temporal_event_checkpoints(
        metric,
        tuple(timeline_years),
        region,
    )
    map_view = region_map_views[region]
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
        "provinces": provinces_payload,
        "provinces_geo": provinces_geo,
        "heat_grid_geo": heat_grid_geo,
        "events": event_checkpoints,
        "map_center": [map_view["center"]["lon"], map_view["center"]["lat"]],
        "map_zoom": map_view["zoom"],
    }

    html_str = build_temporal_heatmap_html(payload)
    components.html(html_str, height=720, scrolling=False)

    with st.expander("Xem bảng dữ liệu theo thời gian (1995–2024)"):
        display_pivot = pivoted.reindex(columns=timeline_years)
        display_pivot.index.name = "Tỉnh/thành"
        st.dataframe(display_pivot, use_container_width=True)

def render_map():
    st.title(f"🇻🇳 Bản đồ lúa {region_label}")
    st.caption(
        f"Dữ liệu Gold: năm {year}, {season_label}. "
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
        prev = [p for p in prev if p.get("curve_number") == 2]
        if prev:
            st.session_state.selected = prev[0].get("location") or fdf.iloc[prev[0]["point_index"]]["Name"]

        sel = st.session_state.selected
        if sel is not None and sel not in set(fdf["Name"]):
            sel = st.session_state.selected = None

        if sel is not None:
            v = view[sel]
            center, zoom = {"lat": v["lat"], "lon": v["lon"]}, v["zoom"]
        else:
            center = region_map_views[region]["center"]
            zoom = region_map_views[region]["zoom"]

        fig = go.Figure()

        # Lớp nền phủ kín vùng đang xem để không để lộ khoảng trắng.
        region_feature = next(
            feature for feature in load_two_regions()["features"]
            if feature["properties"]["Name"] == region_geo_names[region]
        )
        fig.add_trace(go.Choroplethmap(
            geojson={"type": "FeatureCollection", "features": [region_feature]},
            featureidkey="properties.Name",
            locations=[region_geo_names[region]],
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
        z_plot = z.apply(lambda x: math.log10(max(x, 1))) if use_log else z
        fig.add_trace(go.Choroplethmap(
            geojson=subset_geo(tuple(fdf["Name"])), featureidkey="properties.Name",
            locations=fdf["Name"], z=z_plot,
            colorscale=palette, marker_opacity=opacity,
            marker=dict(line=dict(width=0.6, color="white")),
            colorbar=dict(title=("log10 " if use_log else "") + metric_label, thickness=12),
            hovertext=[f"<b>{t}</b><br>{v}<br>{metric_label}: {x:,.0f}"
                       for t, v, x in zip(fdf["Name"], fdf["vung"], z)],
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
            if st.button("↩ Thu nhỏ về vùng"):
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
    map_layer = st.radio(
        "Lớp bản đồ",
        options=["Loại đất", "Phân vùng"],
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

    all_soil_features = []
    soil_features = []
    if map_layer == "Loại đất":
        all_soil_features = load_clipped_soil_map()["features"]
        soil_features = [
            feature
            for feature in all_soil_features
            if selected_region == "Tất cả"
            or feature["properties"]["region_name"] == selected_region
        ]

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
            marker_opacity=0.14 if map_layer == "Loại đất" else 0.72,
            marker=dict(line=dict(width=2, color="#ffffff")),
            showscale=False,
            hovertext=[
                f"<b>{feature['properties']['name_vi']}</b><br>"
                f"{feature['properties']['province_count']} tỉnh/thành"
            ],
            hoverinfo="text",
        ))

    soil_codes = sorted({
        feature["properties"]["domsoil"] for feature in all_soil_features
    })
    visible_soil_codes = sorted({
        feature["properties"]["domsoil"] for feature in soil_features
    })
    if soil_features:
        soil_colors = px.colors.qualitative.Dark24
        soil_color_by_code = {
            code: soil_colors[index % len(soil_colors)]
            for index, code in enumerate(soil_codes)
        }
        soil_code_index = {code: index for index, code in enumerate(soil_codes)}
        soil_color_scale = []
        for index, code in enumerate(soil_codes):
            soil_color_scale.extend([
                [index / len(soil_codes), soil_color_by_code[code]],
                [(index + 1) / len(soil_codes), soil_color_by_code[code]],
            ])

        soil_geojson = {
            "type": "FeatureCollection",
            "features": soil_features,
        }
        fig.add_trace(go.Choroplethmap(
            geojson=soil_geojson,
            featureidkey="properties.gid",
            locations=[feature["properties"]["gid"] for feature in soil_features],
            z=[
                soil_code_index[feature["properties"]["domsoil"]] + 0.5
                for feature in soil_features
            ],
            zmin=0,
            zmax=len(soil_codes),
            colorscale=soil_color_scale,
            colorbar=dict(
                title="Mã đất",
                tickmode="array",
                tickvals=[soil_code_index[code] + 0.5 for code in visible_soil_codes],
                ticktext=visible_soil_codes,
                len=0.82,
            ),
            marker_opacity=0.88,
            marker=dict(line=dict(width=0.45, color="#ffffff")),
            hovertext=[
                f"<b>{feature['properties']['Type']}</b><br>"
                f"Mã đất: {feature['properties']['domsoil']}<br>"
                f"Mã FAO: {feature['properties']['faosoil']}<br>"
                f"Vùng: {feature['properties']['region_name']}"
                for feature in soil_features
            ],
            hoverinfo="text",
            showscale=True,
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
        margin=dict(l=0, r=70 if soil_features else 0, t=0, b=0),
        height=650,
    )

    left, right = st.columns([3, 2])
    with left:
        if map_layer == "Loại đất":
            st.caption(
                "Các polygon loại đất được cắt theo ranh giới GeoJSON của hai vùng; "
                "di chuột lên bản đồ để xem tên và mã đất."
            )
            if not soil_features:
                st.warning("Không có polygon loại đất giao với vùng đang chọn.")
        st.plotly_chart(fig, use_container_width=True)

    with right:
        if map_layer == "Loại đất":
            st.subheader("Loại đất hiển thị")
            soil_summary = []
            for code in visible_soil_codes:
                code_features = [
                    feature for feature in soil_features
                    if feature["properties"]["domsoil"] == code
                ]
                soil_summary.append({
                    "Mã đất": code,
                    "Số polygon": len(code_features),
                    "Tên loại đất": "; ".join(sorted({
                        feature["properties"]["Type"] for feature in code_features
                    })),
                })
            st.dataframe(
                soil_summary,
                use_container_width=True,
                hide_index=True,
            )
            st.caption(
                "Lớp đất là dữ liệu phân loại tĩnh; ranh giới polygon được giới hạn "
                "theo GeoJSON vùng, không biểu diễn biến động theo năm."
            )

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

with tab_dashboard:
    render_dashboard()
