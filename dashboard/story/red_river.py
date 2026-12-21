"""Import-safe Red River Delta chart builders for the Streamlit dashboard."""

import runpy
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np


def _chart_item(
    chart_id: str,
    category: str,
    title: str,
    question: str,
    insight: str,
    decision: str,
    caveat: str,
    figure: Any,
) -> dict[str, Any]:
    return {
        "id": chart_id,
        "part": "Red River Delta",
        "category": category,
        "title": title,
        "question": question,
        "insight": insight,
        "decision": decision,
        "caveat": caveat,
        "figure": figure,
    }


def build_red_river_charts(
    data: dict[str, Any],
    *,
    selected_regions: list[str] | None = None,
    year_range: tuple[int, int] = (1995, 2024),
) -> list[dict[str, Any]]:
    """Build Red River Delta figures from the repository's Gold production tables."""
    regions = selected_regions or ["Mekong", "Red river"]
    if "Red river" not in regions:
        return []
    rice = data["rice_environment"]
    rrd = rice[
        rice["region"].eq("Red river")
        & rice["year"].between(year_range[0], year_range[1])
    ].copy()
    if rrd.empty:
        return []

    rrd["province_name"] = rrd["province_name"].fillna(rrd["province_id"])
    annual = (
        rrd.groupby(["province_name", "year"], as_index=False)
        .agg(production_kt=("production_kt", "sum"), area_kha=("area_kha", "sum"))
    )
    annual["yield_qt_ha"] = (
        annual["production_kt"] * 10 / annual["area_kha"].replace(0, np.nan)
    )
    charts: list[dict[str, Any]] = []

    fig, ax = plt.subplots(figsize=(12, 6))
    for name, group in annual.groupby("province_name"):
        ax.plot(group["year"], group["yield_qt_ha"], linewidth=1.2, marker=".", label=name)
    ax.set(title="Red River Delta annual yield by province", xlabel="Year", ylabel="Yield (quintals/ha)")
    ax.grid(alpha=0.25)
    ax.legend(ncol=3, fontsize=7.5, bbox_to_anchor=(0.5, -0.18), loc="upper center")
    fig.tight_layout()
    charts.append(_chart_item(
        "rrd_province_yield_trend", "Production", "Red River Delta Yield Trends by Province",
        "How have annual yields changed across Red River Delta provinces?",
        "The lines show area-weighted annual yields reconstructed from summed production and area.",
        "Prioritize province-specific follow-up where yields are volatile or trend downward.",
        "Regional and provincial annual values are calculated from the selected seasons and year range.",
        fig,
    ))

    latest = (
        annual.groupby("province_name", as_index=False)
        .agg(yield_qt_ha=("yield_qt_ha", "mean"), area_kha=("area_kha", "mean"))
        .dropna(subset=["yield_qt_ha", "area_kha"])
    )
    fig, ax = plt.subplots(figsize=(9, 6))
    ax.scatter(latest["area_kha"], latest["yield_qt_ha"], s=65, color="#2563eb", alpha=0.8)
    for row in latest.itertuples():
        ax.annotate(
            row.province_name,
            (row.area_kha, row.yield_qt_ha),
            xytext=(4, 4),
            textcoords="offset points",
            fontsize=7,
        )
    ax.set(
        title="Red River Delta: mean yield and rice area",
        xlabel="Mean rice area (thousand ha)",
        ylabel="Mean yield (quintals/ha)",
    )
    ax.grid(alpha=0.25)
    fig.tight_layout()
    charts.append(_chart_item(
        "rrd_area_yield_scatter", "Production", "Red River Delta Area and Yield by Province",
        "How do average rice area and yield differ across provinces?",
        "Each point represents one province, averaged over the selected years and seasons.",
        "Use the provincial distribution to distinguish intensification opportunities from land-pressure issues.",
        "The averages are descriptive and do not imply that area causes yield differences.",
        fig,
    ))

    seasonal = (
        rrd.groupby(["year", "season_id"], as_index=False)
        .agg(production_kt=("production_kt", "sum"), area_kha=("area_kha", "sum"))
    )
    seasonal["yield_qt_ha"] = (
        seasonal["production_kt"] * 10 / seasonal["area_kha"].replace(0, np.nan)
    )
    fig, ax = plt.subplots(figsize=(10, 4.8))
    for season_id, group in seasonal.groupby("season_id"):
        ax.plot(group["year"], group["yield_qt_ha"], marker="o", markersize=3, label=season_id.upper())
    ax.set(title="Red River Delta yield by season", xlabel="Year", ylabel="Yield (quintals/ha)")
    ax.grid(alpha=0.25)
    ax.legend(title="Season")
    fig.tight_layout()
    charts.append(_chart_item(
        "rrd_season_yield", "Seasonal production", "Red River Delta Seasonal Yield",
        "How do the seasonal yield series compare over time?",
        "Seasonal yields are calculated using total production divided by total area.",
        "Use season-specific trends when planning heat, storm, and drainage adaptation.",
        "Season IDs follow the Gold dimension table; the chart does not infer planting dates.",
        fig,
    ))

    return charts


if __name__ == "__main__":
    runpy.run_path(
        str(Path(__file__).with_name("red_river_legacy.py")),
        run_name="__main__",
    )
