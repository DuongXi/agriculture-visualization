"""Streamlit map tabs: temporal heatmap, static province choropleth, and two-region soil view"""

import math

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from dashboard.config import METRIC_META, REGION_GEO_NAMES, REGION_MAP_VIEWS
from dashboard.data import (
    build_temporal_event_checkpoints,
    build_temporal_map_assets,
    load_clipped_soil_map,
    load_geo,
    load_two_regions,
    subset_geo,
)
from dashboard.harvest_classification import HARVEST_TOLERANCE
from dashboard.temporal_heatmap import build_temporal_heatmap_html


def render_temporal_map(
    *,
    region: str,
    region_label: str,
    season_label: str,
    metric: str,
    metric_label: str,
    all_df: pd.DataFrame,
    lo: float,
    hi: float,
    value_range: tuple[float, float],
    harvest_classification: bool,
    baseline_window_years: int,
    yield_baselines: dict,
    palette: str = "YlOrRd",
    opacity: float = 0.85,
    use_log: bool = False,
):
    if harvest_classification:
        st.title(f"Classification mức thu hoạch - {region_label}")
        st.caption(
            f"Màu phân loại năng suất theo tối đa {baseline_window_years} năm trước "
            f"của cùng tỉnh và mùa vụ; ngưỡng phân loại ±{HARVEST_TOLERANCE:.0%}. "
            "Năng suất nội suy thay đổi theo thanh thời gian, còn mốc so sánh lấy từ năm đang hiển thị."
        )
    else:
        st.title(f"Dịch chuyển {region_label} (1995-2024)")
        st.caption(
            f"Vùng: **{region_label}** · Mùa vụ: **{season_label}** · "
            f"Chỉ tiêu: **{metric_label}**."
        )

    provinces_geo, heat_grid_geo, prov_meta = build_temporal_map_assets(region)
    timeline_years = sorted(all_df["nam"].unique().tolist())

    pivoted = all_df.pivot_table(index="Name", columns="nam", values=metric, aggfunc="first")
    provinces_payload = []
    for meta in prov_meta:
        name = meta["name"]
        province_baselines = yield_baselines.get(name, {})
        vals = []
        for yr in timeline_years:
            val = pivoted.loc[name, yr] if (name in pivoted.index and yr in pivoted.columns) else None
            vals.append(None if pd.isna(val) else round(float(val), 3))
        provinces_payload.append({
            **meta,
            "values": vals,
            "yield_baselines": [
                {
                    "average": (
                        round(province_baselines[int(yr)][0], 4)
                        if province_baselines.get(int(yr), (None, 0))[0] is not None
                        else None
                    ),
                    "years": province_baselines.get(int(yr), (None, 0))[1],
                }
                for yr in timeline_years
            ] if harvest_classification else [],
        })

    meta_info = METRIC_META[metric]
    event_checkpoints = build_temporal_event_checkpoints(metric, tuple(timeline_years), region)
    map_view = REGION_MAP_VIEWS[region]
    payload = {
        "years": timeline_years,
        "metric_label": metric_label,
        "unit": meta_info["unit"],
        "decimals": meta_info["decimals"],
        "agg_mode": meta_info["agg_mode"],
        "palette": palette,
        "opacity": float(opacity),
        "use_log": bool(use_log),
        "global_min": lo,
        "global_max": hi,
        "filter_min": float(value_range[0]),
        "filter_max": float(value_range[1]),
        "harvest_classification": harvest_classification,
        "baseline_window_years": baseline_window_years,
        "harvest_tolerance_percent": HARVEST_TOLERANCE * 100,
        "provinces": provinces_payload,
        "provinces_geo": provinces_geo,
        "heat_grid_geo": heat_grid_geo,
        "events": event_checkpoints,
        "map_center": [map_view["center"]["lon"], map_view["center"]["lat"]],
        "map_zoom": map_view["zoom"],
        "region_label": region_label,
    }

    components.html(build_temporal_heatmap_html(payload), height=720, scrolling=False)

    with st.expander("Xem bảng dữ liệu theo thời gian (1995-2024)"):
        display_pivot = pivoted.reindex(columns=timeline_years)
        display_pivot.index.name = "Tỉnh/thành"
        st.dataframe(display_pivot, use_container_width=True)


def render_map(
    *,
    region: str,
    region_label: str,
    year: int,
    season_label: str,
    metric: str,
    metric_label: str,
    fdf: pd.DataFrame,
    others: pd.DataFrame,
    palette: str = "YlOrRd",
    opacity: float = 0.85,
    use_log: bool = False,
):
    st.title(f"🇻🇳 Bản đồ lúa {region_label}")
    st.caption(
        f"Dữ liệu Gold: năm {year}, {season_label}. "
        "Năng suất và khí hậu được nối theo province_id, năm và mùa vụ."
    )

    if fdf.empty:
        st.warning("Không có tỉnh/thành nào khớp bộ lọc.")
        return

    _, view = load_geo()
    c1, c2, c3 = st.columns(3)
    top = fdf.loc[fdf[metric].idxmax()]
    c1.metric("Số tỉnh/thành đang hiển thị", len(fdf))
    c2.metric(f"Cao nhất: {top['tinh']}", f"{top[metric]:,.0f}")
    c3.metric("Trung bình", f"{fdf[metric].mean():,.0f}")

    left, right = st.columns([3, 2])
    with left:
        if "selected" not in st.session_state:
            st.session_state.selected = None
        if "map_key" not in st.session_state:
            st.session_state.map_key = 0

        map_key = f"map_{st.session_state.map_key}"
        state = st.session_state.get(map_key)
        prev = state["selection"]["points"] if state and state.get("selection") else []
        prev = [p for p in prev if p.get("curve_number") == 2]
        if prev:
            st.session_state.selected = prev[0].get("location") or fdf.iloc[prev[0]["point_index"]]["Name"]

        sel = st.session_state.selected
        if sel is not None and sel not in set(fdf["Name"]):
            sel = st.session_state.selected = None

        if sel is not None:
            v = view[sel]
            center, zoom = {"lat": v["lat"], "lon": v["lon"]}, v["zoom"]
        else:
            center = REGION_MAP_VIEWS[region]["center"]
            zoom = REGION_MAP_VIEWS[region]["zoom"]

        fig = go.Figure()
        region_feature = next(
            feature for feature in load_two_regions()["features"]
            if feature["properties"]["Name"] == REGION_GEO_NAMES[region]
        )
        fig.add_trace(go.Choroplethmap(
            geojson={"type": "FeatureCollection", "features": [region_feature]},
            featureidkey="properties.Name",
            locations=[REGION_GEO_NAMES[region]],
            z=[1],
            colorscale=[[0, "#dbeafe"], [1, "#dbeafe"]],
            marker=dict(line=dict(width=0.5, color="white")),
            showscale=False,
            hoverinfo="skip",
        ))
        fig.add_trace(go.Choroplethmap(
            geojson=subset_geo(tuple(others["Name"])),
            featureidkey="properties.Name",
            locations=others["Name"],
            z=[0] * len(others),
            colorscale=[[0, "#e5e7eb"], [1, "#e5e7eb"]],
            showscale=False,
            marker=dict(line=dict(width=0.5, color="white")),
            hoverinfo="skip",
        ))

        z = fdf[metric].astype(float)
        z_plot = z.apply(lambda x: math.log10(max(x, 1))) if use_log else z
        fig.add_trace(go.Choroplethmap(
            geojson=subset_geo(tuple(fdf["Name"])),
            featureidkey="properties.Name",
            locations=fdf["Name"],
            z=z_plot,
            colorscale=palette,
            marker_opacity=opacity,
            marker=dict(line=dict(width=0.6, color="white")),
            colorbar=dict(title=("log10 " if use_log else "") + metric_label, thickness=12),
            hovertext=[
                f"<b>{t}</b><br>{v}<br>{metric_label}: {x:,.0f}"
                for t, v, x in zip(fdf["Name"], fdf["vung"], z)
            ],
            hoverinfo="text",
            selected=dict(marker=dict(opacity=opacity)),
            unselected=dict(marker=dict(opacity=opacity)),
        ))

        if sel is not None:
            fig.add_trace(go.Choroplethmap(
                geojson=subset_geo((sel,)),
                featureidkey="properties.Name",
                locations=[sel],
                z=[0],
                colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]],
                showscale=False,
                marker=dict(line=dict(width=3, color="#111827")),
                hoverinfo="skip",
            ))

        fig.add_trace(go.Scattermap(
            lat=[16.5, 9.5],
            lon=[112.0, 114.0],
            mode="markers+text",
            text=["Quần đảo Hoàng Sa", "Quần đảo Trường Sa"],
            textposition="bottom center",
            textfont=dict(size=12, color="#b71c1c"),
            marker=dict(size=9, color="#d32f2f"),
            hovertext=["Quần đảo Hoàng Sa (Đà Nẵng)", "Quần đảo Trường Sa (Khánh Hòa)"],
            hoverinfo="text",
            showlegend=False,
        ))

        fig.update_layout(
            map=dict(style="carto-positron", center=center, zoom=zoom),
            margin=dict(l=0, r=0, t=0, b=0),
            height=650,
            uirevision=str(sel),
        )
        st.plotly_chart(
            fig,
            use_container_width=True,
            on_select="rerun",
            selection_mode="points",
            key=map_key,
        )

        if sel is not None:
            info = fdf[fdf["Name"] == sel].iloc[0]
            st.success(
                f"**{info['tinh']}** ({info['vung']}): "
                f"diện tích {info['dien_tich']:,.1f} nghìn ha · "
                f"sản lượng {info['san_luong']:,.1f} nghìn tấn · "
                f"năng suất {info['nang_suat']:,.2f} tấn/ha"
            )
            if st.button("↩ Thu nhỏ về vùng"):
                st.session_state.selected = None
                st.session_state.map_key += 1
                st.rerun()
        else:
            st.info("Nhấn vào một tỉnh/thành trên bản đồ để phóng to tới đó.")

    with right:
        st.subheader("Xếp hạng")
        bar = px.bar(
            fdf.sort_values(metric),
            x=metric,
            y="Name",
            color=metric,
            color_continuous_scale=palette,
            orientation="h",
            height=650,
            labels={metric: metric_label, "Name": ""},
        )
        bar.update_layout(margin=dict(l=0, r=0, t=0, b=0), coloraxis_showscale=False)
        st.plotly_chart(bar, use_container_width=True)

    with st.expander("Xem bảng dữ liệu"):
        st.dataframe(
            fdf.rename(columns={
                "Name": "Tên GeoJSON",
                "tinh": "Tỉnh/thành",
                "vung": "Vùng",
                "dien_tich": "Diện tích (nghìn ha)",
                "san_luong": "Sản lượng (nghìn tấn)",
                "nang_suat": "Năng suất (tấn/ha)",
                "gio_nang": "Tổng giờ nắng",
                "luong_mua": "Tổng lượng mưa",
                "do_am": "Độ ẩm (%)",
                "nhiet_do": "Nhiệt độ (°C)",
            }),
            use_container_width=True,
            hide_index=True,
        )


def render_two_regions():
    st.title("Hai vùng Đồng bằng")
    st.caption(
        "Hiển thị địa giới cũ trước 2025: Đồng bằng sông Cửu Long gồm 13 tỉnh/thành "
        "và Đồng bằng sông Hồng gồm 11 tỉnh/thành."
    )

    regions_geo = load_two_regions()
    region_features = regions_geo["features"]
    region_names = [feature["properties"]["Name"] for feature in region_features]

    selected_region = st.radio(
        "Chọn vùng hiển thị",
        options=["Tất cả"] + region_names,
        horizontal=True,
    )
    map_layer = st.radio(
        "Lớp bản đồ",
        options=["Loại đất", "Phân vùng"],
        horizontal=True,
    )

    visible_features = (
        region_features
        if selected_region == "Tất cả"
        else [f for f in region_features if f["properties"]["Name"] == selected_region]
    )

    colors = {"Mekong Delta": "#16a34a", "Red River Delta": "#2563eb"}

    all_soil_features = []
    soil_features = []
    if map_layer == "Loại đất":
        all_soil_features = load_clipped_soil_map()["features"]
        soil_features = [
            feature for feature in all_soil_features
            if selected_region == "Tất cả"
            or feature["properties"]["region_name"] == selected_region
        ]

    fig = go.Figure()
    for feature in visible_features:
        region_name = feature["properties"]["Name"]
        fig.add_trace(go.Choroplethmap(
            geojson={"type": "FeatureCollection", "features": [feature]},
            featureidkey="properties.Name",
            locations=[region_name],
            z=[1],
            colorscale=[[0, colors[region_name]], [1, colors[region_name]]],
            zmin=0,
            zmax=1,
            marker_opacity=0.14 if map_layer == "Loại đất" else 0.72,
            marker=dict(line=dict(width=2, color="#ffffff")),
            showscale=False,
            hovertext=[
                f"<b>{feature['properties']['name_vi']}</b><br>"
                f"{feature['properties']['province_count']} tỉnh/thành"
            ],
            hoverinfo="text",
        ))

    soil_codes = sorted({f["properties"]["domsoil"] for f in all_soil_features})
    visible_soil_codes = sorted({f["properties"]["domsoil"] for f in soil_features})
    if soil_features:
        soil_colors = px.colors.qualitative.Dark24
        soil_color_by_code = {
            code: soil_colors[index % len(soil_colors)]
            for index, code in enumerate(soil_codes)
        }
        soil_code_index = {code: index for index, code in enumerate(soil_codes)}
        soil_color_scale = []
        for index, code in enumerate(soil_codes):
            soil_color_scale.extend([
                [index / len(soil_codes), soil_color_by_code[code]],
                [(index + 1) / len(soil_codes), soil_color_by_code[code]],
            ])

        fig.add_trace(go.Choroplethmap(
            geojson={"type": "FeatureCollection", "features": soil_features},
            featureidkey="properties.gid",
            locations=[f["properties"]["gid"] for f in soil_features],
            z=[soil_code_index[f["properties"]["domsoil"]] + 0.5 for f in soil_features],
            zmin=0,
            zmax=len(soil_codes),
            colorscale=soil_color_scale,
            colorbar=dict(
                title="Mã đất",
                tickmode="array",
                tickvals=[soil_code_index[code] + 0.5 for code in visible_soil_codes],
                ticktext=visible_soil_codes,
                len=0.82,
            ),
            marker_opacity=0.88,
            marker=dict(line=dict(width=0.45, color="#ffffff")),
            hovertext=[
                f"<b>{f['properties']['Type']}</b><br>"
                f"Mã đất: {f['properties']['domsoil']}<br>"
                f"Mã FAO: {f['properties']['faosoil']}<br>"
                f"Vùng: {f['properties']['region_name']}"
                for f in soil_features
            ],
            hoverinfo="text",
            showscale=True,
        ))

    labels = [
        ("Mekong Delta", "Đồng bằng sông Cửu Long", 9.65, 105.55),
        ("Red River Delta", "Đồng bằng sông Hồng", 20.95, 106.05),
    ]
    for region_name, region_label, lat, lon in labels:
        if selected_region != "Tất cả" and selected_region != region_name:
            continue
        fig.add_trace(go.Scattermap(
            lat=[lat],
            lon=[lon],
            mode="markers+text",
            text=[region_label],
            textposition="middle center",
            textfont=dict(size=13, color="#111827"),
            marker=dict(size=1, color=colors[region_name]),
            hoverinfo="skip",
            showlegend=False,
        ))

    if selected_region == "Mekong Delta":
        center, zoom = {"lat": 9.8, "lon": 105.5}, 7
    elif selected_region == "Red River Delta":
        center, zoom = {"lat": 21.0, "lon": 106.1}, 7
    else:
        center, zoom = {"lat": 15.5, "lon": 108.1}, 5

    fig.update_layout(
        map=dict(style="carto-positron", center=center, zoom=zoom),
        margin=dict(l=0, r=70 if soil_features else 0, t=0, b=0),
        height=650,
    )

    left, right = st.columns([3, 2])
    with left:
        if map_layer == "Loại đất":
            st.caption(
                "Các polygon loại đất được cắt theo ranh giới GeoJSON của hai vùng; "
                "di chuột lên bản đồ để xem tên và mã đất."
            )
            if not soil_features:
                st.warning("Không có polygon loại đất giao với vùng đang chọn.")
        st.plotly_chart(fig, use_container_width=True)

    with right:
        if map_layer == "Loại đất":
            st.subheader("Loại đất hiển thị")
            soil_summary = [
                {
                    "Mã đất": code,
                    "Số polygon": len(code_features),
                    "Tên loại đất": "; ".join(sorted({f["properties"]["Type"] for f in code_features})),
                }
                for code in visible_soil_codes
                for code_features in [[f for f in soil_features if f["properties"]["domsoil"] == code]]
            ]
            st.dataframe(soil_summary, use_container_width=True, hide_index=True)
            st.caption(
                "Lớp đất là dữ liệu phân loại tĩnh; ranh giới polygon được giới hạn "
                "theo GeoJSON vùng, không biểu diễn biến động theo năm."
            )

        st.subheader("Thông tin vùng")
        for feature in visible_features:
            props = feature["properties"]
            provinces = ", ".join(props["provinces"])
            color = colors[props["Name"]]
            st.markdown(
                f"<div style='border-left:6px solid {color};padding:10px 12px;"
                f"margin-bottom:12px;background:#f8fafc;border-radius:6px'>"
                f"<b>{props['name_vi']}</b><br>"
                f"{props['province_count']} tỉnh/thành: {provinces}</div>",
                unsafe_allow_html=True,
            )

        st.subheader("Danh sách GeoJSON")
        st.dataframe(
            [
                {
                    "Vùng": f["properties"]["name_vi"],
                    "Tên lớp": f["properties"]["Name"],
                    "Số tỉnh/thành": f["properties"]["province_count"],
                }
                for f in visible_features
            ],
            use_container_width=True,
            hide_index=True,
        )
