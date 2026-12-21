"""Download the raw economic sources into Bronze (collect_rr_data/bronze/economic/).

Run   : python3 00_download_economic_bronze.py                 # everything that can be automated
        python3 00_download_economic_bronze.py --only faostat vfa
        python3 00_download_economic_bronze.py --out /tmp/test --vfa-max-pages 1   # quick test
Files that already exist are skipped unless --force is given. Raw files are saved unchanged; record new
downloads in bronze/economic/MANIFEST.csv (URL, date, coverage, notes).

Sources downloaded here
  faostat : FAOSTAT bulk ZIPs (Asia): Producer Prices, Trade Crops & Livestock, Fertilizers by Nutrient
  usda    : USDA FAS PSD grains & pulses (rice supply and use, marketing years)
  fpma    : FAO GIEWS FPMA series catalogue + the 8 Viet Nam rice price series (Mekong wholesale)
  vfa     : Vietnam Food Association WordPress API, categories 9 (domestic prices), 10 (export prices),
            16 (statistics); one JSON file per page of 100 posts. robots.txt allows /wp-json/.

Sources NOT downloaded here (manual, see README_pipeline.md)
  - GSO PX-Web tables V03.10, V03.12, V02.58, V14.28, V14.36, V14.47, V06.03 (pxweb.nso.gov.vn):
    open the table, select all provinces and years, "Save as" PX file -> bronze/economic/gsopxweb/<code>.px
  - WFP VAM Viet Nam food prices (HDX dataset wfp-food-prices-for-viet-nam): Bronze only, not used in Silver.
  - GSO statistical yearbook CSVs (V06.13/14, V09.07, V09.13, V11.xx), World Bank Pink Sheet and WDI CSVs:
    taken from Hoa's package team_materials/TASK_2-4/02_Data/Raw_Data_CSV_De_Xem/.

Next steps: 07_parse_vfa.py -> 08_build_economic_silver.py -> 09_eda_economic.py
"""
import argparse
import json
import os
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT = os.path.join(HERE, "..", "bronze", "economic")
UA = {"User-Agent": "Mozilla/5.0 (research data download)"}

FAOSTAT = "https://bulks-faostat.fao.org/production/{}.zip"
FAOSTAT_FILES = ["Prices_E_Asia", "Trade_CropsLivestock_E_Asia", "Inputs_FertilizersNutrient_E_Asia"]
USDA = "https://apps.fas.usda.gov/psdonline/downloads/psd_grains_pulses_csv.zip"
FPMA_LIST = "https://fpma.fao.org/giews/v4/price_module/api/v1/FpmaSerieDomestic/"
FPMA_PRICE = "https://fpma.fao.org/giews/v4/price_module/api/v1/FpmaSeriePrice/?uuid__in={}"
VFA = ("https://vietfood.org.vn/wp-json/wp/v2/posts?categories={cid}&per_page=100&page={page}"
       "&_fields=id,date,modified,slug,link,title,content,categories")
VFA_CATS = [(9, "gia_noi_dia"), (10, "gia_xuat_khau"), (16, "thong_ke")]


def fetch(url, retries=4, timeout=300):
    """GET with retries; returns bytes, or None on HTTP 400 (WordPress: page past the end)."""
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 400:
                return None
            err = e
        except Exception as e:  # network hiccup
            err = e
        time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"download failed after {retries} tries: {url} ({err})")


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    print(f"  saved {os.path.relpath(path)} ({len(data) / 1e6:.2f} MB)")


def want(path, force):
    if os.path.exists(path) and not force:
        print(f"  skip (exists) {os.path.relpath(path)}")
        return False
    return True


def get_faostat(out, force):
    for name in FAOSTAT_FILES:
        p = os.path.join(out, "faostat", name + ".zip")
        if want(p, force):
            save(p, fetch(FAOSTAT.format(name)))


def get_usda(out, force):
    p = os.path.join(out, "usda_psd", "psd_grains_pulses_csv.zip")
    if want(p, force):
        save(p, fetch(USDA))


def get_fpma(out, force):
    lst = os.path.join(out, "fao_fpma", "fpma_series_list.json")
    if want(lst, force):
        save(lst, fetch(FPMA_LIST + "?iso3_country_code=VNM"))
    series = json.load(open(lst))["results"]
    uuids = [s["uuid"] for s in series if s.get("iso3_country_code") == "VNM"]
    print(f"  {len(uuids)} Viet Nam series")
    p = os.path.join(out, "fao_fpma", "fpma_vnm_prices.json")
    if want(p, force):
        save(p, fetch(FPMA_PRICE.format(",".join(uuids))))


def get_vfa(out, force, max_pages=None):
    for cid, name in VFA_CATS:
        page = 1
        while max_pages is None or page <= max_pages:
            p = os.path.join(out, "vfa", "raw_json", f"{name}_p{page:02d}.json")
            if os.path.exists(p) and not force:
                body = open(p, "rb").read()
                print(f"  skip (exists) {os.path.relpath(p)}")
            else:
                body = fetch(VFA.format(cid=cid, page=page), timeout=150)
                if body is None:
                    break
                save(p, body)
                time.sleep(1)  # be polite to the server
            if len(json.loads(body)) < 100:
                break
            page += 1


STEPS = {"faostat": get_faostat, "usda": get_usda, "fpma": get_fpma, "vfa": get_vfa}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="+", choices=list(STEPS), help="run only these sources")
    ap.add_argument("--out", default=DEFAULT_OUT, help="Bronze economic folder (default: %(default)s)")
    ap.add_argument("--force", action="store_true", help="re-download files that already exist")
    ap.add_argument("--vfa-max-pages", type=int, help="limit VFA pages per category (testing)")
    a = ap.parse_args()
    for name in a.only or list(STEPS):
        print(f"[{name}]")
        if name == "vfa":
            get_vfa(a.out, a.force, a.vfa_max_pages)
        else:
            STEPS[name](a.out, a.force)
    print("Done. Record new files in MANIFEST.csv, then run 07_parse_vfa.py and 08_build_economic_silver.py.")
    

"""Provenance & quality audit of Hoa's TASK 2-4 (03/12-04/12) RRD datasets.

One row per column in Hoa's data dictionary (242 vars). For each column:
  - stated source (from Hoa's dictionary)
  - whether a raw file backing that source exists in the TASK_2-4 package
  - how the values actually vary in the data (by province? by year?)
  - a provenance verdict + specific issues found

Usage:
  python -I 01_audit_hoa_0312_provenance.py <TASK_2-4 dir> <output dir>
Hoa's files are only read, never modified.
"""
import re
import sys
from pathlib import Path

import pandas as pd

PKG = Path(sys.argv[1])
OUT = Path(sys.argv[2])
DATA = PKG / "02_Data"
RAW = DATA / "Raw_Data_CSV_De_Xem"
REGION_ROW = "Đồng bằng sông Hồng"

# Tables in priority order: the first table containing a column is the one profiled.
TABLES = [
    "RRD_Master_Integrated_Yield_Env_Soil_Econ_1995_2024.csv",
    "RRD_Climate_Disaster_and_Weather_Extremes_1995_2024.csv",
    "RRD_Soil_Salinity_and_Usable_Land_0312.csv",
    "Vietnam_and_RRD_Rice_Price_Cost_Pollution_1995_2024.csv",
    "RRD_Sentinel5P_AirPollution_and_CloudMissing_2019_2024.csv",
    "RRD_Seasonal_Long_Panel_B.csv",
    "RRD_ML_Ready_Active_Seasons_B.csv",
    "RRD_Rice_Yield_AgroClimate_Fused_B.csv",
    "RRD_Rice_Yield_Core_B.csv",
    "Vietnam_RRD_vs_MRD_Regional_Comparison_1995_2024.csv",
    "dim_province_mapping_RRD_63_to_34.csv",
]

raw_files = [p.name for p in RAW.rglob("*") if p.is_file()]


def raw_evidence(source: str) -> str:
    """Which raw file in the package backs the stated source (or 'none')."""
    codes = re.findall(r"V(\d{2})\.(\d{2})", source)
    if codes:
        hits = [f for f in raw_files for a, b in codes if f.startswith(f"V{a}_{b}")]
        return "; ".join(sorted(set(hits))) if hits else "none (GSO code not found in raw folder)"
    rules = [
        ("NASA POWER", "raw_nasa_power/*.json (12 points)"),
        ("Open-Meteo", "aggregates only (OpenMeteo_ERA5_*_TheoNam/TheoVu.csv); daily raw not saved, re-fetchable from API"),
        ("Pink Sheet", "CMO-Historical-Data-Monthly/Annual.xlsx"),
        ("World Bank WDI", "WorldBank_WDI_*.csv"),
        ("Sentinel-5P", "Mendeley_Sentinel5P_*.csv"),
        ("Dynamic World", "Mendeley_DienTich_DatCanhTac_VeTinh_10m_*.csv"),
        ("Google DW", "Mendeley_DienTich_DatCanhTac_VeTinh_10m_*.csv"),
        ("WorldCover", "Mendeley_DienTich_DatCanhTac_VeTinh_10m_*.csv"),
        ("GIS Overlay", "vietnam_soil_map_vi.geojson + gadm41_VNM_1.json.zip"),
        ("OD Mekong Soil", "vietnam_soil_map_vi.geojson (FAO soil-unit codes only)"),
        ("FAO Soil Lookup", "none: soil map holds only FAO unit codes, no pH/ECe/SOC/clay values; lookup table not in package"),
        ("FAO-UNESCO", "none: soil map holds only FAO unit codes, no pH values; lookup table not in package"),
        ("Tổng hợp GIS Đất", "none: composite of soil-lookup values"),
        ("VAWR", "none: no VAWR file or link in package"),
        ("Bộ T", "none: no Ministry of Finance / cost survey file in package"),
        ("GSO PPI + WB", "none: price series construction not documented"),
        ("Kinh tế môi trường", "none: formula/assumptions not in package"),
        ("IPCC", "none: emission factors not in package"),
        ("carbon", "none: carbon price series not in package"),
        ("Carbon Pricing", "none: carbon price series not in package"),
        ("Tổng hợp khí tượng", "none: hand-written event list"),
        ("Tổng hợp 03/12", "none: derived from hand-written event list"),
        ("dim_province_mapping", "dim_province_mapping_RRD_63_to_34.csv"),
        ("Nghị quyết", "dim_province_mapping_RRD_63_to_34.csv"),
    ]
    for key, ev in rules:
        if key in source:
            return ev
    return "n/a (computed in-pipeline from other columns)"


def verdict(var: str, source: str) -> str:
    s = source
    if var == "is_coastal_salinity_province":
        return "C_derived_from_traceable"  # coastline adjacency is plain geography
    if var in {"major_climate_disaster_event", "is_major_disaster_year"}:
        return "F_manual_text_unverified"
    if any(k in s for k in ["FAO Soil Lookup", "FAO-UNESCO", "VAWR", "Tổng hợp GIS Đất"]):
        return "E_undocumented_estimate"
    if any(k in s for k in ["Bộ T", "GSO PPI + WB", "Kinh tế môi trường", "IPCC", "carbon",
                            "Carbon Pricing", "Doanh thu", "Quy đổi theo tỷ giá"]):
        return "D_modelled_assumption_undocumented"
    if var in {"est_gross_revenue_million_vnd_ha", "est_unit_production_cost_vnd_kg",
               "prov_total_paddy_ghg_kton_co2e"}:
        return "D_modelled_assumption_undocumented"  # built on D-class price/cost/GHG inputs
    if re.search(r"GSO V\d|World Bank WDI|Pink Sheet", s):
        return "A_official_statistic"
    if any(k in s for k in ["NASA POWER Monthly", "Open-Meteo", "Sentinel-5P", "DW (10m)", "WorldCover"]):
        return "B_reanalysis_or_satellite"
    if any(k in s for k in ["dim_province_mapping", "Nghị quyết", "GSO 63", "Chuẩn hóa", "Kiểm toán",
                            "NASA POWER Grid", "Phân loại Task B", "Đặc trưng ML", "GSO / Quốc tế"]):
        return "K_key_or_metadata"
    return "C_derived_from_traceable"


# Specific issues found by inspection (see audit notes for evidence).
ISSUES = {
    "ann_cold_snap_days_lt13c": "Counts days with daily MIN temp < 13°C (Hòa's dictionary states Tmin). Official 'rét hại' uses daily "
                                "MEAN <= 13°C. Verified Hà Nội 2008: Tmin<13 = 77 (matches file), Tmean<=13 = 34. "
                                "Definition mismatch, not an error: rename or recompute.",
    "season_cold_snap_days_lt13c": "Same as ann_cold_snap_days_lt13c (Tmin, not Tmean).",
    "ann_severe_cold_days_lt10c": "Uses Tmin < 10°C; not the official definition (mean-based). Label only.",
    "soil_ph_topsoil_mean": "Soil map has only FAO unit codes; pH comes from an unshipped lookup. Hà Tây = Hà Nội by construction (GADM post-2008 polygon).",
    "soil_ph_topsoil": "Same as soil_ph_topsoil_mean.",
    "soil_salinity_ece_dsm_mean": "From unshipped FAO lookup; not a measurement. Hà Tây = Hà Nội by construction.",
    "soil_salinity_ece_dsm": "Same as soil_salinity_ece_dsm_mean.",
    "soil_organic_carbon_pct": "From unshipped FAO lookup. Hà Tây = Hà Nội by construction.",
    "soil_clay_pct": "From unshipped FAO lookup. Hà Tây = Hà Nội by construction.",
    "paddy_soil_suitability_index": "Composite of lookup pH/ECe; formula not documented.",
    "salinity_1permil_max_km": "Static per province, no VAWR file/link. All inland provinces = 0.",
    "salinity_4permil_max_km": "Static per province, no VAWR file/link.",
    "peak_estuary_salinity_permil": "5 of 6 non-coastal rows share an identical 0.2‰ placeholder; no station named.",
    "estuary_rivers": "The same irrigation-system string (Bắc Hưng Hải / Sông Hồng / Sông Đuống) is copied onto every inland row, incl. Vĩnh Phúc and Hà Nam; not province-specific.",
    "saline_risk_level": "Qualitative label built on unverified salinity estimates.",
    "domestic_paddy_price_rrd_vnd_kg": "One value per year for all provinces; construction not documented. Acts as a year proxy in ML.",
    "domestic_paddy_price_vnd_kg": "Same as domestic_paddy_price_rrd_vnd_kg (year proxy in ML table).",
    "monetary_cost_million_vnd_ha": "One value per year for all provinces; no cost survey in package. Year proxy in ML.",
    "rrd_monetary_cost_million_vnd_ha": "One value per year; no cost survey in package.",
    "mrd_monetary_cost_million_vnd_ha": "One value per year; no cost survey in package.",
    "pollution_cost_million_vnd_ha": "Emission factor × assumed carbon price; inputs not shipped. Year proxy in ML.",
    "paddy_pollution_cost_million_vnd_ha": "Emission factor × assumed carbon price; inputs not shipped.",
    "shadow_carbon_price_usd_tco2e": "Series (15, 16, 17.1 USD/tCO2e from 1995) has no source series in the package.",
    "global_rice_viet_5pct_fused_usd_ton": "1995-2009 gap-filled with fixed ratio VN5%/Thai5% = 0.918; must carry is_imputed flag.",
    "major_climate_disaster_event": "Free text, one label per year shared by all provinces; 14 distinct events. IBTrACS: Xangsane 2006 (526 km), Lekima 2007 (261 km), Noru 2022 (495 km) never within 200 km of RRD; 6 'normal' years had >=2 passes within 100 km at >=34 kt (see crosscheck_ibtracs_vs_hoa_disaster_label.csv).",
    "is_major_disaster_year": "Derived from the free-text event list; region-wide, not province-specific.",
    "gso_nat_paddy_damaged_ha": "National total repeated on every province row (not provincial).",
    "gso_nat_disaster_loss_billion_vnd": "National total repeated on every province row (not provincial).",
    "ann_max_wind_gust_kmh": "Reproduced exactly from Open-Meteo ERA5 (Hà Nội 2008 = 49.7, 2024 = 116.6). OK.",
}


def load_tables():
    out = {}
    for t in TABLES:
        p = DATA / t
        if p.exists():
            out[t] = pd.read_csv(p, encoding="utf-8-sig", low_memory=False)
    return out


def profile(var, tables):
    for name, df in tables.items():
        if var not in df.columns:
            continue
        d = df
        if "location" in d.columns:
            d = d[d["location"] != REGION_ROW]
        col = d[var]
        res = {"profiled_in_table": name,
               "missing_pct": round(col.isna().mean() * 100, 1),
               "n_distinct": int(col.nunique(dropna=True))}
        has_loc, has_year = "location" in d.columns, "year" in d.columns
        by_loc = by_year = "n/a"
        keys = [k for k in ["year", "season_key"] if k in d.columns]
        if has_loc:
            by_loc = bool((d.groupby(keys)[var].nunique() > 1).any()) if keys else bool(col.nunique() > 1)
        if has_year:
            gk = [k for k in ["location", "season_key"] if k in d.columns]
            by_year = bool((d.groupby(gk)[var].nunique() > 1).any()) if gk else bool(col.nunique() > 1)
        res["varies_by_province"] = by_loc
        res["varies_by_year"] = by_year
        return res
    return {"profiled_in_table": "not found in any table", "missing_pct": None,
            "n_distinct": None, "varies_by_province": None, "varies_by_year": None}


def main():
    dic = pd.read_csv(DATA / "LOG" / "00_TU_DIEN_BIEN_DATA_DICTIONARY_VI.csv", encoding="utf-8-sig")
    dic.columns = ["variable", "group", "meaning_vi", "unit", "stated_source", "tables", "missing_note"]
    tables = load_tables()

    rows = []
    for _, r in dic.iterrows():
        v, src = r["variable"], str(r["stated_source"])
        row = {"variable": v, "group": r["group"], "unit": r["unit"], "stated_source": src,
               "added_0312": ("03/12" in str(r["group"])) or ("03/12" in src) or ("Open-Meteo" in src),
               "raw_file_in_package": raw_evidence(src),
               **profile(v, tables),
               "verdict": verdict(v, src),
               "issue": ISSUES.get(v, "")}
        rows.append(row)
    a = pd.DataFrame(rows)

    # Programmatic checks that back the ISSUES text
    soil = tables["RRD_Soil_Salinity_and_Usable_Land_0312.csv"].set_index("location")
    num = soil.select_dtypes("number").columns
    soilcols = [c for c in soil.columns if c.startswith(("pct_", "soil_", "salinity_", "peak_"))]
    hatay_copy = all(soil.loc["Hà Tây", c] == soil.loc["Hà Nội", c] for c in soilcols)
    inland = soil[soil["is_coastal_salinity_province"] == 0]
    print(f"Hà Tây soil/salinity values identical to Hà Nội ({len(soilcols)} cols): {hatay_copy}")
    print(f"Inland peak_estuary_salinity values: {sorted(inland['peak_estuary_salinity_permil'].unique())}")

    # Gold recommendation per verdict
    rec = {
        "A_official_statistic": "accept",
        "B_reanalysis_or_satellite": "accept (note grid resolution)",
        "C_derived_from_traceable": "accept (document formula)",
        "K_key_or_metadata": "accept",
        "D_modelled_assumption_undocumented": "exclude from ML; keep in Gold only with is_estimate flag once assumptions are documented",
        "E_undocumented_estimate": "exclude until replaced by a traceable source (e.g. SoilGrids for pH/SOC/clay)",
        "F_manual_text_unverified": "replace/verify with IBTrACS storm exposure",
    }
    a["gold_recommendation"] = a["verdict"].map(rec)
    a.loc[a["variable"].str.contains("cold_snap|severe_cold"), "gold_recommendation"] = \
        "accept after renaming to *_tmin_lt13c / *_tmin_lt10c (or recompute with daily mean)"
    sg = {"soil_ph_topsoil_mean": "phh2o_0-30cm_cropland", "soil_ph_topsoil": "phh2o_0-30cm_cropland",
          "soil_organic_carbon_pct": "soc_0-30cm_cropland (g/kg; /10 for %)",
          "soil_clay_pct": "clay_0-30cm_cropland"}
    for v, rep in sg.items():
        a.loc[a["variable"] == v, "gold_recommendation"] = (
            f"replace with SoilGrids v2 {rep} (silver/soil/province_soil_soilgrids_v2_wide.csv; modelled, documented)")
    a.loc[a["variable"].str.startswith("soil_salinity_ece"), "gold_recommendation"] = \
        "exclude: no traceable source (SoilGrids has no ECe)"
    a.loc[a["variable"] == "global_rice_viet_5pct_fused_usd_ton", "gold_recommendation"] = \
        "accept with is_imputed=1 for 1995-2009"

    OUT.mkdir(parents=True, exist_ok=True)
    a.to_csv(OUT / "audit_hoa_0312_provenance.csv", index=False, encoding="utf-8-sig")

    summ = (a.groupby(["verdict"]).agg(n_columns=("variable", "size"),
                                       n_added_0312=("added_0312", "sum")).reset_index())
    summ.to_csv(OUT / "audit_hoa_0312_summary.csv", index=False, encoding="utf-8-sig")
    print(summ.to_string(index=False))
    flagged = a[a["verdict"].isin(["D_modelled_assumption_undocumented", "E_undocumented_estimate",
                                    "F_manual_text_unverified"])]
    print("\nColumns flagged D/E/F:", len(flagged))
    print(flagged[["variable", "verdict", "varies_by_province", "varies_by_year"]].to_string(index=False))


if __name__ == "__main__":
    main()
    
    
"""Tropical-cyclone exposure per RRD province x year x season from IBTrACS v04r01.

Source: NOAA NCEI IBTrACS v04r01, Western Pacific basin CSV (public domain, no login)
  https://www.ncei.noaa.gov/products/international-best-track-archive

Method
  - Keep main tracks (TRACK_TYPE == 'main'), ISO_TIME 1995-2024 (times are UTC).
  - Interpolate each storm's 3-hourly fixes to 1-hourly (lat, lon, winds linear) so that
    a fast storm cannot "jump over" a province between two fixes.
  - Province points = Hoa's 12 representative points (from her NASA POWER monthly file),
    so outputs join 1:1 with her tables on `location`.
  - For every storm x province: closest approach (km), time & month of closest approach,
    max wind while within 100 km and within 200 km.
      WMO_WIND  = official RSMC Tokyo 10-min sustained wind (kt)  -> primary
      USA_WIND  = JTWC 1-min sustained wind (kt)                   -> secondary (not comparable with WMO)
  - Season of an encounter = month of closest approach (local time UTC+7):
      DX (Đông Xuân) = Jan-May, MUA (Mùa) = Jun-Oct, OFF = Nov-Dec (outside RRD crop calendar).

Zero storms is a true zero (not missing). Wind/distance statistics are NaN when no storm
came within the radius -> missing_reason = 'structural' (nothing to measure).

Usage
  python -I 02_ibtracs_storm_exposure_rrd.py <ibtracs_wp_csv> <hoa_nasa_monthly_csv> <hoa_climate_extremes_csv> <out_dir>
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

IB, NASA, HOA_EXT, OUT = map(Path, sys.argv[1:5])
YEARS = range(1995, 2025)
RADII = (100, 200)
REGION = "Đồng bằng sông Hồng"
SRC = "ibtracs_v04r01_wp"


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


ALL_NAMES_BY_YEAR = {}


def norm(s):
    """Upper-case ASCII letters only, words separated by single spaces (Sơn Tinh -> SON TINH)."""
    import re
    import unicodedata
    s = s.replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[^A-Za-z]+", " ", s).upper().split())


def season_of(month):
    return "DX" if month <= 5 else ("MUA" if month <= 10 else "OFF")


def load_tracks():
    cols = ["SID", "SEASON", "NAME", "ISO_TIME", "LAT", "LON", "WMO_WIND", "USA_WIND", "TRACK_TYPE"]
    t = pd.read_csv(IB, usecols=cols, skiprows=[1], low_memory=False, keep_default_na=False)
    t = t[t["TRACK_TYPE"] == "main"].copy()
    t["ISO_TIME"] = pd.to_datetime(t["ISO_TIME"])
    t = t[(t["ISO_TIME"] >= "1994-12-31") & (t["ISO_TIME"] < "2025-01-02")]
    for c in ["LAT", "LON", "WMO_WIND", "USA_WIND"]:
        t[c] = pd.to_numeric(t[c].replace({"": np.nan, " ": np.nan}), errors="coerce")
    for y, g in t.groupby(t["ISO_TIME"].dt.year):
        ALL_NAMES_BY_YEAR[y] = {norm(n) for n in g["NAME"].unique()}
    # coarse pre-filter: anything that ever came within ~8 degrees of the delta
    box = t["LAT"].between(12, 29) & t["LON"].between(98, 115)
    t = t[t["SID"].isin(t.loc[box, "SID"].unique())]
    print(f"main-track fixes kept: {len(t):,} from {t.SID.nunique()} storms passing near the region")
    return t


def interpolate_hourly(t):
    out = []
    for sid, g in t.groupby("SID"):
        g = g.drop_duplicates("ISO_TIME").set_index("ISO_TIME").sort_index()
        idx = pd.date_range(g.index.min(), g.index.max(), freq="1h")
        num = g[["LAT", "LON", "WMO_WIND", "USA_WIND"]].reindex(g.index.union(idx))
        num = num.interpolate(method="time", limit_area="inside").reindex(idx)
        num["SID"], num["NAME"] = sid, g["NAME"].iloc[0]
        out.append(num.reset_index(names="ISO_TIME"))
    h = pd.concat(out, ignore_index=True)
    h["local_time"] = h["ISO_TIME"] + pd.Timedelta(hours=7)
    return h


def province_points():
    n = pd.read_csv(NASA, encoding="utf-8-sig")
    pts = n.groupby("province")[["lat", "lon"]].first().reset_index().rename(columns={"province": "location"})
    print(f"province points from Hoa's NASA file: {len(pts)}")
    return pts


def encounters(h, pts):
    rows = []
    for _, p in pts.iterrows():
        d = haversine_km(p.lat, p.lon, h["LAT"].values, h["LON"].values)
        hh = h.assign(dist_km=d)
        hh = hh[hh["dist_km"] <= max(RADII)]
        for sid, g in hh.groupby("SID"):
            # a storm can visit twice (rare); treat each SID as one event per province
            i = g["dist_km"].idxmin()
            r = {"location": p.location, "SID": sid, "storm_name": g.loc[i, "NAME"],
                 "closest_time_local": g.loc[i, "local_time"], "min_dist_km": round(g.loc[i, "dist_km"], 1),
                 "wmo_wind_kt_at_closest": g.loc[i, "WMO_WIND"]}
            for R in RADII:
                w = g[g["dist_km"] <= R]
                r[f"within_{R}km"] = len(w) > 0
                r[f"max_wmo_wind_kt_{R}km"] = w["WMO_WIND"].max() if len(w) else np.nan
                r[f"max_usa_wind_kt_{R}km"] = w["USA_WIND"].max() if len(w) else np.nan
            rows.append(r)
    e = pd.DataFrame(rows)
    e["year"] = e["closest_time_local"].dt.year
    e["month"] = e["closest_time_local"].dt.month
    e["season_key"] = e["month"].map(season_of)
    e = e[e["year"].isin(YEARS)]
    e = e[~((e["location"] == "Hà Tây") & (e["year"] >= 2008))]  # Hà Tây merged into Hà Nội 08/2008
    return e.sort_values(["closest_time_local", "location"]).reset_index(drop=True)


def aggregate(e, pts):
    """Wide table: one row per location x year x season_key (DX, MUA, OFF, ANNUAL)."""
    locs = list(pts.location) + [REGION]
    grid = pd.MultiIndex.from_product([locs, YEARS, ["DX", "MUA", "OFF", "ANNUAL"]],
                                      names=["location", "year", "season_key"]).to_frame(index=False)
    # region row: unique storms within R of ANY province, closest distance over provinces
    reg = (e.sort_values("min_dist_km").groupby("SID").agg(
        storm_name=("storm_name", "first"), closest_time_local=("closest_time_local", "first"),
        min_dist_km=("min_dist_km", "min"), wmo_wind_kt_at_closest=("wmo_wind_kt_at_closest", "first"),
        **{f"within_{R}km": (f"within_{R}km", "any") for R in RADII},
        **{f"max_wmo_wind_kt_{R}km": (f"max_wmo_wind_kt_{R}km", "max") for R in RADII},
        **{f"max_usa_wind_kt_{R}km": (f"max_usa_wind_kt_{R}km", "max") for R in RADII},
        year=("year", "first"), month=("month", "first"), season_key=("season_key", "first"),
    ).reset_index().assign(location=REGION))
    ee = pd.concat([e, reg], ignore_index=True)
    ee_ann = ee.assign(season_key="ANNUAL")
    ee = pd.concat([ee, ee_ann], ignore_index=True)

    def agg(g):
        out = {}
        for R in RADII:
            w = g[g[f"within_{R}km"]]
            out[f"storm_count_{R}km"] = len(w)
            out[f"storm_max_wmo_wind_kt_{R}km"] = w[f"max_wmo_wind_kt_{R}km"].max() if len(w) else np.nan
            out[f"storm_max_usa_wind_kt_{R}km"] = w[f"max_usa_wind_kt_{R}km"].max() if len(w) else np.nan
            out[f"storm_names_{R}km"] = "; ".join(sorted(set(w["storm_name"]))) if len(w) else ""
        out["storm_min_dist_km"] = g["min_dist_km"].min() if len(g) else np.nan
        return pd.Series(out)

    a = pd.DataFrame([{"location": k[0], "year": k[1], "season_key": k[2], **agg(g)}
                      for k, g in ee.groupby(["location", "year", "season_key"])])
    w = grid.merge(a, how="left", on=["location", "year", "season_key"])
    num = [c for c in w.columns if c.startswith(("storm_max", "storm_min"))]
    w[num] = w[num].astype(float).round(1)
    for R in RADII:
        w[f"storm_count_{R}km"] = w[f"storm_count_{R}km"].fillna(0).astype(int)
        w[f"storm_names_{R}km"] = w[f"storm_names_{R}km"].fillna("")
    # Hà Tây only existed 1995-2007; keep rows but flag them
    w["is_historical_hatay"] = (w["location"] == "Hà Tây")
    w = w[~((w["location"] == "Hà Tây") & (w["year"] >= 2008))]
    return w


def to_long(w):
    """Dương's mediated schema (long) + province key + quality columns."""
    season_map = {"DX": ("seasonal", "dong_xuan"), "MUA": ("seasonal", "mua"),
                  "OFF": ("seasonal", "off_season_nov_dec"), "ANNUAL": ("annual", None)}
    ind = {
        "storm_count_100km": "count", "storm_count_200km": "count",
        "storm_max_wmo_wind_kt_100km": "kt (10-min, RSMC Tokyo)",
        "storm_max_wmo_wind_kt_200km": "kt (10-min, RSMC Tokyo)",
        "storm_max_usa_wind_kt_200km": "kt (1-min, JTWC)",
        "storm_min_dist_km": "km",
    }
    rows = []
    for _, r in w.iterrows():
        grain, season = season_map[r.season_key]
        for k, unit in ind.items():
            v = r[k]
            miss = None
            if pd.isna(v):
                miss = "structural"  # no storm within radius -> nothing to measure
            rows.append({"province_name": r.location, "year": r.year, "period_grain": grain,
                         "season": season, "month": None, "indicator": k, "value": v, "unit": unit,
                         "source_dataset": SRC, "missing_reason": miss, "is_imputed": 0})
    return pd.DataFrame(rows)


def crosscheck(w, e, h, pts):
    """Region-level storms per year vs Hoa's free-text disaster label and ERA5 gust."""
    hoa = pd.read_csv(HOA_EXT, encoding="utf-8-sig")
    h_reg = hoa[hoa.location == REGION][["year", "major_climate_disaster_event", "is_major_disaster_year"]]
    h_gust = hoa[hoa.location != REGION].groupby("year")["ann_max_wind_gust_kmh"].max().rename("hoa_era5_max_gust_kmh_any_prov")
    r = w[(w.location == REGION) & (w.season_key == "ANNUAL")][
        ["year", "storm_count_100km", "storm_count_200km", "storm_max_wmo_wind_kt_200km", "storm_names_200km"]]
    x = r.merge(h_reg, on="year", how="left").merge(h_gust, on="year", how="left")
    # Storm names mentioned in Hoa's label, matched against ALL WP storm names of that year
    all_names = ALL_NAMES_BY_YEAR
    near200 = e[e.within_200km].groupby("year")["storm_name"].apply(lambda s: {norm(n) for n in s})
    # closest approach of every storm (whole track, hourly) to any RRD province point
    pp = pts[pts.location != "Hà Tây"]
    d = np.min([haversine_km(p.lat, p.lon, h["LAT"].values, h["LON"].values) for _, p in pp.iterrows()], axis=0)
    hh = h.assign(dist_km=d, year=h["local_time"].dt.year, nname=h["NAME"].map(norm))
    closest = hh.groupby(["year", "nname"])["dist_km"].min()
    # strong passes: >= 34 kt (tropical-storm strength) WMO wind while within 100 km of the province
    strong = (e[e["max_wmo_wind_kt_100km"] >= 34].groupby("year")["SID"].nunique())
    x["storm_passes_100km_ge34kt"] = x["year"].map(strong).fillna(0).astype(int)
    named, confirmed, not_near, dist_txt = [], [], [], []
    for _, r in x.iterrows():
        lab = norm(str(r.major_climate_disaster_event))
        cands = [n for n in all_names.get(r.year, set()) if n and n != "UNNAMED" and f" {n} " in f" {lab} "]
        near = near200.get(r.year, set())
        named.append("; ".join(cands))
        confirmed.append("; ".join(c for c in cands if c in near))
        not_near.append("; ".join(c for c in cands if c not in near))
        dist_txt.append("; ".join(f"{c}={closest.get((r.year, c), np.nan):.0f}km" for c in cands))
    x["hoa_label_storm_names"] = named
    x["confirmed_within_200km"] = confirmed
    x["named_but_not_within_200km"] = not_near
    x["named_storm_closest_approach_km"] = dist_txt
    x["is_normal_label"] = x["major_climate_disaster_event"].str.startswith("Bình thường", na=False)
    x["flag"] = np.select(
        [x.named_but_not_within_200km != "",
         x.is_normal_label & (x.storm_passes_100km_ge34kt >= 2)],
        ["named_storm_closest_approach_gt_200km",
         "labelled_normal_but_>=2_passes_within_100km_at_>=34kt"], default="")
    return x


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pts = province_points()
    h = interpolate_hourly(load_tracks())
    e = encounters(h, pts)
    w = aggregate(e, pts)
    lg = to_long(w)
    x = crosscheck(w, e, h, pts)

    e.to_csv(OUT / "rrd_storm_encounters_ibtracs_1995_2024.csv", index=False, encoding="utf-8-sig")
    w.to_csv(OUT / "rrd_storm_exposure_wide_1995_2024.csv", index=False, encoding="utf-8-sig")
    lg.to_csv(OUT / "rrd_storm_exposure_long_mediated_schema.csv", index=False, encoding="utf-8-sig")
    x.to_csv(OUT / "crosscheck_ibtracs_vs_hoa_disaster_label.csv", index=False, encoding="utf-8-sig")

    print(f"encounters: {len(e)} (storm x province within {max(RADII)} km), unique storms: {e.SID.nunique()}")
    print(f"wide: {w.shape}, long: {lg.shape}")
    print(e[e.year == 2024][["location", "storm_name", "closest_time_local", "min_dist_km",
                              "max_wmo_wind_kt_100km", "max_wmo_wind_kt_200km"]].to_string(index=False))
    print(x[(x.flag != "") | (x.hoa_label_storm_names != "")][["year", "storm_count_100km", "storm_passes_100km_ge34kt",
          "hoa_label_storm_names", "named_storm_closest_approach_km", "flag"]].to_string(index=False))
    print("Hà Tây max year in encounters:", e[e.location == "Hà Tây"].year.max())


if __name__ == "__main__":
    main()
    

"""Province-level topsoil properties from SoilGrids 2.0 (ISRIC, 250 m), RRD + MRD.

Source: ISRIC SoilGrids 2.0 (CC BY 4.0), fetched through ISRIC's WCS service
(https://maps.isric.org) as one GeoTIFF per property x depth x region, in EPSG:4326 (~250 m).
The GeoTIFFs are kept as Bronze in bronze/soilgrids/.
SoilGrids values are machine-learning PREDICTIONS trained on ~230k soil profiles:
documented and reproducible, but not field measurements. SoilGrids has no salinity (ECe).

Per province (GADM 4.1 polygon) and property, depth 0-5, 5-15, 15-30 cm and the
thickness-weighted 0-30 cm mean, two zonal statistics:
  *_all       mean over all valid pixels in the province
  *_cropland  mean weighted by ESA WorldCover 2021 cropland fraction per pixel
Units after ISRIC conversion factors (SoilGrids FAQ):
  phh2o /10 -> pH | soc /10 -> g/kg | clay, sand /10 -> % | nitrogen /100 -> g/kg | cec /10 -> cmol(c)/kg

Usage: python -I 03_soilgrids_province_soil.py <gadm41_VNM_1.json> <hoa_soil_csv> <bronze_dir> <out_dir>
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import geometry_mask

from geo_common import cropland_fraction, load_provinces

GADM, HOA_SOIL, BRONZE, OUT = map(Path, sys.argv[1:5])
WCS = ("https://maps.isric.org/mapserv?map=/map/{p}.map&SERVICE=WCS&VERSION=2.0.1&REQUEST=GetCoverage"
       "&COVERAGEID={p}_{d}_mean&FORMAT=GEOTIFF_INT16&SUBSET=long({x0},{x1})&SUBSET=lat({y0},{y1})"
       "&SUBSETTINGCRS=http://www.opengis.net/def/crs/EPSG/0/4326&OUTPUTCRS=http://www.opengis.net/def/crs/EPSG/0/4326")
PROPS = {"phh2o": (10, "pH"), "soc": (10, "g/kg"), "clay": (10, "%"), "sand": (10, "%"),
         "nitrogen": (100, "g/kg"), "cec": (10, "cmol(c)/kg")}
DEPTHS = {"0-5cm": 5, "5-15cm": 10, "15-30cm": 15}
SRC = "soilgrids_v2"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    provs = load_provinces(GADM)
    import urllib.request
    BRONZE.mkdir(parents=True, exist_ok=True)
    rows = {p["location"]: {"location": p["location"], "region": p["region"]} for p in provs}
    wc_ids = set()
    for region in ("RRD", "MRD"):
        rp = [p for p in provs if p["region"] == region]
        x0 = round(min(p["geometry"].bounds[0] for p in rp) - 0.05, 3)
        y0 = round(min(p["geometry"].bounds[1] for p in rp) - 0.05, 3)
        x1 = round(max(p["geometry"].bounds[2] for p in rp) + 0.05, 3)
        y1 = round(max(p["geometry"].bounds[3] for p in rp) + 0.05, 3)
        layers_raw, grid = {}, None
        for prop in PROPS:
            for d in DEPTHS:
                f = BRONZE / f"{region.lower()}_{prop}_{d}_mean.tif"
                if not f.exists():
                    url = WCS.format(p=prop, d=d, x0=x0, x1=x1, y0=y0, y1=y1)
                    for attempt in range(4):
                        try:
                            urllib.request.urlretrieve(url, f)
                            break
                        except Exception:
                            if attempt == 3:
                                raise
                            time.sleep(5)
                with rasterio.open(f) as s:
                    a = s.read(1).astype("float32")
                    if grid is None:
                        grid = (s.crs, s.transform, a.shape)
                    assert (s.transform, a.shape) == grid[1:], f"grid mismatch {f.name}"
                    a[(a == s.nodata) | (a <= 0)] = np.nan  # nodata (and 0 = no prediction)
                layers_raw[(prop, d)] = a
        crs, wtr, shape = grid
        crop, ids = cropland_fraction(crs, wtr, shape, (x0, y0, x1, y1))
        wc_ids |= set(ids)
        masks = {p["location"]: ~geometry_mask([p["geometry"]], shape, wtr, all_touched=False) for p in rp}
        print(f"{region}: grid {shape}, cropland pixels(>0.5) = {(crop > 0.5).sum():,}", flush=True)
        for prop, (fac, unit) in PROPS.items():
            layers = {d: layers_raw[(prop, d)] / fac for d in DEPTHS}
            layers["0-30cm"] = sum(layers[d] * w for d, w in DEPTHS.items()) / sum(DEPTHS.values())
            for d, a in layers.items():
                for loc, m in masks.items():
                    v = m & ~np.isnan(a)
                    rows[loc][f"{prop}_{d}_all"] = float(np.nanmean(a[v])) if v.any() else np.nan
                    w = np.where(v, np.nan_to_num(crop), 0)
                    rows[loc][f"{prop}_{d}_cropland"] = float((a[v] * w[v]).sum() / w[v].sum()) if w.sum() > 0 else np.nan
        for loc, m in masks.items():
            rows[loc]["n_pixels_250m"] = int(m.sum())
            rows[loc]["cropland_share_pct"] = round(float(np.nanmean(crop[m])) * 100, 1)

    wide = pd.DataFrame(rows.values())
    num = [c for c in wide.columns if c.endswith(("_all", "_cropland"))]
    wide[num] = wide[num].round(3)
    wide.to_csv(OUT / "province_soil_soilgrids_v2_wide.csv", index=False, encoding="utf-8-sig")

    # long, Dương's mediated schema (static grain)
    long = []
    for _, r in wide.iterrows():
        for prop, (fac, unit) in PROPS.items():
            for d in list(DEPTHS) + ["0-30cm"]:
                for stat in ("all", "cropland"):
                    v = r[f"{prop}_{d}_{stat}"]
                    long.append({"province_name": r.location, "year": None, "period_grain": "static",
                                 "season": None, "month": None, "indicator": f"soil_{prop}_{d}_{stat}",
                                 "value": v, "unit": unit, "source_dataset": SRC,
                                 "missing_reason": None if pd.notna(v) else "not_collected", "is_imputed": 0})
    pd.DataFrame(long).to_csv(OUT / "province_soil_soilgrids_v2_long_mediated_schema.csv",
                              index=False, encoding="utf-8-sig")

    # comparison with Hòa's lookup-based values (RRD only)
    hoa = pd.read_csv(HOA_SOIL, encoding="utf-8-sig")
    hoa = hoa[["location", "soil_ph_topsoil_mean", "soil_organic_carbon_pct", "soil_clay_pct"]]
    cmp_ = wide[wide.region == "RRD"][["location", "phh2o_0-30cm_cropland", "soc_0-30cm_cropland",
                                        "clay_0-30cm_cropland"]].merge(hoa, on="location", how="left")
    cmp_["soc_0-30cm_cropland_pct"] = cmp_["soc_0-30cm_cropland"] / 10  # g/kg -> %
    cmp_["diff_ph"] = (cmp_["soil_ph_topsoil_mean"] - cmp_["phh2o_0-30cm_cropland"]).round(2)
    cmp_["diff_soc_pct"] = (cmp_["soil_organic_carbon_pct"] - cmp_["soc_0-30cm_cropland_pct"]).round(2)
    cmp_["diff_clay_pct"] = (cmp_["soil_clay_pct"] - cmp_["clay_0-30cm_cropland"]).round(1)
    cmp_.to_csv(OUT / "compare_soilgrids_vs_hoa_lookup_rrd.csv", index=False, encoding="utf-8-sig")
    rk = cmp_[["phh2o_0-30cm_cropland", "soil_ph_topsoil_mean"]].corr(method="spearman").iloc[0, 1]

    pd.Series(sorted(wc_ids), name="esa_worldcover_item_id").to_csv(OUT / "manifest_worldcover_items.csv", index=False)
    print(wide[["location", "region", "cropland_share_pct", "phh2o_0-30cm_cropland", "soc_0-30cm_cropland",
                "clay_0-30cm_cropland", "cec_0-30cm_cropland"]].to_string(index=False))
    print(cmp_[["location", "phh2o_0-30cm_cropland", "soil_ph_topsoil_mean", "diff_ph",
                "soc_0-30cm_cropland_pct", "soil_organic_carbon_pct", "clay_0-30cm_cropland",
                "soil_clay_pct"]].round(2).to_string(index=False))
    print(f"Spearman rank corr pH (SoilGrids vs Hòa lookup), RRD n={len(cmp_)}: {rk:.2f}")


if __name__ == "__main__":
    main()

"""Province-level rice-season NDVI from MODIS Terra MOD13Q1 v061 (250 m, 16-day), 2000-2024.

Source: NASA LP DAAC MOD13Q1 v061, read as COGs from Microsoft Planetary Computer
(collection `modis-13Q1-061`, anonymous SAS token; no NASA login needed). Tiles are not
stored locally: the Bronze record is the manifest of STAC item IDs used.

Per province (GADM 4.1 polygon) and 16-day composite:
  - pixels = inside polygon AND ESA WorldCover 2021 cropland fraction >= 0.5 (static mask)
  - valid  = pixel_reliability in {0 good, 1 marginal} and NDVI != fill (-3000); NDVI scale 1e-4
  - ndvi_mean over valid crop pixels; valid_share = valid / crop pixels
  - if valid_share < 0.20 -> value missing, missing_reason = 'cloud' (too few clear pixels)
Composite month = month of the composite midpoint (start date + 8 days).

Season aggregation (Gold crop calendar):
  RRD: DX = Jan-May (year Y), MUA = Jun-Oct
  MRD: DX = Nov(Y-1)-Mar(Y) counted in harvest year Y, HT_TD = Apr-Nov
  metrics: ndvi_mean (mean of valid composites), ndvi_peak (max of valid composites),
           n_composites, n_cloud_missing, cloud_missing_pct

Usage:
  python -I 04_modis_ndvi_province.py <gadm41_VNM_1.json> <out_dir> <REGION: RRD|MRD> [first_year last_year] [--pilot]
Per-year results are appended to <out_dir>/<region>_ndvi_16day.csv; finished years are skipped on rerun.
"""
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.errors import RasterioIOError
from rasterio.features import rasterize
from rasterio.windows import from_bounds
import warnings
from shapely.ops import transform as shp_transform
warnings.filterwarnings("ignore", category=DeprecationWarning)

from geo_common import cropland_fraction, load_provinces, sas_token, stac_search

GADM, OUT, REGION = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
args = [a for a in sys.argv[4:] if not a.startswith("--")]
Y0, Y1 = (int(args[0]), int(args[1])) if len(args) == 2 else (2000, 2024)
PILOT = "--pilot" in sys.argv
COLL = "modis-13Q1-061"
NDVI, REL = "250m_16_days_NDVI", "250m_16_days_pixel_reliability"
MIN_VALID = 0.20
SRC = "modis_mod13q1_061"

_tok = {}
_lock = threading.Lock()


def token(href, force=False):
    """SAS token for the blob container of `href` (collection-level tokens are refused for MODIS COGs)."""
    acct = href.split("//")[1].split(".")[0]
    cont = href.split(".net/")[1].split("/")[0]
    key = f"{acct}/{cont}"
    with _lock:
        t = _tok.get(key)
        if force or t is None or time.time() - t[1] > 600:
            _tok[key] = (sas_token(key), time.time())
        return _tok[key][0]


def read_window(href, win):
    for attempt in range(4):
        try:
            with rasterio.open("/vsicurl/" + href + "?" + token(href, force=attempt > 0)) as s:
                return s.read(1, window=win)
        except RasterioIOError as e:
            if attempt == 3:
                raise
            time.sleep(3 * (attempt + 1))


def tile_of(item_id):
    return item_id.split(".")[2]  # e.g. h27v06


def prepare_tiles(items, provs):
    """Per tile: window over the region, province label raster, cropland mask (computed once)."""
    tiles = {}
    for it in items:
        tid = tile_of(it["id"])
        if tid in tiles:
            continue
        href = it["assets"][NDVI]["href"]
        with rasterio.open("/vsicurl/" + href + "?" + token(href)) as s:
            crs, tr, bounds = s.crs, s.transform, s.bounds
        to_t = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform
        geoms = [(i, shp_transform(to_t, p["geometry"])) for i, p in enumerate(provs)]
        geoms = [(i, g) for i, g in geoms if g.intersects(
            __import__("shapely.geometry", fromlist=["box"]).box(*bounds))]
        if not geoms:
            tiles[tid] = None
            continue
        minx = max(min(g.bounds[0] for _, g in geoms), bounds.left)
        miny = max(min(g.bounds[1] for _, g in geoms), bounds.bottom)
        maxx = min(max(g.bounds[2] for _, g in geoms), bounds.right)
        maxy = min(max(g.bounds[3] for _, g in geoms), bounds.top)
        win = from_bounds(minx, miny, maxx, maxy, transform=tr).round_offsets().round_lengths()
        wtr = rasterio.windows.transform(win, tr)
        shape = (int(win.height), int(win.width))
        labels = rasterize([(g, i + 1) for i, g in geoms], out_shape=shape, transform=wtr, fill=0, dtype="int16")
        bb84 = (min(provs[i]["geometry"].bounds[0] for i, _ in geoms) - 0.05,
                min(provs[i]["geometry"].bounds[1] for i, _ in geoms) - 0.05,
                max(provs[i]["geometry"].bounds[2] for i, _ in geoms) + 0.05,
                max(provs[i]["geometry"].bounds[3] for i, _ in geoms) + 0.05)
        crop, _ = cropland_fraction(crs, wtr, shape, bb84)
        labels = np.where(np.nan_to_num(crop) >= 0.5, labels, 0)
        tiles[tid] = {"win": win, "labels": labels}
        print(f"  tile {tid}: window {shape}, crop pixels per province:",
              {provs[i]["location"]: int((labels == i + 1).sum()) for i, _ in geoms}, flush=True)
    return tiles


def process_date(date, its, tiles, nprov):
    s_sum = np.zeros(nprov + 1)
    n_val = np.zeros(nprov + 1)
    n_all = np.zeros(nprov + 1)
    for it in its:
        t = tiles.get(tile_of(it["id"]))
        if t is None:
            continue
        nd = read_window(it["assets"][NDVI]["href"], t["win"]).astype("float32")
        rl = read_window(it["assets"][REL]["href"], t["win"])
        lab = t["labels"]
        ok = (lab > 0) & np.isin(rl, (0, 1)) & (nd != -3000)
        s_sum += np.bincount(lab[ok], weights=nd[ok] * 1e-4, minlength=nprov + 1)
        n_val += np.bincount(lab[ok], minlength=nprov + 1)
        n_all += np.bincount(lab[lab > 0], minlength=nprov + 1)
    return date, s_sum, n_val, n_all, [it["id"] for it in its]


def run_year(year, provs, tiles_cache):
    bb = [min(p["geometry"].bounds[0] for p in provs), min(p["geometry"].bounds[1] for p in provs),
          max(p["geometry"].bounds[2] for p in provs), max(p["geometry"].bounds[3] for p in provs)]
    feats = stac_search({"collections": [COLL], "bbox": bb, "limit": 1000,
                         "datetime": f"{year}-01-01T00:00:00Z/{year}-12-31T23:59:59Z"})
    feats = [f for f in feats if f["id"].startswith("MOD13Q1.")  # Terra only
             and f["properties"]["start_datetime"].startswith(str(year))]  # no overlap with previous year
    by_date = {}
    for f in feats:
        by_date.setdefault(f["properties"]["start_datetime"][:10], []).append(f)
    new = [f for f in feats if tile_of(f["id"]) not in tiles_cache]
    if new:
        tiles_cache.update(prepare_tiles(new, provs))
    dates = sorted(by_date)
    if PILOT:
        dates = dates[:4]
    nprov = len(provs)
    rows, manifest = [], []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for date, s_sum, n_val, n_all, ids in ex.map(lambda d: process_date(d, by_date[d], tiles_cache, nprov), dates):
            manifest += ids
            mid = pd.Timestamp(date) + pd.Timedelta(days=8)
            for i, p in enumerate(provs, start=1):
                share = n_val[i] / n_all[i] if n_all[i] else np.nan
                mean = s_sum[i] / n_val[i] if n_val[i] else np.nan
                miss = None
                if n_all[i] == 0:
                    miss, mean = "not_collected", np.nan
                elif share < MIN_VALID:
                    miss, mean = "cloud", np.nan
                rows.append({"location": p["location"], "region": p["region"], "composite_start": date,
                             "composite_mid": mid.date().isoformat(), "year": mid.year, "month": mid.month,
                             "ndvi_mean": round(mean, 4) if pd.notna(mean) else np.nan,
                             "valid_share": round(share, 3), "n_crop_pixels": int(n_all[i]),
                             "missing_reason": miss})
    return pd.DataFrame(rows), manifest


def season_table(d):
    d = d.copy()
    if REGION == "RRD":
        d["season_key"] = np.select([d.month <= 5, d.month <= 10], ["DX", "MUA"], default="OFF")
        d["season_year"] = d["year"]
    else:  # MRD Gold calendar
        dx = (d.month >= 11) | (d.month <= 3)
        d["season_year"] = np.where(d.month >= 11, d.year + 1, d.year)
        d["season_key"] = np.where(dx, "DX", "HT_TD")
        # HT_TD = Apr-Nov: November composites belong to both DX(Y+1) and HT_TD(Y)
        nov = d[d.month == 11].assign(season_key="HT_TD", season_year=lambda x: x.year)
        d = pd.concat([d, nov], ignore_index=True)
    d = d[d.season_key != "OFF"]
    g = d.groupby(["location", "region", "season_year", "season_key"])
    s = g.agg(ndvi_mean=("ndvi_mean", "mean"), ndvi_peak=("ndvi_mean", "max"),
              n_composites=("ndvi_mean", "size"), n_valid=("ndvi_mean", "count"),
              mean_valid_share=("valid_share", "mean")).reset_index().rename(columns={"season_year": "year"})
    s["n_cloud_missing"] = s["n_composites"] - s["n_valid"]
    s["cloud_missing_pct"] = (100 * s["n_cloud_missing"] / s["n_composites"]).round(1)
    s[["ndvi_mean", "ndvi_peak", "mean_valid_share"]] = s[["ndvi_mean", "ndvi_peak", "mean_valid_share"]].round(4)
    s = s[(s.year >= 2000) & (s.year <= 2024)].copy()
    # a season is partial when it has fewer composites than the usual count for that season
    # (usual = mode across years; e.g. RRD DX 9, MUA 10; MRD DX 10, HT_TD 15)
    expected = s.groupby("season_key")["n_composites"].agg(lambda v: v.mode().iloc[0])
    s["expected_composites"] = s["season_key"].map(expected)
    s["is_partial_season"] = s["n_composites"] < s["expected_composites"]
    return s


def to_long(s):
    smap = {"DX": "dong_xuan", "MUA": "mua", "HT_TD": "he_thu-thu_dong"}
    rows = []
    for _, r in s.iterrows():
        for k, unit in [("ndvi_mean", "NDVI (unitless)"), ("ndvi_peak", "NDVI (unitless)"),
                        ("cloud_missing_pct", "%")]:
            v = r[k]
            rows.append({"province_name": r.location, "year": r.year, "period_grain": "seasonal",
                         "season": smap[r.season_key], "month": None, "indicator": f"satellite_{k}",
                         "value": v, "unit": unit, "source_dataset": SRC,
                         "missing_reason": None if pd.notna(v) else "cloud", "is_imputed": 0})
    return pd.DataFrame(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    provs = load_provinces(GADM, regions=(REGION,))
    tag = REGION.lower() + ("_pilot" if PILOT else "")
    f16, fman = OUT / f"{tag}_ndvi_16day.csv", OUT / f"{tag}_manifest_stac_items.csv"
    done = set(pd.read_csv(f16, encoding="utf-8-sig")["composite_start"].str[:4].astype(int)) if f16.exists() else set()
    tiles = {}
    for y in range(Y0, Y1 + 1):
        if y in done:
            continue
        t0 = time.time()
        df, man = run_year(y, provs, tiles)
        if df.empty:
            print(f"{REGION} {y}: no MOD13Q1 composites (record starts 2000-02-18), skipped", flush=True)
            continue
        df.to_csv(f16, mode="a", header=not f16.exists(), index=False, encoding="utf-8-sig" if not f16.exists() else "utf-8")
        pd.Series(man, name="stac_item_id").to_csv(fman, mode="a", header=not fman.exists(), index=False)
        print(f"{REGION} {y}: {df.composite_start.nunique()} composites, "
              f"cloud-missing {100 * (df.missing_reason == 'cloud').mean():.0f}%, {time.time() - t0:.0f}s", flush=True)
        if PILOT:
            print(df.head(15).to_string(index=False))
            return
    d = pd.read_csv(f16, encoding="utf-8-sig")
    d.to_csv(f16, index=False, encoding="utf-8-sig")  # final copy with BOM so Excel shows Vietnamese names
    s = season_table(d)
    s.to_csv(OUT / f"{tag}_ndvi_season_wide.csv", index=False, encoding="utf-8-sig")
    to_long(s).to_csv(OUT / f"{tag}_ndvi_season_long_mediated_schema.csv", index=False, encoding="utf-8-sig")
    print(s.groupby("season_key")[["ndvi_mean", "ndvi_peak", "cloud_missing_pct"]].describe().round(3).T)


if __name__ == "__main__":
    main()

"""Sanity checks for the MODIS NDVI features (RRD).

1. Yagi check: NDVI of the composites after Typhoon Yagi (landfall 2024-09-07) vs the same
   composites in 2023, per province. Reported as an observation, not proof of damage.
2. Does seasonal NDVI track Hòa's yield? Spearman correlations of ndvi_peak / ndvi_mean with
   yield (level) and with yield anomaly vs 5-yr trend, pooled and within-province (demeaned).
3. Cloud-driven missingness by season (for the data-quality story).

Usage: python -I 05_validate_ndvi.py <rrd_ndvi_16day.csv> <rrd_ndvi_season_wide.csv> <hoa_ml_csv> <out_dir>
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

F16, FSEA, FML, OUT = map(Path, sys.argv[1:5])


def main():
    d = pd.read_csv(F16, encoding="utf-8-sig")
    s = pd.read_csv(FSEA, encoding="utf-8-sig")
    ml = pd.read_csv(FML, encoding="utf-8-sig")

    # 1. Yagi
    # MODIS composites start on fixed day-of-year (2024 is a leap year, so dates shift by one day)
    d["doy"] = pd.to_datetime(d["composite_start"]).dt.day_of_year
    d["start_year"] = d["composite_start"].str[:4].astype(int)
    sep = d[d["doy"].isin([241, 257, 273]) & d["start_year"].isin([2023, 2024])]
    y = sep.pivot_table(index=["location", "doy"], columns="start_year", values="ndvi_mean").reset_index()
    y["window"] = y["doy"].map({241: "28/29 Aug-12/13 Sep (spans landfall)", 257: "13/14-28/29 Sep (after)",
                                273: "29/30 Sep-14/15 Oct"})
    y["diff_2024_minus_2023"] = (y[2024] - y[2023]).round(3)
    # longer baseline: 2014-2023 mean / SD per province and composite -> z-score of 2024
    base = d[d["doy"].isin([241, 257, 273]) & d["start_year"].between(2014, 2023)]
    bst = base.groupby(["location", "doy"])["ndvi_mean"].agg(base_mean_2014_2023="mean", base_sd_2014_2023="std",
                                                            base_n_valid="count").reset_index()
    y = y.merge(bst, on=["location", "doy"], how="left")
    y["z_2024_vs_2014_2023"] = ((y[2024] - y["base_mean_2014_2023"]) / y["base_sd_2014_2023"]).round(2)
    y.to_csv(OUT / "check_yagi_ndvi_sep2024_vs_sep2023.csv", index=False, encoding="utf-8-sig")
    print("Yagi check (composite start dates around landfall):")
    print(y.round(3).to_string(index=False))

    # 2. NDVI vs yield
    m = s.merge(ml[["location", "year", "season_key", "target_yield_quintal_ha", "target_yield_anomaly_pct"]],
                on=["location", "year", "season_key"], how="inner")
    rows = []
    for season, g in m.groupby("season_key"):
        g = g.dropna(subset=["ndvi_peak", "ndvi_mean"])
        for x in ["ndvi_peak", "ndvi_mean"]:
            for yv in ["target_yield_quintal_ha", "target_yield_anomaly_pct"]:
                pooled = g[[x, yv]].corr("spearman").iloc[0, 1]
                dm = g.assign(**{x: g[x] - g.groupby("location")[x].transform("mean"),
                                 yv: g[yv] - g.groupby("location")[yv].transform("mean")})
                within = dm[[x, yv]].corr("spearman").iloc[0, 1]
                rows.append({"season_key": season, "feature": x, "target": yv, "n": len(g),
                             "spearman_pooled": round(pooled, 3), "spearman_within_province": round(within, 3)})
    # cloud confound check: peak is a max over valid composites -> fewer valid composites, lower peak?
    for season, g in m.groupby("season_key"):
        g = g.dropna(subset=["ndvi_peak"])
        dm = lambda col: g[col] - g.groupby("location")[col].transform("mean")  # noqa: E731
        r_cloud = pd.concat([dm("ndvi_peak"), dm("n_valid")], axis=1).corr("spearman").iloc[0, 1]
        clear = g[g["cloud_missing_pct"] <= 30]
        dmc = lambda col: clear[col] - clear.groupby("location")[col].transform("mean")  # noqa: E731
        r_clear = pd.concat([dmc("ndvi_peak"), dmc("target_yield_anomaly_pct")], axis=1).corr("spearman").iloc[0, 1]
        # partial correlation (ranks) controlling for n_valid, within province
        rk = pd.DataFrame({k: dm(k).rank() for k in ["ndvi_peak", "target_yield_anomaly_pct", "n_valid"]})
        res = {}
        for k in ["ndvi_peak", "target_yield_anomaly_pct"]:
            b = np.polyfit(rk["n_valid"], rk[k], 1)
            res[k] = rk[k] - np.polyval(b, rk["n_valid"])
        r_partial = np.corrcoef(res["ndvi_peak"], res["target_yield_anomaly_pct"])[0, 1]
        rows.append({"season_key": season, "feature": "ndvi_peak", "target": "target_yield_anomaly_pct",
                     "n": len(g), "spearman_pooled": None, "spearman_within_province": round(r_partial, 3),
                     "note": "within-province, partial on n_valid (cloud control)"})
        rows.append({"season_key": season, "feature": "ndvi_peak", "target": "target_yield_anomaly_pct",
                     "n": len(clear), "spearman_pooled": None, "spearman_within_province": round(r_clear, 3),
                     "note": "within-province, only seasons with cloud_missing_pct <= 30"})
        rows.append({"season_key": season, "feature": "ndvi_peak", "target": "n_valid (clear composites)",
                     "n": len(g), "spearman_pooled": None, "spearman_within_province": round(r_cloud, 3),
                     "note": "does cloud loss mechanically lower the peak?"})
    c = pd.DataFrame(rows)
    c.to_csv(OUT / "check_ndvi_vs_yield_correlation.csv", index=False, encoding="utf-8-sig")
    print("\nNDVI vs Hòa's yield (2000-2024, active seasons):")
    print(c.to_string(index=False))

    # 3. Cloud missingness
    cl = s.groupby("season_key").agg(cloud_missing_pct_mean=("cloud_missing_pct", "mean"),
                                     seasons_with_no_valid_composite=("n_valid", lambda v: int((v == 0).sum())),
                                     n_province_seasons=("n_valid", "size")).round(1).reset_index()
    by_m = d.groupby("month").apply(lambda g: round(100 * (g["missing_reason"] == "cloud").mean(), 1),
                                    include_groups=False).rename("cloud_missing_pct")
    cl.to_csv(OUT / "check_ndvi_cloud_missing_by_season.csv", index=False, encoding="utf-8-sig")
    by_m.to_csv(OUT / "check_ndvi_cloud_missing_by_month.csv", encoding="utf-8-sig")
    print("\nCloud-driven missing (province x composite with <20% clear crop pixels):")
    print(cl.to_string(index=False))
    print(by_m.to_frame().T.to_string())


if __name__ == "__main__":
    main()
    

"""Build corrected copies of Hòa's TASK 2-4 tables (Hòa's originals are not modified).

Rules (same as audit_hoa_0312_provenance.csv / README section 1):
  R1 cold-day columns use daily Tmin, not the official mean-based 'rét hại' -> rename to *_tmin_lt13c_days / *_tmin_lt10c_days
  R2 soil pH / SOC / clay from an unshipped FAO lookup -> keep as *_fao_lookup_unsourced, add SoilGrids v2
     cropland 0-30 cm values (soil_ph_soilgrids, soil_soc_pct_soilgrids, soil_clay_pct_soilgrids).
     ML table: lookup columns dropped, SoilGrids only.
  R3 unsourced salinity / ECe / suitability / estuary text -> suffix _unsourced; dropped from ML table
  R4 modelled price / cost / pollution / profit columns (undocumented assumptions) -> suffix _est; dropped from ML table
  R5 hand-written disaster label -> kept, plus IBTrACS storm counts / wind and a per-year label check
  R6 VN 5% rice price gap-filled 1995-2009 with fixed ratio -> add global_rice_viet_5pct_is_imputed

Usage: python -I 06_build_corrected_hoa_tables.py <hoa_02_Data_dir> <collect_rr_data_dir> <out_dir>
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HOA, MINE, OUT = map(Path, sys.argv[1:4])
REGION = "Đồng bằng sông Hồng"
ML = "RRD_ML_Ready_Active_Seasons_B.csv"
TABLES = [
    "RRD_Master_Integrated_Yield_Env_Soil_Econ_1995_2024.csv",
    "RRD_Climate_Disaster_and_Weather_Extremes_1995_2024.csv",
    "RRD_Soil_Salinity_and_Usable_Land_0312.csv",
    "Vietnam_and_RRD_Rice_Price_Cost_Pollution_1995_2024.csv",
    "RRD_Seasonal_Long_Panel_B.csv",
    ML,
]
COLD = {"cold_snap_days_lt13c": "tmin_lt13c_days", "severe_cold_days_lt10c": "tmin_lt10c_days"}
SOIL_LOOKUP = ["soil_ph_topsoil_mean", "soil_ph_topsoil", "soil_organic_carbon_pct", "soil_clay_pct"]
UNSOURCED = ["soil_salinity_ece_dsm_mean", "soil_salinity_ece_dsm", "paddy_soil_suitability_index", "estuary_rivers",
             "salinity_1permil_max_km", "salinity_4permil_max_km", "peak_estuary_salinity_permil", "saline_risk_level"]
ESTIMATE = ["domestic_paddy_price_rrd_vnd_kg", "domestic_paddy_price_rrd_usd_ton", "domestic_paddy_price_vnd_kg",
            "rrd_monetary_cost_million_vnd_ha", "mrd_monetary_cost_million_vnd_ha", "monetary_cost_million_vnd_ha",
            "paddy_ghg_intensity_tco2e_ha", "shadow_carbon_price_usd_tco2e", "paddy_pollution_cost_usd_ha",
            "paddy_pollution_cost_million_vnd_ha", "pollution_cost_million_vnd_ha", "est_gross_revenue_million_vnd_ha",
            "est_unit_production_cost_vnd_kg", "est_farmer_net_profit_million_vnd_ha",
            "est_eco_adjusted_net_benefit_million_vnd_ha", "est_season_net_profit_million_vnd_ha",
            "prov_total_paddy_ghg_kton_co2e"]

log = []


def note(table, old, new, action, reason):
    log.append({"table": table, "column_original": old, "column_corrected": new, "action": action, "reason": reason})


def soilgrids_by_location():
    s = pd.read_csv(MINE / "silver/soil/province_soil_soilgrids_v2_wide.csv", encoding="utf-8-sig")
    s = s[s.region == "RRD"].copy()
    s["w"] = s["n_pixels_250m"] * s["cropland_share_pct"] / 100  # cropland pixels, for the region row
    cols = {"phh2o_0-30cm_cropland": "soil_ph_soilgrids", "soc_0-30cm_cropland": "soil_soc_pct_soilgrids",
            "clay_0-30cm_cropland": "soil_clay_pct_soilgrids"}
    out = s[["location"] + list(cols)].rename(columns=cols)
    out["soil_soc_pct_soilgrids"] = out["soil_soc_pct_soilgrids"] / 10  # g/kg -> %
    reg = {c: np.average(out[c], weights=s["w"]) for c in cols.values()}
    hatay = out[out.location == "Hà Nội"].assign(location="Hà Tây")  # same post-2008 GADM polygon
    out = pd.concat([out, hatay, pd.DataFrame([{"location": REGION, **reg}])], ignore_index=True)
    out[list(cols.values())] = out[list(cols.values())].round(3)
    return out


def storms():
    w = pd.read_csv(MINE / "silver/storm_exposure/rrd_storm_exposure_wide_1995_2024.csv", encoding="utf-8-sig")
    x = pd.read_csv(MINE / "silver/storm_exposure/crosscheck_ibtracs_vs_hoa_disaster_label.csv", encoding="utf-8-sig")
    ann = w[w.season_key == "ANNUAL"][["location", "year", "storm_count_100km", "storm_count_200km",
                                        "storm_max_wmo_wind_kt_200km"]]
    sea = w[w.season_key.isin(["DX", "MUA"])][["location", "year", "season_key", "storm_count_100km",
                                                "storm_count_200km", "storm_max_wmo_wind_kt_200km"]]
    chk = x[["year", "flag", "named_storm_closest_approach_km"]].rename(
        columns={"flag": "ibtracs_label_check", "named_storm_closest_approach_km": "ibtracs_named_storm_closest_km"})
    chk["ibtracs_label_check"] = chk["ibtracs_label_check"].fillna("").replace("", "consistent")
    return ann, sea, chk


def correct(name, df, sg, ann, sea, chk):
    is_ml = name == ML
    ren, drop = {}, []
    for c in df.columns:
        for k, v in COLD.items():
            if k in c:
                ren[c] = c.replace(k, v)
                note(name, c, ren[c], "rename", "counts days with daily MIN temp; official rét hại uses daily MEAN <= 13°C")
        if c in SOIL_LOOKUP:
            if is_ml:
                drop.append(c)
                note(name, c, "", "drop", "value from unshipped FAO lookup; replaced by SoilGrids")
            else:
                ren[c] = c + "_fao_lookup_unsourced"
                note(name, c, ren[c], "rename", "value from unshipped FAO lookup; SoilGrids added alongside")
        if c in UNSOURCED:
            if is_ml:
                drop.append(c)
                note(name, c, "", "drop", "no traceable source (VAWR / FAO lookup not in package)")
            else:
                ren[c] = c + "_unsourced"
                note(name, c, ren[c], "rename", "no traceable source (VAWR / FAO lookup not in package)")
        if c in ESTIMATE:
            if is_ml:
                drop.append(c)
                note(name, c, "", "drop", "modelled, one value per year for all provinces: acts only as a year marker")
            else:
                ren[c] = c + "_est"
                note(name, c, ren[c], "rename", "modelled with undocumented assumptions")
    df = df.drop(columns=drop).rename(columns=ren)

    # R2: add SoilGrids where the table carried soil values
    if any(c in SOIL_LOOKUP for c in ren) or any(c in SOIL_LOOKUP for c in drop):
        df = df.merge(sg, on="location", how="left")
        for c in sg.columns[1:]:
            note(name, "", c, "add", "SoilGrids v2, cropland-weighted 0-30 cm (modelled, documented, reproducible)")

    # R5: storm exposure from IBTrACS
    if "year" in df.columns and "location" in df.columns and name != "RRD_Soil_Salinity_and_Usable_Land_0312.csv":
        if "season_key" in df.columns:
            cols = ["storm_count_100km", "storm_count_200km"] + ([] if is_ml else ["storm_max_wmo_wind_kt_200km"])
            df = df.merge(sea[["location", "year", "season_key"] + cols], on=["location", "year", "season_key"],
                          how="left")
            if not is_ml:  # Hè Thu rows: structural (season does not exist in RRD)
                ht = df["season_key"] == "HT"
                df.loc[ht, cols] = np.nan
        else:
            cols = ["storm_count_100km", "storm_count_200km", "storm_max_wmo_wind_kt_200km"]
            df = df.merge(ann, on=["location", "year"], how="left")
        for c in cols:
            note(name, "", c, "add", "IBTrACS v04r01 storm exposure (season or annual), joins on location/year")
    if "major_climate_disaster_event" in df.columns:
        df = df.merge(chk, on="year", how="left")
        note(name, "", "ibtracs_label_check", "add",
             "per-year check of the hand-written disaster label against IBTrACS")
        note(name, "", "ibtracs_named_storm_closest_km", "add", "closest approach of storms named in the label")

    # R6: imputed VN 5% rice price
    if "global_rice_viet_5pct_fused_usd_ton" in df.columns:
        if "global_rice_viet_5pct_raw_wb_usd_ton" in df.columns:
            imp = df["global_rice_viet_5pct_raw_wb_usd_ton"].isna() & df["global_rice_viet_5pct_fused_usd_ton"].notna()
        else:
            imp = df["year"].between(1995, 2009) & df["global_rice_viet_5pct_fused_usd_ton"].notna()
        df["global_rice_viet_5pct_is_imputed"] = imp.astype(int)
        note(name, "", "global_rice_viet_5pct_is_imputed", "add",
             "1995-2009 filled with fixed ratio VN5%/Thai5% = 0.918")
    return df


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sg = soilgrids_by_location()
    ann, sea, chk = storms()
    for t in TABLES:
        df = pd.read_csv(HOA / t, encoding="utf-8-sig", low_memory=False)
        n0, c0 = df.shape
        out = correct(t, df, sg, ann, sea, chk)
        assert len(out) == n0, f"row count changed in {t}"
        f = OUT / t.replace(".csv", "_corrected.csv")
        out.to_csv(f, index=False, encoding="utf-8-sig")
        print(f"{t}: {n0} rows, {c0} -> {out.shape[1]} cols, NaN cells {int(out.isna().sum().sum())}")
    pd.DataFrame(log).to_csv(OUT / "corrections_log.csv", index=False, encoding="utf-8-sig")
    print(pd.DataFrame(log).groupby(["table", "action"]).size().unstack(fill_value=0))


if __name__ == "__main__":
    main()

"""Parse Vietnam Food Association (VFA) posts downloaded from the WordPress API.

Input : bronze/economic/vfa/raw_json/{gia_noi_dia,gia_xuat_khau,thong_ke}_pNN.json
Output: bronze/economic/vfa/parsed/
    vfa_domestic_price_weekly_long.csv  week_end, province, product_group, product, price_vnd_kg
    vfa_export_price_daily_long.csv     date, country, rice_type, price_low_usd_t, price_high_usd_t
    vfa_export_by_market_monthly.csv    month, market, qty_t, value_usd, share_pct
    vfa_parse_log.csv                   one line per post: parsed rows or reason skipped

Values are kept as published (no cleaning). Run: python3 07_parse_vfa.py
"""
import glob
import html
import json
import os
import re
import unicodedata

import pandas as pd
from bs4 import BeautifulSoup

ROOT = os.path.join(os.path.dirname(__file__), "..", "bronze", "economic", "vfa")
RAW = os.path.join(ROOT, "raw_json")
OUT = os.path.join(ROOT, "parsed")

PROVINCES = ["Tiền Giang", "Long An", "Đồng Tháp", "Cần Thơ", "An Giang", "Bạc Liêu", "Kiên Giang",
             "Sóc Trăng", "Vĩnh Long", "Trà Vinh", "Hậu Giang", "Bến Tre", "Cà Mau"]
SUMMARY_COLS = {"giá cao nhất": "ALL_max", "giá bq": "ALL_mean", "giá bình quân": "ALL_mean"}


def norm(s):
    s = unicodedata.normalize("NFC", html.unescape(s or ""))
    return re.sub(r"\s+", " ", s).strip()


def num(s):
    """'7.350' / '6,750' / '1.056' -> 7350.0 ; '–', '' -> None. Shares like '23,27%' handled separately."""
    s = norm(s).replace(" ", "")
    if not re.fullmatch(r"-?[\d.,]+", s) or not re.search(r"\d", s):
        return None
    return float(re.sub(r"[.,]", "", s))


def grid(table):
    """Expand rowspan/colspan into a rectangular list of rows of text."""
    rows, carry = [], {}
    for tr in table.find_all("tr"):
        row, col = [], 0
        cells = tr.find_all(["td", "th"])
        ci = 0
        while ci < len(cells) or col in carry:
            if col in carry:
                txt, left = carry[col]
                row.append(txt)
                carry[col] = (txt, left - 1) if left > 1 else None
                if carry[col] is None:
                    del carry[col]
                col += 1
                continue
            c = cells[ci]; ci += 1
            txt = norm(c.get_text(" "))
            cs = int(c.get("colspan", 1) or 1); rs = int(c.get("rowspan", 1) or 1)
            for _ in range(cs):
                row.append(txt)
                if rs > 1:
                    carry[col] = (txt, rs - 1)
                col += 1
        rows.append(row)
    return rows


def load(prefix):
    posts = []
    for f in sorted(glob.glob(os.path.join(RAW, f"{prefix}_p*.json"))):
        posts += json.load(open(f, encoding="utf-8"))
    return posts


def title_dates(title):
    return re.findall(r"(\d{1,2})/(\d{1,2})/(\d{4})", title)


log = []


def parse_domestic(p):
    title = norm(p["title"]["rendered"])
    soup = BeautifulSoup(p["content"]["rendered"], "lxml")
    t = soup.find("table")
    if t is None:
        log.append((p["link"], "domestic", 0, "no table")); return []
    d = title_dates(title)
    if len(d) >= 2:
        dd, mm, yy = d[-1]; week_end = f"{yy}-{int(mm):02d}-{int(dd):02d}"
    else:
        week_end = p["date"][:10]
    g = grid(t)
    # province header row: the row containing the most province names
    best, hi = None, -1
    for i, r in enumerate(g):
        n = sum(any(pv.lower() in c.lower() for pv in PROVINCES) for c in r)
        if n > (best or 0):
            best, hi = n, i
    if hi < 0:
        log.append((p["link"], "domestic", 0, "no province header")); return []
    head = g[hi]
    colmap = {}  # col index -> province (first column of each province block = current week)
    seen = set()
    for j, c in enumerate(head):
        lc = c.lower()
        pv = next((pv for pv in PROVINCES if pv.lower() in lc), None)
        key = pv or next((v for k, v in SUMMARY_COLS.items() if k in lc), None)
        if key and key not in seen:
            colmap[j] = key; seen.add(key)
        elif key in ("ALL_max", "ALL_mean") and key in seen:
            pass
    # summary columns may be single-width; ensure both captured even if repeated label
    for j, c in enumerate(head):
        k = next((v for kk, v in SUMMARY_COLS.items() if kk in c.lower()), None)
        if k and j not in colmap and k not in colmap.values():
            colmap[j] = k
    # Header colspans are sometimes wrong (e.g. 21/05/2026). The date sub-header row is reliable:
    # value columns are the date cells (current-week date when two dates per province), provinces in header order,
    # summary columns are the last columns of the table.
    provs = list(dict.fromkeys(v for v in colmap.values() if not v.startswith("ALL_")))
    summ = list(dict.fromkeys(v for v in colmap.values() if v.startswith("ALL_")))
    for r in g[hi + 1:hi + 4]:
        dates = [j for j, c in enumerate(r) if re.fullmatch(r"\d{1,2}/\d{1,2}", c)]
        if not dates:
            continue
        end = week_end[8:10].lstrip("0") + "/" + week_end[5:7].lstrip("0")
        cur = [j for j in dates if "/".join(x.lstrip("0") for x in r[j].split("/")) == end]
        cols = cur if len(cur) == len(provs) else dates if len(dates) == len(provs) else None
        if cols:
            ncol = len(r)
            colmap = dict(zip(cols, provs))
            colmap.update({ncol - len(summ) + i: s for i, s in enumerate(summ)})
        break
    out, group = [], None
    for r in g[hi + 1:]:
        if r and r[0] and all(num(c) is None for c in r[1:]) and len(set(c for c in r if c)) == 1:
            group = r[0]  # full-width group row, e.g. "Lúa Tươi Tại Ruộng"
            continue
        labels = [c for j, c in enumerate(r) if j < min(colmap) and c]
        if not labels or all(re.fullmatch(r"[\d/ +–\-]*", c) for c in labels):
            continue  # date sub-header rows
        product = labels[-1]
        group = labels[0] if len(labels) > 1 else group
        for j, pv in colmap.items():
            if j < len(r):
                v = num(r[j])
                if v is not None:
                    out.append(dict(week_end=week_end, province=pv, product_group=group, product=product,
                                    price_vnd_kg=v, title=title, link=p["link"]))
    log.append((p["link"], "domestic", len(out), "" if out else "table parsed, no values"))
    return out


def parse_export(p):
    title = norm(p["title"]["rendered"])
    t = BeautifulSoup(p["content"]["rendered"], "lxml").find("table")
    if t is None:
        log.append((p["link"], "export", 0, "no table")); return []
    d = title_dates(title)
    date = f"{d[-1][2]}-{int(d[-1][1]):02d}-{int(d[-1][0]):02d}" if d else p["date"][:10]
    out, country = [], None
    for r in grid(t):
        vals = [num(c) for c in r]
        texts = [c for c, v in zip(r, vals) if v is None and c and "nguồn" not in c.lower()]
        nums = [v for v in vals if v is not None]
        if len(nums) < 2 or not texts:
            continue
        if len(texts) >= 2:
            country, rtype = texts[0], texts[1]
        else:
            rtype = texts[0]
        out.append(dict(date=date, country=country, rice_type=rtype, price_low_usd_t=nums[0],
                        price_high_usd_t=nums[1], link=p["link"]))
    log.append((p["link"], "export", len(out), "" if out else "table parsed, no values"))
    return out


def parse_market(p):
    title = norm(p["title"]["rendered"])
    t = BeautifulSoup(p["content"]["rendered"], "lxml").find("table")
    m = re.search(r"tháng (\d{1,2})/(\d{4})", title, re.I)
    if t is None or not m:
        log.append((p["link"], "market", 0, "no table" if t is None else "no month in title")); return []
    month = f"{m.group(2)}-{int(m.group(1)):02d}"
    out = []
    for r in grid(t):
        if len(r) < 3 or "thị trường" in r[0].lower():
            continue
        qty, val = num(r[1]), num(r[2])
        share = None
        if len(r) > 3:
            s = norm(r[3]).replace("%", "").replace(".", "").replace(",", ".")
            share = float(s) if re.fullmatch(r"[\d.]+", s) else None
        if qty is None and val is None:
            continue
        out.append(dict(month=month, market=r[0], qty_t=qty, value_usd=val, share_pct=share, link=p["link"]))
    log.append((p["link"], "market", len(out), "" if out else "table parsed, no values"))
    return out


def parse_annual_1989_2017(posts):
    """Post 'Xuất khẩu gạo Việt Nam giai đoạn 1989 – 2017': year, million t, million USD FOB."""
    out = []
    for p in posts:
        if "1989" not in p["slug"] or "giai-doan" not in p["slug"]:
            continue
        cells = [norm(c.get_text(" ")) for c in BeautifulSoup(p["content"]["rendered"], "lxml").find_all("td")]
        for i, c in enumerate(cells[:-2]):
            if re.fullmatch(r"(19|20)\d\d", c):
                q = cells[i + 1].replace(",", ""); v = cells[i + 2].replace(",", "")
                if re.fullmatch(r"[\d.]+", q) and re.fullmatch(r"[\d.]+", v):
                    out.append(dict(year=int(c), export_qty_mt=float(q), export_fob_musd=float(v), link=p["link"]))
        log.append((p["link"], "annual_1989_2017", len(out), ""))
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    dom = [x for p in load("gia_noi_dia") for x in parse_domestic(p)]
    exp = [x for p in load("gia_xuat_khau") for x in parse_export(p)]
    tk = load("thong_ke")
    mkt = [x for p in tk for x in parse_market(p)]
    ann = parse_annual_1989_2017(tk)
    for name, rows in [("vfa_domestic_price_weekly_long", dom), ("vfa_export_price_daily_long", exp),
                       ("vfa_export_by_market_monthly", mkt), ("vfa_export_annual_1989_2017", ann)]:
        df = pd.DataFrame(rows).drop_duplicates()
        df.to_csv(os.path.join(OUT, name + ".csv"), index=False, encoding="utf-8-sig")
        print(name, df.shape)
    pd.DataFrame(log, columns=["link", "kind", "rows", "note"]).to_csv(
        os.path.join(OUT, "vfa_parse_log.csv"), index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()

"""Build the Silver economic tables from Bronze sources.

Bronze inputs
  collect_rr_data/bronze/economic/  faostat/, usda_psd/, wfp/, fao_fpma/, gsopxweb/*.px, vfa/parsed/
  team_materials/TASK_2-4/02_Data/Raw_Data_CSV_De_Xem/  (Hoa's raw GSO V09/V11 CSVs, WB Pink Sheet, WDI, CMO monthly)

Silver outputs (collect_rr_data/silver/economic/)
  econ_national_year_long_mediated_schema.csv / econ_national_year_wide.csv
  econ_province_year_long_mediated_schema.csv / econ_province_year_wide.csv
  econ_month_long.csv
  econ_mekong_paddy_rice_price_weekly.csv
  econ_export_price_daily.csv
  econ_export_by_market_monthly.csv
  check_economic_silver.csv, README_economic_silver.md (README written by hand)

Rules
  * One indicator per source: series from different sources are never merged here (Gold chooses).
  * Indicator names carry product + price type + currency (paddy_farmgate_vnd_kg, rice5_fob_usd_t ...).
  * missing_reason codes follow the Gold standard: structural / admin_change / not_collected / suspect.
  * data_status: final / preliminary (GSO "So bo") / estimate (GSO "Uoc tinh").
"""
import json
import os
import re
import unicodedata
import zipfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CR = os.path.dirname(HERE)
BR = os.path.join(CR, "bronze", "economic")
OUT = os.path.join(CR, "silver", "economic")
HOA = os.path.join(CR, "..", "team_materials", "TASK_2-4", "02_Data", "Raw_Data_CSV_De_Xem")
HOA_GSO = os.path.join(HOA, "03_GSO_GiaCa_XuatNhapKhau_ThienTai_MoiTruong_CSV")
HOA_WB = os.path.join(HOA, "06_WorldBank_va_Sentinel5P_Gia_PhatThai_CSV")
Y0, Y1 = 1995, 2026

LONG_COLS = ["province_name", "region", "year", "period_grain", "season", "month", "indicator", "value", "unit",
             "source_dataset", "missing_reason", "is_imputed", "data_status", "note"]
NATIONAL, WORLD = "Cả nước", "Thế giới"

checks = []


def check(name, ok, detail):
    """ok=True/False -> pass/fail; ok=None -> info (comparison reported, no pass/fail rule)."""
    st = "info" if ok is None else "pass" if ok else "fail"
    if any(c["check"] == name for c in checks):
        return
    checks.append(dict(check=name, status=st, detail=detail))
    print(st.upper() + " " + name + " | " + str(detail))


def rec(**kw):
    r = dict(province_name=NATIONAL, region="VN", year=None, period_grain="annual", season="", month="",
             indicator=None, value=np.nan, unit="", source_dataset="", missing_reason="", is_imputed=0,
             data_status="final", note="")
    r.update(kw)
    if pd.isna(r["value"]) and not r["missing_reason"]:
        r["missing_reason"] = "not_collected"
    return r


def series_recs(s, indicator, unit, source, region="VN", prov=NATIONAL, note="", status=None):
    out = []
    for y, v in s.items():
        if y is None or pd.isna(y) or not (Y0 <= int(y) <= Y1) or pd.isna(v):
            continue
        out.append(rec(province_name=prov, region=region, year=int(y), indicator=indicator, value=float(v),
                       unit=unit, source_dataset=source, note=note,
                       data_status=(status.get(int(y), "final") if status else "final")))
    return out


def gso_year(label):
    """'2015.0' -> (2015,'final'); 'Sơ bộ 2024' / 'So b? 2024' -> (2024,'preliminary'); 'Ước tính 2025' -> estimate."""
    s = str(label)
    m = re.search(r"(19|20)\d\d", s)
    if not m:
        return None, None
    y = int(m.group(0))
    low = strip(s)
    st = "preliminary" if ("so b" in low) else "estimate" if ("uoc tinh" in low or "c tinh" in low) else "final"
    return y, st


def strip(s):
    s = unicodedata.normalize("NFD", str(s)).translate(str.maketrans({"Đ": "D", "đ": "d", "Ð": "D", "ð": "d"}))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s).strip().lower()


# ----------------------------------------------------------------------------------------------- provinces
RRD = sorted(pd.read_csv(os.path.join(CR, "silver", "ndvi", "rrd_ndvi_season_wide.csv")).location.unique())
MRD = sorted(pd.read_csv(os.path.join(CR, "silver", "ndvi", "mrd_ndvi_season_wide.csv")).location.unique())
CANON = {p: "RRD" for p in RRD + ["Hà Tây"]}
CANON.update({p: "MRD" for p in MRD})
CANON.update({"Đồng bằng sông Hồng": "RRD_region", "Đồng bằng sông Cửu Long": "MRD_region", NATIONAL: "VN"})


def match_province(label):
    """GSO PX labels lost letters ('?') or accents ('Vinh Phúc'). Compare accent-stripped, '?' = any one char."""
    lab = strip(label)
    if re.fullmatch(r"(c. nu.c|t.ng s.)", lab):
        return NATIONAL
    pat = re.compile("^" + re.escape(lab).replace(r"\?", ".") + "$")
    hits = [p for p in CANON if pat.match(strip(p))]
    return hits[0] if len(hits) == 1 else (None if not hits else "AMBIGUOUS:" + "|".join(hits))


# ----------------------------------------------------------------------------------------------- PX reader
def read_px(path):
    t = open(path, "rb").read().decode("iso-8859-15")  # declared CODEPAGE; letters outside it are "?"
    meta, data = t.split("DATA=", 1)
    meta = re.sub(r'"\s*\r?\n\s*"', "", meta)  # join continued strings
    kv = {}
    for m in re.finditer(r'([A-Z\-]+)(\("[^"]*"\))?=(.*?);\s*(?:\r?\n|$)', meta, re.S):
        kv[m.group(1) + (m.group(2) or "")] = m.group(3)
    q = lambda s: re.findall(r'"([^"]*)"', s)
    dims = q(kv["STUB"]) + q(kv.get("HEADING", ""))
    vals = {d: q(kv[f'VALUES("{d}")']) for d in dims}
    toks = [x for x in re.findall(r'"[^"]*"|[^\s;"]+', data.replace("\x00", " ")) if x.strip()]
    n = int(np.prod([len(vals[d]) for d in dims]))
    assert len(toks) == n, f"{path}: {len(toks)} values vs {n} cells"
    idx = pd.MultiIndex.from_product([vals[d] for d in dims], names=dims)
    df = pd.DataFrame({"raw": toks}, index=idx).reset_index()
    df["value"] = pd.to_numeric(df.raw, errors="coerce")
    df["missing_reason"] = np.where(df.value.notna(), "",
                                    np.where(df.raw.str.strip('"') == "-", "structural", "not_collected"))
    return kv, dims, df


# ----------------------------------------------------------------------------------------------- A. national annual
def national_annual():
    R = []
    # FAOSTAT producer prices (paddy, farm gate)
    p = pd.read_csv(zipfile.ZipFile(os.path.join(BR, "faostat", "Prices_E_Asia.zip")).open("Prices_E_Asia_NOFLAG.csv"),
                    encoding="latin1")
    v = p[(p["Area Code (M49)"].astype(str).str.contains("704")) & (p.Item == "Rice")]
    yc = [c for c in p.columns if re.fullmatch(r"Y\d{4}", c)]
    row = lambda el, mo="Annual value": v[(v.Element == el) & (v.Months == mo)][yc].iloc[0].rename(lambda c: int(c[1:]))
    fao_vnd = row("Producer Price (LCU/tonne)") / 1000
    R += series_recs(fao_vnd, "paddy_farmgate_vnd_kg", "VND/kg", "faostat_pp")
    R += series_recs(row("Producer Price (USD/tonne)"), "paddy_farmgate_usd_t", "USD/t", "faostat_pp")
    R += series_recs(row("Producer Price Index (2014-2016 = 100)"), "paddy_producer_price_index_2014_2016",
                     "index (2014-2016=100)", "faostat_pp")
    # FAOSTAT trade
    t = pd.read_csv(zipfile.ZipFile(os.path.join(BR, "faostat", "Trade_CropsLivestock_E_Asia.zip")).open(
        "Trade_CropsLivestock_E_Asia_NOFLAG.csv"), encoding="latin1")
    t = t[t["Area Code (M49)"].astype(str).str.contains("704")]
    yc = [c for c in t.columns if re.fullmatch(r"Y\d{4}", c)]
    tr = lambda it, el: t[(t.Item == it) & (t.Element == el)][yc].iloc[0].rename(lambda c: int(c[1:]))
    R += series_recs(tr("Rice, milled", "Export quantity") / 1000, "rice_milled_export_qty_kt_faostat", "thousand t", "faostat_tcl")
    R += series_recs(tr("Rice, milled", "Export value") / 1000, "rice_milled_export_value_musd_faostat", "million USD", "faostat_tcl")
    for r in R:
        if r["indicator"].startswith("rice_milled_export") and r["year"] >= 2012:
            r["note"] = "from 2012 excludes broken and husked rice (separate FAOSTAT items); use *_milled_eq for totals"
    R += series_recs(tr("Rice, paddy (rice milled equivalent)", "Export quantity") / 1000,
                     "rice_export_qty_kt_milled_eq_faostat", "thousand t (milled equivalent, all rice items)", "faostat_tcl")
    R += series_recs(tr("Rice, paddy (rice milled equivalent)", "Export value") / 1000,
                     "rice_export_value_musd_milled_eq_faostat", "million USD", "faostat_tcl")
    R += series_recs(tr("Rice, paddy (rice milled equivalent)", "Import quantity") / 1000,
                     "rice_import_qty_kt_milled_eq_faostat", "thousand t (milled equivalent)", "faostat_tcl")
    R += series_recs(tr("Rice, paddy (rice milled equivalent)", "Import value") / 1000,
                     "rice_import_value_musd_faostat", "million USD", "faostat_tcl")

    # GSO raw CSVs (Hoa's download): exports, fertilizer imports, price indices
    def gso(file, key_col_val, value_unit, indicator, unit, source):
        d = pd.read_csv(os.path.join(HOA_GSO, file))
        c = d.columns
        d = d[d[c[0]].str.strip() == key_col_val]
        out = []
        for _, r in d.iterrows():
            y, st = gso_year(r[c[1]])
            if y is None or pd.isna(r[c[2]]):
                continue
            out.append(rec(year=y, indicator=indicator, value=float(r[c[2]]), unit=unit, source_dataset=source,
                           data_status=st))
        assert out, (file, key_col_val)
        return out

    exp_q = gso("V09_07_Xuat_khau_Gao_va_Hang_hoa_chu_yeu_1995_2024.csv", "Gạo (Nghìn tấn)", None,
                "rice_export_qty_kt_gso", "thousand t", "gso_v09_07")
    for r in exp_q:  # 2016 equals 2015 exactly in source (FAOSTAT 4.49 Mt, VFA 4.89 Mt) -> suspect, keep value
        if r["year"] == 2016:
            r["missing_reason"] = "suspect"
            r["note"] = "identical to 2015 (6582.2) in GSO source; FAOSTAT 4489 kt, VFA 4890 kt"
    R += exp_q
    R += gso("V09_07_Xuat_khau_Gao_va_Hang_hoa_chu_yeu_1995_2024.csv", "Gạo (Triệu đô la Mỹ)", None,
             "rice_export_value_musd_gso", "million USD", "gso_v09_07")
    R += gso("V09_13_Nhap_khau_Phan_bon_Ure_DAP_NPK_Kali_1995_2024.csv", "Phân bón (Nghìn tấn)", None,
             "fertilizer_import_qty_kt_gso", "thousand t", "gso_v09_13")
    R += gso("V09_13_Nhap_khau_Phan_bon_Ure_DAP_NPK_Kali_1995_2024.csv", "Phân bón (Triệu đô la Mỹ)", None,
             "fertilizer_import_value_musd_gso", "million USD", "gso_v09_13")
    R += gso("V09_13_Nhap_khau_Phan_bon_Ure_DAP_NPK_Kali_1995_2024.csv", "Phân urê (Nghìn tấn)", None,
             "urea_import_qty_kt_gso", "thousand t", "gso_v09_13")
    R += gso("V11_14_Chi_so_gia_tieu_dung_CPI_Luong_thuc_2000_2024.csv", "Chỉ số giá tiêu dùng", None,
             "cpi_prev_year_100", "index (previous year=100)", "gso_v11_cpi")
    R += gso("V11_14_Chi_so_gia_tieu_dung_CPI_Luong_thuc_2000_2024.csv", "Lương thực", None,
             "cpi_food_grains_prev_year_100", "index (previous year=100)", "gso_v11_cpi")
    R += gso("V11_24_Chi_so_gia_vat_tu_nguyen_nhien_lieu_san_xuat_NN.csv",
             "Sử dụng cho sản xuất nông, lâm nghiệp và thủy sản", None,
             "agri_input_price_index_prev_year_100", "index (previous year=100)", "gso_v11_input_price")
    R += gso("V11_26_Chi_so_gia_san_xuat_nong_nghiep_PPI_nam_truoc_100.csv", "Sản phẩm từ cây hàng năm", None,
             "annual_crop_ppi_prev_year_100", "index (previous year=100)", "gso_v11_ppi")
    R += gso("V11_27_Chi_so_gia_san_xuat_nong_nghiep_PPI_goc_2010_100.csv", "Sản phẩm từ cây hàng năm", None,
             "annual_crop_ppi_2010_100", "index (2010=100)", "gso_v11_ppi")
    R += gso("V11_32_Chi_so_gia_xuat_khau_Gao_USD_nam_truoc_100.csv", "Gạo", None,
             "rice_export_price_index_usd_prev_year_100", "index (previous year=100)", "gso_v11_export_price")

    # GSO PX V06.03 (national): output value per ha of cropland
    kv, dims, df = read_px(os.path.join(BR, "gsopxweb", "V06.03.px"))
    meas, yr, land = dims
    d = df[df[land].map(strip).str.contains("trong trot") & df[meas].map(strip).str.startswith("gia tr")]
    for _, r in d.iterrows():
        y, st = gso_year(r[yr])
        R.append(rec(year=y, indicator="cropland_output_value_per_ha_mvnd", value=r.value, unit="million VND/ha",
                     source_dataset="gso_pxweb_v06_03", missing_reason=r.missing_reason, data_status=st))

    # VFA annual exports 1989-2017
    a = pd.read_csv(os.path.join(BR, "vfa", "parsed", "vfa_export_annual_1989_2017.csv")).set_index("year")
    R += series_recs(a.export_qty_mt * 1000, "rice_export_qty_kt_vfa", "thousand t", "vfa_annual_1989_2017")
    R += series_recs(a.export_fob_musd, "rice_export_fob_value_musd_vfa", "million USD (FOB)", "vfa_annual_1989_2017")

    # USDA PSD (marketing year)
    z = zipfile.ZipFile(os.path.join(BR, "usda_psd", "psd_grains_pulses_csv.zip"))
    u = pd.read_csv(z.open(z.namelist()[0]))
    u = u[(u.Country_Code == "VM") & (u.Commodity_Description == "Rice, Milled")]
    check("usda one row per (year, attribute)", not u.duplicated(["Market_Year", "Attribute_Description"]).any(), len(u))
    for attr, ind in [("Production", "usda_rice_milled_production_kt"), ("Domestic Consumption", "usda_rice_consumption_kt"),
                      ("Exports", "usda_rice_exports_kt"), ("Imports", "usda_rice_imports_kt"),
                      ("Ending Stocks", "usda_rice_ending_stocks_kt")]:
        s = u[u.Attribute_Description == attr].set_index("Market_Year").Value
        last = int(u.Market_Year.max())
        R += series_recs(s, ind, "thousand t (milled)", "usda_psd",
                         note="USDA marketing year (MY 2023 = 2023/24)", status={last - 1: "estimate", last: "estimate"})

    # World Bank Pink Sheet (annual, Hoa raw CSV) -> world prices
    pk = pd.read_csv(os.path.join(HOA_WB, "WorldBank_PinkSheet_Gia_Gao_PhanBon_DauTho_1980_2025.csv"))
    pk = pk.set_index("Year").apply(pd.to_numeric, errors="coerce")
    for col, ind, unit in [("Rice, Thai 5%", "rice5_thai_fob_usd_t", "USD/t"), ("Rice, Thai 25%", "rice25_thai_fob_usd_t", "USD/t"),
                           ("Rice, Thai A.1", "rice_thai_a1_broken_fob_usd_t", "USD/t"),
                           ("Rice, Viet Namese 5%", "rice5_viet_fob_usd_t", "USD/t"),
                           ("Urea", "urea_world_usd_t", "USD/t"), ("DAP", "dap_world_usd_t", "USD/t"),
                           ("Potassium chloride", "potash_world_usd_t", "USD/t"),
                           ("Crude oil, average", "crude_oil_world_usd_bbl", "USD/bbl")]:
        R += series_recs(pk[col], ind, unit, "worldbank_pinksheet_annual", region="WORLD", prov=WORLD)

    # WDI (Hoa raw CSV)
    w = pd.read_csv(os.path.join(HOA_WB, "WorldBank_WDI_DatCanhTac_PhanBon_PhatThai_CH4_N2O_VN_1995_2024.csv")).set_index("year")
    for col, ind, unit in [("vnd_per_usd_rate", "vnd_per_usd", "VND/USD"), ("vn_cpi_2010_100", "cpi_2010_100", "index (2010=100)"),
                           ("vn_inflation_pct", "inflation_pct", "%"), ("agri_gdp_share_pct", "agri_gdp_share_pct", "% of GDP")]:
        R += series_recs(w[col], ind, unit, "worldbank_wdi")

    # derived: real paddy price (2010 VND)
    real = (fao_vnd / w.vn_cpi_2010_100 * 100).dropna()
    R += series_recs(real, "paddy_farmgate_real_vnd_kg_2010", "VND/kg (2010 prices)", "derived:faostat_pp/worldbank_wdi_cpi",
                     note="paddy_farmgate_vnd_kg / cpi_2010_100 * 100")
    df = pd.DataFrame(R)[LONG_COLS]
    return df, fao_vnd


# ----------------------------------------------------------------------------------------------- B. province annual
PX_TABLES = {
    "V03.12": ("grdp_per_capita_mvnd", "million VND/person/year"),
    "V03.10": ("grdp_growth_index_prev_year_100", "index (previous year=100), 2010 constant prices"),
    "V14.36": ("income_per_worker_month_kvnd", "thousand VND/worker/month"),
    "V14.47": ("poverty_rate_pct", "% of households"),
    "V02.58": ("labour_productivity_mvnd_per_worker", "million VND/worker/year"),
}
INCOME_SRC = [(r"^t.ng s.$", "total"), (r"luong", "wage_salary"), (r"phi n.ng", "non_agri"),
              (r"^thu t. n.ng", "agri_forestry_fishery"), (r"thu kh.c$", "other")]


def poverty_standard(y):
    if y <= 2008:
        return "income-based standard 2006-2010"
    if y <= 2016:
        return "income-based standard 2011-2015 (CPI-updated; PX note)"
    return "multidimensional standard (inferred from GSO practice; not stated in PX note)"


def province_annual():
    R = []
    for code in list(PX_TABLES) + ["V14.28"]:
        kv, dims, df = read_px(os.path.join(BR, "gsopxweb", f"{code}.px"))
        pdim = dims[0]
        ydim = next(d for d in dims if strip(d).startswith("nam"))
        labels = df[pdim].unique()
        mapped = {l: match_province(l) for l in labels}
        amb = [l for l, m in mapped.items() if m and m.startswith("AMBIGUOUS")]
        need = [p for p in CANON if (p != "Hà Tây" or code == "V14.47") and (p != NATIONAL or code not in ("V03.12", "V03.10"))]
        got = set(m for m in mapped.values() if m and not m.startswith("AMBIGUOUS"))
        check(f"{code} provinces matched", not amb and set(need) <= got,
              f"ambiguous={amb} missing={sorted(set(need) - got)}")
        df["province_name"] = df[pdim].map(mapped)
        df = df[df.province_name.isin(CANON)]
        src = "gso_pxweb_" + code.lower().replace(".", "_")
        for _, r in df.iterrows():
            y, st = gso_year(r[ydim])
            if code == "V14.28":
                sdim = dims[2]
                key = next(v for k, v in INCOME_SRC if re.search(k, strip(r[sdim])))
                ind, unit = f"income_per_capita_month_kvnd_{key}", "thousand VND/person/month"
            else:
                ind, unit = PX_TABLES[code]
            mr = r.missing_reason
            note = ""
            if r.province_name == "Hà Tây" and y >= 2008 and pd.isna(r.value):  # merged into Hà Nội 08/2008 (PX note)
                mr = "admin_change"
            if code == "V14.47":
                note = poverty_standard(y)
            R.append(rec(province_name=r.province_name, region=CANON[r.province_name], year=y, indicator=ind,
                         value=r.value, unit=unit, source_dataset=src, missing_reason=mr, data_status=st, note=note))
    df = pd.DataFrame(R)[LONG_COLS]
    # identity check V14.28: 4 sources sum to total
    w = df[df.indicator.str.startswith("income_per_capita")].pivot_table(index=["province_name", "year"], columns="indicator",
                                                                          values="value")
    parts = w[[c for c in w.columns if not c.endswith("_total")]].sum(axis=1, min_count=4)
    diff = (parts - w["income_per_capita_month_kvnd_total"]).abs()
    check("V14.28 sources sum to total (flattening order)", (diff.dropna() <= 2).mean() > 0.98,
          f"max abs diff {diff.max():.1f}, share within 2 kVND {(diff.dropna() <= 2).mean():.3f}")
    return df


# ----------------------------------------------------------------------------------------------- C. monthly
MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August",
                                      "September", "October", "November", "December"], 1)}


def mrec(month, geo, region, ind, val, unit, src, note=""):
    return dict(month=month, year=int(month[:4]), geography=geo, region=region, indicator=ind, value=float(val), unit=unit,
                source_dataset=src, note=note)


def monthly():
    R = []
    # FAOSTAT monthly producer price
    p = pd.read_csv(zipfile.ZipFile(os.path.join(BR, "faostat", "Prices_E_Asia.zip")).open("Prices_E_Asia_NOFLAG.csv"),
                    encoding="latin1")
    v = p[(p["Area Code (M49)"].astype(str).str.contains("704")) & (p.Item == "Rice") &
          (p.Element == "Producer Price (LCU/tonne)") & p.Months.isin(MONTHS)]
    for _, r in v.iterrows():
        for c in [c for c in p.columns if re.fullmatch(r"Y\d{4}", c)]:
            if pd.notna(r[c]):
                R.append(mrec(f"{c[1:]}-{MONTHS[r.Months]:02d}", NATIONAL, "VN", "paddy_farmgate_vnd_kg", r[c] / 1000,
                              "VND/kg", "faostat_pp_monthly"))
    # World Bank CMO monthly
    cmo = pd.read_excel(os.path.join(HOA, "_File_Goc_Parquet_JSON_GeoJSON", "CMO-Historical-Data-Monthly.xlsx"),
                        "Monthly Prices", header=4).rename(columns={"Unnamed: 0": "m"}).iloc[1:]
    cmo.columns = [str(c).strip() for c in cmo.columns]
    for col, ind, unit in [("Rice, Thai 5%", "rice5_thai_fob_usd_t", "USD/t"), ("Rice, Thai 25%", "rice25_thai_fob_usd_t", "USD/t"),
                           ("Rice, Viet Namese 5%", "rice5_viet_fob_usd_t", "USD/t"), ("Urea", "urea_world_usd_t", "USD/t"),
                           ("DAP", "dap_world_usd_t", "USD/t"), ("Potassium chloride **", "potash_world_usd_t", "USD/t"),
                           ("Crude oil, average", "crude_oil_world_usd_bbl", "USD/bbl")]:
        for _, r in cmo.iterrows():
            val = pd.to_numeric(r[col], errors="coerce")
            mm = re.fullmatch(r"(\d{4})M(\d{2})", str(r.m))
            if mm and pd.notna(val) and int(mm.group(1)) >= Y0:
                R.append(mrec(f"{mm.group(1)}-{mm.group(2)}", WORLD, "WORLD", ind, val, unit, "worldbank_cmo_monthly"))
    # FAO FPMA (Mekong wholesale)
    meta = {x["uuid"]: x for x in json.load(open(os.path.join(BR, "fao_fpma", "fpma_series_list.json")))["results"]
            if x["iso3_country_code"] == "VNM"}
    fp = json.load(open(os.path.join(BR, "fao_fpma", "fpma_vnm_prices.json")))["results"]
    prov_fix = {"Dong Thap": "Đồng Tháp", "An Giang": "An Giang", "Bac Lieu": "Bạc Liêu"}
    for s in fp:
        m = meta[s["uuid"]]
        pct = re.search(r"(\d+)%", m["commodity_name"]).group(1)
        for dp in s["datapoints"]:
            if dp["periodicity"] == "monthly":
                R.append(mrec(dp["date"][:7], prov_fix[m["market_name"]], "MRD", f"rice{pct}_wholesale_vnd_kg",
                              dp["price_value"], "VND/kg", "fao_fpma", note=f"original source: {m['source_name']}"))
    # VFA domestic -> monthly mean of weekly (farm-gate paddy only); VFA export daily -> monthly mean
    wk = weekly_mekong()
    f = wk[wk.product_code.isin(["paddy_farmgate_ordinary", "paddy_farmgate_long_grain"])].copy()
    f["month"] = f.week_end.str[:7]
    g = f.groupby(["month", "province_name", "product_code"]).price_vnd_kg.mean().reset_index()
    for _, r in g.iterrows():
        R.append(mrec(r.month, r.province_name, "MRD", r.product_code + "_vnd_kg", r.price_vnd_kg, "VND/kg",
                      "vfa_domestic_weekly", note="monthly mean of weekly quotes"))
    ex = export_daily()
    e = ex[ex.rice_type_code == "5pct"].copy()
    e["month"] = e.date.str[:7]
    g = e.groupby(["month", "country"]).price_mid_usd_t.mean().reset_index()
    for _, r in g.iterrows():
        R.append(mrec(r.month, r.country, "WORLD", "rice5_fob_usd_t", r.price_mid_usd_t, "USD/t (FOB, mid of low/high)",
                      "vfa_oryza_export_daily", note="monthly mean of daily quotes"))
    mk = by_market()
    tot = mk[mk.is_total]
    for _, r in tot.iterrows():
        R.append(mrec(r.month, NATIONAL, "VN", "rice_export_qty_t_vfa", r.qty_t, "t", "vfa_export_by_market"))
        R.append(mrec(r.month, NATIONAL, "VN", "rice_export_value_usd_vfa", r.value_usd, "USD", "vfa_export_by_market"))
    df = pd.DataFrame(R)
    dup = df.duplicated(["month", "geography", "indicator", "source_dataset"])
    check("monthly: no duplicate key", not dup.any(), int(dup.sum()))
    return df.sort_values(["indicator", "geography", "month"])


PRODUCT = {("luatuoitairuong", "hat dai"): "paddy_farmgate_long_grain", ("luatuoitairuong", "lua thuong"): "paddy_farmgate_ordinary",
           ("luakho/uottaikho", "hat dai"): "paddy_warehouse_long_grain", ("luakho/uottaikho", "lua thuong"): "paddy_warehouse_ordinary",
           ("gaonguyenlieu", "lut loai 1"): "brown_rice_grade1", ("gaonguyenlieu", "lut loai 2"): "brown_rice_grade2",
           ("gaonguyenlieu", "xat trang loai 1"): "milled_rice_grade1", ("gaonguyenlieu", "xat trang loai 2"): "milled_rice_grade2",
           ("phupham", "tam 1/2"): "broken_rice_1_2", ("phupham", "tam 2/3"): "broken_rice_2_3", ("phupham", "tam 3/4"): "broken_rice_3_4",
           ("phupham", "cam xat"): "bran_milling", ("phupham", "cam lau"): "bran_polishing"}


def weekly_mekong():
    d = pd.read_csv(os.path.join(BR, "vfa", "parsed", "vfa_domestic_price_weekly_long.csv"))
    g = d.product_group.map(lambda s: strip(s).replace(" ", ""))
    p = d["product"].map(strip)

    def code(gi, pi):
        if gi.startswith("gaotpxk"):
            m = re.fullmatch(r"(\d+)%", pi)
            return f"export_grade_rice_{m.group(1)}pct_broken" if m else None
        return PRODUCT.get((gi, pi))
    d["product_code"] = [code(a, b) for a, b in zip(g, p)]
    unk = d[d.product_code.isna()][["product_group", "product"]].drop_duplicates()
    check("vfa weekly: all products mapped", unk.empty, unk.values.tolist()[:5])
    d["province_name"] = d.province.replace({"ALL_mean": "ĐBSCL (VFA bình quân)", "ALL_max": "ĐBSCL (VFA cao nhất)"})
    d["region"] = "MRD"
    d["is_suspect"] = (d.price_vnd_kg < 1500) | (d.price_vnd_kg > 40000)
    d = d.sort_values("link").drop_duplicates(["week_end", "province_name", "product_code"], keep="last")
    return d[["week_end", "province_name", "region", "product_code", "product_group", "product", "price_vnd_kg", "is_suspect",
              "link"]].sort_values(["product_code", "province_name", "week_end"])


COUNTRY = {"thai lan": "Thailand", "viet nam": "Vietnam", "an do": "India", "pakistan": "Pakistan",
           "mien dien": "Myanmar", "my": "USA"}


def export_daily():
    d = pd.read_csv(os.path.join(BR, "vfa", "parsed", "vfa_export_price_daily_long.csv"))
    d["country"] = d.country.map(lambda s: COUNTRY.get(strip(s).replace("la n", "lan")))
    d = d[d.country.notna()].copy()  # drops ~20 rows of domestic posts misfiled under export category
    rt = d.rice_type.map(strip)
    d["rice_type_code"] = np.where(rt.str.fullmatch(r"5% tam"), "5pct", np.where(rt.str.fullmatch(r"25% tam"), "25pct", rt))
    d["price_mid_usd_t"] = (d.price_low_usd_t + d.price_high_usd_t) / 2
    d["is_suspect"] = (d.price_low_usd_t > d.price_high_usd_t) | (d.price_mid_usd_t < 150) | (d.price_mid_usd_t > 3000)
    d = d.drop_duplicates(["date", "country", "rice_type"])
    return d[["date", "country", "rice_type", "rice_type_code", "price_low_usd_t", "price_high_usd_t", "price_mid_usd_t",
              "is_suspect", "link"]]


def by_market():
    d = pd.read_csv(os.path.join(BR, "vfa", "parsed", "vfa_export_by_market_monthly.csv"))
    # one post per month: keep the post with most rows (repeated months come from re-posts with slug suffix -2)
    n = d.groupby(["month", "link"]).size().reset_index(name="n").sort_values(["month", "n"])
    keep = n.drop_duplicates("month", keep="last").link
    check("vfa market: repeated month posts", None, f"{n.month.duplicated().sum()} month(s) had >1 post; kept largest")
    d = d[d.link.isin(keep)].copy()
    d["is_total"] = d.market.map(strip).str.contains("tong cong|total")
    d["is_other"] = d.market.map(strip).str.contains("khac")
    return d


# ----------------------------------------------------------------------------------------------- checks
def cross_checks(nat, fao_vnd):
    hoa = pd.read_csv(os.path.join(CR, "silver", "hoa_corrected",
                                   "Vietnam_and_RRD_Rice_Price_Cost_Pollution_1995_2024_corrected.csv")).set_index("year")
    j = pd.concat([fao_vnd.rename("fao"), hoa.domestic_paddy_price_rrd_vnd_kg_est.rename("hoa")], axis=1).dropna()
    check("FAOSTAT paddy price vs Hoa estimate", j.fao.corr(j.hoa) > 0.95,
          f"r={j.fao.corr(j.hoa):.3f}, Hoa/FAO median={np.median(j.hoa / j.fao):.2f} (n={len(j)})")
    w = nat.pivot_table(index="year", columns="indicator", values="value")
    a = w[["rice_export_qty_kt_gso", "rice_milled_export_qty_kt_faostat", "rice_export_qty_kt_vfa"]].dropna()
    r1 = (a.rice_milled_export_qty_kt_faostat / a.rice_export_qty_kt_gso)
    check("exports GSO vs FAOSTAT milled (definition change 2012: broken/husked split out)", None,
          "FAO/GSO by year: " + ", ".join(f"{y}:{v:.2f}" for y, v in r1.items()))
    r2 = (a.rice_export_qty_kt_vfa / a.rice_export_qty_kt_gso)
    check("exports GSO vs VFA annual", (r2.drop(2016, errors="ignore").sub(1).abs() < 0.15).all(),
          "VFA/GSO: " + ", ".join(f"{y}:{v:.2f}" for y, v in r2.items()))
    mk = by_market()
    t = mk[mk.is_total].groupby(mk.month.str[:4]).agg(kt=("qty_t", lambda s: s.sum() / 1e3), n=("month", "nunique"))
    t = t[t.n == 12]
    g = w.rice_export_qty_kt_gso
    cmp = {int(y): row.kt / g[int(y)] for y, row in t.iterrows() if int(y) in g.dropna().index}
    check("VFA monthly totals vs GSO annual", all(abs(v - 1) < 0.05 for v in cmp.values()),
          ", ".join(f"{y}:{v:.3f}" for y, v in cmp.items()))
    allm = mk[mk.is_total].groupby(mk.month.str[:4]).agg(kt=("qty_t", lambda s: s.sum() / 1e3), n=("month", "nunique"))
    inc = allm[allm.n < 12]
    check("VFA years with <12 monthly totals (not compared)", None,
          "; ".join(f"{y}: {int(r.n)} months, {r.kt:.0f} kt" for y, r in inc.iterrows()))
    wfp = pd.read_csv(os.path.join(BR, "wfp", "wfp_food_prices_vnm.csv"), skiprows=[1])
    fp = json.load(open(os.path.join(BR, "fao_fpma", "fpma_vnm_prices.json")))["results"]
    meta = {x["uuid"]: x for x in json.load(open(os.path.join(BR, "fao_fpma", "fpma_series_list.json")))["results"]}
    res = []
    for s in fp:
        m = meta[s["uuid"]]
        f = pd.Series({dp["date"][:7]: dp["price_value"] for dp in s["datapoints"] if dp["periodicity"] == "monthly"})
        sub = wfp[wfp.market == m["market_name"]]
        ww = sub.set_index(sub.date.str[:7]).price
        k = f.index.intersection(ww.index)
        if len(k):
            res.append(f"{m['market_name']} {m['commodity_name']}: n={len(k)} mean|diff|={(f[k] - ww[k]).abs().mean():.0f}")
    check("WFP vs FPMA (WFP excluded from Silver if a series matches)", None, "; ".join(res))


def main():
    os.makedirs(OUT, exist_ok=True)
    nat, fao_vnd = national_annual()
    prov = province_annual()
    for name, df, key in [("econ_national_year", nat, ["province_name", "year", "indicator", "source_dataset"]),
                          ("econ_province_year", prov, ["province_name", "year", "indicator"])]:
        d = df.duplicated(key)
        check(f"{name}: no duplicate key", not d.any(), int(d.sum()))
        df = df.sort_values(["indicator", "province_name", "year"])
        df.to_csv(os.path.join(OUT, f"{name}_long_mediated_schema.csv"), index=False, encoding="utf-8-sig")
        idx = ["year"] if name == "econ_national_year" else ["province_name", "region", "year"]
        wide = df.pivot_table(index=idx, columns="indicator", values="value", aggfunc="first").reset_index()
        if name == "econ_province_year":
            st = df.groupby(["province_name", "year"]).data_status.agg(lambda s: "final" if (s == "final").all() else
                                                                       "preliminary" if "preliminary" in set(s) else "estimate")
            wide = wide.merge(st.rename("data_status").reset_index(), on=["province_name", "year"])
        fl = df[(df.missing_reason.fillna("") != "") | (df.data_status != "final")].copy()
        fl["flag"] = fl.missing_reason.fillna("").where(fl.missing_reason.fillna("") != "", fl.data_status)
        if len(fl):
            fw = fl.pivot_table(index=idx, columns="indicator", values="flag", aggfunc="first")
            fw.columns = [c + "_flag" for c in fw.columns]
            wide = wide.merge(fw.reset_index(), on=idx, how="left")
        wide.to_csv(os.path.join(OUT, f"{name}_wide.csv"), index=False, encoding="utf-8-sig")
        print(name, "long", df.shape, "wide", wide.shape)
    mon = monthly()
    mon.to_csv(os.path.join(OUT, "econ_month_long.csv"), index=False, encoding="utf-8-sig")
    wk = weekly_mekong()
    wk.to_csv(os.path.join(OUT, "econ_mekong_paddy_rice_price_weekly.csv"), index=False, encoding="utf-8-sig")
    ex = export_daily()
    ex.to_csv(os.path.join(OUT, "econ_export_price_daily.csv"), index=False, encoding="utf-8-sig")
    mk = by_market()
    mk.to_csv(os.path.join(OUT, "econ_export_by_market_monthly.csv"), index=False, encoding="utf-8-sig")
    for n, d in [("monthly", mon), ("weekly", wk), ("export daily", ex), ("by market", mk)]:
        print(n, d.shape)
    cross_checks(nat, fao_vnd)
    ndvi = set(RRD) | set(MRD)
    names = set(wk.province_name) | set(mon[mon.region == "MRD"].geography) | set(prov.province_name)
    real = {n for n in names if not n.startswith("ĐBSCL (VFA") and n in CANON and CANON[n] in ("RRD", "MRD") and n != "Hà Tây"}
    bad = {n for n in names if n not in CANON and not n.startswith("ĐBSCL (VFA")}
    check("province names byte-exact with NDVI Silver (NFC)", not bad and real <= ndvi and
          all(unicodedata.is_normalized("NFC", n) for n in names), f"not in canon: {sorted(bad)}")
    pd.DataFrame(checks).to_csv(os.path.join(OUT, "check_economic_silver.csv"), index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()

09_eda_economic.py

"""EDA for the economic Silver tables and Story #4 (economics vs yield / weather).

Inputs : collect_rr_data/silver/economic/*.csv
         team_materials/.../01_GSO_Lua_va_CayTrong_CSV/V06_13/14/17/23 (GSO rice area & yield by province, Hoa's raw)
Outputs: collect_rr_data/eda/economic/fig*.png, eda_economic_numbers.csv, eda_revenue_by_province_year.csv
Run    : python3 09_eda_economic.py              (Vietnamese figures + numbers, eda/economic/)
         EDA_LANG=en python3 09_eda_economic.py  (English figures for the report, report_econ/figures/; no titles,
                                                  source lines or CSVs - the LaTeX caption carries them)
"""
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CR = os.path.dirname(HERE)
SIL = os.path.join(CR, "silver", "economic")
EN = os.environ.get("EDA_LANG", "vi") == "en"
OUT = os.path.join(CR, "report_econ", "figures") if EN else os.path.join(CR, "eda", "economic")
GSO = os.path.join(CR, "..", "team_materials", "TASK_2-4", "02_Data", "Raw_Data_CSV_De_Xem", "01_GSO_Lua_va_CayTrong_CSV")
os.makedirs(OUT, exist_ok=True)

# ---- reference palette (dataviz skill, light mode)
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = ("#257de0", "#f47230", "#00b894", "#f2a600",
                                                           "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
CAT = [BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED]
TXT, TXT2, GRID, MID = "#191919", "#666666", "#e6e6e6", "#efefef"
DIV = mcolors.LinearSegmentedColormap.from_list("div", ["#ec4647", "#f5a3a3", MID, "#84b9f3", "#1757ac"])
SEQ = mcolors.LinearSegmentedColormap.from_list("seq", ["#f4f8fd", "#84b9f3", "#2370cd", "#0e3d7e"])
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": "#bdbdbd", "axes.labelcolor": TXT2,
                     "xtick.color": TXT2, "ytick.color": TXT2, "axes.titlecolor": TXT, "axes.titlesize": 12,
                     "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
                     "lines.linewidth": 2, "axes.axisbelow": True, "legend.frameon": False, "figure.dpi": 150, "savefig.bbox": "tight"})
NUM = []  # key numbers for the findings note


def note(key, value, desc):
    NUM.append(dict(key=key, value=value, description=desc))


def T(vi, en):
    """Pick the label for the current language."""
    return en if EN else vi


def ascii_name(n):
    """Province names without diacritics for the English report (pdflatex-safe, matches the text)."""
    import unicodedata
    n = n.replace("Đ", "D").replace("đ", "d")
    return "".join(c for c in unicodedata.normalize("NFKD", n) if not unicodedata.combining(c))


PN = ascii_name if EN else (lambda n: n)


def title(ax, text):
    """Single-panel headline title: Vietnamese figures only (the report caption replaces it)."""
    if not EN:
        ax.set_title(text)


def suptitle(fig, text, **kw):
    if not EN:
        fig.suptitle(text, x=0.01, ha="left", fontweight="bold", fontsize=12, color=TXT, **kw)


def save(fig, name, source):
    if not EN:
        fig.text(0.01, -0.02, "Nguồn / Source: " + source, fontsize=7.5, color=TXT2, ha="left", va="top")
    fig.savefig(os.path.join(OUT, name))
    plt.close(fig)


def to_csv(df, name, **kw):
    if not EN:
        df.to_csv(os.path.join(OUT, name), encoding="utf-8-sig", **kw)


def gso_year(s):
    m = re.search(r"(19|20)\d\d", str(s))
    return int(m.group(0)) if m else None


# ---------------------------------------------------------------- load
nat = pd.read_csv(os.path.join(SIL, "econ_national_year_wide.csv")).set_index("year")
mon = pd.read_csv(os.path.join(SIL, "econ_month_long.csv"))
prov_econ = pd.read_csv(os.path.join(SIL, "econ_province_year_wide.csv"))
mkt = pd.read_csv(os.path.join(SIL, "econ_export_by_market_monthly.csv"))
RRD = sorted(pd.read_csv(os.path.join(CR, "silver", "ndvi", "rrd_ndvi_season_wide.csv")).location.unique())
MRD = sorted(pd.read_csv(os.path.join(CR, "silver", "ndvi", "mrd_ndvi_season_wide.csv")).location.unique())
REG = {**{p: "RRD" for p in RRD}, **{p: "MRD" for p in MRD}}


def gso_table(fname, col):
    d = pd.read_csv(os.path.join(GSO, fname))
    d.columns = ["name", "year_raw", col]
    d["year"] = d.year_raw.map(gso_year)
    return d[["name", "year", col]]


ylds = gso_table("V06_14_Nang_suat_lua_ca_nam_Ta_ha.csv", "yield_qt_ha")
area = gso_table("V06_13_Dien_tich_lua_ca_nam_Nghin_ha.csv", "area_kha")
y = ylds.merge(area, on=["name", "year"], how="outer")
y["yield_t_ha"] = y.yield_qt_ha / 10
missing = set(REG) - set(y.name)
assert not missing, missing

price = nat["paddy_farmgate_vnd_kg"].dropna()          # FAOSTAT 2000-2024, national
cpi = nat["cpi_2010_100"]
real = nat["paddy_farmgate_real_vnd_kg_2010"].dropna()
fx = nat["vnd_per_usd"]

# ---------------------------------------------------------------- F1 coverage
cov_groups = [
    (T("Giá lúa tại ruộng (FAOSTAT)", "Farm-gate paddy price (FAOSTAT)"), "paddy_farmgate_vnd_kg"),
    (T("Giá XK gạo VN 5% (WB)", "VN 5% export price (WB)"), "rice5_viet_fob_usd_t"),
    (T("Giá XK gạo Thái 5% (WB)", "Thai 5% export price (WB)"), "rice5_thai_fob_usd_t"),
    (T("Giá phân urê thế giới (WB)", "World urea price (WB)"), "urea_world_usd_t"),
    (T("XK gạo – khối lượng (GSO)", "Rice exports – volume (GSO)"), "rice_export_qty_kt_gso"),
    (T("XK gạo – kim ngạch (GSO)", "Rice exports – value (GSO)"), "rice_export_value_musd_gso"),
    (T("XK gạo – kim ngạch (VFA)", "Rice exports – value (VFA)"), "rice_export_fob_value_musd_vfa"),
    (T("NK gạo (FAOSTAT)", "Rice imports (FAOSTAT)"), "rice_import_qty_kt_milled_eq_faostat"),
    (T("NK phân bón (GSO)", "Fertilizer imports (GSO)"), "fertilizer_import_qty_kt_gso"),
    (T("CPI lương thực (GSO)", "Food-grain CPI (GSO)"), "cpi_food_grains_prev_year_100"),
    (T("PPI cây hàng năm (GSO)", "Annual-crop PPI (GSO)"), "annual_crop_ppi_2010_100"),
    (T("Chỉ số giá đầu vào NN (GSO)", "Farm input price index (GSO)"), "agri_input_price_index_prev_year_100"),
    (T("Tỷ giá, CPI (WDI)", "Exchange rate, CPI (WDI)"), "vnd_per_usd"),
    (T("Cung–cầu gạo (USDA)", "Rice supply & use (USDA)"), "usda_rice_exports_kt")]
pe = prov_econ[prov_econ.province_name.isin(REG)]
prov_groups = [(T("GRDP/người – tỉnh (GSO)", "GRDP per capita – province (GSO)"), "grdp_per_capita_mvnd"),
               (T("Thu nhập/người theo nguồn – tỉnh (GSO)", "Income per capita by source – province (GSO)"), "income_per_capita_month_kvnd_total"),
               (T("Tỷ lệ hộ nghèo – tỉnh (GSO)", "Poverty rate – province (GSO)"), "poverty_rate_pct")]
mon_groups = [(T("Giá lúa tại ruộng ĐBSCL – tuần (VFA)", "MRD farm-gate paddy – weekly (VFA)"), "paddy_farmgate_ordinary_vnd_kg"),
              (T("Giá bán buôn gạo ĐBSCL – tháng (FAO FPMA)", "MRD wholesale rice – monthly (FAO FPMA)"), "rice25_wholesale_vnd_kg"),
              (T("Giá lúa tại ruộng – tháng (FAOSTAT)", "Farm-gate paddy – monthly (FAOSTAT)"), "paddy_farmgate_vnd_kg"),
              (T("XK theo thị trường – tháng (VFA)", "Exports by market – monthly (VFA)"), "rice_export_qty_t_vfa")]
years = list(range(1995, 2027))
rows, labels = [], []
for lab, col in cov_groups:
    s = nat[col].dropna().index if col in nat else []
    rows.append([1 if yy in s else 0 for yy in years]); labels.append(lab)
for lab, col in prov_groups:
    s = set(pe.dropna(subset=[col]).year)
    rows.append([2 if yy in s else 0 for yy in years]); labels.append(lab)
for lab, ind in mon_groups:
    s = set(mon[mon.indicator == ind].year)
    rows.append([3 if yy in s else 0 for yy in years]); labels.append(lab)
M = np.array(rows)
fig, ax = plt.subplots(figsize=(11, 6.6))
cm = mcolors.ListedColormap(["#f2f2f2", BLUE, ORANGE, AQUA])
ax.imshow(M, aspect="auto", cmap=cm, vmin=0, vmax=3, interpolation="none")
ax.set_yticks(range(len(labels)), labels, fontsize=8.5)
ax.set_xticks(range(0, len(years), 5), years[::5])
ax.set_xticks(np.arange(-.5, len(years), 1), minor=True); ax.set_yticks(np.arange(-.5, len(labels), 1), minor=True)
ax.grid(which="minor", color="white", linewidth=2); ax.grid(which="major", visible=False)
ax.tick_params(which="minor", length=0)
for sp in ax.spines.values():
    sp.set_visible(False)
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color=BLUE, label=T("Toàn quốc / thế giới, theo năm", "National / world, annual")),
                   Patch(color=ORANGE, label=T("Theo tỉnh, theo năm", "Province, annual")),
                   Patch(color=AQUA, label=T("Theo tháng / tuần (năm có số liệu)", "Monthly / weekly (years with data)"))], loc="upper left",
          bbox_to_anchor=(0, -0.08), ncol=3, fontsize=8.5)
title(ax, "Độ phủ dữ liệu kinh tế theo năm — chỉ chuỗi toàn quốc phủ đủ 1995–2024")
save(fig, "fig01_data_coverage.png", "Silver economic tables (GSO, FAOSTAT, World Bank, USDA, VFA, FAO FPMA)")

# ---------------------------------------------------------------- F2 price levels nominal vs real
fig, ax = plt.subplots(figsize=(9, 4.6))
ax.plot(price.index, price.values, color=BLUE, label=T("Danh nghĩa (VND/kg)", "Nominal (VND/kg)"))
ax.plot(real.index, real.values, color=ORANGE, label=T("Thực, giá năm 2010 (VND/kg)", "Real, 2010 prices (VND/kg)"))
ax.text(price.index[-1] + .3, price.iloc[-1], T("Danh nghĩa", "Nominal"), color=TXT, va="center", fontsize=9)
ax.text(real.index[-1] + .3, real.iloc[-1], T("Thực (2010)", "Real (2010)"), color=TXT, va="center", fontsize=9)
for yy, lab in [(2008, T("Khủng hoảng lương thực 2008", "2008 food crisis")), (2023, T("Ấn Độ cấm XK 2023", "India export ban 2023"))]:
    ax.axvline(yy, color="#bdbdbd", lw=1, ls="--"); ax.text(yy - .2, ax.get_ylim()[1] * .97, lab, ha="right", va="top", fontsize=8, color=TXT2)
ax.set_ylabel(T("VND/kg lúa", "VND per kg paddy")); ax.set_xlim(1999.5, 2026.5)
title(ax, f"Giá lúa tại ruộng: tăng {price.loc[2024]/price.loc[2000]:.1f}× danh nghĩa nhưng chỉ +{(real.loc[2024]/real.loc[2000]-1)*100:.0f}% theo giá thực (2000–2024)")
save(fig, "fig02_paddy_price_nominal_real.png", "FAOSTAT Producer Prices (paddy, Viet Nam); World Bank WDI CPI (2010=100)")
note("paddy_nominal_2000_2024", f"{price.loc[2000]:.0f} -> {price.loc[2024]:.0f} VND/kg", "FAOSTAT farm-gate paddy, nominal")
note("paddy_real_2000_2024", f"{real.loc[2000]:.0f} -> {real.loc[2024]:.0f} VND/kg (2010 prices)", "deflated by WDI CPI")

# ---------------------------------------------------------------- F3 transmission: indices 2010=100
fob_vnd = (nat.rice5_viet_fob_usd_t.fillna(nat.rice5_thai_fob_usd_t * np.nan) * fx / 1000)
thai_vnd = nat.rice5_thai_fob_usd_t * fx / 1000
urea_vnd = nat.urea_world_usd_t * fx / 1000
idx = lambda s: s / s.loc[2010] * 100
yrs = range(2000, 2025)
fig, ax = plt.subplots(figsize=(9, 4.8))
for s, c, lab in [(idx(price).reindex(yrs), BLUE, T("Giá lúa tại ruộng VN", "VN farm-gate paddy")),
                  (idx(thai_vnd).reindex(yrs), ORANGE, T("Giá XK gạo Thái 5% (quy VND)", "Thai 5% export price (in VND)")),
                  (idx(urea_vnd).reindex(yrs), AQUA, T("Giá phân urê thế giới (quy VND)", "World urea price (in VND)"))]:
    ax.plot(s.index, s.values, color=c, label=lab)
ax.axhline(100, color="#bdbdbd", lw=1)
ax.set_ylabel(T("Chỉ số, 2010 = 100", "Index, 2010 = 100")); ax.legend(loc="upper left", fontsize=8.5)
title(ax, "Giá lúa trong nước đi theo giá gạo thế giới; phân bón dao động mạnh hơn")
save(fig, "fig03_price_transmission_index.png", "FAOSTAT PP; World Bank Pink Sheet (Thai 5%, Urea); WDI VND/USD")
dl = lambda s: np.log(s.reindex(yrs)).diff()
note("corr_dlog_paddy_vs_thai5_vnd", round(dl(price).corr(dl(thai_vnd)), 2), "annual log-change correlation 2001-2024")
note("corr_dlog_paddy_vs_urea_vnd", round(dl(price).corr(dl(urea_vnd)), 2), "annual log-change correlation 2001-2024")
# monthly transmission (2011-2024): FAOSTAT monthly vs Thai 5% USD
fm = mon[(mon.indicator == "paddy_farmgate_vnd_kg") & (mon.source_dataset == "faostat_pp_monthly")].set_index("month").value
tm = mon[(mon.indicator == "rice5_thai_fob_usd_t") & (mon.source_dataset == "worldbank_cmo_monthly")].set_index("month").value
j = pd.concat([fm, tm], axis=1, keys=["p", "w"]).dropna().sort_index()
lp, lw = np.log(j.p).diff(), np.log(j.w).diff()
lagc = ", ".join(f"lag{k}: {lp.corr(lw.shift(k)):.2f}" for k in range(0, 4))
note("corr_monthly_dlog_paddy_vs_thai5_lag0_3", lagc, "monthly log-change correlation by lag (months), 2011-2025")

# ---------------------------------------------------------------- F4 paddy-urea ratio
ratio = (urea_vnd / price).dropna()
note("urea_paddy_ratio_median_max", f"median {ratio.median():.2f}, max {ratio.max():.2f} in {ratio.idxmax()}", "kg paddy per kg urea")
# Fertilizer actually applied: team Environmental Silver (env_national_silver; FAOSTAT Fertilizers by Nutrient),
# national average kg of N, P2O5, K2O per ha of cropland per year.
_env = pd.read_csv(os.path.join(CR, "..", "team_materials", "Silver", "Environment", "env_national_silver.csv"))
_env = _env[_env.period == "annual"].set_index("year")
nut = _env[["nitrogen_usage", "phosphorus_usage", "potassium_usage"]].rename(
    columns={"nitrogen_usage": "N", "phosphorus_usage": "P2O5", "potassium_usage": "K2O"}).loc[1995:2024]
note("pesticide_usage_kg_ha_2000_2024", f"{_env.pesticide_usage[2000]:.1f} -> {_env.pesticide_usage[2024]:.1f}", "env_national_silver (FAOSTAT)")
# nutrients -> products: P2O5 from DAP (18-46-0), K2O from potassium chloride (60% K2O), the rest of N from urea (46% N)
dap_kg = nut.P2O5 / 0.46
prod_kg = pd.DataFrame({"urea": (nut.N - 0.18 * dap_kg) / 0.46, "dap": dap_kg, "mop": nut.K2O / 0.6})
prod_px = pd.DataFrame({"urea": nat.urea_world_usd_t, "dap": nat.dap_world_usd_t, "mop": nat.potash_world_usd_t})
basket = prod_kg.mul(prod_px.reindex(prod_kg.index)).mul(fx.reindex(prod_kg.index), axis=0) / 1000   # VND / ha cropland / year
basket_kg = basket.div(price, axis=0).dropna()          # kg paddy to pay for it
nat_yield = y[y.name == "CẢ NƯỚC"].set_index("year").yield_t_ha
fig, axs = plt.subplots(1, 2, figsize=(12, 4.4), gridspec_kw={"width_ratios": [1, 1.25]}); fig.subplots_adjust(wspace=.25)
for col_, c, lab in [("N", BLUE, T("Đạm (N)", "Nitrogen (N)")), ("P2O5", ORANGE, T("Lân (P₂O₅)", "Phosphate (P₂O₅)")),
                     ("K2O", AQUA, T("Kali (K₂O)", "Potash (K₂O)"))]:
    axs[0].plot(nut.index, nut[col_], color=c, label=lab)
    axs[0].annotate(lab, (nut.index[-1], nut[col_].iloc[-1]), xytext=(4, 0), textcoords="offset points", fontsize=8.5, color=TXT, va="center")
axs[0].set_xlim(1994, 2029); axs[0].set_ylim(0, None)
axs[0].set_title(T("Lượng dưỡng chất bón (kg/ha đất trồng trọt/năm)", "Nutrients applied (kg per ha of cropland per year)"), fontsize=10.5)
tot = basket_kg.sum(axis=1)
pct = basket_kg.div(nat_yield.reindex(basket_kg.index) * 1000, axis=0) * 100   # % of one crop's output (= % of its revenue)
bottom = np.zeros(len(pct))
for col_, c, lab in [("urea", BLUE, T("Urê (đạm)", "Urea (N)")), ("dap", ORANGE, T("DAP (lân + đạm)", "DAP (P + N)")),
                     ("mop", AQUA, T("Kali clorua", "Potassium chloride"))]:
    axs[1].bar(pct.index, pct[col_], bottom=bottom, color=c, width=.75, edgecolor="white", linewidth=1, label=lab)
    bottom += pct[col_].values
ptot = pct.sum(axis=1)
axs[1].axhline(ptot.median(), color=TXT2, lw=1, ls="--")
axs[1].text(2025.4, ptot.median(), f"{T('trung vị', 'median')}\n{ptot.median():.0f}%", fontsize=8, color=TXT2, va="center")
axs[1].annotate(f"{ptot.idxmax()}: {ptot.max():.0f}%", (ptot.idxmax(), ptot.max()), xytext=(-6, 4), textcoords="offset points",
                ha="right", fontsize=8.5, color=TXT)
from matplotlib.ticker import PercentFormatter
axs[1].yaxis.set_major_formatter(PercentFormatter(decimals=0)); axs[1].yaxis.set_major_locator(plt.MultipleLocator(4))
axs[1].set_xlim(1998.8, 2027.5)
axs[1].legend(loc="upper left", fontsize=8.5, ncol=3); axs[1].set_ylim(0, ptot.max() * 1.2); axs[1].grid(axis="x", visible=False)
axs[1].set_title(T("Chi phí phân bón/ha/năm, % sản lượng (= doanh thu) của 1 vụ lúa", "Fertilizer cost per ha per year, % of one rice crop's output (= revenue)"),
                 fontsize=10.5)
suptitle(fig, "Chi phí phân bón: ~150 kg đạm, ~55 kg lân, ~35 kg kali/ha/năm; thường bằng ~10% doanh thu một vụ lúa, năm 2022 lên 18%", y=1.02)
save(fig, "fig04_fertilizer_cost_share.png", "Team Environmental Silver env_national_silver (FAOSTAT Fertilizers by Nutrient, per ha of cropland, all crops); World Bank Pink Sheet urea, DAP, "
     "potassium chloride (world prices, not retail) × WDI VND/USD; FAOSTAT farm-gate paddy price")
share_ = (tot / nat_yield.reindex(tot.index) / 10).round(1)   # kg vs t/ha*1000 -> %
note("fertilizer_nutrients_kg_ha_2000_2010_2024", "; ".join(f"{t_}: N {nut.N[t_]:.0f}, P2O5 {nut.P2O5[t_]:.0f}, K2O {nut.K2O[t_]:.0f}" for t_ in (2000, 2010, 2024)),
     "env_national_silver (FAOSTAT), per ha cropland, all crops")
note("fertilizer_basket_kg_paddy_ha", f"median {tot.median():.0f}, min {tot.min():.0f} ({tot.idxmin()}), max {tot.max():.0f} ({tot.idxmax()}); 2024 {tot[2024]:.0f}",
     "kg paddy to buy urea+DAP+KCl for 1 ha cropland/year")
note("fertilizer_basket_pct_one_crop", f"median {share_.median():.1f}%, 2022 {share_[2022]:.1f}%, 2024 {share_[2024]:.1f}%, min {share_.min():.1f}% ({share_.idxmin()})",
     "basket in kg paddy / national yield per sown ha (one crop)")
note("fertilizer_urea_share_of_cost", f"median {(basket_kg.urea / tot).median()*100:.0f}%", "urea share of basket cost")

# ---------------------------------------------------------------- F5 seasonality
def seasonal(s):
    s = s.sort_index()
    s.index = pd.PeriodIndex(s.index, freq="M")
    s = s.asfreq("M")
    trend = s.rolling(13, center=True, min_periods=9).mean()
    dev = (s / trend - 1) * 100
    return dev.groupby(dev.index.month).agg(["mean", "count"])

vfa_m = mon[(mon.indicator == "paddy_farmgate_ordinary_vnd_kg") & (mon.geography == "ĐBSCL (VFA bình quân)")].set_index("month").value
s_nat, s_mrd = seasonal(fm[fm.index <= "2024-12"]), seasonal(vfa_m)
fig, axs = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
for ax, s, lab, wins in [(axs[0], s_nat, T("Toàn quốc (FAOSTAT, 2011–2024)", "National (FAOSTAT, 2011–2024)"),
                          [(5, 6, T("ĐX ĐBSH", "RRD winter-spring")), (9, 10, T("Mùa ĐBSH", "RRD main"))]),
                         (axs[1], s_mrd, T("ĐBSCL (VFA, lúa thường, 2020–2026)", "MRD (VFA, ordinary paddy, 2020–2026)"),
                          [(2, 4, T("ĐX", "WS")), (7, 8, T("HT", "SA")), (10, 11, T("TĐ", "AW"))])]:
    for a, b, t in wins:
        ax.axvspan(a - .5, b + .5, color="#f2f2f2", zorder=0); ax.text((a + b) / 2, 0.02, t, transform=ax.get_xaxis_transform(),
                                                                         ha="center", fontsize=8, color=TXT2)
    ax.bar(s.index, s["mean"], color=[BLUE if v >= 0 else RED for v in s["mean"]], width=.7)
    ax.axhline(0, color="#999999", lw=1)
    ax.set_xticks(range(1, 13)); ax.set_title(lab, fontsize=10.5); ax.set_xlabel(T("Tháng", "Month"))
axs[0].set_ylabel(T("% so với xu hướng 13 tháng", "% vs 13-month centred trend"))
suptitle(fig, "Mùa vụ của giá lúa: giá thường thấp hơn xu hướng vào tháng thu hoạch (vùng tô xám)", y=1.02)
save(fig, "fig05_price_seasonality.png", "FAOSTAT monthly producer price; VFA weekly farm-gate (monthly mean, 7-province average). Harvest windows: Thái's season table")
for k, s in [("nat", s_nat), ("mrd", s_mrd)]:
    note(f"seasonality_{k}_min_max_month", f"min {s['mean'].idxmin()} ({s['mean'].min():.1f}%), max {s['mean'].idxmax()} ({s['mean'].max():.1f}%)",
         "mean % deviation from 13-month centred mean by calendar month")

# ---------------------------------------------------------------- F6 exports: volume, unit value, markets
q = nat.rice_export_qty_kt_gso.copy(); q.loc[2016] = np.nan  # suspect in source
v = nat.rice_export_value_musd_gso.combine_first(nat.rice_export_fob_value_musd_vfa)
qv = nat.rice_export_qty_kt_gso.copy(); qv.loc[2016] = nat.rice_export_qty_kt_vfa.loc[2016]
unit = (v / qv * 1000).dropna()
fig, axs = plt.subplots(1, 2, figsize=(11, 4.2))
axs[0].bar(q.index, q.values / 1000, color=BLUE, width=.75)
axs[0].bar([2016], [nat.rice_export_qty_kt_vfa.loc[2016] / 1000], color="white", edgecolor=BLUE, hatch="////", width=.75)
axs[0].annotate(T("2016: số GSO lỗi (trùng 2015),\ndùng số VFA", "2016: GSO value repeats 2015,\nVFA value used"), (2016, nat.rice_export_qty_kt_vfa.loc[2016] / 1000), xytext=(2004.5, 8.6),
                fontsize=7.5, color=TXT2, arrowprops=dict(arrowstyle="-", color="#999999", lw=.8))
axs[0].set_title(T("Khối lượng XK gạo (triệu tấn)", "Export volume (million t)"), fontsize=10.5)
axs[1].plot(unit.index, unit.values, color=ORANGE)
axs[1].set_title(T("Đơn giá XK bình quân (USD/tấn) = kim ngạch / khối lượng", "Export unit value (USD/t) = value / volume"), fontsize=10.5)
suptitle(fig, "Xuất khẩu gạo tăng gấp 4,5 lần từ 1995; đơn giá tăng vọt 2008 và 2023–2024", y=1.02)
save(fig, "fig06_exports_volume_unit_value.png", "GSO V09.07 (2010–2024 value); VFA annual 1989–2017 (value 1995–2009, volume 2016)")
note("export_qty_1995_2024", f"{q.loc[1995]:.0f} -> {q.loc[2024]:.0f} kt", "GSO")
note("export_unit_value_2023_2024", f"{unit.loc[2023]:.0f}, {unit.loc[2024]:.0f} USD/t", "value/volume")

# F6b: volume and unit value on one chart (indexed, one axis) + year-on-year changes
qi = qv.reindex(unit.index)
fig, axs = plt.subplots(1, 2, figsize=(12, 4.6), gridspec_kw={"width_ratios": [1.3, 1]}); fig.subplots_adjust(wspace=.22)
for s_, c, lab, dy in [(qi / qi.loc[2010] * 100, BLUE, T("Khối lượng", "Volume"), -6), (unit / unit.loc[2010] * 100, ORANGE, T("Đơn giá", "Unit value"), 6)]:
    axs[0].plot(s_.index, s_.values, color=c, label=lab)
    axs[0].annotate(lab, (s_.index[-1], s_.iloc[-1]), xytext=(4, dy), textcoords="offset points", fontsize=8.5, color=TXT, va="center")
axs[0].axhline(100, color="#bdbdbd", lw=1); axs[0].set_xlim(1994, 2028)
axs[0].set_ylabel(T("Chỉ số, 2010 = 100", "Index, 2010 = 100"))
axs[0].set_title(T("Khối lượng và đơn giá XK (chỉ số, 2010 = 100)", "Export volume and unit value (index, 2010 = 100)"), fontsize=10.5)
dq, du = (np.log(qi).diff() * 100).dropna(), (np.log(unit).diff() * 100).dropna()
r_lvl, r_chg = np.corrcoef(qi, unit)[0, 1], dq.corr(du)
axs[1].scatter(dq, du, s=40, color=VIOLET, edgecolor="white", linewidth=1.5, zorder=3)
axs[1].axhline(0, color="#999999", lw=1); axs[1].axvline(0, color="#999999", lw=1)
for yr in [2000, 2008, 2009, 2016, 2023, 2024, 1996]:
    axs[1].annotate(str(yr), (dq[yr], du[yr]), xytext=(-28, 3) if yr == 2009 else (5, 3), textcoords="offset points", fontsize=7.5, color=TXT)
axs[1].set_ylim(du.min() - 12, du.max() + 8)
for (xq, yq, txt) in [(.98, .97, T("cả hai tăng", "both up")), (.02, .03, T("cả hai giảm", "both down")),
                      (.98, .03, T("bán nhiều hơn, giá thấp hơn", "more volume, lower price")), (.02, .97, T("bán ít hơn, giá cao hơn", "less volume, higher price"))]:
    axs[1].text(xq, yq, txt, transform=axs[1].transAxes, ha="right" if xq > .5 else "left", va="top" if yq > .5 else "bottom", fontsize=8, color=TXT2)
axs[1].set_xlabel(T("% đổi khối lượng so với năm trước", "% change in volume vs previous year"))
axs[1].set_ylabel(T("% đổi đơn giá so với năm trước", "% change in unit value vs previous year"))
axs[1].set_title(T(f"Thay đổi cùng năm: r = {r_chg:.2f} (n = {len(dq)})", f"Same-year changes: r = {r_chg:.2f} (n = {len(dq)})"), fontsize=10.5)
suptitle(fig, f"Khối lượng và đơn giá cùng tăng dài hạn (r = {r_lvl:.2f}); thay đổi hằng năm không liên quan (r = {r_chg:.2f})", y=1.02)
save(fig, "fig06b_exports_volume_vs_unit_value.png", "GSO V09.07; VFA annual (value 1995–2009, volume 2016). Unit value = value / volume")
both_ = pd.concat([dq, du], axis=1, keys=["q", "u"])
t_ = np.arange(len(qi)); _dt = lambda s_: np.log(s_.values) - np.polyval(np.polyfit(t_, np.log(s_.values), 1), t_)
note("export_volume_vs_unit_value_corr", f"levels r={r_lvl:.2f}; detrended (log-linear) r={np.corrcoef(_dt(qi), _dt(unit))[0,1]:.2f}; "
     f"yoy change r={r_chg:.2f} (n={len(dq)})", "1995-2024")
note("export_volume_vs_unit_value_quadrants", f"both up {((both_.q>0)&(both_.u>0)).sum()}, vol up/price down {((both_.q>0)&(both_.u<0)).sum()}, "
     f"vol down/price up {((both_.q<0)&(both_.u>0)).sum()}, both down {((both_.q<0)&(both_.u<0)).sum()}", "years by sign of yoy change")

# F6c: is the export unit value set by the world price? VN unit value vs Thai 5% FOB (same unit, one axis)
th5 = nat.rice5_thai_fob_usd_t.reindex(unit.index)
fig, axs = plt.subplots(1, 2, figsize=(12, 4.6), gridspec_kw={"width_ratios": [1.3, 1]}); fig.subplots_adjust(wspace=.22)
for s_, c, lab, dy in [(unit, ORANGE, T("Đơn giá XK Việt Nam", "VN export unit value"), 9), (th5, VIOLET, T("Giá gạo Thái 5% (FOB)", "Thai 5% FOB price"), -9)]:
    axs[0].plot(s_.index, s_.values, color=c, label=lab)
    axs[0].annotate(lab, (s_.index[-1], s_.iloc[-1]), xytext=(4, dy), textcoords="offset points", fontsize=8.5, color=TXT, va="center")
axs[0].set_xlim(1994, 2031); axs[0].set_ylim(0, None); axs[0].set_ylabel("USD/t")
axs[0].set_title(T("Đơn giá XK Việt Nam và giá gạo Thái 5% (USD/tấn)", "VN export unit value and Thai 5% price (USD/t)"), fontsize=10.5)
du_, dt_ = (np.log(unit).diff() * 100), (np.log(th5).diff() * 100)
j_ = pd.concat([dt_, du_], axis=1, keys=["t", "u"]).dropna()
r6c, b6c = j_.t.corr(j_.u), np.polyfit(j_.t, j_.u, 1)
axs[1].scatter(j_.t, j_.u, s=40, color=ORANGE, edgecolor="white", linewidth=1.5, zorder=3)
xx = np.linspace(j_.t.min(), j_.t.max(), 10); axs[1].plot(xx, np.polyval(b6c, xx), color=TXT2, lw=1.2, ls="--")
axs[1].axhline(0, color="#999999", lw=1); axs[1].axvline(0, color="#999999", lw=1)
for yr in [2008, 2009, 2023, 2000, 2013]:
    axs[1].annotate(str(yr), (j_.t[yr], j_.u[yr]), xytext=(5, 3), textcoords="offset points", fontsize=7.5, color=TXT)
axs[1].set_xlabel(T("% đổi giá gạo Thái so với năm trước", "% change in Thai 5% price vs previous year"))
axs[1].set_ylabel(T("% đổi đơn giá XK Việt Nam", "% change in VN export unit value"))
axs[1].set_title(T(f"Thay đổi cùng năm: r = {r6c:.2f}, R² = {r6c**2:.2f} (n = {len(j_)})",
                   f"Same-year changes: r = {r6c:.2f}, R² = {r6c**2:.2f} (n = {len(j_)})"), fontsize=10.5)
suptitle(fig, "Đơn giá xuất khẩu của Việt Nam đi theo giá gạo thế giới (giá Thái 5%)", y=1.02)
save(fig, "fig06c_export_unit_value_vs_world_price.png", "GSO V09.07; VFA annual; World Bank Pink Sheet (Thai 5% broken, FOB Bangkok)")
note("export_unit_value_vs_thai5", f"levels r={unit.corr(th5):.2f}; yoy change r={r6c:.2f}, R2={r6c**2:.2f}, slope {b6c[0]:.2f} (n={len(j_)}); "
     f"2010-2024 yoy r={j_.loc[2010:].t.corr(j_.loc[2010:].u):.2f}; unit/Thai median {(unit / th5).median():.2f}", "1995-2024")
note("export_volume_vs_thai5_yoy", f"r={np.log(qi).diff().corr(np.log(th5).diff()):.2f}", "volume does not follow the world price")

# markets 100% bars by year (top markets folded into 'Other')
mm = mkt[~mkt.is_total & ~mkt.is_other.astype(bool)].copy()
mm["year"] = mm.month.str[:4].astype(int)
mm["market"] = mm.market.replace({"Campuchia": "Cambodia", "Hongkong": "Hong Kong", "Ivory Coast": "Côte d'Ivoire"})
tot = mkt[mkt.is_total].assign(year=lambda d: d.month.str[:4].astype(int)).groupby("year").qty_t.sum()
byy = mm.groupby(["year", "market"]).qty_t.sum().unstack(fill_value=0)
top = byy.sum().sort_values(ascending=False).index[:6].tolist()
share = byy[top].div(tot, axis=0) * 100
share[T("Khác", "Other")] = 100 - share.sum(axis=1)
share = share.loc[[yy for yy in share.index if yy <= 2025]]
fig, ax = plt.subplots(figsize=(10, 4.6))
bottom = np.zeros(len(share))
cols = CAT[:6] + ["#bdbdbd"]
for c, colr in zip(share.columns, cols):
    ax.bar(share.index, share[c], bottom=bottom, color=colr, width=.7, edgecolor="white", linewidth=2, label=c)
    bottom += share[c].values
ax.set_ylabel(T("% khối lượng XK", "% of export volume")); ax.set_ylim(0, 100); ax.grid(axis="x", visible=False)
ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=8.5)
title(ax, "Thị trường XK gạo: Philippines chiếm ~40% khối lượng; Indonesia nổi lên 2023–2024")
save(fig, "fig07_export_markets_share.png", "VFA monthly 'Thị trường xuất khẩu gạo' (2020 has 11 months)")
note("philippines_share_by_year", ", ".join(f"{yy}:{v:.0f}%" for yy, v in share["Philippines"].items()), "share of VN rice export volume")

# ---------------------------------------------------------------- F8 revenue per ha & decomposition
yy = y[y.name.isin(list(REG) + ["Đồng bằng sông Hồng", "Đồng bằng sông Cửu Long"])].copy()
yy = yy[(yy.year >= 2000) & (yy.year <= 2024)]
yy["price_vnd_kg"] = yy.year.map(price)
yy["real_price_vnd_kg"] = yy.year.map(real)
yy["revenue_mvnd_ha"] = yy.yield_t_ha * yy.price_vnd_kg / 1000            # t/ha * VND/kg = thousand VND/ha ... /1000 -> million
yy["revenue_real_mvnd_ha"] = yy.yield_t_ha * yy.real_price_vnd_kg / 1000
yy["region"] = yy.name.map(REG).fillna(yy.name.map({"Đồng bằng sông Hồng": "RRD_region", "Đồng bằng sông Cửu Long": "MRD_region"}))


def decompose(g):
    g = g.sort_values("year")
    dR = np.log(g.revenue_real_mvnd_ha).diff(); dP = np.log(g.real_price_vnd_kg).diff(); dY = np.log(g.yield_t_ha).diff()
    return pd.DataFrame({"year": g.year, "dlogR": dR, "dlogP": dP, "dlogY": dY})


dec = {r: decompose(yy[yy.name == n]) for r, n in [("ĐBSH", "Đồng bằng sông Hồng"), ("ĐBSCL", "Đồng bằng sông Cửu Long")]}
RLAB = {"ĐBSH": T("ĐBSH", "RRD"), "ĐBSCL": T("ĐBSCL", "MRD")}
fig, axs = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
for ax, (r, d) in zip(axs, dec.items()):
    d = d.dropna()
    ax.bar(d.year - .2, d.dlogP * 100, width=.4, color=BLUE, label=T("do giá (thực)", "real price"))
    ax.bar(d.year + .2, d.dlogY * 100, width=.4, color=ORANGE, label=T("do năng suất", "yield"))
    ax.axhline(0, color="#999999", lw=1)
    vp, vy, cv = d.dlogP.var(), d.dlogY.var(), 2 * d.dlogP.cov(d.dlogY)
    share_p = (vp + cv / 2) / d.dlogR.var() * 100
    ax.set_title(T(f"{r}: giá giải thích ~{share_p:.0f}% biến động doanh thu",
                  f"{RLAB[r]}: price explains ~{share_p:.0f}% of revenue variance"), fontsize=10.5)
    note(f"revenue_var_share_price_{r}", f"{share_p:.0f}%", "share of var(dlog real revenue/ha) from price (incl. half covariance), 2001-2024")
    note(f"sd_dlog_price_vs_yield_{r}", f"price {d.dlogP.std()*100:.1f}%, yield {d.dlogY.std()*100:.1f}%", "SD of annual % change")
axs[0].set_ylabel(T("% thay đổi so với năm trước", "% change vs previous year")); axs[0].set_ylim(None, 24)
axs[0].legend(loc="upper left", ncol=2, fontsize=8.5)
suptitle(fig, "Doanh thu lúa/ha (giá thực × năng suất): biến động hằng năm chủ yếu do giá, không phải năng suất", y=1.02)
save(fig, "fig08_revenue_decomposition.png", "GSO V06.14 regional yield; FAOSTAT national farm-gate price deflated by WDI CPI. Same national price for both deltas.")

# F8b: |price change| / |yield change| per year (log scale; > 1 = price moved more than yield)
fig, ax = plt.subplots(figsize=(10, 4.4))
for (r, d), c in zip(dec.items(), [BLUE, ORANGE]):
    d = d.dropna().set_index("year")
    rat = (d.dlogP.abs() / d.dlogY.abs())
    ax.plot(rat.index, rat.values, color=c, marker="o", markersize=4.5, markeredgecolor="white", label=RLAB[r])
    ax.annotate(RLAB[r], (rat.index[-1], rat.iloc[-1]), xytext=(7, 0), textcoords="offset points", fontsize=8.5, color=TXT,
                va="center", ha="left")
    note(f"price_to_yield_change_ratio_{r}", f"median {rat.median():.1f}; ratio>1 in {(rat > 1).sum()}/{len(rat)} years",
         "|dlog real price| / |dlog yield|, 2001-2024")
ax.set_yscale("log"); ax.axhline(1, color=TXT2, lw=1.2, ls="--")
ax.set_ylim(0.1, 40)
for yv, txt, va in [(1, T("= 1: giá và năng suất\nbiến động bằng nhau", "= 1: price and yield\nmoved equally"), "center"),
                    (25, T("> 1: giá biến động\nmạnh hơn năng suất", "> 1: price moved\nmore than yield"), "center"),
                    (0.15, T("< 1: năng suất biến động\nmạnh hơn giá", "< 1: yield moved\nmore than price"), "center")]:
    ax.text(1.01, yv, txt, transform=ax.get_yaxis_transform(), fontsize=8, color=TXT2, va=va, ha="left")
from matplotlib.ticker import FuncFormatter
ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
ax.set_xlim(2000, 2026.6)
ax.set_ylabel(T("|% đổi giá thực| / |% đổi năng suất| (thang log)", "|% change real price| / |% change yield| (log scale)"))
title(ax, "Tỷ lệ biến động do giá / biến động do năng suất, hằng năm: phần lớn các năm > 1")
save(fig, "fig08b_price_yield_change_ratio.png", "GSO V06.14 regional yield; FAOSTAT farm-gate price deflated by WDI CPI")

# ---------------------------------------------------------------- F9 yield-shock revenue loss heatmap
def trend_fit(g):
    g = g.sort_values("year")
    ok = g.yield_t_ha.notna()
    t = g.year[ok]
    coef = np.polyfit(t, g.yield_t_ha[ok], 2)
    g["yield_trend"] = np.polyval(coef, g.year)
    return g


pp = yy[yy.name.isin(REG)].groupby("name", group_keys=False).apply(trend_fit)
pp["yield_anom_t_ha"] = pp.yield_t_ha - pp.yield_trend
pp["rev_loss_from_yield_mvnd_ha"] = pp.yield_anom_t_ha * pp.price_vnd_kg / 1000
to_csv(pp, "eda_revenue_by_province_year.csv", index=False)
H = pp.pivot(index="name", columns="year", values="rev_loss_from_yield_mvnd_ha")
H = H.loc[[p for p in RRD if p in H.index] + [p for p in MRD if p in H.index]]
lim = np.nanpercentile(np.abs(H.values), 98)
fig, ax = plt.subplots(figsize=(12, 7.5))
im = ax.imshow(H.values, aspect="auto", cmap=DIV, vmin=-lim, vmax=lim, interpolation="none")
ax.set_yticks(range(len(H)), [PN(n) for n in H.index], fontsize=8.5); ax.set_xticks(range(0, H.shape[1], 2), H.columns[::2])
ax.set_xticks(np.arange(-.5, H.shape[1], 1), minor=True); ax.set_yticks(np.arange(-.5, len(H), 1), minor=True)
ax.grid(which="minor", color="white", linewidth=1.5); ax.grid(which="major", visible=False); ax.tick_params(which="minor", length=0)
ax.axhline(len(RRD) - .5, color=TXT, lw=1.2)
for lab_, y0_, y1_ in [(T("ĐBSH", "RRD"), 0, len(RRD)), (T("ĐBSCL", "MRD"), len(RRD), len(H))]:
    ax.text(-0.155, 1 - (y0_ + y1_) / 2 / len(H), lab_, transform=ax.transAxes, rotation=90, ha="center", va="center",
            fontsize=9.5, fontweight="bold", color=TXT)
for sp in ax.spines.values():
    sp.set_visible(False)
cb = fig.colorbar(im, ax=ax, shrink=.6, pad=.01); cb.set_label(T("triệu VND/ha (âm = mất doanh thu)", "million VND/ha (negative = revenue lost)"), color=TXT2); cb.outline.set_visible(False)
title(ax, "Doanh thu mất/được do năng suất lệch xu hướng (= lệch năng suất × giá lúa năm đó)")
save(fig, "fig09_yield_shock_revenue_heatmap.png", "GSO V06.14 province annual yield (quadratic trend per province); FAOSTAT farm-gate price, nominal")
worst = pp.nsmallest(8, "rev_loss_from_yield_mvnd_ha")[["name", "year", "yield_anom_t_ha", "rev_loss_from_yield_mvnd_ha"]]
note("worst_yield_revenue_losses", "; ".join(f"{r.name} {r.year}: {r.rev_loss_from_yield_mvnd_ha:.1f} tr/ha" for r in worst.itertuples()),
     "largest negative yield-driven revenue anomalies (million VND/ha, nominal)")
for r in ["RRD", "MRD"]:
    s = pp[pp.name.map(REG) == r]
    note(f"rev_from_yield_sd_{r}", f"{s.rev_loss_from_yield_mvnd_ha.std():.2f} tr/ha; revenue mean 2020-24 {s[s.year>=2020].revenue_mvnd_ha.mean():.1f} tr/ha",
         "SD of yield-driven revenue anomaly vs mean revenue")

# ---------------------------------------------------------------- F10 supply response
nat_y = y[y.name == "CẢ NƯỚC"].set_index("year")
reg_area = {r: y[y.name == n].set_index("year").area_kha for r, n in [("ĐBSH", "Đồng bằng sông Hồng"), ("ĐBSCL", "Đồng bằng sông Cửu Long")]}
RLAB = {"ĐBSH": T("ĐBSH", "RRD"), "ĐBSCL": T("ĐBSCL", "MRD")}
dP_lag = np.log(real).diff().shift(1)
fig, axs = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True)
for ax, (r, a), c in zip(axs, reg_area.items(), [BLUE, ORANGE]):
    dA = np.log(a).diff()
    d = pd.concat([dP_lag, dA], axis=1, keys=["p", "a"]).dropna()
    ax.scatter(d.p * 100, d.a * 100, s=40, color=c, edgecolor="white", linewidth=1.5)
    rr = d.p.corr(d.a)
    ax.set_title(f"{RLAB[r]}: r = {rr:.2f} (n={len(d)})", fontsize=10.5)
    ax.set_xlabel(T("% đổi giá thực năm trước", "% change in real price, previous year"))
    ax.axhline(0, color="#999999", lw=1); ax.axvline(0, color="#999999", lw=1)
    note(f"area_response_corr_{r}", round(rr, 2), "corr(dlog rice area_t, dlog real price_t-1)")
axs[0].set_ylabel(T("% đổi diện tích gieo trồng lúa", "% change in rice sown area"))
suptitle(fig, "Phản ứng cung: diện tích lúa gần như không phản ứng với giá năm trước", y=1.02)
save(fig, "fig10_area_supply_response.png", "GSO V06.13 regional rice area; FAOSTAT real farm-gate price (lag 1 year)")

# ---------------------------------------------------------------- F11 province economics vs rice
pe = prov_econ[prov_econ.province_name.isin(REG)].copy()
pe["agri_income_share_pct"] = pe.income_per_capita_month_kvnd_agri_forestry_fishery / pe.income_per_capita_month_kvnd_total * 100
rec = pe[pe.year.between(2018, 2024)].groupby("province_name").agg(agri_share=("agri_income_share_pct", "mean"),
                                                                   income=("income_per_capita_month_kvnd_total", "mean"),
                                                                   poverty=("poverty_rate_pct", "mean"),
                                                                   grdp=("grdp_per_capita_mvnd", "mean"))
ry = yy[yy.name.isin(REG) & yy.year.between(2018, 2024)].groupby("name").agg(yield_t_ha=("yield_t_ha", "mean"), area=("area_kha", "mean"))
rec = rec.join(ry)
rec["region"] = rec.index.map(REG)
fig, axs = plt.subplots(1, 2, figsize=(12.5, 4.8)); fig.subplots_adjust(wspace=.3)
for r, c, lab in [("RRD", BLUE, T("ĐBSH", "RRD")), ("MRD", ORANGE, T("ĐBSCL", "MRD"))]:
    s = rec[rec.region == r]
    axs[0].scatter(s.agri_share, s.income / 1000, s=45, color=c, edgecolor="white", linewidth=1.5, label=lab)
    axs[1].scatter(s.yield_t_ha, s.agri_share, s=45, color=c, edgecolor="white", linewidth=1.5, label=lab)
for ax_, xcol, ycol in [(axs[0], "agri_share", "income"), (axs[1], "yield_t_ha", "agri_share")]:
    for nme in rec[ycol].nlargest(2).index.tolist() + rec[ycol].nsmallest(1).index.tolist():
        xv, yv = rec.loc[nme, xcol], rec.loc[nme, ycol] / (1000 if ycol == "income" else 1)
        ax_.annotate(PN(nme), (xv, yv), xytext=(5, 3), textcoords="offset points", fontsize=7.5, color=TXT)
axs[0].set_xlabel(T("% thu nhập từ nông-lâm-thủy sản", "% of income from agriculture, forestry, fishery"))
axs[0].set_ylabel(T("Thu nhập bình quân (triệu VND/người/tháng)", "Income (million VND/person/month)"))
_r = rec.agri_share.corr(rec.income)
axs[0].set_title(T(f"Phụ thuộc nông nghiệp ↔ thu nhập thấp (r = {_r:.2f})", f"Farm dependence vs income (r = {_r:.2f})"), fontsize=10.5)
axs[1].set_xlabel(T("Năng suất lúa (t/ha)", "Rice yield (t/ha)"))
axs[1].set_ylabel(T("% thu nhập từ nông-lâm-thủy sản", "% of income from agriculture, forestry, fishery"))
_k = rec[rec.region=='MRD'].agri_share.mean()/rec[rec.region=='RRD'].agri_share.mean()
axs[1].set_title(T(f"Cùng mức năng suất, ĐBSCL phụ thuộc nông nghiệp ~{_k:.0f}× ĐBSH",
                   f"Same yield, MRD ~{_k:.0f}× more farm-dependent than RRD"), fontsize=10.5)
axs[0].legend(loc="upper right", fontsize=8.5)
suptitle(fig, "Kinh tế tỉnh và lúa gạo (bình quân 2018–2024)", y=1.02)
save(fig, "fig11_province_income_vs_rice.png", "GSO PX-Web V14.28 (income by source), GSO V06.13/14 (rice). 2024 preliminary.")
to_csv(rec, "eda_province_econ_vs_rice_2018_2024.csv")
note("corr_agri_share_vs_income", round(rec.agri_share.corr(rec.income), 2), "24 provinces, means 2018-2024")
note("corr_agri_share_vs_poverty", round(rec.agri_share.corr(rec.poverty), 2), "24 provinces, means 2018-2024")
note("agri_share_mean_RRD_MRD", f"RRD {rec[rec.region=='RRD'].agri_share.mean():.1f}%, MRD {rec[rec.region=='MRD'].agri_share.mean():.1f}%", "")

# ---------------------------------------------------------------- F12 rice revenue trend by region (per ha and total, real)
pv = yy[yy.name.isin(REG)].copy()
pv["region"] = pv.name.map(REG)
pv["rev_total_bn"] = pv.revenue_mvnd_ha * pv.area_kha             # million VND/ha * thousand ha = billion VND
pv["rev_total_real_bn"] = pv.revenue_real_mvnd_ha * pv.area_kha
agg = pv.groupby(["region", "year"]).apply(lambda d: pd.Series({
    "real_per_ha": (d.revenue_real_mvnd_ha * d.area_kha).sum() / d.area_kha.sum(),
    "nom_per_ha": (d.revenue_mvnd_ha * d.area_kha).sum() / d.area_kha.sum(),
    "real_total_kbn": d.rev_total_real_bn.sum() / 1000, "nom_total_kbn": d.rev_total_bn.sum() / 1000,
    "area_kha": d.area_kha.sum()}), include_groups=False).reset_index()
fig, axs = plt.subplots(1, 2, figsize=(12, 4.4)); fig.subplots_adjust(wspace=.25)
for r, c, lab in [("RRD", BLUE, T("ĐBSH", "RRD")), ("MRD", ORANGE, T("ĐBSCL", "MRD"))]:
    a = agg[agg.region == r].set_index("year")
    axs[0].plot(a.index, a.real_per_ha, color=c, label=lab)
    axs[1].plot(a.index, a.real_total_kbn, color=c, label=lab)
    for ax_, col in [(axs[0], "real_per_ha"), (axs[1], "real_total_kbn")]:
        ax_.annotate(lab, (2024, a.loc[2024, col]), xytext=(4, 0), textcoords="offset points", fontsize=8.5, color=TXT, va="center")
    for k, col in [("per_ha", "real_per_ha"), ("total_kbn", "real_total_kbn")]:
        note(f"rice_revenue_real_{k}_{r}_2000_2010_2024", " -> ".join(f"{a.loc[t, col]:.1f}" for t in (2000, 2010, 2024)),
             "area-weighted, 2010 prices" if k == "per_ha" else "thousand billion VND, 2010 prices")
    note(f"rice_revenue_nominal_per_ha_{r}_2024", f"{a.loc[2024, 'nom_per_ha']:.1f} tr/ha", "nominal, per sown ha")
    note(f"rice_revenue_nominal_total_{r}_2024", f"{a.loc[2024, 'nom_total_kbn']:.1f} nghìn tỷ VND", "nominal")
    note(f"rice_area_kha_{r}_2010_2024", f"{a.loc[2010, 'area_kha']:.0f} -> {a.loc[2024, 'area_kha']:.0f}", "sown area, thousand ha")
for ax_ in axs:
    ax_.axvline(2010, color="#999999", lw=1, ls="--"); ax_.set_xlim(1999, 2027); ax_.set_ylim(0, None)
axs[0].set_title(T("Doanh thu/ha gieo trồng (triệu VND, giá 2010)", "Revenue per sown ha (million VND, 2010 prices)"), fontsize=10.5)
axs[1].set_title(T("Tổng doanh thu lúa của vùng (nghìn tỷ VND/năm, giá 2010)", "Regional total (trillion VND/year, 2010 prices)"), fontsize=10.5)
suptitle(fig, "Doanh thu lúa (giá thực) tăng mạnh đến 2010–2011 rồi đi ngang; tổng doanh thu ĐBSH giảm vì diện tích giảm", y=1.02)
save(fig, "fig12_rice_revenue_trend_region.png", "GSO V06.13/14 province rice area & yield (24 provinces, area-weighted); FAOSTAT farm-gate price deflated by WDI CPI")
to_csv(agg, "eda_rice_revenue_region_year.csv", index=False)

# ---------------------------------------------------------------- F13 rice revenue by province, latest year
p24 = pv[pv.year == 2024].copy()
fig, axs = plt.subplots(1, 2, figsize=(12, 6.2)); fig.subplots_adjust(wspace=.45)
for ax_, col, ttl, fmt in [(axs[0], "revenue_mvnd_ha", T("Doanh thu/ha gieo trồng (triệu VND)", "Revenue per sown ha (million VND)"), "{:.0f}"),
                           (axs[1], "rev_total_bn", T("Tổng doanh thu lúa của tỉnh (nghìn tỷ VND/năm)", "Province total (trillion VND/year)"), "{:.1f}")]:
    s = p24.sort_values(col)
    vals = s[col] / (1000 if col == "rev_total_bn" else 1)
    ax_.barh([PN(n) for n in s.name], vals, color=[BLUE if r == "RRD" else ORANGE for r in s.region], height=.72)
    for i, v in enumerate(vals):
        ax_.text(v, i, " " + fmt.format(v), va="center", fontsize=7.5, color=TXT2)
    ax_.set_title(ttl, fontsize=10.5); ax_.grid(axis="y", visible=False); ax_.tick_params(axis="y", labelsize=8.5)
    ax_.set_xlim(0, vals.max() * 1.15)
from matplotlib.patches import Patch
axs[1].legend(handles=[Patch(color=BLUE, label=T("ĐBSH", "RRD")), Patch(color=ORANGE, label=T("ĐBSCL", "MRD"))], loc="lower right", fontsize=8.5)
top, bot = p24.nlargest(1, "revenue_mvnd_ha").iloc[0], p24.nsmallest(1, "revenue_mvnd_ha").iloc[0]
note("rice_revenue_per_ha_2024_max_min", f"{top['name']} {top.revenue_mvnd_ha:.1f}, {bot['name']} {bot.revenue_mvnd_ha:.1f} tr/ha", "nominal, per sown ha")
t1 = p24.nlargest(1, "rev_total_bn").iloc[0]
note("rice_revenue_total_2024_max", f"{t1['name']} {t1.rev_total_bn/1000:.1f} nghìn tỷ VND", "nominal")
suptitle(fig, "Doanh thu lúa theo tỉnh năm 2024: ĐBSCL cao hơn cả trên mỗi ha lẫn tổng", y=1.0)
save(fig, "fig13_rice_revenue_by_province_2024.png", "GSO V06.13/14 (2024 preliminary); FAOSTAT 2024 farm-gate price, nominal, same price for all provinces")

to_csv(pd.DataFrame(NUM), "eda_economic_numbers.csv", index=False)
for r in NUM:
    print(f"{r['key']}: {r['value']}")

Displaying 09_eda_economic.py.
Previous