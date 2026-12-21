"""Import-safe Mekong environmental chart builders for the Streamlit dashboard."""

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
        "part": "Mekong Delta",
        "category": category,
        "title": title,
        "question": question,
        "insight": insight,
        "decision": decision,
        "caveat": caveat,
        "figure": figure,
    }


def build_mekong_charts(
    data: dict[str, Any],
    *,
    selected_regions: list[str] | None = None,
    year_range: tuple[int, int] = (1995, 2024),
) -> list[dict[str, Any]]:
    """Build Mekong-focused climate and production figures from Gold data."""
    regions = selected_regions or ["Mekong", "Red river"]
    rice = data["rice_environment"]
    mekong = rice[
        rice["region"].eq("Mekong")
        & rice["region"].isin(regions)
        & rice["year"].between(year_range[0], year_range[1])
    ].copy()
    if mekong.empty:
        return []

    charts: list[dict[str, Any]] = []
    seasonal = (
        mekong.groupby(["year", "season_id"], as_index=False)
        .agg(production_kt=("production_kt", "sum"), area_kha=("area_kha", "sum"))
    )
    seasonal["yield_qt_ha"] = (
        seasonal["production_kt"] * 10 / seasonal["area_kha"].replace(0, float("nan"))
    )
    fig, ax = plt.subplots(figsize=(10, 4.8))
    for season_id, group in seasonal.groupby("season_id"):
        ax.plot(group["year"], group["yield_qt_ha"], marker="o", markersize=3, label=season_id.upper())
    ax.set(title="Mekong Delta yield by season", xlabel="Year", ylabel="Yield (quintals/ha)")
    ax.grid(alpha=0.25)
    ax.legend(title="Season")
    fig.tight_layout()
    charts.append(_chart_item(
        "env_mekong_season_yield", "Mekong Delta", "Mekong Delta Seasonal Yield",
        "How do seasonal yields differ in the Mekong Delta?",
        "Area-weighted yield is derived from summed production and area for each year and season.",
        "Protect seasonal water availability while adapting calendars to local climate risk.",
        "Season IDs follow the Gold dimension table; this chart does not establish climate causality.",
        fig,
    ))

    climate = mekong.dropna(subset=["t2m_mean_c", "yield_qt_ha"])
    if not climate.empty:
        fig, ax = plt.subplots(figsize=(8, 5.5))
        points = ax.scatter(
            climate["t2m_mean_c"],
            climate["yield_qt_ha"],
            c=climate["year"],
            cmap="viridis",
            alpha=0.65,
        )
        fig.colorbar(points, ax=ax, label="Year")
        ax.set(
            title="Mekong Delta yield and mean temperature",
            xlabel="Mean temperature (°C)",
            ylabel="Yield (quintals/ha)",
        )
        ax.grid(alpha=0.25)
        fig.tight_layout()
        charts.append(_chart_item(
            "env_mekong_temperature_yield", "Climate and production",
            "Mekong Delta Yield and Mean Temperature",
            "How are observed yield and seasonal mean temperature distributed?",
            "Points are province-season-year observations, colored by year.",
            "Use the pattern to guide further analysis; do not infer a temperature effect from this scatter alone.",
            "The chart is observational and does not control for season, inputs, or province-level differences.",
            fig,
        ))

    if "sunshine_hours" in mekong.columns:
        sunshine = mekong.groupby("year", as_index=False)["sunshine_hours"].mean().dropna()
        if not sunshine.empty:
            fig, ax = plt.subplots(figsize=(10, 4.8))
            ax.plot(sunshine["year"], sunshine["sunshine_hours"], color="#d4a017", marker="o", markersize=3)
            ax.set(title="Mekong Delta sunshine hours", xlabel="Year", ylabel="Mean sunshine hours")
            ax.grid(alpha=0.25)
            fig.tight_layout()
            charts.append(_chart_item(
                "env_mekong_sunshine", "Climate and production", "Mekong Delta Sunshine Trend",
                "How has mean sunshine exposure changed over the selected years?",
                "Annual values average the available province-season observations.",
                "Use sunshine trends alongside rainfall and water availability when reviewing seasonal production.",
                "The chart shows association over time and is not a causal estimate.",
                fig,
            ))

    province_year = (
        mekong.groupby(["province_id", "province_name", "year"], as_index=False)
        .agg(production_kt=("production_kt", "sum"), area_kha=("area_kha", "sum"))
    )
    province_year["yield_qt_ha"] = (
        province_year["production_kt"] * 10
        / province_year["area_kha"].replace(0, float("nan"))
    )

    fig, ax = plt.subplots(figsize=(12, 6))
    for province_name, group in province_year.groupby("province_name"):
        ax.plot(group["year"], group["yield_qt_ha"] / 10, linewidth=1.2, label=province_name)
    ax.set(
        title="Mekong Delta annual rice yield by province",
        xlabel="Year",
        ylabel="Yield (tonnes/ha)",
    )
    ax.grid(alpha=0.25)
    ax.legend(ncol=3, fontsize=7.5, bbox_to_anchor=(0.5, -0.18), loc="upper center")
    fig.tight_layout()
    charts.append(_chart_item(
        "mekong_province_yield_trend", "Provincial production",
        "Mekong Delta Yield Trends by Province",
        "How have annual rice yields changed across Mekong provinces?",
        "Annual yields are computed from summed production and area across seasons.",
        "Use province-level trends to target yield stability and extension support.",
        "The annual yield combines seasons and is not a season-specific estimate.",
        fig,
    ))

    mean_yield = (
        province_year.groupby("province_name", as_index=False)["yield_qt_ha"]
        .mean()
        .sort_values("yield_qt_ha")
    )
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.barh(mean_yield["province_name"], mean_yield["yield_qt_ha"] / 10, color="#0f766e")
    ax.set(
        title="Average annual rice yield by Mekong province",
        xlabel="Yield (tonnes/ha)",
        ylabel="Province",
    )
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    charts.append(_chart_item(
        "mekong_province_yield_rank", "Provincial production",
        "Average Yield by Mekong Province",
        "Which provinces have higher average annual yields in the selected period?",
        "Bars compare province-level means of annual yields across the selected years.",
        "Use the ranking to identify provinces for closer investigation, not as a performance score.",
        "Differences may reflect crop mix, season composition, and reporting coverage.",
        fig,
    ))

    heatmap = province_year.pivot(
        index="province_name",
        columns="year",
        values="yield_qt_ha",
    ).sort_index()
    if not heatmap.empty:
        fig, ax = plt.subplots(figsize=(13, 6))
        image = ax.imshow(
            heatmap.values / 10,
            aspect="auto",
            cmap="RdYlGn",
            interpolation="nearest",
        )
        ax.set_yticks(np.arange(len(heatmap.index)), labels=heatmap.index)
        ax.set_xticks(np.arange(len(heatmap.columns)), labels=heatmap.columns, rotation=45)
        ax.set(
            title="Mekong Delta yield heatmap by province and year",
            xlabel="Year",
            ylabel="Province",
        )
        fig.colorbar(image, ax=ax, label="Yield (tonnes/ha)")
        fig.tight_layout()
        charts.append(_chart_item(
            "mekong_yield_heatmap", "Provincial production",
            "Mekong Delta Yield by Province and Year",
            "Which province-year combinations stand out in annual yield?",
            "The heatmap shows area-weighted annual yields for each province over the selected period.",
            "Investigate sustained low-yield or unusually changing province-year patterns against local conditions.",
            "Annual values combine seasons; missing combinations remain blank.",
            fig,
        ))

    if {"area_kha", "production_kt"}.issubset(province_year.columns):
        area_production = (
            province_year.groupby("province_name", as_index=False)
            .agg(
                area_kha=("area_kha", "mean"),
                production_kt=("production_kt", "mean"),
            )
            .sort_values("production_kt")
        )
        fig, ax = plt.subplots(figsize=(11, 6))
        positions = np.arange(len(area_production))
        ax.barh(
            positions,
            area_production["production_kt"] / 1000,
            color="#2563eb",
            label="Production (million tonnes/year)",
        )
        ax.set_yticks(positions, labels=area_production["province_name"])
        ax.set_xlabel("Mean annual production (million tonnes)")
        ax.set_title("Mekong rice production by province")
        ax.grid(axis="x", alpha=0.25)
        area_axis = ax.twiny()
        area_axis.plot(
            area_production["area_kha"],
            positions,
            color="#dc2626",
            marker="o",
            label="Area (thousand ha/year)",
        )
        area_axis.set_xlabel("Mean annual rice area (thousand ha)")
        handles, labels = ax.get_legend_handles_labels()
        area_handles, area_labels = area_axis.get_legend_handles_labels()
        ax.legend(handles + area_handles, labels + area_labels, loc="lower right", fontsize=8)
        fig.tight_layout()
        charts.append(_chart_item(
            "mekong_province_production_area", "Provincial production",
            "Rice Production and Area by Mekong Province",
            "How do mean annual rice production and sown area vary by province?",
            "Bars show mean annual production; red markers show mean annual sown area.",
            "Consider both production scale and land footprint when comparing provinces.",
            "The selected years are averaged after summing seasonal values within each province-year.",
            fig,
        ))

    coastal_provinces = {
        "Bến Tre", "Trà Vinh", "Sóc Trăng", "Bạc Liêu",
        "Cà Mau", "Kiên Giang", "Tiền Giang",
    }
    winter_spring = mekong[mekong["season_id"].eq("s1")].copy()
    coastal = winter_spring[winter_spring["province_name"].isin(coastal_provinces)]
    if not coastal.empty:
        coastal_annual = (
            coastal.groupby(["province_name", "year"], as_index=False)
            .agg(production_kt=("production_kt", "sum"), area_kha=("area_kha", "sum"))
        )
        coastal_annual["yield_t_ha"] = (
            coastal_annual["production_kt"] / coastal_annual["area_kha"].replace(0, float("nan"))
        )
        region_annual = (
            winter_spring.groupby("year", as_index=False)
            .agg(production_kt=("production_kt", "sum"), area_kha=("area_kha", "sum"))
        )
        region_annual["yield_t_ha"] = (
            region_annual["production_kt"] / region_annual["area_kha"].replace(0, float("nan"))
        )
        fig, ax = plt.subplots(figsize=(11, 5.5))
        for province_name, group in coastal_annual.groupby("province_name"):
            ax.plot(group["year"], group["yield_t_ha"], marker=".", linewidth=1.3, label=province_name)
        ax.plot(
            region_annual["year"],
            region_annual["yield_t_ha"],
            color="#111827",
            linestyle="--",
            linewidth=2.5,
            label="Mekong area-weighted average",
        )
        ax.set(
            title="Winter-Spring yield in coastal Mekong provinces",
            xlabel="Year",
            ylabel="Yield (tonnes/ha)",
        )
        ax.grid(alpha=0.25)
        ax.legend(ncol=2, fontsize=8)
        fig.tight_layout()
        charts.append(_chart_item(
            "mekong_coastal_winter_spring", "Coastal provinces",
            "Winter-Spring Yield in Coastal Provinces",
            "How do coastal-province yields compare with the Mekong-wide average?",
            "The chart compares selected coastal provinces with the area-weighted delta average in season s1.",
            "Review low-yield years alongside drought and salinity observations before targeting support.",
            "Province group is a descriptive coastal set; it is not a formal exposure classification.",
            fig,
        ))

    if year_range[0] <= 2015 and year_range[1] >= 2024:
        endpoints = province_year[province_year["year"].isin([2015, 2024])]
        area_change = endpoints.pivot(
            index="province_name",
            columns="year",
            values="area_kha",
        ).dropna(subset=[2015, 2024])
        if not area_change.empty:
            area_change["change_pct"] = (
                area_change[2024] / area_change[2015] - 1
            ) * 100
            area_change = area_change.sort_values("change_pct")
            fig, ax = plt.subplots(figsize=(10, 6))
            colors = np.where(area_change["change_pct"] < 0, "#dc2626", "#0f766e")
            ax.barh(area_change.index, area_change["change_pct"], color=colors)
            ax.axvline(0, color="#334155", linewidth=0.8)
            ax.set(
                title="Change in Mekong rice area, 2015 to 2024",
                xlabel="Change in annual rice area (%)",
                ylabel="Province",
            )
            ax.grid(axis="x", alpha=0.25)
            fig.tight_layout()
            charts.append(_chart_item(
                "mekong_area_change_2015_2024", "Provincial production",
                "Mekong Rice-Area Change by Province (2015-2024)",
                "Which provinces expanded or contracted rice area between 2015 and 2024?",
                "Changes compare annual area summed across seasons for the two endpoint years.",
                "Use province-specific land transitions when planning livelihood and production support.",
                "Only provinces with observations in both endpoint years are included.",
                fig,
            ))

    climate_columns = [
        column for column in (
            "yield_qt_ha",
            "area_kha",
            "production_kt",
            "t2m_mean_c",
            "rainfall_mm",
            "sunshine_hours",
            "consecutive_dry_days",
            "heat_stress_days",
            "climatic_water_deficit",
        )
        if column in mekong.columns
    ]
    if len(climate_columns) >= 4:
        province_year_metrics = (
            mekong.groupby(["province_id", "year"], as_index=False)[climate_columns]
            .mean(numeric_only=True)
            .dropna(axis=1, how="all")
        )
        correlation = province_year_metrics.drop(
            columns=["province_id", "year"],
            errors="ignore",
        ).corr(min_periods=5)
        if correlation.shape[0] >= 4:
            fig, ax = plt.subplots(figsize=(9, 7))
            image = ax.imshow(correlation.values, cmap="coolwarm", vmin=-1, vmax=1)
            ax.set_xticks(np.arange(len(correlation.columns)), labels=correlation.columns, rotation=45, ha="right")
            ax.set_yticks(np.arange(len(correlation.index)), labels=correlation.index)
            for row_index in range(len(correlation.index)):
                for column_index in range(len(correlation.columns)):
                    value = correlation.iloc[row_index, column_index]
                    if np.isfinite(value):
                        ax.text(column_index, row_index, f"{value:.2f}", ha="center", va="center", fontsize=7)
            ax.set_title("Mekong production and climate correlations")
            fig.colorbar(image, ax=ax, label="Correlation")
            fig.tight_layout()
            charts.append(_chart_item(
                "mekong_climate_yield_correlation", "Climate and production",
                "Mekong Production and Climate Correlations",
                "Which production and climate indicators co-vary across province-years?",
                "Correlations are calculated from province-year means for the selected period.",
                "Treat associations as exploratory signals for targeted analysis, not causal estimates.",
                "Correlations are sensitive to trends and do not control for province or season effects.",
                fig,
            ))

    soil = data["soil_by_province"]
    soc_column = "soc_0_5cm_all_g_kg"
    if soc_column in soil.columns and "sunshine_hours" in mekong.columns:
        sunshine_by_province = (
            mekong.groupby("province_id", as_index=False)
            .agg(sunshine_hours=("sunshine_hours", "mean"), yield_qt_ha=("yield_qt_ha", "mean"))
        )
        soil_scatter = (
            soil[soil["region"].eq("Mekong")]
            .merge(sunshine_by_province, on="province_id", how="inner")
            .dropna(subset=[soc_column, "sunshine_hours", "yield_qt_ha"])
        )
        if not soil_scatter.empty:
            fig, ax = plt.subplots(figsize=(9, 6))
            points = ax.scatter(
                soil_scatter["sunshine_hours"],
                soil_scatter[soc_column],
                s=soil_scatter["yield_qt_ha"] * 15,
                c=soil_scatter["yield_qt_ha"],
                cmap="YlGn",
                edgecolors="#334155",
                alpha=0.85,
            )
            for row in soil_scatter.itertuples():
                ax.annotate(
                    row.province_name,
                    (row.sunshine_hours, getattr(row, soc_column)),
                    xytext=(3, 3),
                    textcoords="offset points",
                    fontsize=7,
                )
            ax.set(
                title="Mekong provincial sunshine, soil carbon, and yield",
                xlabel="Mean sunshine hours",
                ylabel="Soil organic carbon, 0-5 cm (g/kg)",
            )
            fig.colorbar(points, ax=ax, label="Mean yield (quintals/ha)")
            ax.grid(alpha=0.25)
            fig.tight_layout()
            charts.append(_chart_item(
                "mekong_soil_sunshine_yield", "Climate and soil",
                "Mekong Sunshine, Soil Carbon, and Yield",
                "How are provincial sunshine, topsoil carbon, and average yield distributed?",
                "Each point is a province; color and marker size encode average yield.",
                "Use the pattern to identify provinces for soil and climate follow-up, not to infer causation.",
                "Soil carbon is a static provincial estimate; sunshine and yield are period averages.",
                fig,
            ))

    return charts


if __name__ == "__main__":
    runpy.run_path(
        str(Path(__file__).with_name("mekong_analysis.py")),
        run_name="__main__",
    )
