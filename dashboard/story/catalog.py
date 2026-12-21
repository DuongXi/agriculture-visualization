"""Assemble charts for Dashboard and HTML export"""

from typing import Any

from dashboard.story.environmental_issue import *
from dashboard.story.data_loader import (
    filter_region_years,
)
from dashboard.story.data_quality_province import build_data_quality_charts
from dashboard.story.economics import build_economics_charts
from dashboard.story.mekong import build_mekong_charts
from dashboard.story.red_river import build_red_river_charts


def build_story_dashboard_catalog(
    data: dict[str, Any],
    *,
    selected_regions: list[str] | None = None,
    year_range: tuple[int, int] = (1995, 2024),
) -> list[dict[str, Any]]:

    regions = selected_regions if selected_regions else ["Mekong", "Red river"]
    joined = filter_region_years(data["rice_environment"], regions, year_range)
    soil = data["soil_by_province"][data["soil_by_province"]["region"].isin(regions)]
    econ_p = data["econ_province"][data["econ_province"]["region"].isin(regions)]
    env_nat = data["env_national"]

    mk_s1 = data["rice_environment"][
        data["rice_environment"]["region"].eq("Mekong") & data["rice_environment"]["season_id"].eq("s1")
    ].groupby("year")["yield_qt_ha"].mean()
    rr_s4 = data["rice_environment"][
        data["rice_environment"]["region"].eq("Red river") & data["rice_environment"]["season_id"].eq("s4")
    ].groupby("year")["yield_qt_ha"].mean()
    mk_drop_16 = ((mk_s1.loc[2016] / mk_s1.loc[2015]) - 1) * 100
    rr_drop_24 = ((rr_s4.loc[2024] / rr_s4.loc[2023]) - 1) * 100
    catalog = [
        {
            "id": "02_province_quadrant",
            "part": "Environmental",
            "category": "Production & Rice Land",
            "title": "1. Provincial Divergence: Rice-Area Change vs. Yield",
            "question": "Which provinces are expanding rice, intensifying on less land, or stagnating?",
            "insight": (
                "Bến Tre stands out as vulnerable: rice area fell 41.9% while yield was nearly flat (+0.94 quintals/ha). "
                "Kiên Giang, An Giang, Đồng Tháp and Long An expanded both area and yield. All 11 Red River Delta "
                "provinces reduced rice area while raising yields."
            ),
            "decision": "Tailor support by province: enable adaptive livelihood transitions in low-yield coastal areas instead of enforcing unchanged rice acreage.",
            "caveat": "Hậu Giang is excluded because its 2004 separation distorts the 1995-2004 area comparison.",
            "figure": build_02_province_quadrant(data["rice_environment"]),
        },
        {
            "id": "03_climate_shift",
            "part": "Environmental",
            "category": "Climate & Environment",
            "title": "2. Climate Pressures: 1995-2004 vs. 2015-2024",
            "question": "Where are heat and water stresses changing fastest?",
            "insight": (
                "The Mekong Delta has higher baseline maximum VPD (~2.7 kPa) and ET0, while heat-stress days rose "
                "2.7-3.2 times faster in the Red River Delta (Spring: 0.78 to 2.09 days; Summer: 0.81 to 2.56 days)."
            ),
            "decision": "Do not focus heat and water adaptation only on the Mekong Delta; the Red River Delta also needs heat-tolerant varieties and planting calendars that avoid peak heat.",
            "caveat": "Decadal averages reduce year-to-year weather noise but obscure individual extreme years.",
            "figure": build_03_climate_shift(joined),
        },
        {
            "id": "05_detrended_corr",
            "part": "Environmental",
            "category": "Climate & Environment",
            "title": "3. Detrended Correlation: Yield vs. Climate",
            "question": "After removing provincial differences, which climate variables move with yield?",
            "insight": (
                "In the Mekong Delta's Summer-Autumn/Autumn-Winter season, climatic water deficit (CWD) has the strongest "
                "negative yield correlation (r = -0.29). In the Red River Delta, maximum temperature and VPD have weak "
                "positive correlations, potentially reflecting concurrent improvements in varieties, inputs or irrigation."
            ),
            "decision": "Avoid a single climate-warning model for both deltas; establish risk thresholds for each region and season.",
            "caveat": "Correlation does not establish causality and does not control for pests, new varieties, fertilizer or irrigation.",
            "figure": build_05_detrended_correlation(joined),
        },
        {
            "id": "06_mekong_season",
            "part": "Mekong Delta",
            "category": "Climate & Environment",
            "title": "4. Mekong Delta Seasons: Dry Winter-Spring vs. Wet Summer-Autumn",
            "question": "Why does the drier Winter-Spring season yield more than Summer-Autumn/Autumn-Winter?",
            "insight": (
                "Winter-Spring (s1) has more consecutive dry days (13.8 vs. 2.9) and positive CWD (+58.7 vs. -119.4 mm), "
                "yet averages 60.1 quintals/ha versus 46.5 in s2. Better solar exposure, less flooding and irrigation priority "
                "may contribute to the difference."
            ),
            "decision": "Protect freshwater for the high-value Winter-Spring crop and use alternate wetting and drying (AWD) to conserve water.",
            "caveat": "Differences may also reflect planting calendars, solar exposure, pests and farm investment—not rainfall alone.",
            "figure": build_06_mekong_season_comparison(data["rice_environment"]),
        },
        {
            "id": "07_event_timeline",
            "part": "Environmental",
            "category": "Events & Disasters",
            "title": "5. Event Timeline Across Both Deltas (1995-2025)",
            "question": "Which disaster, disease, policy and trade events overlapped?",
            "insight": (
                "Environmental events are interconnected: the 2015-2016 drought and salinity crisis (HAZ-2015-01) was followed "
                "by Resolution 120 (POL-2017-01), overlapping 2019-2020 drought and COVID-19 (EPI-2020-01), then the one-million-hectare "
                "low-emission rice scheme (CROP-2023-01) and Typhoon Yagi (HAZ-2024-01) in the Red River Delta."
            ),
            "decision": "Design multi-risk responses combining disaster insurance, credit and input-stabilization funds rather than treating events in isolation.",
            "caveat": "Timeline spans use issue_year-end_year in dim/fact_events; verify the provinces actually affected.",
            "figure": build_07_event_timeline(
                data["event_facts"],
                data["event_dimensions"],
                data["provinces"],
                (year_range[0], max(year_range[1], 2025)),
            ),
        },
        {
            "id": "08_events_comparison",
            "part": "Environmental",
            "category": "Events & Disasters",
            "title": "6. Selected Events: Mekong Drought-Salinity and Red River Typhoon Yagi",
            "question": "How did rice yields and related climate indicators vary around these events?",
            "insight": (
                f"Mekong Winter-Spring yields fell {mk_drop_16:.1f}% in 2016 ({mk_s1.loc[2015]:.1f} to {mk_s1.loc[2016]:.1f} quintals/ha) "
                f"and declined again in 2020 amid prolonged drought and salinity. Red River Summer yields were stable in 2019-2023 "
                f"before dropping {rr_drop_24:.1f}% in 2024 ({rr_s4.loc[2023]:.1f} to {rr_s4.loc[2024]:.1f} quintals/ha) as Yagi struck all 11 provinces."
            ),
            "decision": "Tailor adaptation: prioritize freshwater storage, salinity barriers and rice-shrimp rotations in the Mekong; use lodging-resistant varieties, rapid drainage and early harvest in the Red River Delta.",
            "caveat": "Timing suggests a strong hypothesis, but disease, varieties and water management still need to be accounted for.",
            "figure": build_08_events_comparison(data["rice_environment"]),
        },
        {
            "id": "12_soil_depth_profile",
            "part": "Environmental",
            "category": "Land & Resources",
            "title": "7. Cropland Soil Properties by Depth (0-30 cm)",
            "question": "How do soil properties vary by depth (Y-axis, 0-30 cm) and factor (X-axis)?",
            "insight": (
                "Mekong soils have more organic carbon (SOC: 40.6 vs. 29.1 g/kg at 0-5 cm), nitrogen and CEC, but are slightly more acidic "
                "at all three depths (pH 5.88-5.94 vs. 6.01-6.08). Red River Delta SOC drops from 29.1 to 16.9 g/kg at 15-30 cm."
            ),
            "decision": "Return organic matter and rice straw to Red River Delta fields instead of burning it; monitor soil acidity and avoid excess nitrogen in the Mekong Delta.",
            "caveat": "SoilGrids data are aggregated for 24 provinces. Color intensity is normalized separately for each factor.",
            "figure": build_12_soil_depth_profile(soil),
        },
        {
            "id": "13_inputs_national",
            "part": "Environmental",
            "category": "Land & Resources",
            "title": "8. Pesticide Use, Agricultural Water Withdrawal and Groundwater Stress (1995-2024)",
            "question": "How did agricultural water withdrawal align with groundwater stress, drought, salinity and subsidence?",
            "insight": (
                "National pesticide use rose nearly 3.8-fold (3.69 to 13.90 kg/ha). Agricultural water withdrawal climbed from 57.3 to 77.8 billion m³ "
                "in 1995-2005 (94.8% of total withdrawal) and remained near 76.0 billion m³ amid Mekong drought, salinity and severe subsidence."
            ),
            "decision": "Expand alternate wetting and drying (CROP-2023-01), replace groundwater pumping with surface-water storage (POL-2017-01), and reduce fertilizer and pesticide use.",
            "caveat": "Water withdrawal is a national FAO AQUASTAT series, interpolated for 1995-2015 and held flat for 2015-2023. Mekong groundwater and subsidence events come from dim_events.csv and cited studies, not measured groundwater CSV time series.",
            "figure": build_13_inputs_national(env_nat),
        },
        {
            "id": "15_decision_matrix",
            "part": "Economics",
            "category": "Economics & Policy",
            "title": "9. Decision Matrix: Environmental Risk vs. Agricultural Income Dependence",
            "question": "With limited resources, which province groups should be prioritized and how?",
            "insight": (
                "A composite risk score (z-scores for CWD, CDD, heat stress, VPD and yield variability, 2015-2024) combined with "
                "agricultural income share (2020-2024) separates 24 provinces into four policy-action groups."
            ),
            "decision": (
                "• Upper right (high risk, high dependence): prioritize adaptive irrigation, crop insurance and the one-million-hectare scheme (CROP-2023-01).\n"
                "• Upper left (high risk, diversified income): invest in extreme-weather protection, drainage and resilient varieties.\n"
                "• Lower right (lower risk, high dependence): increase premium-rice value and reduce fertilizer and pesticide use.\n"
                "• Lower left (urbanization, higher income): protect core high-yield rice areas (POL-2024-01) and limit land conversion."
            ),
            "caveat": "The exploratory composite weights five variables equally. Calibrate weights to each province's policy objectives before formal planning.",
            "figure": build_15_decision_matrix(data["rice_environment"], econ_p),
        },
    ]
    if "Mekong" not in regions:
        catalog = [item for item in catalog if item["part"] != "Mekong Delta"]

    catalog.extend(build_data_quality_charts(
        data,
        selected_regions=regions,
        year_range=year_range,
    ))
    catalog.extend(build_red_river_charts(
        data,
        selected_regions=regions,
        year_range=year_range,
    ))
    catalog.extend(build_economics_charts(
        data,
        selected_regions=regions,
        year_range=year_range,
    ))
    catalog.extend(build_mekong_charts(
        data,
        selected_regions=regions,
        year_range=year_range,
    ))
    return catalog
