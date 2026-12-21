geo_common.py

"""Shared helpers: province polygons (GADM 4.1, 63 pre-2025 provinces), explicit name map,
and an ESA WorldCover 2021 cropland-fraction mask resampled onto any target grid.

Province names follow the team's tables: Hòa's `location` for RRD, Thái's names for MRD.
Matching uses GADM's ASCII VARNAME_1 to avoid Unicode-composition mismatches.
Hà Tây has no polygon: GADM's Hà Nội is the post-2008 boundary (includes former Hà Tây),
which corresponds to Hòa's harmonized `harm_rice_*` series for Hà Nội.
"""
import json
import os
import urllib.request

import numpy as np

os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("CPL_VSIL_CURL_ALLOWED_EXTENSIONS", ".vrt,.tif,.TIF")
os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "5")
os.environ.setdefault("GDAL_HTTP_RETRY_DELAY", "2")
os.environ.setdefault("VSI_CACHE", "TRUE")
os.environ.setdefault("GDAL_HTTP_TIMEOUT", "120")

PROVINCES = {  # GADM VARNAME_1 -> (team location name, region)
    "HaNoi": ("Hà Nội", "RRD"), "VinhPhuc": ("Vĩnh Phúc", "RRD"), "BacNinh": ("Bắc Ninh", "RRD"),
    "QuangNinh": ("Quảng Ninh", "RRD"), "HaiDuong": ("Hải Dương", "RRD"), "HaiPhong": ("Hải Phòng", "RRD"),
    "HungYen": ("Hưng Yên", "RRD"), "ThaiBinh": ("Thái Bình", "RRD"), "HaNam": ("Hà Nam", "RRD"),
    "NamDinh": ("Nam Định", "RRD"), "NinhBinh": ("Ninh Bình", "RRD"),
    "AnGiang": ("An Giang", "MRD"), "BacLieu": ("Bạc Liêu", "MRD"), "BenTre": ("Bến Tre", "MRD"),
    "CaMau": ("Cà Mau", "MRD"), "CanTho": ("Cần Thơ", "MRD"), "HauGiang": ("Hậu Giang", "MRD"),
    "KienGiang": ("Kiên Giang", "MRD"), "LongAn": ("Long An", "MRD"), "SocTrang": ("Sóc Trăng", "MRD"),
    "TienGiang": ("Tiền Giang", "MRD"), "TraVinh": ("Trà Vinh", "MRD"), "VinhLong": ("Vĩnh Long", "MRD"),
    "DongThap": ("Đồng Tháp", "MRD"),
}
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
TOKEN = "https://planetarycomputer.microsoft.com/api/sas/v1/token/{}"


def load_provinces(gadm_json, regions=("RRD", "MRD")):
    """Return list of dicts {location, region, gadm_name, geometry(shapely, EPSG:4326)}."""
    from shapely.geometry import shape
    d = json.load(open(gadm_json, encoding="utf-8"))
    out = []
    for f in d["features"]:
        key = f["properties"]["VARNAME_1"]
        if key in PROVINCES and PROVINCES[key][1] in regions:
            loc, reg = PROVINCES[key]
            out.append({"location": loc, "region": reg, "gadm_name": f["properties"]["NAME_1"],
                        "geometry": shape(f["geometry"])})
    expected = {k for k, v in PROVINCES.items() if v[1] in regions}
    found = {k for k, v in PROVINCES.items() if v[0] in {p["location"] for p in out}}
    assert found == expected, f"unmatched provinces: {expected - found}"
    return out


def stac_search(body):
    req = urllib.request.Request(STAC, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    feats, url = [], None
    while True:
        if url is None:
            r = json.load(urllib.request.urlopen(req, timeout=120))
        else:
            r = json.load(urllib.request.urlopen(url, timeout=120))
        feats += r["features"]
        nxt = [l for l in r.get("links", []) if l.get("rel") == "next"]
        if not nxt:
            return feats
        n = nxt[0]
        if n.get("method", "GET") == "POST":
            req = urllib.request.Request(n["href"], data=json.dumps(n["body"]).encode(),
                                         headers={"Content-Type": "application/json"})
            url = None
        else:
            url = n["href"]


def sas_token(collection):
    return json.load(urllib.request.urlopen(TOKEN.format(collection), timeout=60))["token"]


def cropland_fraction(dst_crs, dst_transform, dst_shape, bbox_wgs84, decimation=8):
    """Fraction (0-1) of ESA WorldCover 2021 class 40 (cropland) inside each target pixel."""
    import rasterio
    from rasterio.warp import reproject, Resampling
    from rasterio.windows import from_bounds
    items = [f for f in stac_search({"collections": ["esa-worldcover"], "bbox": list(bbox_wgs84), "limit": 100})
             if "_2021_" in f["id"]]
    tok = sas_token("esa-worldcover")
    out = np.full(dst_shape, np.nan, dtype="float32")
    for it in items:
        with rasterio.open("/vsicurl/" + it["assets"]["map"]["href"] + "?" + tok) as s:
            l, b, r, t = s.bounds
            ib = (max(l, bbox_wgs84[0]), max(b, bbox_wgs84[1]), min(r, bbox_wgs84[2]), min(t, bbox_wgs84[3]))
            if ib[0] >= ib[2] or ib[1] >= ib[3]:
                continue
            win = from_bounds(*ib, transform=s.transform).round_offsets().round_lengths()
            shp = (max(1, int(win.height // decimation)), max(1, int(win.width // decimation)))
            a = s.read(1, window=win, out_shape=shp)
            src_tr = s.window_transform(win) * s.window_transform(win).scale(win.width / shp[1], win.height / shp[0])
            binary = np.where(a == 0, np.nan, (a == 40).astype("float32"))
            tmp = np.full(dst_shape, np.nan, dtype="float32")
            reproject(binary, tmp, src_transform=src_tr, src_crs=s.crs, src_nodata=np.nan,
                      dst_transform=dst_transform, dst_crs=dst_crs, dst_nodata=np.nan,
                      resampling=Resampling.average)
            out = np.where(np.isnan(out), tmp, out)
    return out, [it["id"] for it in items]