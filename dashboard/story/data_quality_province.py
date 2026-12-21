"""Import-safe data-quality chart builders for the Streamlit dashboard."""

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
        "part": "Data quality",
        "category": category,
        "title": title,
        "question": question,
        "insight": insight,
        "decision": decision,
        "caveat": caveat,
        "figure": figure,
    }


def build_data_quality_charts(
    data: dict[str, Any],
    *,
    selected_regions: list[str] | None = None,
    year_range: tuple[int, int] = (1995, 2024),
) -> list[dict[str, Any]]:
    """Build quality and coverage figures from loaded Gold fact tables."""
    regions = selected_regions or ["Mekong", "Red river"]
    rice = data["rice_environment"]
    rice = rice[
        rice["region"].isin(regions)
        & rice["year"].between(year_range[0], year_range[1])
    ].copy()
    if rice.empty:
        return []

    charts: list[dict[str, Any]] = []
    completeness = (
        rice.assign(yield_missing=rice["yield_qt_ha"].isna().astype(int))
        .groupby(["region", "season_id", "year"], as_index=False)
        .agg(missing_yield_pct=("yield_missing", lambda values: values.mean() * 100))
    )
    fig, ax = plt.subplots(figsize=(11, 4.8))
    for (region, season_id), group in completeness.groupby(["region", "season_id"]):
        ax.plot(
            group["year"],
            group["missing_yield_pct"],
            marker="o",
            markersize=3,
            linewidth=1.5,
            label=f"{region} · {season_id.upper()}",
        )
    ax.set(title="Missing yield records by region and season", xlabel="Year", ylabel="Missing yield (%)")
    ax.set_ylim(bottom=0)
    ax.grid(axis="y", alpha=0.25)
    ax.legend(ncol=2, fontsize=8)
    fig.tight_layout()
    charts.append(_chart_item(
        "dq_yield_completeness", "Completeness", "Yield Data Completeness",
        "Are yield observations missing in particular years, regions, or seasons?",
        "The chart reports the share of production rows with missing yield for every region-season-year group.",
        "Review source records for any year-season spikes before comparing trends.",
        "A zero missing rate does not validate the accuracy of non-missing observations.",
        fig,
    ))

    province_coverage = (
        rice.groupby(["region", "year"])["province_id"]
        .nunique()
        .reset_index(name="province_count")
    )
    fig, ax = plt.subplots(figsize=(11, 4.8))
    for region, group in province_coverage.groupby("region"):
        ax.plot(group["year"], group["province_count"], marker="o", markersize=3, label=region)
    ax.set(title="Provincial coverage in rice-production data", xlabel="Year", ylabel="Provinces represented")
    ax.grid(axis="y", alpha=0.25)
    ax.legend()
    fig.tight_layout()
    charts.append(_chart_item(
        "dq_province_coverage", "Coverage", "Province Coverage by Year",
        "Does the number of provinces represented change over time?",
        "Annual province counts make gaps or administrative-boundary discontinuities visible.",
        "Check coverage changes against province splits and source-table revisions.",
        "Counts are based on rows present in the Gold production table.",
        fig,
    ))

    if "is_extreme" in rice.columns:
        extremes = (
            rice.assign(is_extreme=rice["is_extreme"].fillna(False).astype(bool))
            .groupby(["region", "season_id"], as_index=False)
            .agg(flagged=("is_extreme", "sum"), observations=("province_id", "size"))
        )
        extremes["flagged_pct"] = extremes["flagged"] / extremes["observations"] * 100
        fig, ax = plt.subplots(figsize=(9, 4.8))
        labels = extremes["region"] + " · " + extremes["season_id"].str.upper()
        ax.bar(labels, extremes["flagged_pct"], color="#b45309")
        ax.set(title="Extreme-flagged production observations", ylabel="Flagged rows (%)")
        ax.tick_params(axis="x", rotation=25)
        ax.grid(axis="y", alpha=0.25)
        fig.tight_layout()
        charts.append(_chart_item(
            "dq_extreme_flags", "Outlier flags", "Extreme-Flagged Observations",
            "How are extreme-value flags distributed by region and season?",
            "The chart summarizes the share of rows marked as extreme in the production table.",
            "Inspect flagged source rows before excluding them from analysis.",
            "A flag identifies a review candidate; it is not proof of an erroneous observation.",
            fig,
        ))

    return charts


if __name__ == "__main__":
    runpy.run_path(
        str(Path(__file__).with_name("data_quality_province_pipeline.py")),
        run_name="__main__",
    )
