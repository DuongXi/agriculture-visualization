import json
import sys
from pathlib import Path

import matplotlib as mpl
import matplotlib.colors as mcolors
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from matplotlib.collections import PatchCollection
from matplotlib.patches import Polygon as MplPolygon
from scipy import stats

NB_DIR = Path.cwd()
PKG_ROOT = NB_DIR.parent if NB_DIR.name == "01_Code" else Path("E:/HUST/TQH/Story3_21_12")
CODE_DIR = PKG_ROOT / "01_Code"
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from story3_rrd_queries import (
    load_gold_tables,
    load_rrd_geojson,
    query_province_summary_and_clusters,
    query_rrd_annual,
    query_rrd_panel,
)

GOLD_DIR = Path("E:/HUST/TQH/Agriculture Project/Data/Gold")
SYNCED_SOIL_DIR = PKG_ROOT / "00_Synced_Gold_Data"
GEO63_PATH = Path("E:/HUST/TQH/Agriculture Project/Code/visualization/GIS/geo/Provinces_included_Paracel_SpratlyIslands.geojson")
GEO34_PATH = Path("E:/HUST/TQH/Agriculture Project/Code/visualization/GIS/geo/vietnam_provinces.geojson")
CORE_B_PATH = Path("E:/HUST/TQH/Hoa_TaskB_Red_River_Region/02_Data/RRD_Rice_Yield_Core_B.csv")
FUSED_B_PATH = Path("E:/HUST/TQH/Hoa_TaskB_Red_River_Region/02_Data/RRD_Rice_Yield_AgroClimate_Fused_B.csv")

# Quy ước màu thống nhất toàn bài: xám cho bối cảnh, đỏ gạch cho rủi ro/trọng tâm, xanh lam trầm để đối chiếu
INK = "#0F172A"
GREY_MUTED = "#CBD5E1"
GREY_DARK = "#64748B"
HIGHLIGHT = "#B91C1C"
BLUE_CALM = "#1D4ED8"
TEAL_CALM = "#0F766E"
AMBER_CALM = "#B45309"

mpl.rcParams.update({
    "font.family": "DejaVu Sans",
    "text.color": INK,
    "axes.labelcolor": INK,
    "xtick.color": "#334155",
    "ytick.color": "#334155",
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.85,
    "axes.grid": True,
    "axes.axisbelow": True,
    "grid.color": "#E2E8F0",
    "grid.linestyle": "-",
    "grid.linewidth": 0.6,
    "grid.alpha": 0.65,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})

RRD_PROVINCE_VI = {
    "ha_noi": "Hà Nội", "hai_phong": "Hải Phòng", "hai_duong": "Hải Dương",
    "hung_yen": "Hưng Yên", "bac_ninh": "Bắc Ninh", "vinh_phuc": "Vĩnh Phúc",
    "ha_nam": "Hà Nam", "nam_dinh": "Nam Định", "thai_binh": "Thái Bình",
    "ninh_binh": "Ninh Bình", "quang_ninh": "Quảng Ninh",
}

RRD_LABEL_OFFSETS = {
    "ha_noi": (-0.11, 0.04), "bac_ninh": (0.04, 0.08), "hung_yen": (-0.06, -0.02),
    "hai_duong": (0.02, 0.04), "hai_phong": (0.14, -0.06), "ha_nam": (-0.09, -0.03),
    "thai_binh": (0.07, -0.02), "nam_dinh": (0.07, -0.09), "ninh_binh": (-0.11, -0.05),
    "vinh_phuc": (-0.04, 0.06), "quang_ninh": (0.05, 0.03),
}

def _extract_polygons_and_centroid(geom: dict):
    polys = []
    if geom["type"] == "Polygon":
        polys.append(np.asarray(geom["coordinates"][0], dtype=float))
    elif geom["type"] == "MultiPolygon":
        for p in geom["coordinates"]:
            polys.append(np.asarray(p[0], dtype=float))
    best_area, best_cent = -1.0, (106.0, 20.8)
    for arr in polys:
        if len(arr) < 3:
            continue
        x, y = arr[:, 0], arr[:, 1]
        area = 0.5 * abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))
        if area > best_area:
            best_area = area
            best_cent = (float(x.mean()), float(y.mean()))
    return polys, best_cent

def plot_geojson_choropleth(
    ax, geojson, values, key_prop, label_map,
    cmap_name="Reds_r", vmin=None, vmax=None, discrete_colors=None,
    fmt="{:.1f}", cbar_label="", show_values=True, label_offsets=None
):
    label_offsets = label_offsets or {}
    patches_list, face_colors, centroids = [], [], {}
    vals = [v for v in values.values() if pd.notna(v)]
    vmin = (min(vals) if vals else 0.0) if vmin is None else vmin
    vmax = (max(vals) if vals else 1.0) if vmax is None else vmax
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax)
    cmap = plt.get_cmap(cmap_name)

    all_x, all_y = [], []
    for feat in geojson["features"]:
        k = feat["properties"][key_prop]
        polys, cent = _extract_polygons_and_centroid(feat["geometry"])
        centroids[k] = cent
        val = values.get(k, np.nan)
        fc = discrete_colors.get(k, "#E2E8F0") if discrete_colors is not None else (cmap(norm(val)) if pd.notna(val) else "#E2E8F0")
        for arr in polys:
            if arr[:, 0].mean() < 104.5 or arr[:, 0].mean() > 108.5 or arr[:, 1].mean() < 19.6 or arr[:, 1].mean() > 21.8:
                continue
            patches_list.append(MplPolygon(arr, closed=True))
            face_colors.append(fc)
            all_x.extend([arr[:, 0].min(), arr[:, 0].max()])
            all_y.extend([arr[:, 1].min(), arr[:, 1].max()])

    pc = PatchCollection(patches_list, facecolor=face_colors, edgecolor="#334155", linewidth=0.9)
    ax.add_collection(pc)
    ax.set_xlim(min(all_x) - 0.14, max(all_x) + 0.14)
    ax.set_ylim(min(all_y) - 0.12, max(all_y) + 0.12)
    ax.set_aspect("equal")
    ax.axis("off")

    for k, (cx, cy) in centroids.items():
        if k not in label_map:
            continue
        dx, dy = label_offsets.get(k, (0.0, 0.0))
        val = values.get(k, np.nan)
        txt = f"{label_map[k]}\n{fmt.format(val)}" if (show_values and pd.notna(val)) else label_map[k]
        ax.text(
            cx + dx, cy + dy, txt, ha="center", va="center", fontsize=8.2, fontweight="bold", color=INK,
            bbox=dict(boxstyle="round,pad=0.2", facecolor="white", edgecolor="#CBD5E1", alpha=0.88, lw=0.6),
        )

    if discrete_colors is None and cbar_label:
        sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
        sm.set_array([])
        cbar = plt.colorbar(sm, ax=ax, fraction=0.036, pad=0.02, shrink=0.80)
        cbar.set_label(cbar_label, fontsize=9.0, color=INK)
        cbar.ax.tick_params(labelsize=8.5)

tables = load_gold_tables(gold_dir=GOLD_DIR, synced_soil_dir=SYNCED_SOIL_DIR)
rrd = query_rrd_panel(tables)
ann = query_rrd_annual(rrd)
prof = query_province_summary_and_clusters(rrd, tables)
geo_rrd = load_rrd_geojson(GEO63_PATH)
print(f"Đã nạp: {len(rrd)} dòng mùa vụ ĐBSH ({rrd['province_id'].nunique()} tỉnh × {rrd['year'].nunique()} năm × 2 vụ).")