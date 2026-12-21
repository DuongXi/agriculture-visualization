"""Streamlit entrypoint for the interactive Vietnam rice GIS & storytelling app"""

import streamlit as st

from dashboard.config import METRICS, REGION_LABELS, SEASONS_BY_REGION
from dashboard.dashboard_view import render_dashboard
from dashboard.data import load_all_rice_data, load_rice_data, load_rice_years
from dashboard.map_views import render_map, render_temporal_map, render_two_regions
from dashboard.harvest_classification import calculate_trailing_yield_baselines

st.set_page_config(page_title="Bản đồ Việt Nam theo tỉnh", layout="wide")

st.markdown(
    """
    <style>
    .stApp:has([data-testid="stTabs"] [role="tab"]:nth-child(2)[aria-selected="true"]) [data-testid="stSidebar"],
    .stApp:has([data-testid="stTabs"] [role="tab"]:nth-child(3)[aria-selected="true"]) [data-testid="stSidebar"] {
        display: none;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.sidebar.header("Bộ lọc")
region_label = st.sidebar.selectbox("Vùng dữ liệu", list(REGION_LABELS))
region = REGION_LABELS[region_label]

view_mode = st.sidebar.radio(
    "Chế độ bản đồ",
    [
        "Dịch chuyển theo thời gian (60fps)",
        "Classification mức thu hoạch",
        "Phân tích tĩnh theo năm",
    ],
    index=0,
)
is_temporal = view_mode == "Dịch chuyển theo thời gian (60fps)"
is_classification = view_mode == "Classification mức thu hoạch"

years = load_rice_years()
year = st.sidebar.selectbox(
    "Năm",
    years,
    index=len(years) - 1,
    disabled=is_temporal or is_classification,
    help="Ở chế độ dịch chuyển theo thời gian và classification, thanh phát chạy liên tục từ 1995 đến 2024.",
)

seasons = SEASONS_BY_REGION[region]
season_label = st.sidebar.selectbox("Mùa vụ", list(seasons))
season_id = seasons[season_label]

if is_classification:
    metric_label = "Năng suất (tấn/ha)"
    metric = METRICS[metric_label]
else:
    metric_label = st.sidebar.selectbox("Chỉ tiêu hiển thị", list(METRICS))
    metric = METRICS[metric_label]

df = load_rice_data(year, season_id, region)
all_df = load_all_rice_data(season_id, region)
baseline_window_years = (
    st.sidebar.slider(
        "Số năm lịch sử để so sánh",
        min_value=1,
        max_value=5,
        value=3,
        help="So sánh năng suất với các năm trước của cùng tỉnh và cùng mùa vụ.",
    )
    if is_classification
    else 3
)
yield_baselines = (
    calculate_trailing_yield_baselines(all_df, baseline_window_years)
    if is_classification
    else {}
)

range_source = all_df if is_temporal else df
valid_series = range_source[metric].dropna()
lo = float(valid_series.min()) if not valid_series.empty else 0.0
hi = float(valid_series.max()) if not valid_series.empty else 1.0
if lo >= hi:
    hi = lo + 1.0
value_range = (lo, hi) if is_classification else st.sidebar.slider("Khoảng giá trị", lo, hi, (lo, hi))

fdf = df[df[metric].between(*value_range)].reset_index(drop=True)
others = df[~df["Name"].isin(fdf["Name"])]

tab_map, tab_regions, tab_dashboard = st.tabs(["Bản đồ", "Hai vùng", "Dashboard"])

with tab_map:
    if is_temporal or is_classification:
        render_temporal_map(
            region=region,
            region_label=region_label,
            season_label=season_label,
            metric=metric,
            metric_label=metric_label,
            all_df=all_df,
            lo=lo,
            hi=hi,
            value_range=value_range,
            harvest_classification=is_classification,
            baseline_window_years=baseline_window_years,
            yield_baselines=yield_baselines,
        )
    else:
        render_map(
            region=region,
            region_label=region_label,
            year=year,
            season_label=season_label,
            metric=metric,
            metric_label=metric_label,
            fdf=fdf,
            others=others,
        )

with tab_regions:
    render_two_regions()

with tab_dashboard:
    render_dashboard()
