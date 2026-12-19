import pandas as pd

HARVEST_TOLERANCE = 0.1


def calculate_trailing_yield_baselines(
    data: pd.DataFrame,
    window_years: int,
) -> dict[str, dict[int, tuple[float | None, int]]]:
    if not 1 <= window_years <= 5:
        raise ValueError("window_years must be between 1 and 5")

    baselines = {}
    for province, observations in data.groupby("Name"):
        province_baselines = {}
        years = sorted(observations["nam"].dropna().unique())
        for year in years:
            year = int(year)
            past_values = observations.loc[
                observations["nam"].between(year - window_years, year - 1),
                "nang_suat",
            ].dropna()
            average = float(past_values.mean()) if not past_values.empty else None
            province_baselines[year] = (average, len(past_values))
        baselines[str(province)] = province_baselines

    return baselines


def classify_yield(value: float | None, baseline: float | None) -> str | None:
    if pd.isna(value) or pd.isna(baseline) or baseline <= 0:
        return None

    if value < baseline * (1 - HARVEST_TOLERANCE):
        return "poor"
    if value > baseline * (1 + HARVEST_TOLERANCE):
        return "bountiful"
    return "average"
