"""Import-safe economic chart builders for the Streamlit dashboard."""

import runpy
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt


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
        "part": "Economics",
        "category": category,
        "title": title,
        "question": question,
        "insight": insight,
        "decision": decision,
        "caveat": caveat,
        "figure": figure,
    }


def build_economics_charts(
    data: dict[str, Any],
    *,
    selected_regions: list[str] | None = None,
    year_range: tuple[int, int] = (1995, 2024),
) -> list[dict[str, Any]]:
    """Build economic figures from loaded Gold and Silver tables."""
    regions = selected_regions or ["Mekong", "Red river"]
    start_year, end_year = year_range
    econ_year = data["econ_year"]
    econ_year = econ_year[econ_year["year"].between(start_year, end_year)].sort_values("year")
    econ_province = data["econ_province"]
    econ_province = econ_province[
        econ_province["region"].isin(regions)
        & econ_province["year"].between(start_year, end_year)
    ].copy()
    charts: list[dict[str, Any]] = []

    fig, ax = plt.subplots(figsize=(10, 4.8))
    ax.plot(econ_year["year"], econ_year["paddy_farmgate_vnd_kg"], label="Nominal", color="#2563eb")
    ax.plot(
        econ_year["year"],
        econ_year["paddy_farmgate_real_vnd_kg_2010"],
        label="Real (2010 VND)",
        color="#f97316",
    )
    ax.set(title="National farm-gate paddy price", xlabel="Year", ylabel="VND/kg")
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    charts.append(_chart_item(
        "econ_paddy_price", "National prices", "Nominal and Real Paddy Prices",
        "How have nominal and inflation-adjusted paddy prices changed?",
        "The real-price series is expressed in 2010 VND and can be compared with the nominal series.",
        "Use real rather than nominal prices when comparing purchasing power across years.",
        "The national series does not represent farm-gate prices in every province.",
        fig,
    ))

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    axes[0].plot(econ_year["year"], econ_year["rice_export_qty_kt"], color="#0f766e", marker=".")
    axes[0].set(title="Rice export volume", xlabel="Year", ylabel="Thousand tonnes")
    axes[1].plot(econ_year["year"], econ_year["export_unit_value_usd_t"], color="#7c3aed", marker=".")
    axes[1].set(title="Export unit value", xlabel="Year", ylabel="USD/tonne")
    for ax in axes:
        ax.grid(alpha=0.25)
    fig.tight_layout()
    charts.append(_chart_item(
        "econ_rice_exports", "Trade", "Rice Export Volume and Unit Value",
        "How have export volumes and average unit values evolved?",
        "The two panels show national export quantity and the reported export unit-value series.",
        "Interpret export revenues alongside both quantity and unit-value changes.",
        "Unit value is an aggregate ratio and is not a quoted market price.",
        fig,
    ))

    econ_scatter = econ_province.dropna(subset=["income_agri_share_pct", "rice_revenue_mvnd_ha"])
    if not econ_scatter.empty:
        fig, ax = plt.subplots(figsize=(9, 5.5))
        ax.scatter(
            econ_scatter["income_agri_share_pct"],
            econ_scatter["rice_revenue_mvnd_ha"],
            alpha=0.7,
            color="#0f766e",
        )
        latest = (
            econ_scatter.sort_values("year")
            .drop_duplicates("province_id", keep="last")
        )
        for row in latest.itertuples():
            ax.annotate(
                row.province_name,
                (row.income_agri_share_pct, row.rice_revenue_mvnd_ha),
                xytext=(3, 3),
                textcoords="offset points",
                fontsize=7,
            )
        ax.set(
            title="Agricultural income dependence and rice revenue",
            xlabel="Agricultural income share (%)",
            ylabel="Rice revenue (million VND/ha)",
        )
        ax.grid(alpha=0.25)
        fig.tight_layout()
        charts.append(_chart_item(
            "econ_income_revenue", "Provincial economics",
            "Agricultural Income Dependence and Rice Revenue",
            "Do provinces with greater agricultural-income dependence also report higher rice revenue per hectare?",
            "Each point shows the latest available province observation in the selected year range.",
            "Consider both livelihood dependence and rice revenue when prioritizing economic support.",
            "The scatter is descriptive; source years can differ between provinces.",
            fig,
        ))

    return charts


if __name__ == "__main__":
    runpy.run_path(
        str(Path(__file__).with_name("economics_pipeline.py")),
        run_name="__main__",
    )
