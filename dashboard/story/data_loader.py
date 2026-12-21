"""Data loading and spatial preparation helpers for the storytelling charts"""

import json
import math
from pathlib import Path
from typing import Any

import pandas as pd
from shapely.geometry import GeometryCollection, MultiPolygon, Polygon, mapping, shape
from shapely.ops import transform as shapely_transform
from shapely.ops import unary_union

from dashboard.story.config import GEO_REGION_TO_KEY, GOLD, REGION_NAMES, ROOT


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
                    "sunshine_hours",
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

    event_facts = read_csv(GOLD / "fact_events.csv")
    event_dimensions = read_csv(GOLD / "dim_events.csv")
    env_national = read_csv(
        ROOT / "rice_yield" / "Silver" / "Environment" / "env_national_silver.csv"
    )

    return {
        "rice_environment": rice_environment,
        "provinces": provinces,
        "soil_by_province": soil_by_province,
        "econ_province": econ_province,
        "econ_year": econ_year,
        "event_facts": event_facts,
        "event_dimensions": event_dimensions,
        "env_national": env_national,
    }


def polygonal_geometry(geometry: Any) -> Polygon | MultiPolygon | None:
    if isinstance(geometry, (Polygon, MultiPolygon)):
        return geometry
    if isinstance(geometry, GeometryCollection):
        parts = [
            part for part in geometry.geoms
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


def filter_region_years(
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
