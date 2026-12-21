"""Configuration constants for the environmental & economic rice storytelling suite"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
GOLD = ROOT / "rice_yield" / "Gold"

SEASON_NAMES = {
    "s1": "Winter-Spring",
    "s2": "Summer-Autumn / Autumn-Winter",
    "s3": "Spring",
    "s4": "Summer",
}
REGION_NAMES = {
    "Mekong": "Mekong Delta",
    "Red river": "Red River Delta",
}
REGION_SHORT = {
    "Mekong": "Mekong Delta",
    "Red river": "Red River Delta",
}
REGION_COLORS = {
    "Mekong": "#0f766e",
    "Red river": "#2563eb",
}
GEO_REGION_TO_KEY = {
    "Mekong Delta": "Mekong",
    "Red River Delta": "Red river",
}

ENV_HEATMAP_OPTIONS = {
    "Climatic Water Deficit (CWD)": ("climatic_water_deficit", "mm", "RdYlBu_r"),
    "Consecutive Dry Days (CDD)": ("consecutive_dry_days", "days", "YlOrRd"),
    "Heat-Stress Days": ("heat_stress_days", "days", "OrRd"),
    "Maximum VPD (kPa)": ("vpd_max", "kPa", "YlOrRd"),
    "Reference Evapotranspiration (ET0)": ("reference_et0", "mm", "YlOrBr"),
    "Root-Zone Soil Wetness": ("root_zone_soil_wetness", "ratio", "YlGnBu"),
}

DOMAIN_LABELS = {
    "Hazards & Disasters": "Hazards & Disasters",
    "Epidemics": "Epidemics",
    "Crop Changes": "Crop Changes",
    "Policy Changes": "Policy & Land",
    "Trade Changes": "Trade",
    "Admin & Provincial Changes": "Administrative Changes",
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
        "sourceattribution": "© Esri, HERE, Garmin, OpenStreetMap",
        "source": [
            "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"
        ],
    }
]
