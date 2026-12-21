"""Streamlit dashboard view with sectioned static PNG charts."""

import streamlit as st

from dashboard.story.catalog import build_story_dashboard_catalog
from dashboard.story.data_loader import load_story_data
from dashboard.story.report import render_figures_to_png


@st.cache_data(show_spinner=False)
def get_story_data():
    return load_story_data()


@st.cache_data(show_spinner="Rendering chart images...")
def get_story_catalog_images() -> list[dict]:
    raw_catalog = build_story_dashboard_catalog(get_story_data())
    png_list = render_figures_to_png([item["figure"] for item in raw_catalog])
    return [
        {**{k: v for k, v in item.items() if k != "figure"}, "png_bytes": png_bytes}
        for item, png_bytes in zip(raw_catalog, png_list)
    ]


def render_dashboard():
    st.title("Rice, Environment and Economics: Mekong vs. Red River Deltas")
    st.caption(
        "Integrated analysis across five data layers: **Production** · **Climate & environment** · "
        "**Events & disasters** · **Land, pesticides, fertilizer & water** · **Economics**. "
        "Browse the dashboard sections below; charts are rendered from the repository's Gold and Silver data."
    )

    data = get_story_data()
    re_df = data["rice_environment"]

    mk_s1 = re_df[re_df["region"].eq("Mekong") & re_df["season_id"].eq("s1")].groupby("year")["yield_qt_ha"].mean()
    rr_s4 = re_df[re_df["region"].eq("Red river") & re_df["season_id"].eq("s4")].groupby("year")["yield_qt_ha"].mean()
    mk_drop_16 = ((mk_s1.loc[2016] / mk_s1.loc[2015]) - 1) * 100
    rr_drop_24 = ((rr_s4.loc[2024] / rr_s4.loc[2023]) - 1) * 100
    env_nat = data["env_national"]
    pest_ann = env_nat[env_nat["period"].eq("annual") & env_nat["pesticide_usage"].notna()].sort_values("year")
    pest_ratio = pest_ann.iloc[-1]["pesticide_usage"] / pest_ann.iloc[0]["pesticide_usage"]
    ey = data["econ_year"].dropna(subset=["urea_paddy_ratio"])
    urea_peak = ey.loc[ey["urea_paddy_ratio"].idxmax()]

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Mekong drought-salinity event, s1 (2016)", f"{mk_s1.loc[2016]:.1f} quintals/ha", f"{mk_drop_16:.1f}% vs. 2015")
    k2.metric("Red River Typhoon Yagi event, s4 (2024)", f"{rr_s4.loc[2024]:.1f} quintals/ha", f"{rr_drop_24:.1f}% vs. 2023")
    k3.metric("National pesticide use (2024)", f"{pest_ann.iloc[-1]['pesticide_usage']:.2f} kg/ha", f"{pest_ratio:.1f}× vs. 1995", delta_color="inverse")
    k4.metric(f"Peak urea-to-paddy price ratio ({int(urea_peak['year'])})", f"{urea_peak['urea_paddy_ratio']:.2f}×", "Urea costs surged", delta_color="inverse")

    st.divider()

    view_tab = st.radio(
        "Dashboard section",
        [
            "All charts",
            "Data quality",
            "Mekong Delta",
            "Red River Delta",
            "Economics",
            "Environmental",
        ],
        horizontal=True,
        label_visibility="collapsed",
    )

    full_catalog = get_story_catalog_images()

    catalog = full_catalog
    if view_tab != "All charts":
        catalog = [item for item in catalog if item["part"] == view_tab]

    visible_items = catalog

    if not visible_items:
        st.warning("No charts are available in this section.")
        return

    current_part = None
    for item in visible_items:
        if item["part"] != current_part:
            current_part = item["part"]
            st.markdown(f"### {current_part}")

        with st.container(border=True):
            hdr_left, hdr_right = st.columns([4.2, 1])
            with hdr_left:
                st.markdown(f"**{item['title']}**  \n*Category: {item['category']}*")
            with hdr_right:
                st.download_button(
                    "Download PNG",
                    data=item["png_bytes"],
                    file_name=f"{item['id']}.png",
                    mime="image/png",
                    use_container_width=True,
                )
            st.markdown(f"🔎 **Question:** {item['question']}")
            st.image(item["png_bytes"], use_container_width=True)
            c_ins, c_dec = st.columns(2)
            with c_ins:
                st.info(f"**Key finding:** {item['insight']}")
            with c_dec:
                st.success(f"**Recommended action:** {item['decision']}")

