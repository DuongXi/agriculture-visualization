"""Cached data and GeoJSON loading helpers for the Streamlit GIS app"""

import json
import math
import unicodedata

import pandas as pd
import streamlit as st
from shapely.geometry import GeometryCollection, MultiPolygon, Polygon, mapping, shape
from shapely.ops import unary_union

from dashboard.config import (
    EVENT_METRIC_RULES,
    GEO_PATH,
    GOLD_AGROCLIMATE_PATH,
    GOLD_COORDINATES_PATH,
    GOLD_DIM_EVENTS_VI_PATH,
    GOLD_EVENT_TRANSLATIONS_VI_PATH,
    GOLD_FACT_EVENTS_PATH,
    GOLD_RICE_PATH,
    SOIL_MAP_PATH,
    TWO_REGIONS_PATH,
)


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
def load_geo():
    """Load province boundaries for all provinces represented in Gold rice data"""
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
    geo, _ = load_geo()
    keep = set(names)
    return {
        "type": "FeatureCollection",
        "features": [f for f in geo["features"] if f["properties"]["Name"] in keep],
    }


@st.cache_data
def load_two_regions():
    """Đọc GeoJSON gộp hai vùng Mekong và Đồng bằng sông Hồng"""
    return json.loads(TWO_REGIONS_PATH.read_text(encoding="utf-8"))


@st.cache_data
def load_clipped_soil_map():
    """Cắt các polygon loại đất theo ranh giới hai vùng đồng bằng"""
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
                "properties": {**feature["properties"], "region_name": region_name},
                "geometry": json.loads(json.dumps(mapping(clipped_geometry))),
            })

    return {"type": "FeatureCollection", "features": clipped_features}


@st.cache_data
def build_temporal_map_assets(region: str):
    """Build province GeoJSON and a 0.07-degree heat grid for the selected region"""
    geo, view = load_geo()
    region_features = [
        feature for feature in geo["features"]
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

    min_lon, min_lat, max_lon, max_lat = unary_union(
        [shape(feature["geometry"]) for feature in region_features]
    ).bounds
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
    geo, _ = load_geo()
    geo_names = {
        normalize_ascii(feature["properties"]["Name"]): feature["properties"]["Name"]
        for feature in geo["features"]
    }

    rows = []
    for _, record in selected.iterrows():
        province = str(record["province_name"])
        province_key = normalize_ascii(province)
        if province_key not in geo_names:
            continue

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
            "dien_tich": _safe_float(record["area_kha"]),
            "san_luong": _safe_float(record["production_kt"]),
            "gio_nang": _safe_float(record["sunshine_hours"]),
            "luong_mua": _safe_float(record["rainfall_mm_silver"]),
            "do_am": _safe_float(record["rh_pct_silver"]),
            "nhiet_do": _safe_float(record["t2m_mean_c_silver"]),
            "nang_suat": yield_val,
        })

    return pd.DataFrame(rows)


@st.cache_data
def load_rice_years() -> list[int]:
    return sorted(pd.read_csv(GOLD_RICE_PATH)["year"].unique().tolist())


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
        climate, on=["province_id", "year", "season_id"], how="left"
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


@st.cache_data
def build_temporal_event_checkpoints(
    metric: str,
    timeline_years: tuple,
    region: str,
) -> list:
    """Chọn checkpoint sự kiện phù hợp với chỉ tiêu và vùng đang xem"""
    metric_rule_key = (
        "climate" if metric in {"gio_nang", "luong_mua", "do_am", "nhiet_do"} else metric
    )
    rule = EVENT_METRIC_RULES[metric_rule_key]

    fact_events = pd.read_csv(GOLD_FACT_EVENTS_PATH)
    dim_events = pd.read_csv(GOLD_DIM_EVENTS_VI_PATH).merge(
        pd.read_csv(GOLD_EVENT_TRANSLATIONS_VI_PATH),
        on="event_id",
        how="left",
        validate="one_to_one",
    )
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
            (prefix for prefix in rule["domain_scores"] if domain.startswith(prefix)),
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
        translated_impact = event.get(f"{rule['impact_field']}_vi")
        event_rows.append({
            "event_id": event_id,
            "issue_year": int(event_group["issue_year"].min()),
            "end_year": int(event_group["end_year"].max()),
            "name": (
                str(event["event_name_vi"])
                if pd.notna(event["event_name_vi"])
                and str(event["event_name_vi"]).strip()
                else str(event["event_name"])
            ),
            "domain": (
                str(event["domain_vi"])
                if pd.notna(event.get("domain_vi"))
                and str(event["domain_vi"]).strip()
                else str(event["domain"])
            ),
            "impact": (
                str(translated_impact)
                if pd.notna(translated_impact) and str(translated_impact).strip()
                else str(impact_text)
            ),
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
