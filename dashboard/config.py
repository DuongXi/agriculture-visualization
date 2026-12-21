"""Configuration constants for the Streamlit GIS app."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

GEO_PATH = BASE_DIR / "geo/Provinces_included_Paracel_SpratlyIslands.geojson"
TWO_REGIONS_PATH = BASE_DIR / "geo/vietnam_two_regions.geojson"
SOIL_MAP_PATH = BASE_DIR / "geo/soilmap.geojson"

GOLD_RICE_PATH = BASE_DIR / "rice_yield/Gold/fact_rice_production.csv"
GOLD_AGROCLIMATE_PATH = BASE_DIR / "rice_yield/Gold/fact_agroclimate_season.csv"
GOLD_COORDINATES_PATH = BASE_DIR / "rice_yield/Gold/dim_province.csv"
GOLD_FACT_EVENTS_PATH = BASE_DIR / "rice_yield/Gold/fact_events.csv"
GOLD_DIM_EVENTS_PATH = BASE_DIR / "rice_yield/Gold/dim_events.csv"
GOLD_DIM_EVENTS_VI_PATH = BASE_DIR / "rice_yield/Gold/dim_events_vi.csv"
GOLD_EVENT_TRANSLATIONS_VI_PATH = BASE_DIR / "rice_yield/Gold/event_translations_vi.csv"

REGION_LABELS = {
    "Đồng bằng sông Cửu Long": "Mekong",
    "Đồng bằng sông Hồng": "Red river",
}
REGION_GEO_NAMES = {
    "Mekong": "Mekong Delta",
    "Red river": "Red River Delta",
}
REGION_MAP_VIEWS = {
    "Mekong": {"center": {"lat": 10.1, "lon": 105.5}, "zoom": 6.2},
    "Red river": {"center": {"lat": 20.85, "lon": 106.1}, "zoom": 6.4},
}
SEASONS_BY_REGION = {
    "Mekong": {
        "Đông Xuân": "s1",
        "Hè Thu - Thu Đông": "s2",
    },
    "Red river": {
        "Vụ Xuân": "s3",
        "Vụ Mùa": "s4",
    },
}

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
