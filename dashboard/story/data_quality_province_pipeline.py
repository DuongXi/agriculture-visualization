import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.patches as mpatches
from matplotlib.colors import TwoSlopeNorm
from scipy import stats
import statsmodels.formula.api as smf
import matplotlib.ticker as mtick
from pathlib import Path
import matplotlib.colors as mcolors

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Noto Sans", "DejaVu Sans"],
    "axes.unicode_minus": False,
    "axes.edgecolor": "lightgray",
    "axes.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "xtick.color": "dimgray",
    "ytick.color": "dimgray",
    "text.color": "darkslategray",
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.dpi": 160,
    "savefig.bbox": "tight",
    "savefig.facecolor": "white",
})

C_DX, C_HT, C_TOT = "teal", "peru", "darkslategray"
C_SHOCK, C_UNAFF = "firebrick", "lightslategray"

DOMAIN_META = {
    "Hazards & Disasters":        ("firebrick", "Hazards"),
    "Epidemics":                  ("sienna", "Epidemics"),
    "Crop Changes":               ("seagreen", "Crop Shifts"),
    "Trade Changes":              ("darkslateblue", "Trade"),
    "Policy Changes":             ("steelblue", "Policy"),
    "Admin & Provincial Changes": ("slategray", "Admin"),
}
DOMAIN_ORDER = list(DOMAIN_META.keys())

SHORT_EVENT_LABELS = {
    "HAZ-1997-01":  "Linda",
    "HAZ-2000-01":  "Flood",
    "HAZ-2015-01":  "El Niño '15-16",
    "HAZ-2019-01":  "Drought '19-20",
    "EPI-2003-01":  "H5N1",
    "EPI-2006-01":  "BPH/RGSV",
    "EPI-2019-01":  "ASF",
    "EPI-2020-01":  "COVID-19",
    "CROP-2000-01": "Res. 09 (Shrimp/Crop)",
    "CROP-2014-01": "Dec. 3367",
    "CROP-2022-01": "Fruit",
    "CROP-2023-01": "1M ha",
    "CROP-2024-01": "467",
    "TRD-1997-01":  "Quota End",
    "TRD-2007-01":  "WTO",
    "TRD-2008-01":  "'08",
    "TRD-2010-01":  "Dec. 109",
    "TRD-2018-01":  "Dec. 107 / EVFTA",
    "TRD-2020-01":  "1106",
    "TRD-2023-01":  "India Ban",
    "POL-1993-01":  "Land Law '93",
    "POL-2003-01":  "Land Law '03",
    "POL-2013-01":  "Dec. 899 / Land '13",
    "POL-2015-01":  "Dec. 35/62",
    "POL-2017-01":  "Res. 120",
    "POL-2021-01":  "555/326",
    "POL-2024-01":  "L24",
    "ADM-1997-01":  "MH",
    "ADM-2004-01":  "CT/HG",
}

PROVINCE_ID_MAP = {
    "An Giang": "an_giang", "Bạc Liêu": "bac_lieu", "Bến Tre": "ben_tre",
    "Cà Mau": "ca_mau", "Cần Thơ": "can_tho", "Đồng Tháp": "dong_thap",
    "Hậu Giang": "hau_giang", "Kiên Giang": "kien_giang", "Long An": "long_an",
    "Sóc Trăng": "soc_trang", "Tiền Giang": "tien_giang", "Trà Vinh": "tra_vinh",
    "Vĩnh Long": "vinh_long",
}
INLAND_TO_COASTAL = [
    "An Giang", "Đồng Tháp", "Cần Thơ", "Hậu Giang", "Vĩnh Long",
    "Long An", "Tiền Giang", "Kiên Giang", "Sóc Trăng", "Bạc Liêu",
    "Trà Vinh", "Cà Mau", "Bến Tre",
]

BRONZE_MEKONG = "/content/Data/Raw/raw_mekong_delta_rice.csv"
GOLD_EVENTS = "/content/Data/Gold/fact_events.csv"
GOLD_DIM_EVENTS = "/content/Data/Gold/dim_events.csv"
GOLD_RICE = "/content/Data/Gold/fact_rice_production.csv"

# Load BRONZE MEKONG DATA
df = pd.read_csv(BRONZE_MEKONG, encoding="utf-8-sig")
df.columns = [c.strip() for c in df.columns]
df["province_id"] = df["tinh_thanh"].map(PROVINCE_ID_MAP)
df["nang_suat"] = np.where(df["dien_tich"] > 0, df["san_luong"] / df["dien_tich"], np.nan)
df = df.sort_values(["province_id", "mua_vu", "nam"]).reset_index(drop=True)

# Always pass fill_method=None so missing years (e.g., Cà Mau ĐX 2014-2016) stay NaN
df["yield_yoy_pct"] = (
    df.groupby(["province_id", "mua_vu"])["nang_suat"].pct_change(fill_method=None) * 100
)

# Province-season climate anomalies relative to each province's 30-year seasonal mean
for col, short in [("tổng lượng mưa", "rain"), ("nhiệt độ trung bình", "temp")]:
    df[f"{short}_anom"] = df[col] - df.groupby(["province_id", "mua_vu"])[col].transform("mean")

# Load GOLD EVENTS DATA for MEKONG ONLY

# 2. Load & join normalized events tables (13 MRD provinces, active in 1995-2024)
events = pd.read_csv("/content/Data/Gold/fact_events.csv")
dim_events = pd.read_csv("/content/Data/Gold/dim_events.csv")
mrd_ids = set(PROVINCE_ID_MAP.values())

ev_mrd = (
    events[
        events["affected_id"].isin(mrd_ids)
        & (events["end_year"] >= 1995)
        & (events["issue_year"] <= 2024)
    ]
    .merge(dim_events, on="event_id", how="left")
    .copy()
)
ev_mrd["domain_group"] = ev_mrd["domain"].str.split(" - ").str[0].str.strip()

ev_catalog = (
    ev_mrd.groupby(
        ["event_id", "event_name", "domain_group", "issue_year", "end_year", "eff_month"],
        as_index=False,
    )
    .agg(n_mrd=("affected_id", "nunique"))
    .sort_values(["issue_year", "eff_month", "event_id"])
    .reset_index(drop=True)
)

# 3. Regional seasonal aggregates (area-weighted yield)
reg_s = (
    df.groupby(["nam", "mua_vu"], as_index=False)
    .agg(
        area=("dien_tich", "sum"),
        prod=("san_luong", "sum"),
        temp_anom=("temp_anom", "mean"),
        rain_anom=("rain_anom", "mean"),
    )
)
reg_s["w_yield"] = reg_s["prod"] / reg_s["area"]
reg_s = reg_s.sort_values(["mua_vu", "nam"])
reg_s["w_yield_yoy"] = reg_s.groupby("mua_vu")["w_yield"].pct_change(fill_method=None) * 100

dx_s = reg_s[reg_s["mua_vu"] == "dong_xuan"].set_index("nam")
ht_s = reg_s[reg_s["mua_vu"] == "he_thu-thu_dong"].set_index("nam")
yrs = np.arange(1995, 2025)
tot_prod_mt = (dx_s.loc[yrs, "prod"] + ht_s.loc[yrs, "prod"]) / 1000.0
tot_area_mha = (dx_s.loc[yrs, "area"] + ht_s.loc[yrs, "area"]) / 1000.0

def pack_domain_lanes(ev_df, domain_order, pad=0.05):
    """Greedy interval packing so overlapping events stack into clean sub-lanes."""
    placements, domain_bands, y_cursor = [], {}, 0.0
    for dom in reversed(domain_order):
        sub = ev_df[ev_df["domain_group"] == dom].copy()
        sub["x0"] = sub["issue_year"].clip(lower=1995) - 0.40
        sub["x1"] = sub["end_year"].clip(upper=2024) + 0.40
        sub = sub.sort_values(["x0", "x1"], ascending=[True, False])
        lane_ends, dom_items = [], []
        for _, r in sub.iterrows():
            placed = next((li for li, ex in enumerate(lane_ends) if r["x0"] >= ex + pad), None)
            if placed is None:
                placed = len(lane_ends)
                lane_ends.append(r["x1"])
            else:
                lane_ends[placed] = r["x1"]
            dom_items.append((r, placed))
        n_lanes = max(len(lane_ends), 1)
        band_h = n_lanes * 0.48 + 0.30
        for r, li in dom_items:
            yc = y_cursor + 0.39 + (n_lanes - 1 - li) * 0.48
            placements.append((r, yc))
        domain_bands[dom] = (y_cursor, y_cursor + band_h)
        y_cursor += band_h + 0.16
    return placements, domain_bands, y_cursor

print(f"Loaded {len(df)} province-season rows | {len(ev_catalog)} unique MRD events (1995–2024)")

# Events timeline

placements, domain_bands, total_h = pack_domain_lanes(ev_catalog, DOMAIN_ORDER)

# Scale box height safely to fill each sub-lane without overlapping neighbors
lane_ys = sorted({round(yc, 6) for _, yc in placements})
lane_gaps = np.diff(lane_ys) if len(lane_ys) > 1 else []
lane_step = float(np.min(lane_gaps)) if len(lane_gaps) > 0 else 0.60
box_h = min(0.52, max(0.30, lane_step - 0.06))  # leaves gap + accounts for pad=0.01

fig, ax_e = plt.subplots(figsize=(18.5, 9.2))
fig.subplots_adjust(left=0.07, right=0.96, top=0.83, bottom=0.11)

#
# HEAVY IMPACTS EVENTS AS RED VERITCAL DOT LINES
#
GUIDE_EVENTS = [
    (1997, "Linda\n1997", "firebrick"),
    (2000, "Flood & Res. 09\n2000", "slategray"),
    (2004, "CT/HG Split\n2004", "slategray"),
    (2006, "BPH/RGSV\n2006", "sienna"),
    (2016, "El Niño\n2016", "firebrick"),
    (2020, "Drought &\nCOVID '20", "firebrick"),
]
for yr, _, col in GUIDE_EVENTS:
    ax_e.axvline(yr, color=col, ls=":", lw=0.9, alpha=0.45, zorder=1)

#
# Packed non-overlapping event timeline
#
for idx, dom in enumerate(DOMAIN_ORDER):
    y0, y1 = domain_bands[dom]
    ax_e.axhspan(
        y0 - 0.08, y1 + 0.08,
        facecolor="whitesmoke" if idx % 2 == 0 else "white",
        edgecolor="none", zorder=0,
    )

for r, yc in placements:
    col, _ = DOMAIN_META[r["domain_group"]]
    w = max(r["x1"] - r["x0"], 0.80)
    ax_e.add_patch(mpatches.FancyBboxPatch(
        (r["x0"], yc - box_h / 2), w, box_h,
        boxstyle="round,pad=0.01,rounding_size=0.09",
        facecolor=col, edgecolor="white", linewidth=0.6, alpha=0.88, zorder=3,
    ))
    lbl = SHORT_EVENT_LABELS.get(r["event_id"], r["event_id"])
    ax_e.text(
        r["x0"] + w / 2, yc, lbl,
        fontsize=9 if w >= 1.5 else 6.5,
        color="white", ha="center", va="center", fontweight="bold", zorder=4,
    )

ax_e.set_yticks([(domain_bands[d][0] + domain_bands[d][1]) / 2 for d in DOMAIN_ORDER])
ax_e.set_yticklabels([DOMAIN_META[d][1] for d in DOMAIN_ORDER], fontsize=10, fontweight="bold")
ax_e.set_ylim(
    min(-0.15, lane_ys[0] - box_h / 2 - 0.12) if lane_ys else -0.15,
    max(total_h + 0.05, lane_ys[-1] + box_h / 2 + 0.12) if lane_ys else total_h + 0.05,
)
ax_e.set_xlim(1994.2, 2025.5)
ax_e.set_xticks(np.arange(1995, 2025, 2))
ax_e.set_xlabel(
    "Year  (overlapping events packed into sub-lanes)",
    fontsize=11, color="dimgray",
)
ax_e.grid(axis="x", color="gainsboro", lw=0.5, zorder=1)

#
# LEGENDS
#
legend_handles = [
    mpatches.Patch(
        facecolor=DOMAIN_META[d][0], edgecolor="white",
        linewidth=0.6, alpha=0.88, label=d,
    )
    for d in DOMAIN_ORDER
]
ax_e.legend(
    handles=legend_handles,
    loc="lower left",
    bbox_to_anchor=(0.0, 1.015),
    ncol=len(DOMAIN_ORDER),
    frameon=True,
    facecolor="white",
    edgecolor="gainsboro",
    fontsize=11,
    handlelength=1.4,
    columnspacing=1.5,
)

fig.suptitle(
    "Mekong Delta Event Timeline (1995–2024)",
    fontsize=15.5, fontweight="bold", x=0.07, y=0.92, ha="left",
)
fig.text(
    0.07, 0.025,
    "Source: events.csv & dim_events.csv.",
    fontsize=11, color="slategray", ha="left",
)

fig.savefig("fig_events_timeline.png")
plt.show()

# Restructuring vs. ADM-2004-01 Split

fig, (ax1, ax2) = plt.subplots(
    1, 2, figsize=(16.2, 6.4),
    gridspec_kw={"width_ratios": [1.05, 1.15], "wspace": 0.28},
)
fig.subplots_adjust(left=0.065, right=0.96, top=0.80, bottom=0.14)

# Left: Cần Thơ + Hậu Giang stacked total
ct_yr = df[df["province_id"] == "can_tho"].groupby("nam")["dien_tich"].sum()
hg_yr = df[df["province_id"] == "hau_giang"].groupby("nam")["dien_tich"].sum().reindex(yrs, fill_value=0)
comb_yr = ct_yr.reindex(yrs, fill_value=0) + hg_yr

ax1.fill_between(yrs, 0, ct_yr.reindex(yrs), color="steelblue", alpha=0.28, label="Cần Thơ (reported)")
ax1.fill_between(yrs, ct_yr.reindex(yrs), comb_yr, color="peru", alpha=0.32, label="Hậu Giang (split Jan 2004)")
ax1.plot(yrs, ct_yr.reindex(yrs), color="steelblue", lw=2.0, ls="--")
ax1.plot(yrs, comb_yr, color="black", lw=2.4, label="Combined Cần Thơ + Hậu Giang")
ax1.axvline(2003.5, color="firebrick", ls=":", lw=1.3)
ax1.text(
    2003.5, 512, "Province split\nJan 1, 2004",
    color="firebrick", fontsize=7.8, ha="center", fontweight="bold",
    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.9),
)

ax1.annotate(
    "Reported drop:\n453 -> 230k ha\n(-49.3%)",
    xy=(2004, 229.9), xytext=(2008.8, 120),
    fontsize=8.0, color="darkslategray", fontweight="bold", ha="center",
    arrowprops=dict(arrowstyle="->", color="steelblue", lw=0.9),
)
ax1.annotate(
    "Combined total:\n453 -> 458k ha\n(+1.1%)",
    xy=(2004, 458.3), xytext=(2010.5, 492),
    fontsize=8.0, color="black", fontweight="bold", ha="center",
    arrowprops=dict(arrowstyle="->", color="black", lw=0.9),
)

ax1.set_title("A. Effect of the 2004 Split (Cần Thơ & Hậu Giang)", fontsize=11.0, fontweight="bold", loc="left", pad=10)
ax1.set_ylabel("Total Annual Sown Area (thousand ha)", fontsize=9.5, fontweight="bold")
ax1.set_xlabel("Year", fontsize=9)
ax1.set_ylim(0, 560)
ax1.set_xlim(1995, 2024)
ax1.grid(axis="y", color="gainsboro", lw=0.6)
ax1.legend(loc="lower left", frameon=True, facecolor="white", edgecolor="gainsboro", fontsize=8.0)

# Right: 2015 -> 2024 sown area % change with thousand-ha labels
piv_tot = df.groupby(["tinh_thanh", "nam"])["dien_tich"].sum().unstack()
chg_df = pd.DataFrame({
    "a2015": piv_tot[2015],
    "a2024": piv_tot[2024],
    "pct": (piv_tot[2024] - piv_tot[2015]) / piv_tot[2015] * 100,
}).sort_values("pct")
crop00_ids = set(ev_mrd[ev_mrd["event_id"] == "CROP-2000-01"]["affected_id"])
chg_df["is_crop00"] = [PROVINCE_ID_MAP[p] in crop00_ids for p in chg_df.index]
bar_colors = ["firebrick" if v < -20 else ("teal" if v > 0 else "slategray") for v in chg_df["pct"]]

y_pos = np.arange(len(chg_df))
ax2.barh(y_pos, chg_df["pct"], color=bar_colors, alpha=0.86, height=0.68, zorder=3)
ax2.axvline(0, color="darkslategray", lw=1.0, zorder=4)
ax2.set_yticks(y_pos)
ax2.set_yticklabels([f"{p} *" if c else p for p, c in zip(chg_df.index, chg_df["is_crop00"])], fontsize=9.0, fontweight="bold")

for yi, (_, r) in enumerate(chg_df.iterrows()):
    v = r["pct"]
    lbl = f"{v:+.1f}%  ({r['a2015']:.0f} -> {r['a2024']:.0f}k ha)"
    ax2.text(
        v - 2.0 if v < 0 else v + 2.0, yi, lbl, va="center",
        ha="right" if v < 0 else "left", fontsize=7.4, color="darkslategray",
    )

ax2.set_xlim(-132, 152)
ax2.set_title("B. Sown Area Change (2015 -> 2024)", fontsize=11.0, fontweight="bold", loc="left", pad=10)
ax2.set_xlabel("% Change in Total Annual Sown Area, 2015 -> 2024  (* = 2000 shrimp/crop shift province)", fontsize=8.8)
ax2.grid(axis="x", color="gainsboro", lw=0.6, zorder=0)

fig.suptitle(
    "Real Rice Area Changes vs. the 2004 Province Split",
    fontsize=15.0, fontweight="bold", x=0.065, y=0.955, ha="left",
)
fig.text(
    0.065, 0.895,
    "After 2015, rice area dropped most in coastal and fruit-growing provinces (Bến Tre -73%, Tiền Giang -46%, Vĩnh Long -39%).",
    fontsize=11, color="dimgray", ha="left",
)
fig.text(
    0.065, 0.025,
    "Source: raw_mekong_delta_rice.csv & events.csv.",
    fontsize=11, color="slategray", ha="left",
)

fig.savefig("fig_structural_breaks_and_shifts.png")
plt.show()

# Affected vs. Unaffected Shocks

fig, (ax1, ax2) = plt.subplots(
    1, 2, figsize=(16.2, 6.6),
    gridspec_kw={"width_ratios": [1.18, 1.0], "wspace": 0.25},
)
fig.subplots_adjust(left=0.065, right=0.96, top=0.80, bottom=0.14)

# Left: Province yield changes during major events
rng = np.random.default_rng(42)
SHOCK_SPECS = [
    ("HAZ-1997-01", 1998, "dong_xuan",       "Typhoon Linda\nWinter-Spring '98"),
    ("HAZ-2000-01", 2000, "he_thu-thu_dong", "Flood\nSummer-Aut. '00"),
    ("EPI-2006-01", 2006, "he_thu-thu_dong", "Pest & virus\nSummer-Aut. '06"),
    ("HAZ-2015-01", 2016, "dong_xuan",       "El Niño\nWinter-Spring '16"),
    ("HAZ-2019-01", 2020, "dong_xuan",       "Drought\nWinter-Spring '20"),
]
ax1.axhline(0, color="darkslategray", ls="--", lw=1.0, zorder=1)
for i, (eid, yr, seas, lbl) in enumerate(SHOCK_SPECS):
    aff = set(ev_mrd[ev_mrd["event_id"] == eid]["affected_id"])
    sub = df[(df["nam"] == yr) & (df["mua_vu"] == seas) & df["yield_yoy_pct"].notna()].copy()
    sub["is_aff"] = sub["province_id"].isin(aff)
    for is_aff, offset, col in [(False, -0.17, "lightslategray"), (True, 0.17, "firebrick")]:
        g = sub[sub["is_aff"] == is_aff]
        if g.empty:
            continue
        jitter = rng.uniform(-0.075, 0.075, size=len(g))
        ax1.scatter(
            i + offset + jitter, g["yield_yoy_pct"], color=col, s=38, alpha=0.82,
            edgecolor="white", lw=0.5, zorder=3,
        )
        med = g["yield_yoy_pct"].median()
        ax1.plot([i + offset - 0.11, i + offset + 0.11], [med, med], color="black", lw=2.3, zorder=4)
        ax1.scatter([i + offset], [med], color="black", marker="D", s=26, zorder=5)

    worst = sub.loc[sub["yield_yoy_pct"].idxmin()]
    dx_off = 0.02 if i != 4 else -0.05
    ax1.text(
        i + 0.17 + dx_off, worst["yield_yoy_pct"] - 3.2,
        f"{worst['tinh_thanh']}\n({worst['yield_yoy_pct']:.0f}%)",
        fontsize=7.0, color="maroon", ha="center", va="top", fontweight="bold",
    )

for i, yr in [(3, 2016), (4, 2020)]:
    tv = df[(df["nam"] == yr) & (df["mua_vu"] == "dong_xuan") & (df["province_id"] == "tra_vinh")]["yield_yoy_pct"].values[0]
    ax1.text(i + 0.17, tv - 3.2, f"Trà Vinh\n({tv:.0f}%)", fontsize=6.7, color="maroon", ha="center", va="top")

ax1.set_xticks(range(len(SHOCK_SPECS)))
ax1.set_xticklabels([s[3] for s in SHOCK_SPECS], fontsize=8.5, fontweight="bold")
ax1.set_ylim(-115, 22)
ax1.set_ylabel("Province Year-over-Year Yield Change (%)", fontsize=9.5, fontweight="bold")
ax1.set_title("A. Affected vs. Unaffected Provinces in Major Events", fontsize=11.0, fontweight="bold", loc="left", pad=10)
ax1.grid(axis="y", color="gainsboro", lw=0.6, zorder=0)
ax1.legend(handles=[
    plt.Line2D([0], [0], marker="o", color="white", markerfacecolor="firebrick", ms=7.5, label="Affected provinces"),
    plt.Line2D([0], [0], marker="o", color="white", markerfacecolor="lightslategray", ms=7.5, label="Unaffected provinces"),
    plt.Line2D([0], [0], marker="D", color="black", lw=2.0, ms=4.5, label="Group median"),
], loc="lower left", frameon=True, facecolor="white", edgecolor="gainsboro", fontsize=8.0)

# Right: Hot & dry weather vs. yield in Winter-Spring
dx_reg = dx_s.reset_index().dropna(subset=["w_yield_yoy"]).copy()
cnorm = TwoSlopeNorm(vmin=-10.5, vcenter=0, vmax=12.5)
sc = ax2.scatter(
    dx_reg["rain_anom"], dx_reg["temp_anom"],
    c=dx_reg["w_yield_yoy"], cmap="RdYlGn", norm=cnorm,
    s=95, edgecolor="darkslategray", linewidth=0.75, alpha=0.92, zorder=3,
)
ax2.axhline(0, color="darkgray", ls=":", lw=0.9, zorder=1)
ax2.axvline(0, color="darkgray", ls=":", lw=0.9, zorder=1)
ax2.text(
    -252, 0.86, "HOTTER &\nDRIER",
    fontsize=7.6, color="firebrick", fontweight="bold", alpha=0.75, va="center", ha="left",
)

YR_ANNOTS = {
    1998: (-198, 1.27, "center"),
    2002: (-185, -0.07, "left"),
    2005: (-226, 0.25, "left"),
    2016: (-72, 0.78, "left"),
    2017: (274, -0.20, "center"),
    2020: (-192, 0.66, "center"),
    2024: (-98, 1.07, "left"),
}
for _, r in dx_reg.iterrows():
    y = int(r["nam"])
    if y in YR_ANNOTS:
        tx, ty, ha = YR_ANNOTS[y]
        txt = f"{y} ({r['w_yield_yoy']:+.1f}%)" if y in (2016, 2020, 2024, 1998) else f"{y}"
        fw = "bold" if y in (2016, 2020, 2024, 1998) else "normal"
        ax2.annotate(
            txt, xy=(r["rain_anom"], r["temp_anom"]), xytext=(tx, ty),
            fontsize=7.6, fontweight=fw, ha=ha, va="center", color="black",
            arrowprops=dict(arrowstyle="-", color="darkgray", lw=0.6) if y in (1998, 2020, 2024) else None,
            zorder=5,
        )

cb2 = fig.colorbar(sc, ax=ax2, pad=0.025, fraction=0.042)
cb2.set_label("Regional Winter-Spring Yield Change (%)", fontsize=8.5)
ax2.set_xlim(-262, 320)
ax2.set_ylim(-0.92, 1.36)
ax2.set_xlabel("Winter-Spring Rainfall vs. 30-Yr Average (mm)", fontsize=9.2, fontweight="bold")
ax2.set_ylabel("Winter-Spring Temperature vs. 30-Yr Average (°C)", fontsize=9.2, fontweight="bold")
ax2.set_title("B. Hot & Dry Weather vs. Yield (Winter-Spring, 1996–2024)", fontsize=11.0, fontweight="bold", loc="left", pad=10)
ax2.grid(color="whitesmoke", lw=0.6, zorder=0)

fig.suptitle(
    "Uneven Event Losses & Misleading Regional Averages",
    fontsize=15.0, fontweight="bold", x=0.065, y=0.91, ha="left",
)
fig.text(
    0.065, 0.025,
    "Source: raw_mekong_delta_rice.csv & events.csv" ,
    fontsize=11, color="slategray", ha="left",
)

fig.savefig("fig_event_study_and_climate.png")
plt.show()

# Unexplained changes

yrs_s = np.arange(2010, 2025)

def get_area(prov, seas):
    return (
        df[(df["tinh_thanh"] == prov) & (df["mua_vu"] == seas)]
        .set_index("nam")["dien_tich"]
        .reindex(yrs_s)
    )

tv_ht = get_area("Trà Vinh", "he_thu-thu_dong")
bl_ht = get_area("Bạc Liêu", "he_thu-thu_dong")
st_dx = get_area("Sóc Trăng", "dong_xuan")
st_ht = get_area("Sóc Trăng", "he_thu-thu_dong")

prov_yr = df.groupby(["tinh_thanh", "nam"])["dien_tich"].sum().unstack()
mrd_jump_15 = prov_yr[2015].sum() - prov_yr[2014].sum()
tvbl_jump_15 = (prov_yr.loc[["Trà Vinh", "Bạc Liêu"], 2015] - prov_yr.loc[["Trà Vinh", "Bạc Liêu"], 2014]).sum()
tvbl_share_15 = tvbl_jump_15 / mrd_jump_15 * 100

pct_15 = lambda s: (s.loc[2015] / s.loc[2014] - 1) * 100

fig, ax = plt.subplots(figsize=(11.0, 6.2))
fig.subplots_adjust(left=0.08, right=0.96, top=0.80, bottom=0.21)

ax.plot(yrs_s, tv_ht, color="firebrick", lw=2.3, marker="o", ms=4.2,
        label=f"Trà Vinh Summer-Aut. ({pct_15(tv_ht):+.0f}% in 2015)")
ax.plot(yrs_s, bl_ht, color="peru", lw=2.2, marker="s", ms=4.0,
        label=f"Bạc Liêu Summer-Aut. ({pct_15(bl_ht):+.0f}% in 2015)")
ax.plot(yrs_s, st_dx, color="teal", lw=2.0, marker="^", ms=4.0,
        label=f"Sóc Trăng Winter-Spring ({pct_15(st_dx):+.0f}% in 2015)")
ax.plot(yrs_s, st_ht, color="teal", lw=1.7, ls="--", marker="^", ms=3.5, alpha=0.75,
        label=f"Sóc Trăng Summer-Aut. ({pct_15(st_ht):+.0f}% in 2015)")

ax.axvline(2014.5, color="firebrick", ls=":", lw=1.2, alpha=0.7)
ax.text(
    2014.5, 214,
    f"2015 jump\n({tvbl_share_15:.0f}% of +{mrd_jump_15:.0f}k ha)",
    fontsize=8.2, color="firebrick", ha="center", fontweight="bold",
    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="pink", lw=0.8),
)

ax.set_ylabel("Sown Area (thousand ha)", fontsize=9.8, fontweight="bold")
ax.set_xlabel("Year", fontsize=9.5)
ax.set_xlim(2009.5, 2024.5)
ax.set_ylim(-4, 242)
ax.set_xticks(np.arange(2010, 2025, 2))
ax.grid(axis="y", color="gainsboro", lw=0.6)
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2, fontsize=8.0, frameon=False)

fig.suptitle(
    "Sudden Jumps in Coastal Rice Area (2015)",
    fontsize=14.0, fontweight="bold", x=0.08, y=0.94, ha="left",
)
fig.text(
    0.08, 0.865,
    f"Trà Vinh & Bạc Liêu explain {tvbl_share_15:.0f}% of the 2015 Delta jump (+{tvbl_jump_15:.0f} of +{mrd_jump_15:.0f}k ha).",
    fontsize=10.0, color="dimgray", ha="left",
)
fig.text(
    0.08, 0.025,
    "Source: raw_mekong_delta_rice.csv.",
    fontsize=8.2, color="slategray", ha="left",
)

fig.savefig("fig_coastal_area_jumps.png")
plt.show()



plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "ghostwhite",
    "axes.edgecolor": "lightgray",
    "axes.grid": True,
    "grid.color": "gainsboro",
    "grid.linewidth": 0.7,
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
})

fp = fp.sort_values(["province_id", "season_id", "year"]).reset_index(drop=True)
fp["yield_diff"] = fp.groupby(["province_id", "season_id"])["yield_qt_ha"].diff()
fp["yield_yoy"] = fp.groupby(["province_id", "season_id"])["yield_qt_ha"].pct_change(fill_method=None) * 100
fp["area_yoy"] = fp.groupby(["province_id", "season_id"])["area_kha"].pct_change(fill_method=None) * 100
fp["prev_extreme"] = fp.groupby(["province_id", "season_id"])["is_extreme"].shift(1).fillna(False)
fp["prev_area"] = fp.groupby(["province_id", "season_id"])["area_kha"].shift(1)
fp["is_tiny_base"] = (fp["area_kha"] < 5.0) | (fp["prev_area"] < 5.0)
fp["is_adm_break_row"] = (
    ((fp["province_id"] == "can_tho") & (fp["year"] == 2004)) |
    ((fp["province_id"] == "vinh_phuc") & (fp["year"] == 2008)) |
    ((fp["province_id"] == "ha_noi") & (fp["year"] == 2008))
)

# Annual area-weighted yield per region & season
reg_s = fp.groupby(["region", "season_id", "year"]).agg(
    area=("area_kha", "sum"),
    prod=("production_kt", "sum"),
).reset_index()
reg_s["wy"] = reg_s["prod"] / reg_s["area"] * 10

reg_tot = fp.groupby(["region", "year"]).agg(
    area=("area_kha", "sum"),
    prod=("production_kt", "sum"),
).reset_index()

fig, axes = plt.subplots(2, 2, figsize=(14.5, 8.6), sharex=True)
fig.subplots_adjust(hspace=0.28, wspace=0.18, top=0.88, bottom=0.09, left=0.06, right=0.98)

# Colors
c_mk1, c_mk2 = "teal", "lightseagreen"
c_rr3, c_rr4 = "royalblue", "orangered"

# Panel (0,0): Mekong Yield
ax = axes[0, 0]
mk_s1 = reg_s[(reg_s["region"] == "Mekong") & (reg_s["season_id"] == "s1")]
mk_s2 = reg_s[(reg_s["region"] == "Mekong") & (reg_s["season_id"] == "s2")]
ax.plot(mk_s1["year"], mk_s1["wy"], "-o", color=c_mk1, lw=2.1, ms=3.8, label="Winter–Spring")
ax.plot(mk_s2["year"], mk_s2["wy"], "-s", color=c_mk2, lw=2.0, ms=3.5, label="Summer–Autumn & Autumn–Winter")

mk_events = [
    (1997.4, "Linda\n'97", "crimson", 31.5),
    (2000.4, "Flood\n'00", "crimson", 31.5),
    (2006.4, "Pest\n'06", "blueviolet", 31.5),
    (2016.0, "El Niño\n'16", "crimson", 75.5),
    (2020.0, "Salinity\n'20", "crimson", 75.5),
]
for yr, lbl, col, yt in mk_events:
    ax.axvline(yr, color=col, ls="--", lw=1.0, alpha=0.65)
    ax.text(
        yr, yt, lbl, color=col, fontsize=7.5, ha="center", va="bottom", fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.8),
    )
ax.set_title("Mekong Delta — Yield (qt/ha)")
ax.set_ylabel("Yield (qt/ha)")
ax.set_ylim(28, 82)
ax.legend(loc="lower right", fontsize=8, frameon=True, facecolor="white")

# Panel (0,1): Red River Yield
ax = axes[0, 1]
rr_s3 = reg_s[(reg_s["region"] == "Red river") & (reg_s["season_id"] == "s3")]
rr_s4 = reg_s[(reg_s["region"] == "Red river") & (reg_s["season_id"] == "s4")]
ax.plot(rr_s3["year"], rr_s3["wy"], "-o", color=c_rr3, lw=2.1, ms=3.8, label="Spring")
ax.plot(rr_s4["year"], rr_s4["wy"], "-s", color=c_rr4, lw=2.0, ms=3.5, label="Autumn")

rr_logged = [
    (2009.7, "Virus\n'09–'10*", "blueviolet", 71.5),
    (2024.0, "Yagi\n'24", "crimson", 71.5),
]
for yr, lbl, col, yt in rr_logged:
    ax.axvline(yr, color=col, ls="--", lw=1.1, alpha=0.75)
    ax.text(
        yr, yt, lbl, color=col, fontsize=7.5, ha="center", va="bottom", fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.8),
    )

rr_unlogged = [
    (1996.0, "Frankie\n'96", 31.0),
    (2005.0, "Damrey\n'05", 31.0),
    (2007.0, "Spring\n'07", 71.5),
    (2017.0, "Autumn\n'17", 31.0),
]
for yr, lbl, yt in rr_unlogged:
    ax.axvline(yr, color="slategray", ls=":", lw=1.1, alpha=0.8)
    ax.text(
        yr, yt, lbl, color="dimgray", fontsize=7.1, ha="center", va="bottom",
        bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.8),
    )
ax.set_title("Red River Delta — Yield (qt/ha)")
ax.set_ylim(28, 82)
ax.legend(loc="lower right", fontsize=8, frameon=True, facecolor="white")

# Panel (1,0): Mekong Total Annual Area
ax = axes[1, 0]
mk_t = reg_tot[reg_tot["region"] == "Mekong"]
ax.fill_between(mk_t["year"], mk_t["area"], color=c_mk1, alpha=0.12)
ax.plot(mk_t["year"], mk_t["area"], "-o", color=c_mk1, lw=2.2, ms=3.8, label="Total planted area")
for yr, lbl, col in [
    (2000, "Crop shift\n'00", "steelblue"),
    (2004, "Cần Thơ\nsplit '04", "saddlebrown"),
    (2015, "Peak\n4,062k ha", "teal"),
    (2017, "Delta plan\n'17", "steelblue"),
]:
    ax.axvline(yr, color=col, ls="-.", lw=1.0, alpha=0.7)
    y_pos = 4200 if yr in [2015, 2000] else (2600 if yr == 2004 else 2700)
    ax.text(
        yr, y_pos, lbl, color=col, fontsize=7.3, ha="center", fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.85),
    )
ax.set_title("Mekong Delta — Total Planted Area (thousand ha)")
ax.set_ylabel("Planted Area (thousand ha)")
ax.set_xlabel("Year")
ax.set_ylim(2200, 4550)
ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("{x:,.0f}"))
ax.legend(loc="lower right", fontsize=8, frameon=True, facecolor="white")

# Panel (1,1): Red River Total Annual Area
ax = axes[1, 1]
rr_t = reg_tot[reg_tot["region"] == "Red river"]
ax.fill_between(rr_t["year"], rr_t["area"], color=c_rr3, alpha=0.12)
ax.plot(rr_t["year"], rr_t["area"], "-o", color=c_rr3, lw=2.2, ms=3.8, label="Total planted area")
for yr, lbl, col, y_pos in [
    (2000, "Peak\n1,261k ha", "royalblue", 1290),
    (2008, "Mê Linh →\nHà Nội '08", "saddlebrown", 950),
    (2014, "Crop plan\n'14", "steelblue", 1265),
    (2018, "Export rules\n'18", "steelblue", 950),
]:
    ax.axvline(yr, color=col, ls="-.", lw=1.0, alpha=0.7)
    ax.text(
        yr, y_pos, lbl, color=col, fontsize=7.3, ha="center", fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.85),
    )
ax.annotate(
    "−26.4% from\n2000 peak", xy=(2024, 928), xytext=(2019.8, 860),
    arrowprops=dict(arrowstyle="->", color="firebrick", lw=1.2),
    fontsize=8, fontweight="bold", color="firebrick", ha="center",
)
ax.set_title("Red River Delta — Total Planted Area (thousand ha)")
ax.set_xlabel("Year")
ax.set_ylim(820, 1380)
ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("{x:,.0f}"))
ax.legend(loc="upper right", fontsize=8, frameon=True, facecolor="white")

fig.suptitle("Rice Yield & Planted Area vs. Major Events, 1995–2024", fontsize=14, fontweight="bold")
fig.text(
    0.5, 0.922,
    "Red dashed: climate events  |  Purple dashed: pest & disease outbreaks (*virus year missing in data)  |  Gray dotted: unlogged Red River drops",
    ha="center", fontsize=9, color="dimgray",
)
fig.savefig("fig_gold_yield_area_timeline.png", dpi=180)
plt.show()
plt.close(fig)


provs_all = set(fp["province_id"].unique())
ev_24 = ev[ev["affected_id"].isin(provs_all) & (ev["end_year"] >= 1995) & (ev["issue_year"] <= 2024)].copy()

def make_shock_flag(df, ev_id, pairs):
    provs = set(ev_24[ev_24["event_id"] == ev_id]["affected_id"].unique())
    return df.apply(lambda r: 1 if (r["province_id"] in provs and (r["season_id"], r["year"]) in pairs) else 0, axis=1)

fp["shk_linda_97"] = make_shock_flag(fp, "HAZ-1997-01", [("s2", 1997), ("s1", 1998)])
fp["shk_flood_00"] = make_shock_flag(fp, "HAZ-2000-01", [("s2", 2000)])
fp["shk_bph_0607"] = make_shock_flag(fp, "EPI-2006-01", [("s2", 2006), ("s1", 2007)])
fp["shk_drought_16"] = make_shock_flag(fp, "HAZ-2015-01", [("s1", 2016)])
fp["shk_drought_20"] = make_shock_flag(fp, "HAZ-2019-01", [("s1", 2020)])
fp["shk_srbsdv_0910"] = make_shock_flag(fp, "EPI-2009-01", [("s4", 2009), ("s3", 2010), ("s4", 2010)])
fp["shk_yagi_24"] = make_shock_flag(fp, "HAZ-2024-01", [("s4", 2024)])
fp["shk_h5n1_0405"] = fp["year"].isin([2004, 2005]).astype(int)
fp["shk_asf_1920"] = fp["year"].isin([2019, 2020]).astype(int)
fp["shk_covid_2021"] = (
    ((fp["region"] == "Mekong") & (fp["year_season"].isin(["2020_s2", "2021_s1", "2021_s2"]))) |
    ((fp["region"] == "Red river") & (fp["year"].isin([2020, 2021])))
).astype(int)
fp["shk_trd_08"] = (fp["year"] == 2008).astype(int)
fp["shk_trd_2324"] = fp["year_season"].isin(["2023_s2", "2023_s4", "2024_s1", "2024_s2", "2024_s3", "2024_s4"]).astype(int)

mk_terms = [
    ("shk_drought_16", "El Niño '16"),
    ("shk_bph_0607",   "Planthopper '06–'07"),
    ("shk_asf_1920",   "Swine fever '19–'20*"),
    ("shk_drought_20", "Salinity '20"),
    ("shk_flood_00",   "Flood '00"),
    ("shk_trd_2324",   "India rice ban '23–'24"),
    ("shk_h5n1_0405",  "Bird flu '04–'05"),
    ("shk_linda_97",   "Linda '97–'98"),
    ("shk_covid_2021", "COVID-19 '20–'21"),
    ("shk_trd_08",     "Price spike '08"),
]
rr_terms = [
    ("shk_yagi_24",     "Yagi '24"),
    ("shk_h5n1_0405",   "Bird flu '04–'05"),
    ("shk_trd_2324",    "India rice ban '23–'24"),
    ("shk_asf_1920",    "Swine fever '19–'20*"),
    ("shk_srbsdv_0910", "Dwarf virus '09–'10"),
    ("shk_covid_2021",  "COVID-19 '20–'21"),
    ("shk_trd_08",      "Price spike '08"),
]

sub_mk = fp[(fp["region"] == "Mekong") & (~fp["is_tiny_base"]) & (~fp["prev_extreme"]) & (~fp["is_extreme"])].dropna(subset=["yield_diff"]).copy()
sub_mk["ps"] = sub_mk["province_id"] + "_" + sub_mk["season_id"]
m_mk = smf.ols("yield_diff ~ " + " + ".join(t for t, _ in mk_terms) + " + C(ps)", data=sub_mk).fit(
    cov_type="cluster", cov_kwds={"groups": sub_mk["province_id"]}
)

sub_rr = fp[fp["region"] == "Red river"].dropna(subset=["yield_diff"]).copy()
sub_rr["ps"] = sub_rr["province_id"] + "_" + sub_rr["season_id"]
m_rr = smf.ols("yield_diff ~ " + " + ".join(t for t, _ in rr_terms) + " + C(ps)", data=sub_rr).fit(
    cov_type="cluster", cov_kwds={"groups": sub_rr["province_id"]}
)

fig, axes = plt.subplots(1, 2, figsize=(14, 6.2), sharex=True)
fig.subplots_adjust(wspace=0.40, top=0.79, bottom=0.14, left=0.16, right=0.97)

for ax, model, terms, title, subtitle in [
    (axes[0], m_mk, mk_terms, "Mekong Delta", f"excl. Bến Tre extremes | n = {int(m_mk.nobs)} | 95% CI"),
    (axes[1], m_rr, rr_terms, "Red River Delta", f"n = {int(m_rr.nobs)} | 95% CI"),
]:
    y_pos = np.arange(len(terms))[::-1]
    ax.axvline(0, color="darkslategray", lw=1.2, ls="-", zorder=1)
    for idx, (term, lbl) in enumerate(terms):
        y = y_pos[idx]
        coef = model.params[term]
        lo, hi = model.conf_int().loc[term]
        pval = model.pvalues[term]
        col = "crimson" if (pval < 0.05 and coef < 0) else ("seagreen" if (pval < 0.05 and coef > 0) else "slategray")
        ax.plot([lo, hi], [y, y], color=col, lw=2.4, solid_capstyle="round", zorder=3)
        ax.scatter([coef], [y], color=col, s=55, zorder=4)
        star = "***" if pval < 0.001 else ("**" if pval < 0.01 else ("*" if pval < 0.05 else ""))
        ax.text(
            max(hi, coef) + 0.5, y, f"{coef:+.2f}{star}",
            va="center", ha="left", fontsize=8.2, color=col,
            fontweight="bold" if star else "normal",
            bbox=dict(facecolor=ax.get_facecolor(), edgecolor="none", pad=0.8),
            zorder=5,
        )
    ax.set_yticks(y_pos)
    ax.set_yticklabels([lbl for _, lbl in terms], fontsize=9)
    ax.set_ylim(-0.7, len(terms) - 0.3)
    ax.set_xlabel("Change in Annual Yield (qt/ha)")
    ax.set_title(f"{title}\n({subtitle})", fontsize=10, fontweight="bold", pad=8)
    ax.set_xlim(-17.0, 9.5)

leg_handles = [
    mpatches.Patch(color="crimson", label="Lower yield (p < 0.05)"),
    mpatches.Patch(color="seagreen", label="Higher yield (p < 0.05)"),
    mpatches.Patch(color="slategray", label="Not significant (p ≥ 0.05)"),
]
fig.legend(handles=leg_handles, loc="upper center", bbox_to_anchor=(0.51, 0.915), ncol=3, frameon=False, fontsize=9)
fig.suptitle("Estimated Event Effects on Annual Rice Yield (qt/ha)", fontsize=13, fontweight="bold", x=0.51, y=0.965)
fig.text(0.16, 0.028, "*Overlaps with 2020 drought & COVID-19. Adjusted for province & season.", fontsize=8, color="dimgray")
fig.savefig("fig_event_impact_forest.png", dpi=180)
plt.show()
plt.close(fig)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linestyle": "--",
    "figure.facecolor": "white",
    "axes.facecolor": "#fcfcfd",
})

OUTPUT_DIR = Path("outputs_rice_story")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def resolve_file(*candidates: str) -> Path:
    for c in candidates:
        p = Path(c)
        if p.exists():
            return p
    raise FileNotFoundError(f"None of these files were found: {candidates}")

RICE_PATH = resolve_file("Data/Gold/fact_rice_production.csv")
EVENTS_PATH = resolve_file("Data/Gold/dim_events.csv")
PROV_PATH = resolve_file("Data/Gold/dim_province.csv")

rice = pd.read_csv(RICE_PATH)
events = pd.read_csv(EVENTS_PATH)
prov = pd.read_csv(PROV_PATH)

print(f"Loaded: {RICE_PATH.name} {rice.shape} | {EVENTS_PATH.name} {events.shape} | {PROV_PATH.name} {prov.shape}")
print("Missing rows in fact_rice_production:", int(rice["production_kt"].isna().sum()))
print("Extreme-flagged rows (is_extreme=True):")
print(rice[rice["is_extreme"]][["province_id", "year", "season_id", "area_kha", "production_kt", "yield_qt_ha"]].to_string(index=False))

events["category"] = events["event_id"].str.split("-").str[0]
events["event_year"] = events["event_id"].str.extract(r"-(\d{4})-").astype(int)

# Explicit multi-year windows inferred from event names/descriptions in dim_events
EXPLICIT_SPANS = {
    "ADM-1976-01": (1975, 1976),
    "ADM-1979-01": (1978, 1979),
    "HAZ-2015-01": (2015, 2016),  # El Nino drought & salinity intrusion (2015-2016)
    "HAZ-2019-01": (2019, 2020),  # Dry-season drought & saltwater intrusion (2019-2020)
    "EPI-2020-01": (2020, 2021),  # COVID-19 pandemic & Mekong mobility lockdowns
    "TRD-1997-01": (1997, 2001),  # Decision 141/TTg (1997) & Decision 46/2001
    "TRD-2018-01": (2018, 2020),  # Decree 107/2018 & EVFTA (2020)
    "TRD-2023-01": (2023, 2024),  # India ban spillover & 2023-2024 export surge
}

def infer_span(row):
    if row["event_id"] in EXPLICIT_SPANS:
        return pd.Series(EXPLICIT_SPANS[row["event_id"]])
    yr = int(row["event_year"])
    return pd.Series((yr, yr))

def infer_scope(row):
    txt = f"{row['event_name']} {row['impact_rice_prod']}".lower()
    mek_keys = [
        "mekong", "cần thơ", "hậu giang", "cà mau", "bạc liêu", "đồng tháp",
        "tiền giang", "vĩnh long", "trà vinh", "sóc trăng", "an giang",
        "kiên giang", "long an", "bến tre", "cửu long", "minh hải",
        "shrimp", "lúa-tôm", "salinity", "saltwater", "linda",
    ]
    rrd_keys = [
        "red river", "rrd", "northern", "hà nội", "hà tây", "vĩnh phúc",
        "vĩnh phú", "hà nam", "nam định", "nam hà", "hải dương", "hưng yên",
        "hải hưng", "hà bắc", "bắc ninh", "yagi", "kajiki", "thái bình",
        "hải phòng", "ninh bình",
    ]
    other_keys = ["sơn la", "central vietnam", "south central", "central coast", "central highlands"]
    has_mek = any(k in txt for k in mek_keys)
    has_rrd = any(k in txt for k in rrd_keys)
    only_other = any(k in txt for k in other_keys) and not (has_mek or has_rrd)
    if only_other:
        return "Other"
    if has_mek and has_rrd:
        return "Both"
    if has_mek:
        return "Mekong"
    if has_rrd:
        return "Red river"
    return "National"

events[["start_year", "end_year"]] = events.apply(infer_span, axis=1)
events["region_scope"] = events.apply(infer_scope, axis=1)

ev_overlap = events[(events["end_year"] >= rice["year"].min()) & (events["start_year"] <= rice["year"].max())]
print(f"Events overlapping {rice['year'].min()}-{rice['year'].max()}: {len(ev_overlap)} of {len(events)}")
print(ev_overlap.groupby(["category", "region_scope"]).size().unstack(fill_value=0))

# Aggregating to region x year x season cancels out the ADM-2004-01 Can Tho / Hau Giang split
reg = rice.groupby(["region", "year", "season_id"], as_index=False).agg(
    area_kha=("area_kha", "sum"),
    production_kt=("production_kt", "sum"),
    n_provs=("production_kt", "count"),
)
reg["yield_qt_ha"] = reg["production_kt"] * 10.0 / reg["area_kha"]
reg = reg.sort_values(["region", "season_id", "year"]).reset_index(drop=True)

parts = []
for (_, _), g in reg.groupby(["region", "season_id"], sort=False):
    g = g.copy()
    g["prod_yoy_pct"] = g["production_kt"].pct_change() * 100
    g["area_yoy_pct"] = g["area_kha"].pct_change() * 100
    g["yield_yoy_pct"] = g["yield_qt_ha"].pct_change() * 100
    # Exact additive decomposition: delta ln(P) = delta ln(A) + delta ln(Y)
    g["prod_log_chg"] = np.log(g["production_kt"]).diff() * 100
    g["area_log_chg"] = np.log(g["area_kha"]).diff() * 100
    g["yield_log_chg"] = np.log(g["yield_qt_ha"]).diff() * 100
    # 5-yr centered rolling median handles trend plateaus + resists shock distortion
    for col in ["production_kt", "area_kha", "yield_qt_ha"]:
        baseline = g[col].rolling(5, center=True, min_periods=3).median()
        g[f"{col}_roll_anom_pct"] = (g[col] / baseline - 1.0) * 100
    parts.append(g)
reg_df = pd.concat(parts, ignore_index=True)

CATS = ["HAZ", "EPI", "CROP", "TRD", "POL", "ADM"]
for c in CATS:
    reg_df[f"active_{c}"] = 0
    reg_df[f"onset_{c}"] = 0

for idx, row in reg_df.iterrows():
    r_ok = events["region_scope"].isin([row["region"], "Both", "National"])
    active = events[r_ok & (events["start_year"] <= row["year"]) & (events["end_year"] >= row["year"])]
    onset = events[r_ok & (events["start_year"] == row["year"])]
    for c in active["category"].unique():
        reg_df.at[idx, f"active_{c}"] = 1
    for c in onset["category"].unique():
        reg_df.at[idx, f"onset_{c}"] = 1
        
SEASON_LABELS = {
    ("Mekong", "s1"): "Mekong — s1 (Dry / Winter-Spring proxy)",
    ("Mekong", "s2"): "Mekong — s2 (Wet / Summer-Autumn+ proxy)",
    ("Red river", "s3"): "Red River — s3 (Spring proxy)",
    ("Red river", "s4"): "Red River — s4 (Summer / Mùa proxy)",
}
ANNOTS = {
    ("Mekong", "s1"): [
        (2016, "HAZ-2015-01\nEl Niño Salinity\n(-11.3%)", (2012.7, -13.5)),
        (2020, "HAZ-2019-01\nSalinity\n(-2.8%, Area -3.6%)", (2019.6, -11.5)),
    ],
    ("Mekong", "s2"): [
        (2006, "EPI-2006-01\nBPH + Viruses\n(-10.9%)", (2006.7, -13.0)),
        (2000, "HAZ-2000-01 &\nCROP-2000-01", (1998.0, -10.8)),
        (2022, "Post-2021 Area\nPullback (-5.4%)", (2019.0, -13.2)),
    ],
    ("Red river", "s3"): [
        (2007, "Unmatched Drop*\n(-10.4%)", (2007.8, -12.0)),
        (2020, "Area Shrink\n(-3.0%)", (2018.8, -9.2)),
    ],
    ("Red river", "s4"): [
        (2024, "HAZ-2024-01\nTyphoon Yagi\n(-17.1%)", (2019.5, -18.3)),
        (2005, "Unmatched Drop*\n(-14.8%)", (2000.8, -17.5)),
        (2017, "Unmatched Drop*\n(-13.9%)", (2012.5, -16.8)),
    ],
}

fig, axes = plt.subplots(4, 1, figsize=(13.5, 11.5), sharex=True)
cat_colors = {"HAZ": "#f28e2b", "EPI": "#e15759"}
for ax, (reg_name, s_id) in zip(axes, SEASON_LABELS.keys()):
    sub = reg_df[(reg_df["region"] == reg_name) & (reg_df["season_id"] == s_id)].dropna(subset=["prod_yoy_pct"])
    bar_cols = ["#c0392b" if v <= -5 else ("#2c7fb8" if v >= 0 else "#9ecae1") for v in sub["prod_yoy_pct"]]
    ax.bar(sub["year"], sub["prod_yoy_pct"], color=bar_cols, width=0.72, alpha=0.92, zorder=3)
    ax.axhline(0, color="#333", lw=0.9, zorder=4)
    ax.axhline(-5, color="#c0392b", lw=0.7, ls=":", alpha=0.6)
    evs = events[
        events["category"].isin(["HAZ", "EPI"])
        & events["region_scope"].isin([reg_name, "Both", "National"])
        & (events["end_year"] >= 1995) & (events["start_year"] <= 2024)
    ]
    for _, ev in evs.iterrows():
        ax.axvspan(ev["start_year"] - 0.4, ev["end_year"] + 0.4, color=cat_colors[ev["category"]], alpha=0.14, zorder=1)
    for yr, label, (tx, ty) in ANNOTS[(reg_name, s_id)]:
        pt = sub[sub["year"] == yr]
        if not pt.empty:
            ax.annotate(
                label, xy=(yr, pt["prod_yoy_pct"].iloc[0]), xytext=(tx, ty),
                fontsize=8, fontweight="bold", color="#222",
                bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#888", alpha=0.92),
                arrowprops=dict(arrowstyle="->", color="#444", lw=0.9), zorder=6,
            )
    ax.set_title(SEASON_LABELS[(reg_name, s_id)], loc="left", fontsize=11, fontweight="bold", pad=6)
    ax.set_ylabel("YoY Prod (%)", fontsize=9.5)
    ax.set_ylim(min(-14.5, sub["prod_yoy_pct"].min() - 4.0), max(10, sub["prod_yoy_pct"].max() + 3.0))

axes[-1].set_xticks(range(1996, 2025, 2))
axes[-1].set_xlim(1995.2, 2024.8)
fig.legend(
    handles=[
        mpatches.Patch(color="#c0392b", label="Severe Drop (≤ -5% YoY)"),
        mpatches.Patch(color="#2c7fb8", label="Positive YoY Growth"),
        mpatches.Patch(color="#f28e2b", alpha=0.25, label="HAZ Span (in dim_events)"),
        mpatches.Patch(color="#e15759", alpha=0.25, label="EPI Span (in dim_events)"),
    ],
    loc="upper right", bbox_to_anchor=(0.98, 0.965), ncol=2, frameon=True, fontsize=8.5,
)
fig.suptitle("Rice Production Fluctuations (1996–2024) vs. Mapped Events", fontsize=14.5, fontweight="bold", x=0.05, ha="left", y=0.985)
fig.text(0.05, 0.008, "*Unmatched Drop = ≥10% YoY regional drop with no region-matched HAZ/EPI entry in dim_events for that year.", fontsize=8.5, color="#555")
fig.subplots_adjust(left=0.07, right=0.98, top=0.91, bottom=0.05, hspace=0.34)
fig.savefig(OUTPUT_DIR / "fig1_rice_events_timeline.png", dpi=170)
plt.show()

def bh_fdr(pvals):
    p = np.asarray(pvals, dtype=float)
    q = np.full_like(p, np.nan)
    ok = np.isfinite(p)
    pv = p[ok]
    if len(pv) == 0:
        return q
    order = np.argsort(pv)
    ranked = np.minimum.accumulate((pv[order] * len(pv) / np.arange(1, len(pv) + 1))[::-1])[::-1]
    qv = np.empty_like(ranked)
    qv[order] = np.clip(ranked, 0.0, 1.0)
    q[ok] = qv
    return q

scope_defs = [
    ("Mekong s1", reg_df[(reg_df["region"] == "Mekong") & (reg_df["season_id"] == "s1")]),
    ("Mekong s2", reg_df[(reg_df["region"] == "Mekong") & (reg_df["season_id"] == "s2")]),
    ("Red River s3", reg_df[(reg_df["region"] == "Red river") & (reg_df["season_id"] == "s3")]),
    ("Red River s4", reg_df[(reg_df["region"] == "Red river") & (reg_df["season_id"] == "s4")]),
]
metric_specs = [
    ("production_kt_roll_anom_pct", "Production (%)"),
    ("yield_qt_ha_roll_anom_pct", "Yield (%)"),
    ("area_kha_roll_anom_pct", "Area (%)"),
]

corr_records = []
fig, axes = plt.subplots(1, 3, figsize=(14.8, 4.9), sharey=True)
for ax, (metric, mtitle) in zip(axes, metric_specs):
    mat = np.full((len(CATS), len(scope_defs)), np.nan)
    pmat = np.full((len(CATS), len(scope_defs)), np.nan)
    for j, (sname, sub) in enumerate(scope_defs):
        for i, c in enumerate(CATS):
            tmp = sub[[metric, f"active_{c}"]].dropna()
            if len(tmp) >= 8 and tmp[f"active_{c}"].nunique() >= 2:
                rho, pv = stats.spearmanr(tmp[f"active_{c}"], tmp[metric])
                mat[i, j] = rho
                pmat[i, j] = pv
                corr_records.append({
                    "scope": sname, "metric": metric, "category": c,
                    "n": len(tmp), "n_event_yrs": int(tmp[f"active_{c}"].sum()),
                    "spearman_rho": rho, "spearman_p": pv,
                })
    im = ax.imshow(mat, cmap="RdBu_r", vmin=-0.65, vmax=0.65, aspect="auto")
    ax.set_xticks(range(len(scope_defs)))
    ax.set_xticklabels([s[0] for s in scope_defs], rotation=18, ha="right", fontsize=9.5)
    ax.set_yticks(range(len(CATS)))
    ax.set_yticklabels(CATS, fontsize=10, fontweight="bold")
    ax.grid(False)
    for i in range(len(CATS)):
        for j in range(len(scope_defs)):
            if np.isnan(mat[i, j]):
                ax.text(j, i, "n/a", ha="center", va="center", fontsize=8.5, color="gray")
            else:
                star = "**" if pmat[i, j] < 0.01 else ("*" if pmat[i, j] < 0.05 else ("·" if pmat[i, j] < 0.10 else ""))
                ax.text(j, i, f"{mat[i, j]:+.2f}{star}", ha="center", va="center",
                        fontsize=8.8, fontweight="bold" if star else "normal",
                        color="white" if abs(mat[i, j]) > 0.42 else "black")
    ax.set_title(mtitle, fontsize=11, fontweight="bold", pad=8)

fig.subplots_adjust(left=0.07, right=0.88, top=0.83, bottom=0.16, wspace=0.08)
cbar = fig.colorbar(im, cax=fig.add_axes([0.90, 0.18, 0.018, 0.63]))
cbar.set_label("Spearman ρ", fontsize=9.5)
fig.suptitle("Event Correlations by Region, Season & Metric", fontsize=13.5, fontweight="bold", y=0.955)
fig.text(0.07, 0.025, "% vs. 5-yr rolling median | ** p<0.01, * p<0.05, · p<0.10 (unadjusted, n=30/panel)", fontsize=8.5, color="dimgray")
fig.savefig(OUTPUT_DIR / "fig2_correlation_heatmap.png", dpi=170)
plt.show()

corr_df = pd.DataFrame(corr_records)
corr_df["fdr_q"] = corr_df.groupby(["scope", "metric"])["spearman_p"].transform(bh_fdr)
corr_df.sort_values("spearman_p").to_csv(OUTPUT_DIR / "event_category_correlations.csv", index=False)

top_shocks = [
    ("Red River s4\n2024 (Yagi)", "Red river", "s4", 2024),
    ("Red River s4\n2005 (Unmatched)", "Red river", "s4", 2005),
    ("Red River s4\n2017 (Unmatched)", "Red river", "s4", 2017),
    ("Mekong s1\n2016 (El Niño)", "Mekong", "s1", 2016),
    ("Mekong s2\n2006 (BPH/Virus)", "Mekong", "s2", 2006),
    ("Red River s3\n2007 (Unmatched)", "Red river", "s3", 2007),
    ("Mekong s2\n1997 (Linda/shift)", "Mekong", "s2", 1997),
    ("Mekong s2\n2022 (Area drop)", "Mekong", "s2", 2022),
    ("Mekong s1\n2020 (Salinity)", "Mekong", "s1", 2020),
]
dd = pd.DataFrame([
    {
        "label": lbl,
        "area_log": reg_df.query("region==@r & season_id==@s & year==@y")["area_log_chg"].iloc[0],
        "yield_log": reg_df.query("region==@r & season_id==@s & year==@y")["yield_log_chg"].iloc[0],
        "prod_log": reg_df.query("region==@r & season_id==@s & year==@y")["prod_log_chg"].iloc[0],
    }
    for lbl, r, s, y in top_shocks
]).iloc[::-1]

fig, ax = plt.subplots(figsize=(11.5, 5.8))
y_pos = np.arange(len(dd))
ax.barh(y_pos, dd["yield_log"], height=0.62, color="chocolate", label="Yield")
ax.barh(y_pos, dd["area_log"], left=np.where(dd["yield_log"] < 0, dd["yield_log"], 0),
        height=0.62, color="steelblue", label="Area")
ax.scatter(dd["prod_log"], y_pos, color="black", s=45, zorder=5, label="Total")
for i, (_, rr) in enumerate(dd.iterrows()):
    bar_left = min(0, rr["yield_log"]) + min(0, rr["area_log"])
    ax.text(min(rr["prod_log"], bar_left) - 0.35, i, f"{rr['prod_log']:.1f}%", va="center", ha="right", fontsize=8.5, fontweight="bold")
ax.axvline(0, color="black", lw=1)
ax.set_yticks(y_pos)
ax.set_yticklabels(dd["label"], fontsize=9.2)
ax.set_xlabel("Log-change contribution (% pts)", fontsize=10)
ax.set_title("Yield vs. Area Drops in Major Shock Years", fontsize=13, fontweight="bold", pad=12)
ax.legend(loc="lower left", frameon=True, fontsize=9)
ax.set_xlim(-22.5, 2.8)
fig.tight_layout()
fig.savefig(OUTPUT_DIR / "fig3_shock_decomposition.png", dpi=170)
plt.show()

fig, ax = plt.subplots(figsize=(7.6, 4.8))
ct_raw = rice[(rice["province_id"] == "can_tho") & (rice["season_id"] == "s1")].sort_values("year")
hg_raw = rice[(rice["province_id"] == "hau_giang") & (rice["season_id"] == "s1")].sort_values("year")
ct_hg = (
    rice[(rice["province_id"].isin(["can_tho", "hau_giang"])) & (rice["season_id"] == "s1")]
    .groupby("year", as_index=False)["production_kt"]
    .sum()
)

ct_03 = ct_raw.loc[ct_raw["year"] == 2003, "production_kt"].iloc[0]
ct_04 = ct_raw.loc[ct_raw["year"] == 2004, "production_kt"].iloc[0]
hg_04 = hg_raw.loc[hg_raw["year"] == 2004, "production_kt"].iloc[0]
sum_03 = ct_hg.loc[ct_hg["year"] == 2003, "production_kt"].iloc[0]
sum_04 = ct_hg.loc[ct_hg["year"] == 2004, "production_kt"].iloc[0]

ax.plot(ct_raw["year"], ct_raw["production_kt"], marker="o", ms=4, lw=1.8, color="indianred", label="Cần Thơ")
ax.plot(hg_raw["year"], hg_raw["production_kt"], marker="^", ms=4, lw=1.8, color="cadetblue", label="Hậu Giang (2004+)")
ax.plot(ct_hg["year"], ct_hg["production_kt"], lw=2.5, ls="--", color="steelblue", label="Combined")
ax.axvline(2004, color="dimgray", ls=":", lw=1.2)

ax.annotate(
    f"ADM-2004-01 split\nCần Thơ: {(ct_04 / ct_03 - 1) * 100:+.1f}%\nCombined: {(sum_04 / sum_03 - 1) * 100:+.1f}%",
    xy=(2004, ct_04), xytext=(2008.2, 820),
    fontsize=8.3, fontweight="bold",
    bbox=dict(boxstyle="round,pad=0.3", fc="oldlace", ec="goldenrod"),
    arrowprops=dict(arrowstyle="->", color="dimgray"),
)
ax.annotate(
    "", xy=(2004, sum_04), xytext=(2004, ct_04),
    arrowprops=dict(arrowstyle="<->", color="cadetblue", lw=1.5),
)
ax.text(
    2004.35, (ct_04 + sum_04) / 2, f"+{hg_04:.1f}\n(= Hậu Giang)",
    va="center", ha="left", fontsize=7.6, color="teal", fontweight="bold",
)

ax.set_title("Cần Thơ–Hậu Giang Split (s1)", fontsize=11.5, fontweight="bold")
ax.set_xlabel("Year")
ax.set_ylabel("Production (kt)")
ax.set_ylim(0, 1400)
ax.legend(fontsize=8.5, loc="lower left")

fig.tight_layout()
fig.savefig(OUTPUT_DIR / "fig4_admin_break_zero_baseline.png", dpi=170)
plt.show()

ann = reg_df.groupby(["region", "year"], as_index=False)[["area_kha", "production_kt"]].sum()
ann["yield_qt_ha"] = ann["production_kt"] * 10.0 / ann["area_kha"]

fig, axes = plt.subplots(1, 2, figsize=(13.6, 4.8), sharey=True)

for ax, (reg_name, title) in zip(axes, [("Mekong", "Mekong"), ("Red river", "Red River")]):
    g = ann[ann["region"] == reg_name].sort_values("year")
    b = g[g["year"] == 1995].iloc[0]

    ax.bar(
        g["year"], g["production_kt"] / b["production_kt"] * 100,
        width=0.68, color="lightsteelblue", edgecolor="steelblue",
        lw=0.5, alpha=0.85, label="Production", zorder=2,
    )
    ax.axhline(100, color="dimgray", lw=0.9, ls="--", alpha=0.75, zorder=2.5)
    ax.plot(
        g["year"], g["area_kha"] / b["area_kha"] * 100,
        ls=":", lw=2.4, color="forestgreen", label="Area", zorder=3,
    )
    ax.plot(
        g["year"], g["yield_qt_ha"] / b["yield_qt_ha"] * 100,
        ls="-", lw=2.4, color="darkorange", label="Yield", zorder=4,
    )

    ax.set_title(title, fontsize=11.5, fontweight="bold", pad=8)
    ax.set_xlabel("Year")
    ax.set_xlim(1994.2, 2024.8)
    ax.set_ylim(0, 260)

axes[0].set_ylabel("Index (1995 = 100)")

handles, labels = axes[0].get_legend_handles_labels()
order = [labels.index("Production"), labels.index("Area"), labels.index("Yield")]
fig.legend(
    [handles[i] for i in order], [labels[i] for i in order],
    loc="upper center", ncol=3, frameon=False,
    bbox_to_anchor=(0.5, 0.905), fontsize=9.5, columnspacing=1.8,
)
fig.suptitle("Mekong vs. Red River Trends", fontsize=13, fontweight="bold", y=0.965)
fig.tight_layout(rect=[0, 0, 1, 0.85])
fig.savefig(OUTPUT_DIR / "fig5_structural_trends.png", dpi=170)
plt.show()