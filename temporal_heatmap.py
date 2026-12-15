import json
from typing import Any


PALETTES = {
    "YlOrRd": [
        "#ffffcc", "#ffeda0", "#fed976", "#feb24c",
        "#fd8d3c", "#fc4e2a", "#e31a1c", "#bd0026", "#800026",
    ],
    "Viridis": [
        "#440154", "#482878", "#3e4989", "#31688e",
        "#26828e", "#1f9e89", "#35b779", "#6ece58", "#b5de2b", "#fde725",
    ],
    "Blues": [
        "#f7fbff", "#deebf7", "#c6dbef", "#9ecae1",
        "#6baed6", "#4292c6", "#2171b5", "#08519c", "#08306b",
    ],
    "Plasma": [
        "#0d0887", "#46039f", "#7201a8", "#9c179e",
        "#bd3786", "#d8576b", "#ed7953", "#fb9f3a", "#fdca26", "#f0f921",
    ],
    "Turbo": [
        "#30123b", "#4662d7", "#36aaf9", "#1ae4b6",
        "#72fe5e", "#c8ef34", "#faba39", "#f66b19", "#ca2a04", "#7a0403",
    ],
    "Greens": [
        "#f7fcf5", "#e5f5e0", "#c7e9c0", "#a1d99b",
        "#74c476", "#41ab5d", "#238b45", "#006d2c", "#00441b",
    ],
}


def build_temporal_heatmap_html(payload: dict[str, Any]) -> str:
    """Build a self-contained 60fps MapLibre GL JS temporal heatmap + ranking HTML widget."""
    payload_json = json.dumps(payload, ensure_ascii=False)
    palettes_json = json.dumps(PALETTES, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<link rel="stylesheet" href="https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.css" />
<style>
  :root {{
    --bg: #ffffff;
    --panel: #f8fafc;
    --border: #e2e8f0;
    --text: #0f172a;
    --muted: #64748b;
    --accent: #0f766e;
    --accent-soft: #ccfbf1;
    --radius: 12px;
  }}

  * {{ box-sizing: border-box; }}

  body {{
    margin: 0;
    padding: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
    color: var(--text);
    background: transparent;
    overflow-x: hidden;
  }}

  .shell {{
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}

  /* Playback & Mode Toolbar */
  .toolbar {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 10px;
    padding: 9px 12px;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: var(--radius);
  }}

  .play-group {{
    display: flex;
    align-items: center;
    gap: 6px;
  }}

  .btn {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    height: 36px;
    padding: 0 14px;
    border-radius: 9px;
    border: 1px solid var(--border);
    background: #fff;
    color: var(--text);
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    transition: background-color 150ms ease, border-color 150ms ease, transform 120ms ease;
    user-select: none;
  }}

  .btn:hover {{ background: #f1f5f9; border-color: #cbd5e1; }}
  .btn:active {{ transform: scale(0.98); }}
  .btn:focus-visible {{ outline: 2px solid var(--accent); outline-offset: 2px; }}

  .btn-primary {{
    background: var(--accent);
    border-color: var(--accent);
    color: #fff;
    min-width: 108px;
  }}
  .btn-primary:hover {{ background: #0d9488; border-color: #0d9488; }}

  .btn-icon {{
    width: 36px;
    padding: 0;
  }}

  .year-readout {{
    display: flex;
    align-items: baseline;
    gap: 8px;
    min-width: 128px;
  }}

  .year-big {{
    font-size: 26px;
    font-weight: 800;
    font-variant-numeric: tabular-nums;
    letter-spacing: -0.02em;
    color: var(--text);
    line-height: 1;
  }}

  .year-sub {{
    font-size: 11px;
    font-weight: 600;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
  }}

  .scrubber-wrap {{
    flex: 1 1 240px;
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 200px;
  }}

  /* Native range slider styling (Modern Web Guidance) */
  input[type="range"].timeline-slider {{
    --slider-track-size: 0.45rem;
    --slider-thumb-size: 1.15rem;
    --slider-track-radius: 999px;
    --slider-thumb-radius: 50%;
    --slider-track-color: #cbd5e1;
    --slider-fill-color: #0f766e;
    --slider-thumb-color: #0f766e;
    --attr-min: 1995;
    --attr-max: 2024;
    --control-value: 1995;
    --slider-progress: calc(
      (var(--control-value) - var(--attr-min)) /
      (var(--attr-max) - var(--attr-min)) * 100%
    );

    appearance: none;
    inline-size: 100%;
    block-size: 28px;
    margin: 0;
    padding: 0;
    border: 0;
    background: transparent;
    cursor: pointer;
  }}

  input[type="range"].timeline-slider::-webkit-slider-runnable-track {{
    block-size: var(--slider-track-size);
    border: 0;
    border-radius: var(--slider-track-radius);
    background: linear-gradient(
      to right,
      var(--slider-fill-color) var(--slider-progress),
      var(--slider-track-color) var(--slider-progress)
    );
  }}

  input[type="range"].timeline-slider::-webkit-slider-thumb {{
    -webkit-appearance: none;
    appearance: none;
    inline-size: var(--slider-thumb-size);
    block-size: var(--slider-thumb-size);
    margin-block-start: calc((var(--slider-track-size) - var(--slider-thumb-size)) / 2);
    border: 2px solid #ffffff;
    border-radius: var(--slider-thumb-radius);
    background: var(--slider-thumb-color);
    box-shadow: 0 1px 4px rgba(15, 23, 42, 0.25);
  }}

  input[type="range"].timeline-slider::-moz-range-track {{
    block-size: var(--slider-track-size);
    border: 0;
    border-radius: var(--slider-track-radius);
    background: var(--slider-track-color);
  }}

  input[type="range"].timeline-slider::-moz-range-progress {{
    block-size: var(--slider-track-size);
    border-radius: var(--slider-track-radius);
    background: var(--slider-fill-color);
  }}

  input[type="range"].timeline-slider::-moz-range-thumb {{
    inline-size: var(--slider-thumb-size);
    block-size: var(--slider-thumb-size);
    border: 2px solid #ffffff;
    border-radius: var(--slider-thumb-radius);
    background: var(--slider-thumb-color);
    box-shadow: 0 1px 4px rgba(15, 23, 42, 0.25);
  }}

  input[type="range"].timeline-slider:focus-visible {{
    outline: 2px solid var(--slider-fill-color);
    outline-offset: 3px;
  }}

  .ticks {{
    display: flex;
    justify-content: space-between;
    padding: 0 2px;
  }}

  .tick-btn {{
    border: 0;
    background: transparent;
    padding: 0 3px;
    font-size: 11px;
    font-weight: 600;
    color: var(--muted);
    cursor: pointer;
    font-variant-numeric: tabular-nums;
    border-radius: 4px;
  }}
  .tick-btn:hover {{ color: var(--accent); background: #e2e8f0; }}

  .segmented {{
    display: inline-flex;
    background: #e2e8f0;
    padding: 3px;
    border-radius: 9px;
    gap: 2px;
  }}

  .seg-btn {{
    border: 0;
    background: transparent;
    color: #475569;
    font-size: 12px;
    font-weight: 600;
    padding: 6px 10px;
    border-radius: 7px;
    cursor: pointer;
    transition: background-color 150ms ease, color 150ms ease;
    white-space: nowrap;
  }}

  .seg-btn.active {{
    background: #ffffff;
    color: var(--text);
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08);
  }}

  .toggle-pill {{
    display: inline-flex;
    align-items: center;
    gap: 5px;
    height: 32px;
    padding: 0 10px;
    border-radius: 9px;
    border: 1px solid var(--border);
    background: #fff;
    font-size: 12px;
    font-weight: 600;
    color: #475569;
    cursor: pointer;
  }}

  .toggle-pill.active {{
    background: var(--accent-soft);
    border-color: #5eead4;
    color: #0f766e;
  }}

  /* Main Split Grid */
  .main-grid {{
    display: grid;
    grid-template-columns: minmax(0, 1.55fr) minmax(300px, 1fr);
    gap: 14px;
    align-items: stretch;
  }}

  @media (max-width: 900px) {{
    .main-grid {{
      grid-template-columns: 1fr;
    }}
  }}

  .map-card {{
    position: relative;
    height: 555px;
    border-radius: var(--radius);
    overflow: hidden;
    border: 1px solid var(--border);
    background: #e2e8f0;
  }}

  #map {{
    width: 100%;
    height: 100%;
  }}

  #province-svg-overlay {{
    position: absolute;
    inset: 0;
    z-index: 3;
    width: 100%;
    height: 100%;
    pointer-events: none;
  }}

  .map-overlay-legend {{
    position: absolute;
    top: 12px;
    left: 12px;
    z-index: 5;
    background: rgba(255, 255, 255, 0.92);
    backdrop-filter: blur(8px);
    border: 1px solid rgba(226, 232, 240, 0.9);
    border-radius: 10px;
    padding: 9px 12px;
    min-width: 210px;
    box-shadow: 0 4px 12px rgba(15, 23, 42, 0.08);
    pointer-events: none;
  }}

  .legend-title {{
    font-size: 11px;
    font-weight: 700;
    color: var(--text);
    margin-bottom: 6px;
    display: flex;
    justify-content: space-between;
    gap: 8px;
  }}

  .legend-bar {{
    height: 10px;
    border-radius: 999px;
    border: 1px solid rgba(15, 23, 42, 0.08);
  }}

  .legend-ticks {{
    display: flex;
    justify-content: space-between;
    font-size: 10px;
    font-weight: 600;
    color: var(--muted);
    margin-top: 4px;
    font-variant-numeric: tabular-nums;
  }}

  .map-reset-btn {{
    position: absolute;
    top: 12px;
    right: 50px;
    z-index: 5;
    display: none;
    align-items: center;
    gap: 5px;
    padding: 7px 11px;
    border-radius: 8px;
    border: 1px solid var(--border);
    background: rgba(255, 255, 255, 0.95);
    color: var(--text);
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.12);
  }}
  .map-reset-btn.visible {{ display: inline-flex; }}

  .centroid-pill {{
    position: absolute;
    bottom: 12px;
    left: 12px;
    z-index: 5;
    background: rgba(15, 23, 42, 0.84);
    color: #f8fafc;
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 11px;
    font-weight: 500;
    display: flex;
    align-items: center;
    gap: 7px;
    pointer-events: none;
    font-variant-numeric: tabular-nums;
  }}
  .centroid-dot {{
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #38bdf8;
    box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.35);
  }}

  .centroid-marker-start {{
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: #ffffff;
    border: 2.5px solid #0284c7;
    box-shadow: 0 1px 4px rgba(15, 23, 42, 0.25);
  }}

  .centroid-marker-head {{
    width: 14px;
    height: 14px;
    border-radius: 50%;
    background: #0ea5e9;
    border: 2.5px solid #ffffff;
    box-shadow: 0 0 0 4px rgba(14, 165, 233, 0.28), 0 2px 6px rgba(15, 23, 42, 0.3);
  }}

  .map-tooltip {{
    position: absolute;
    z-index: 10;
    pointer-events: none;
    opacity: 0;
    background: rgba(15, 23, 42, 0.94);
    color: #f8fafc;
    padding: 9px 12px;
    border-radius: 9px;
    font-size: 12px;
    line-height: 1.45;
    min-width: 175px;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.25);
    transition: opacity 100ms ease;
    transform: translate(12px, -50%);
  }}
  .map-tooltip.visible {{ opacity: 1; }}
  .tt-name {{ font-weight: 700; font-size: 13px; color: #ffffff; margin-bottom: 2px; }}
  .tt-val {{ font-variant-numeric: tabular-nums; color: #5eead4; font-weight: 700; }}
  .tt-meta {{ font-size: 11px; color: #cbd5e1; font-variant-numeric: tabular-nums; }}

  /* Right Side Live Panel */
  .side-panel {{
    display: flex;
    flex-direction: column;
    gap: 8px;
    height: 555px;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 10px 12px;
  }}

  .kpi-strip {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
  }}

  .kpi-box {{
    background: #ffffff;
    border: 1px solid var(--border);
    border-radius: 9px;
    padding: 8px 10px;
  }}

  .kpi-label {{
    font-size: 11px;
    font-weight: 600;
    color: var(--muted);
  }}

  .kpi-val {{
    font-size: 17px;
    font-weight: 800;
    color: var(--text);
    font-variant-numeric: tabular-nums;
    margin-top: 2px;
  }}

  .kpi-delta {{
    font-size: 11px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    margin-top: 1px;
  }}
  .delta-up {{ color: #059669; }}
  .delta-down {{ color: #dc2626; }}
  .delta-flat {{ color: var(--muted); }}

  /* Ranking List with smooth FLIP Y translation */
  .ranking-header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 13px;
    font-weight: 700;
    color: var(--text);
  }}

  .ranking-container {{
    position: relative;
    flex: 1 1 auto;
    min-height: 286px;
    overflow: hidden;
  }}

  .rank-row {{
    position: absolute;
    left: 0;
    right: 0;
    height: 21px;
    display: grid;
    grid-template-columns: 20px 88px 1fr 68px;
    align-items: center;
    gap: 6px;
    padding: 0 4px;
    border-radius: 6px;
    cursor: pointer;
    transition: transform 280ms cubic-bezier(0.22, 1, 0.36, 1), background-color 140ms ease, opacity 160ms ease;
    will-change: transform;
  }}

  @media (prefers-reduced-motion: reduce) {{
    .rank-row {{
      transition: background-color 140ms ease, opacity 160ms ease;
    }}
  }}

  .rank-row:hover {{ background: #e2e8f0; }}
  .rank-row.selected {{ background: #ccfbf1; }}
  .rank-row.dimmed {{ opacity: 0.38; }}

  .rank-pos {{
    font-size: 11px;
    font-weight: 700;
    color: var(--muted);
    text-align: right;
    font-variant-numeric: tabular-nums;
  }}

  .rank-name {{
    font-size: 12px;
    font-weight: 600;
    color: var(--text);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}

  .rank-bar-track {{
    display: block;
    height: 10px;
    background: #e2e8f0;
    border-radius: 999px;
    overflow: hidden;
  }}

  .rank-bar-fill {{
    display: block;
    height: 100%;
    border-radius: 999px;
    width: 0%;
    will-change: width;
  }}

  .rank-val {{
    font-size: 11.5px;
    font-weight: 700;
    color: var(--text);
    text-align: right;
    font-variant-numeric: tabular-nums;
  }}

  /* Sparkline */
  .spark-card {{
    background: #ffffff;
    border: 1px solid var(--border);
    border-radius: 9px;
    padding: 8px 10px 6px;
  }}

  .spark-title {{
    display: flex;
    justify-content: space-between;
    font-size: 11px;
    font-weight: 600;
    color: var(--muted);
    margin-bottom: 4px;
  }}

  #sparkline {{
    width: 100%;
    height: 68px;
    display: block;
    cursor: pointer;
  }}

  .fallback-msg {{
    display: none;
    padding: 24px;
    text-align: center;
    color: #991b1b;
    background: #fef2f2;
    font-size: 14px;
    font-weight: 600;
  }}
</style>
</head>
<body>
<div class="shell">
  <div class="toolbar">
    <div class="play-group">
      <button type="button" id="play-btn" class="btn btn-primary">▶ Phát</button>
      <button type="button" id="reset-btn" class="btn btn-icon" title="Về năm đầu" aria-label="Về năm đầu">↺</button>
    </div>

    <div class="year-readout">
      <span id="year-display" class="year-big">1995</span>
      <span id="year-sub" class="year-sub"></span>
    </div>

    <div class="scrubber-wrap">
      <input
        type="range"
        id="time-slider"
        class="timeline-slider"
        aria-label="Dòng thời gian theo năm"
        min="1995"
        max="2024"
        step="0.02"
        value="1995"
      />
      <div id="ticks" class="ticks"></div>
    </div>

    <div class="segmented" role="group" aria-label="Tốc độ phát">
      <button type="button" class="seg-btn speed-btn" data-speed="0.6">0.5x</button>
      <button type="button" class="seg-btn speed-btn active" data-speed="1.3">1x</button>
      <button type="button" class="seg-btn speed-btn" data-speed="2.6">2x</button>
      <button type="button" class="seg-btn speed-btn" data-speed="5.2">4x</button>
    </div>

    <div class="segmented" role="group" aria-label="Kiểu hiển thị bản đồ">
      <button type="button" class="seg-btn mode-btn active" data-mode="hybrid">Kết hợp</button>
      <button type="button" class="seg-btn mode-btn" data-mode="heatmap">Heatmap</button>
      <button type="button" class="seg-btn mode-btn" data-mode="choropleth">Tô màu tỉnh</button>
    </div>

    <button type="button" id="trail-btn" class="toggle-pill active" title="Hiển thị đường dịch chuyển trọng tâm">
      📍 Quỹ đạo
    </button>
    <button type="button" id="loop-btn" class="toggle-pill active" title="Tự động lặp lại">
      🔁 Lặp
    </button>
  </div>

  <div class="main-grid">
    <div class="map-card">
      <div id="map"></div>
      <div id="fallback-msg" class="fallback-msg">
        Không thể tải thư viện bản đồ MapLibre GL JS. Vui lòng kiểm tra kết nối mạng.
      </div>
      <div class="map-overlay-legend">
        <div class="legend-title">
          <span id="legend-metric"></span>
          <span id="legend-badge"></span>
        </div>
        <div id="legend-bar" class="legend-bar"></div>
        <div class="legend-ticks">
          <span id="leg-min"></span>
          <span id="leg-mid"></span>
          <span id="leg-max"></span>
        </div>
      </div>
      <button type="button" id="map-reset-cam" class="map-reset-btn">↩ Toàn vùng ĐBSCL</button>
      <div id="centroid-pill" class="centroid-pill">
        <span class="centroid-dot"></span>
        <span id="centroid-text">Trọng tâm giá trị đang dịch chuyển...</span>
      </div>
      <div id="map-tooltip" class="map-tooltip"></div>
    </div>

    <div class="side-panel">
      <div class="kpi-strip">
        <div class="kpi-box">
          <div id="kpi-agg-label" class="kpi-label">Toàn vùng</div>
          <div id="kpi-agg-val" class="kpi-val">—</div>
          <div id="kpi-agg-delta" class="kpi-delta delta-flat">—</div>
        </div>
        <div class="kpi-box">
          <div class="kpi-label">Dẫn đầu hiện tại</div>
          <div id="kpi-top-name" class="kpi-val">—</div>
          <div id="kpi-top-val" class="kpi-delta delta-flat">—</div>
        </div>
      </div>

      <div class="ranking-header">
        <span>Xếp hạng dịch chuyển theo tỉnh</span>
        <span style="font-size:11px;font-weight:500;color:#64748b;">Nhấn tỉnh để phóng to</span>
      </div>

      <div id="ranking-container" class="ranking-container"></div>

      <div class="spark-card">
        <div class="spark-title">
          <span id="spark-label">Xu hướng toàn vùng</span>
          <span id="spark-range"></span>
        </div>
        <svg id="sparkline" viewBox="0 0 360 68" preserveAspectRatio="none"></svg>
      </div>
    </div>
  </div>
</div>

<script src="https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js"></script>
<script>
(function() {{
  const DATA = {payload_json};
  const PALETTES = {palettes_json};

  if (typeof maplibregl === "undefined") {{
    document.getElementById("fallback-msg").style.display = "block";
    return;
  }}

  const years = DATA.years;
  const minYear = years[0];
  const maxYear = years[years.length - 1];
  const nYears = years.length;
  const provinces = DATA.provinces; // array of {{ pid, name, lon, lat, values: [y0..yn] }}
  const nProv = provinces.length;
  const colors = PALETTES[DATA.palette] || PALETTES.YlOrRd;
  const baseOpacity = DATA.opacity;
  const useLog = DATA.use_log;
  const filterMin = DATA.filter_min;
  const filterMax = DATA.filter_max;
  const globalMin = DATA.global_min;
  const globalMax = DATA.global_max;
  const isSumAgg = DATA.agg_mode === "sum";

  // Precompute hex -> rgb for fast 60fps interpolation
  const rgbStops = colors.map(hex => {{
    const h = hex.replace("#", "");
    return [
      parseInt(h.slice(0, 2), 16),
      parseInt(h.slice(2, 4), 16),
      parseInt(h.slice(4, 6), 16),
    ];
  }});

  function samplePalette(t) {{
    const clamped = Math.max(0, Math.min(1, t));
    const scaled = clamped * (rgbStops.length - 1);
    const i0 = Math.floor(scaled);
    const i1 = Math.min(i0 + 1, rgbStops.length - 1);
    const f = scaled - i0;
    const r = Math.round(rgbStops[i0][0] + (rgbStops[i1][0] - rgbStops[i0][0]) * f);
    const g = Math.round(rgbStops[i0][1] + (rgbStops[i1][1] - rgbStops[i0][1]) * f);
    const b = Math.round(rgbStops[i0][2] + (rgbStops[i1][2] - rgbStops[i0][2]) * f);
    return `rgb(${{r}},${{g}},${{b}})`;
  }}

  function transformVal(v) {{
    if (v === null || v === undefined || Number.isNaN(v)) return null;
    return useLog ? Math.log10(Math.max(v, 0.1)) : v;
  }}

  const tLo = transformVal(globalMin);
  const tHi = transformVal(globalMax);
  const tSpan = (tHi - tLo) > 1e-9 ? (tHi - tLo) : 1;

  function normalizeVal(v) {{
    const tv = transformVal(v);
    if (tv === null) return null;
    return Math.max(0, Math.min(1, (tv - tLo) / tSpan));
  }}

  function formatNumber(v) {{
    if (v === null || v === undefined || Number.isNaN(v)) return "—";
    if (DATA.decimals === 0) return Math.round(v).toLocaleString("vi-VN");
    return v.toLocaleString("vi-VN", {{
      minimumFractionDigits: DATA.decimals,
      maximumFractionDigits: DATA.decimals,
    }});
  }}

  // Fritsch-Carlson Monotone Cubic Hermite slopes per province for C1 smooth transitions without overshoot
  function computeMonotoneSlopes(vals) {{
    const n = vals.length;
    const m = new Array(n).fill(0);
    const d = new Array(n - 1).fill(null);

    for (let i = 0; i < n - 1; i++) {{
      if (vals[i] !== null && vals[i + 1] !== null) {{
        d[i] = vals[i + 1] - vals[i];
      }}
    }}

    for (let i = 1; i < n - 1; i++) {{
      const d0 = d[i - 1];
      const d1 = d[i];
      if (d0 === null || d1 === null) {{
        m[i] = 0;
      }} else if (d0 * d1 <= 0) {{
        m[i] = 0;
      }} else {{
        // Harmonic mean keeps curve strictly monotone
        m[i] = (2 * d0 * d1) / (d0 + d1);
      }}
    }}

    if (d[0] !== null) m[0] = d[0];
    if (d[n - 2] !== null) m[n - 1] = d[n - 2];

    for (let i = 0; i < n - 1; i++) {{
      if (d[i] === null) continue;
      if (Math.abs(d[i]) < 1e-9) {{
        m[i] = 0;
        m[i + 1] = 0;
      }} else {{
        const a = m[i] / d[i];
        const b = m[i + 1] / d[i];
        const s = a * a + b * b;
        if (s > 9) {{
          const tau = 3 / Math.sqrt(s);
          m[i] = tau * a * d[i];
          m[i + 1] = tau * b * d[i];
        }}
      }}
    }}
    return m;
  }}

  const provSlopes = provinces.map(p => computeMonotoneSlopes(p.values));

  function evalProvinceAt(pIdx, tYear) {{
    const vals = provinces[pIdx].values;
    const slopes = provSlopes[pIdx];
    const clamped = Math.max(minYear, Math.min(maxYear, tYear));
    const idx = Math.min(nYears - 2, Math.max(0, Math.floor(clamped - minYear)));
    const u = clamped - (minYear + idx);
    const v0 = vals[idx];
    const v1 = vals[idx + 1];

    if (v0 === null && v1 === null) return null;
    if (v0 === null) return u >= 0.5 ? v1 : null;
    if (v1 === null) return u < 0.5 ? v0 : null;

    const u2 = u * u;
    const u3 = u2 * u;
    const h00 = 2 * u3 - 3 * u2 + 1;
    const h10 = u3 - 2 * u2 + u;
    const h01 = -2 * u3 + 3 * u2;
    const h11 = u3 - u2;
    return h00 * v0 + h10 * slopes[idx] + h01 * v1 + h11 * slopes[idx + 1];
  }}

  // Precompute first valid baseline per province (for % change tooltip)
  const baselineFirst = provinces.map(p => {{
    for (let i = 0; i < nYears; i++) {{
      if (p.values[i] !== null && p.values[i] > 0) return {{ year: years[i], val: p.values[i] }};
    }}
    return null;
  }});

  // Compute regional aggregate series for sparkline
  const regionalSeries = years.map((yr, yi) => {{
    let sum = 0, cnt = 0;
    for (let p = 0; p < nProv; p++) {{
      const v = provinces[p].values[yi];
      if (v !== null) {{
        sum += v;
        cnt += 1;
      }}
    }}
    if (cnt === 0) return 0;
    return isSumAgg ? sum : sum / cnt;
  }});

  // Precompute annual weighted centroid trajectory points for smooth path lookup
  function computeCentroidAt(tYear, currentVals) {{
    let wSum = 0, lonSum = 0, latSum = 0;
    for (let i = 0; i < nProv; i++) {{
      const v = currentVals[i];
      if (v === null || v <= 0) continue;
      if (v < filterMin || v > filterMax) continue;
      wSum += v;
      lonSum += v * provinces[i].lon;
      latSum += v * provinces[i].lat;
    }}
    if (wSum <= 0) return null;
    return [lonSum / wSum, latSum / wSum];
  }}

  // Pre-sample trail every 0.25 years and record cumulative arc-length for exact line-gradient sync
  const trailSamples = [];
  let totalTrailLen = 0;
  for (let y = minYear; y <= maxYear + 1e-6; y += 0.25) {{
    const vals = provinces.map((_, i) => evalProvinceAt(i, y));
    const c = computeCentroidAt(y, vals);
    if (c) {{
      if (trailSamples.length > 0) {{
        const prev = trailSamples[trailSamples.length - 1].coord;
        totalTrailLen += Math.hypot(c[0] - prev[0], c[1] - prev[1]);
      }}
      trailSamples.push({{ y, coord: c, cumLen: totalTrailLen }});
    }}
  }}
  trailSamples.forEach(s => {{
    s.frac = totalTrailLen > 1e-9 ? s.cumLen / totalTrailLen : 0;
  }});

  function getTrailArcProgress(tYear) {{
    if (trailSamples.length < 2 || totalTrailLen <= 1e-9) return 0.001;
    for (let i = 0; i < trailSamples.length - 1; i++) {{
      const a = trailSamples[i];
      const b = trailSamples[i + 1];
      if (tYear <= b.y) {{
        const u = Math.max(0, Math.min(1, (tYear - a.y) / Math.max(1e-6, b.y - a.y)));
        return a.frac + (b.frac - a.frac) * u;
      }}
    }}
    return 1;
  }}

  // Build Legend
  document.getElementById("legend-metric").textContent = DATA.metric_label;
  document.getElementById("legend-badge").textContent = useLog ? "Thang log" : DATA.unit;
  document.getElementById("legend-bar").style.background = `linear-gradient(to right, ${{colors.join(", ")}})`;
  document.getElementById("leg-min").textContent = formatNumber(globalMin);
  document.getElementById("leg-mid").textContent = formatNumber((globalMin + globalMax) / 2);
  document.getElementById("leg-max").textContent = formatNumber(globalMax);

  // Build Timeline Year Ticks
  const ticksEl = document.getElementById("ticks");
  const stepTick = (maxYear - minYear) > 15 ? 5 : 2;
  for (let y = minYear; y <= maxYear; y++) {{
    if (y === minYear || y === maxYear || (y - minYear) % stepTick === 0) {{
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "tick-btn";
      btn.textContent = y;
      btn.addEventListener("click", () => {{
        pause();
        setTime(y);
      }});
      ticksEl.appendChild(btn);
    }}
  }}

  // Build Ranking DOM rows once (FLIP/transform reordered)
  const rankingContainer = document.getElementById("ranking-container");
  const rankRows = provinces.map((p, idx) => {{
    const row = document.createElement("div");
    row.className = "rank-row";
    row.innerHTML = `
      <span class="rank-pos"></span>
      <span class="rank-name" title="${{p.name}}">${{p.name}}</span>
      <span class="rank-bar-track"><span class="rank-bar-fill"></span></span>
      <span class="rank-val"></span>
    `;
    row.addEventListener("click", () => selectProvince(idx));
    rankingContainer.appendChild(row);
    return {{
      el: row,
      posEl: row.querySelector(".rank-pos"),
      fillEl: row.querySelector(".rank-bar-fill"),
      valEl: row.querySelector(".rank-val"),
    }};
  }});

  // Build Sparkline SVG
  const sparkSvg = document.getElementById("sparkline");
  document.getElementById("spark-label").textContent = isSumAgg
    ? `Tổng ${{DATA.metric_label.toLowerCase()}} (1995–2024)`
    : `Trung bình ${{DATA.metric_label.toLowerCase()}} (1995–2024)`;
  document.getElementById("spark-range").textContent = `${{minYear}} – ${{maxYear}}`;

  const spW = 360, spH = 68, spPadX = 6, spPadY = 8;
  const spMin = Math.min(...regionalSeries);
  const spMax = Math.max(...regionalSeries);
  const spSpan = (spMax - spMin) > 1e-9 ? (spMax - spMin) : 1;

  function spX(tYear) {{
    return spPadX + ((tYear - minYear) / Math.max(1, maxYear - minYear)) * (spW - 2 * spPadX);
  }}
  function spY(val) {{
    return spH - spPadY - ((val - spMin) / spSpan) * (spH - 2 * spPadY);
  }}

  const pathPts = regionalSeries.map((v, i) => `${{i === 0 ? "M" : "L"}}${{spX(years[i]).toFixed(1)}},${{spY(v).toFixed(1)}}`).join(" ");
  const areaPts = `${{pathPts}} L${{spX(maxYear).toFixed(1)}},${{spH - spPadY}} L${{spX(minYear).toFixed(1)}},${{spH - spPadY}} Z`;

  sparkSvg.innerHTML = `
    <defs>
      <linearGradient id="spGrad" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#0f766e" stop-opacity="0.28"/>
        <stop offset="100%" stop-color="#0f766e" stop-opacity="0.02"/>
      </linearGradient>
    </defs>
    <path d="${{areaPts}}" fill="url(#spGrad)" />
    <path d="${{pathPts}}" fill="none" stroke="#0f766e" stroke-width="2" stroke-linejoin="round" />
    <line id="sp-head-line" x1="${{spX(minYear)}}" y1="2" x2="${{spX(minYear)}}" y2="${{spH - 2}}" stroke="#0f172a" stroke-width="1.4" stroke-dasharray="3 2" />
    <circle id="sp-head-dot" cx="${{spX(minYear)}}" cy="${{spY(regionalSeries[0])}}" r="4" fill="#0f766e" stroke="#ffffff" stroke-width="1.5" />
  `;
  const spHeadLine = document.getElementById("sp-head-line");
  const spHeadDot = document.getElementById("sp-head-dot");

  function scrubSparkline(evt) {{
    const rect = sparkSvg.getBoundingClientRect();
    const frac = Math.max(0, Math.min(1, (evt.clientX - rect.left) / rect.width));
    const targetYear = minYear + frac * (maxYear - minYear);
    pause();
    setTime(targetYear);
  }}
  let sparkDragging = false;
  sparkSvg.addEventListener("pointerdown", e => {{
    sparkDragging = true;
    sparkSvg.setPointerCapture(e.pointerId);
    scrubSparkline(e);
  }});
  sparkSvg.addEventListener("pointermove", e => {{
    if (sparkDragging) scrubSparkline(e);
  }});
  sparkSvg.addEventListener("pointerup", () => {{ sparkDragging = false; }});

  // State
  const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let currentTime = prefersReducedMotion ? maxYear : minYear;
  let isPlaying = !prefersReducedMotion;
  let speed = 1.3; // years per second
  let loopEnabled = true;
  let displayMode = "hybrid"; // "hybrid" | "heatmap" | "choropleth"
  let showTrail = true;
  let selectedPid = null;
  let hoveredPid = null;
  let mapReady = false;

  const playBtn = document.getElementById("play-btn");
  const resetBtn = document.getElementById("reset-btn");
  const slider = document.getElementById("time-slider");
  const yearDisplay = document.getElementById("year-display");
  const yearSub = document.getElementById("year-sub");
  const trailBtn = document.getElementById("trail-btn");
  const loopBtn = document.getElementById("loop-btn");
  const mapResetCamBtn = document.getElementById("map-reset-cam");
  const centroidPill = document.getElementById("centroid-pill");
  const centroidText = document.getElementById("centroid-text");
  const tooltip = document.getElementById("map-tooltip");

  slider.min = minYear;
  slider.max = maxYear;
  slider.style.setProperty("--attr-min", minYear);
  slider.style.setProperty("--attr-max", maxYear);

  function syncPlayButton() {{
    playBtn.textContent = isPlaying ? "⏸ Tạm dừng" : "▶ Phát";
  }}

  function play() {{
    if (currentTime >= maxYear - 0.01) currentTime = minYear;
    isPlaying = true;
    syncPlayButton();
  }}

  function pause() {{
    isPlaying = false;
    syncPlayButton();
  }}

  playBtn.addEventListener("click", () => {{
    if (isPlaying) pause();
    else play();
  }});

  document.addEventListener("keydown", e => {{
    if (e.code === "Space" && e.target.tagName !== "INPUT" && e.target.tagName !== "BUTTON") {{
      e.preventDefault();
      if (isPlaying) pause();
      else play();
    }}
  }});

  resetBtn.addEventListener("click", () => {{
    currentTime = minYear;
    updateFrame(currentTime);
  }});

  slider.addEventListener("input", () => {{
    pause();
    setTime(parseFloat(slider.value));
  }});

  document.querySelectorAll(".speed-btn").forEach(btn => {{
    btn.addEventListener("click", () => {{
      document.querySelectorAll(".speed-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      speed = parseFloat(btn.dataset.speed);
    }});
  }});

  document.querySelectorAll(".mode-btn").forEach(btn => {{
    btn.addEventListener("click", () => {{
      document.querySelectorAll(".mode-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      displayMode = btn.dataset.mode;
      applyLayerVisibility();
      updateFrame(currentTime);
    }});
  }});

  trailBtn.addEventListener("click", () => {{
    showTrail = !showTrail;
    trailBtn.classList.toggle("active", showTrail);
    centroidPill.style.display = showTrail ? "flex" : "none";
    applyLayerVisibility();
    updateFrame(currentTime);
  }});

  loopBtn.addEventListener("click", () => {{
    loopEnabled = !loopEnabled;
    loopBtn.classList.toggle("active", loopEnabled);
  }});

  // Initialize MapLibre GL JS with fast inline Esri World Light Gray basemap (no API key, instant style.load)
  const BASE_STYLE = {{
    version: 8,
    glyphs: "https://tiles.openfreemap.org/fonts/{{fontstack}}/{{range}}.pbf",
    sources: {{
      esri: {{
        type: "raster",
        tiles: [
          "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{{z}}/{{y}}/{{x}}",
        ],
        tileSize: 256,
        attribution: "&copy; Esri, HERE, Garmin, OpenStreetMap",
      }},
    }},
    layers: [
      {{
        id: "esri-basemap",
        type: "raster",
        source: "esri",
      }},
    ],
  }};

  const map = new maplibregl.Map({{
    container: "map",
    center: [105.72, 9.95],
    zoom: 7.05,
    minZoom: 5.5,
    maxZoom: 11,
    attributionControl: true,
    style: BASE_STYLE,
  }});
  window.__map = map;

  map.addControl(new maplibregl.NavigationControl({{ showCompass: false }}), "top-right");

  function buildInterpolatedStops(paletteArr) {{
    const stops = [];
    const n = paletteArr.length;
    for (let i = 0; i < n; i++) {{
      stops.push(i / (n - 1), paletteArr[i]);
    }}
    return stops;
  }}

  function buildHeatmapColorExpr(paletteArr) {{
    const stops = [0, "rgba(0,0,0,0)"];
    const n = paletteArr.length;
    for (let i = 0; i < n; i++) {{
      const d = 0.08 + (i / (n - 1)) * 0.92;
      const alpha = Math.min(0.95, 0.35 + (i / (n - 1)) * 0.6);
      const h = paletteArr[i].replace("#", "");
      const r = parseInt(h.slice(0, 2), 16);
      const g = parseInt(h.slice(2, 4), 16);
      const b = parseInt(h.slice(4, 6), 16);
      stops.push(d, `rgba(${{r}},${{g}},${{b}},${{alpha.toFixed(2)}})`);
    }}
    return ["interpolate", ["linear"], ["heatmap-density"], ...stops];
  }}

  let startMarker = null;
  let headMarker = null;
  let cachedYear0 = -1;
  let lastTrailP = -1;
  let provinceSvgOverlay = null;
  const provinceSvgPaths = [];
  const latestSvgNorms = new Array(nProv).fill(null);
  const latestSvgVisible = new Array(nProv).fill(false);

  function geometryToProjectedPath(geometry) {{
    const polygons = geometry.type === "MultiPolygon"
      ? geometry.coordinates
      : [geometry.coordinates];
    const parts = [];

    polygons.forEach(polygon => {{
      polygon.forEach(ring => {{
        if (!ring || ring.length < 3) return;
        const commands = ring.map((coord, idx) => {{
          const point = map.project([coord[0], coord[1]]);
          return `${{idx === 0 ? "M" : "L"}}${{point.x.toFixed(2)}},${{point.y.toFixed(2)}}`;
        }});
        parts.push(commands.join(" ") + " Z");
      }});
    }});

    return parts.join(" ");
  }}

  function initProvinceSvgOverlay() {{
    provinceSvgOverlay = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    provinceSvgOverlay.id = "province-svg-overlay";

    DATA.provinces_geo.features.forEach(feature => {{
      const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("vector-effect", "non-scaling-stroke");
      path.setAttribute("stroke", "rgba(255,255,255,0.9)");
      path.setAttribute("stroke-width", "0.9");
      provinceSvgOverlay.appendChild(path);
      provinceSvgPaths.push({{ pid: feature.properties.pid, path, geometry: feature.geometry }});
    }});

    document.querySelector(".map-card").appendChild(provinceSvgOverlay);
    updateProvinceSvgOverlay();

    map.on("move", updateProvinceSvgOverlay);
    map.on("resize", updateProvinceSvgOverlay);
  }}

  function updateProvinceSvgOverlay() {{
    if (!provinceSvgOverlay || typeof map.project !== "function") return;
    const rect = map.getContainer().getBoundingClientRect();
    provinceSvgOverlay.setAttribute("viewBox", `0 0 ${{rect.width}} ${{rect.height}}`);

    provinceSvgPaths.forEach(item => {{
      item.path.setAttribute("d", geometryToProjectedPath(item.geometry));
      const norm = latestSvgNorms[item.pid];
      const visible = latestSvgVisible[item.pid];
      item.path.setAttribute("fill", visible && norm !== null
        ? samplePalette(norm)
        : "#e2e8f0");
      item.path.setAttribute("fill-opacity", visible
        ? Math.max(0.42, baseOpacity)
        : "0.55");
    }});
  }}

  function buildWeightExprForYearIdx(yIdx) {{
    const pairs = ["match", ["get", "pid"]];
    for (let i = 0; i < nProv; i++) {{
      const v = provinces[i].values[yIdx];
      const inRange = v !== null && v >= filterMin && v <= filterMax;
      const norm = inRange ? normalizeVal(v) : null;
      latestSvgNorms[i] = norm;
      latestSvgVisible[i] = inRange;
      pairs.push(i, norm !== null ? (0.12 + 0.88 * norm) : 0);
    }}
    pairs.push(0);
    return pairs;
  }}

  function applyLayerVisibility() {{
    if (!mapReady) return;
    const showChoro = displayMode === "hybrid" || displayMode === "choropleth";
    const showHeat = displayMode === "hybrid" || displayMode === "heatmap";

    map.setPaintProperty(
      "provinces-fill",
      "fill-opacity",
      showChoro
        ? [
            "case",
            ["==", ["feature-state", "visible"], false],
            0.16,
            displayMode === "hybrid" ? Math.max(0.22, baseOpacity * 0.42) : baseOpacity,
          ]
        : 0
    );

    ["rice-heatmap-a", "rice-heatmap-b"].forEach(id => {{
      if (map.getLayer(id)) {{
        map.setLayoutProperty(id, "visibility", showHeat ? "visible" : "none");
      }}
    }});

    const trailVis = showTrail ? "visible" : "none";
    ["centroid-trail-bg", "centroid-trail"].forEach(id => {{
      if (map.getLayer(id)) map.setLayoutProperty(id, "visibility", trailVis);
    }});
    if (startMarker) startMarker.getElement().style.display = showTrail ? "block" : "none";
    if (headMarker) headMarker.getElement().style.display = showTrail ? "block" : "none";
  }}

  function selectProvince(pid) {{
    if (selectedPid === pid) {{
      resetCamera();
      return;
    }}
    selectedPid = pid;
    const p = provinces[pid];
    mapResetCamBtn.classList.add("visible");
    if (mapReady) {{
      map.flyTo({{ center: [p.lon, p.lat], zoom: 8.2, duration: 750, essential: true }});
      for (let i = 0; i < nProv; i++) {{
        map.setFeatureState({{ source: "provinces", id: i }}, {{ selected: i === pid }});
      }}
    }}
    updateFrame(currentTime);
  }}

  function resetCamera() {{
    selectedPid = null;
    mapResetCamBtn.classList.remove("visible");
    if (mapReady) {{
      map.flyTo({{ center: [105.72, 9.95], zoom: 7.05, duration: 750, essential: true }});
      for (let i = 0; i < nProv; i++) {{
        map.setFeatureState({{ source: "provinces", id: i }}, {{ selected: false }});
      }}
    }}
    updateFrame(currentTime);
  }}

  mapResetCamBtn.addEventListener("click", resetCamera);

  function initOverlayLayers() {{
    if (map.getSource("provinces")) return;

    map.addSource("provinces", {{
      type: "geojson",
      data: DATA.provinces_geo,
      promoteId: "pid",
    }});

    map.addSource("heat-grid", {{
      type: "geojson",
      data: DATA.heat_grid_geo,
    }});

    map.addSource("province-labels-src", {{
      type: "geojson",
      data: {{
        type: "FeatureCollection",
        features: provinces.map(p => ({{
          type: "Feature",
          geometry: {{ type: "Point", coordinates: [p.lon, p.lat] }},
          properties: {{ name: p.name }},
        }})),
      }},
    }});

    map.addSource("centroid-trail-src", {{
      type: "geojson",
      lineMetrics: true,
      data: trailSamples.length >= 2
        ? {{
            type: "FeatureCollection",
            features: [{{
              type: "Feature",
              geometry: {{ type: "LineString", coordinates: trailSamples.map(s => s.coord) }},
              properties: {{}},
            }}],
          }}
        : {{ type: "FeatureCollection", features: [] }},
    }});

    map.addLayer({{
      id: "provinces-fill",
      type: "fill",
      source: "provinces",
      paint: {{
        "fill-color": [
          "case",
          ["==", ["feature-state", "visible"], false],
          "#e2e8f0",
          ["interpolate", ["linear"], ["coalesce", ["feature-state", "t"], 0], ...buildInterpolatedStops(colors)],
        ],
        "fill-opacity": Math.max(0.22, baseOpacity * 0.42),
      }},
    }});

    map.addLayer({{
      id: "rice-heatmap-a",
      type: "heatmap",
      source: "heat-grid",
      paint: {{
        "heatmap-weight": 0,
        "heatmap-intensity": ["interpolate", ["linear"], ["zoom"], 5.5, 0.32, 7.0, 0.42, 9.0, 0.52],
        "heatmap-color": buildHeatmapColorExpr(colors),
        "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 5.5, 13, 6.5, 19, 7.05, 27, 8.0, 48, 9.5, 110],
        "heatmap-opacity": baseOpacity,
      }},
    }});

    map.addLayer({{
      id: "rice-heatmap-b",
      type: "heatmap",
      source: "heat-grid",
      paint: {{
        "heatmap-weight": 0,
        "heatmap-intensity": ["interpolate", ["linear"], ["zoom"], 5.5, 0.32, 7.0, 0.42, 9.0, 0.52],
        "heatmap-color": buildHeatmapColorExpr(colors),
        "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 5.5, 13, 6.5, 19, 7.05, 27, 8.0, 48, 9.5, 110],
        "heatmap-opacity": 0,
      }},
    }});

    map.addLayer({{
      id: "provinces-outline",
      type: "line",
      source: "provinces",
      paint: {{
        "line-color": [
          "case",
          ["==", ["feature-state", "selected"], true],
          "#0f172a",
          ["==", ["feature-state", "hovered"], true],
          "#1e293b",
          "rgba(255, 255, 255, 0.85)",
        ],
        "line-width": [
          "case",
          ["==", ["feature-state", "selected"], true],
          2.8,
          ["==", ["feature-state", "hovered"], true],
          2.0,
          0.9,
        ],
      }},
    }});

    map.addLayer({{
      id: "centroid-trail-bg",
      type: "line",
      source: "centroid-trail-src",
      layout: {{ "line-cap": "round", "line-join": "round" }},
      paint: {{
        "line-width": 5,
        "line-opacity": 0.78,
        "line-gradient": [
          "interpolate", ["linear"], ["line-progress"],
          0, "#ffffff",
          0.001, "#ffffff",
          0.002, "rgba(255,255,255,0)",
          1, "rgba(255,255,255,0)",
        ],
      }},
    }});

    map.addLayer({{
      id: "centroid-trail",
      type: "line",
      source: "centroid-trail-src",
      layout: {{ "line-cap": "round", "line-join": "round" }},
      paint: {{
        "line-width": 2.6,
        "line-opacity": 0.95,
        "line-gradient": [
          "interpolate", ["linear"], ["line-progress"],
          0, "#0284c7",
          0.001, "#0284c7",
          0.002, "rgba(2,132,199,0)",
          1, "rgba(2,132,199,0)",
        ],
      }},
    }});

    const startEl = document.createElement("div");
    startEl.className = "centroid-marker-start";
    startMarker = new maplibregl.Marker({{ element: startEl }})
      .setLngLat(trailSamples.length > 0 ? trailSamples[0].coord : [105.72, 9.95])
      .addTo(map);

    const headEl = document.createElement("div");
    headEl.className = "centroid-marker-head";
    headMarker = new maplibregl.Marker({{ element: headEl }})
      .setLngLat(trailSamples.length > 0 ? trailSamples[0].coord : [105.72, 9.95])
      .addTo(map);

    map.addLayer({{
      id: "province-labels",
      type: "symbol",
      source: "province-labels-src",
      layout: {{
        "text-field": ["get", "name"],
        "text-font": ["Noto Sans Bold"],
        "text-size": ["interpolate", ["linear"], ["zoom"], 6, 10.5, 8.5, 13.5],
        "text-allow-overlap": false,
      }},
      paint: {{
        "text-color": "#0f172a",
        "text-halo-color": "rgba(255,255,255,0.92)",
        "text-halo-width": 1.8,
      }},
    }});

    // Hover & Click interaction
    map.on("mousemove", "provinces-fill", e => {{
      if (!e.features || !e.features.length) return;
      map.getCanvas().style.cursor = "pointer";
      const pid = e.features[0].properties.pid;
      if (hoveredPid !== pid) {{
        if (hoveredPid !== null) {{
          map.setFeatureState({{ source: "provinces", id: hoveredPid }}, {{ hovered: false }});
        }}
        hoveredPid = pid;
        map.setFeatureState({{ source: "provinces", id: hoveredPid }}, {{ hovered: true }});
      }}
      tooltip.style.left = `${{e.point.x}}px`;
      tooltip.style.top = `${{e.point.y}}px`;
      tooltip.classList.add("visible");
      renderTooltip(pid);
    }});

    map.on("mouseleave", "provinces-fill", () => {{
      map.getCanvas().style.cursor = "";
      if (hoveredPid !== null) {{
        map.setFeatureState({{ source: "provinces", id: hoveredPid }}, {{ hovered: false }});
      }}
      hoveredPid = null;
      tooltip.classList.remove("visible");
    }});

    map.on("click", "provinces-fill", e => {{
      if (!e.features || !e.features.length) return;
      selectProvince(e.features[0].properties.pid);
    }});

    mapReady = true;
    map.resize();
    initProvinceSvgOverlay();
    applyLayerVisibility();
    updateFrame(currentTime);
  }}

  map.on("style.load", initOverlayLayers);
  map.on("load", initOverlayLayers);

  let latestVals = new Array(nProv).fill(null);
  let latestRanks = new Array(nProv).fill(null);

  function renderTooltip(pid) {{
    if (pid === null) return;
    const p = provinces[pid];
    const v = latestVals[pid];
    const rank = latestRanks[pid];
    const base = baselineFirst[pid];
    let deltaHtml = "";
    if (v !== null && base && base.val > 0) {{
      const pct = ((v - base.val) / base.val) * 100;
      const sign = pct >= 0 ? "+" : "";
      deltaHtml = `<div class="tt-meta">So với ${{base.year}}: ${{sign}}${{pct.toFixed(1)}}%</div>`;
    }}
    tooltip.innerHTML = `
      <div class="tt-name">${{p.name}}</div>
      <div class="tt-val">${{v !== null ? formatNumber(v) + " " + DATA.unit : "Không có dữ liệu"}}</div>
      <div class="tt-meta">Xếp hạng: ${{rank ? "#" + rank + "/" + nProv : "—"}} · Năm ${{Math.round(currentTime)}}</div>
      ${{deltaHtml}}
    `;
  }}

  function setTime(tYear) {{
    currentTime = Math.max(minYear, Math.min(maxYear, tYear));
    updateFrame(currentTime);
  }}

  function updateFrame(tYear) {{
    const displayYr = Math.round(tYear);
    yearDisplay.textContent = displayYr;
    const monthApprox = Math.min(12, Math.max(1, Math.round((tYear - Math.floor(tYear)) * 12) + 1));
    yearSub.textContent = tYear < maxYear ? `T${{monthApprox}}/${{Math.floor(tYear)}}` : "Cuối kỳ";

    slider.value = tYear.toFixed(2);
    slider.setAttribute("aria-valuetext", `Năm ${{displayYr}}`);
    slider.style.setProperty("--control-value", tYear);

    const curVals = new Array(nProv);
    let aggSum = 0, aggCnt = 0;

    for (let i = 0; i < nProv; i++) {{
      const v = evalProvinceAt(i, tYear);
      curVals[i] = v;
      latestVals[i] = v;

      const inRange = v !== null && v >= filterMin && v <= filterMax;
      const norm = inRange ? normalizeVal(v) : null;

      if (v !== null && inRange) {{
        aggSum += v;
        aggCnt += 1;
      }}

      if (mapReady) {{
        map.setFeatureState(
          {{ source: "provinces", id: i }},
          {{ t: norm !== null ? norm : 0, visible: inRange }}
        );
      }}
    }}

    updateProvinceSvgOverlay();

    if (mapReady) {{
      // Double-buffered 60fps heatmap crossfade (updates weights only when integer year changes)
      const yIdx0 = Math.min(nYears - 2, Math.max(0, Math.floor(tYear - minYear)));
      const yIdx1 = Math.min(nYears - 1, yIdx0 + 1);
      const alpha = Math.max(0, Math.min(1, tYear - (minYear + yIdx0)));
      if (cachedYear0 !== yIdx0) {{
        cachedYear0 = yIdx0;
        map.setPaintProperty("rice-heatmap-a", "heatmap-weight", buildWeightExprForYearIdx(yIdx0));
        map.setPaintProperty("rice-heatmap-b", "heatmap-weight", buildWeightExprForYearIdx(yIdx1));
      }}
      const heatBaseOp = displayMode === "hybrid" ? Math.min(0.92, baseOpacity * 0.95) : baseOpacity;
      const showHeat = displayMode === "hybrid" || displayMode === "heatmap";
      map.setPaintProperty("rice-heatmap-a", "heatmap-opacity", showHeat ? (1 - alpha) * heatBaseOp : 0);
      map.setPaintProperty("rice-heatmap-b", "heatmap-opacity", showHeat ? alpha * heatBaseOp : 0);

      // Update Center-of-Gravity trail gradient & HTML markers
      if (showTrail) {{
        const headCoord = computeCentroidAt(tYear, curVals);
        const rawP = getTrailArcProgress(tYear);
        if (Math.abs(rawP - lastTrailP) >= 0.004 || rawP <= 0.002 || rawP >= 0.998) {{
          lastTrailP = rawP;
          const p0 = Math.max(0.001, Math.min(0.996, rawP));
          const p1 = Math.min(0.998, p0 + 0.002);
          map.setPaintProperty("centroid-trail-bg", "line-gradient", [
            "interpolate", ["linear"], ["line-progress"],
            0, "#ffffff",
            p0, "#ffffff",
            p1, "rgba(255,255,255,0)",
            1, "rgba(255,255,255,0)",
          ]);
          map.setPaintProperty("centroid-trail", "line-gradient", [
            "interpolate", ["linear"], ["line-progress"],
            0, "#0284c7",
            p0, "#0284c7",
            p1, "rgba(2,132,199,0)",
            1, "rgba(2,132,199,0)",
          ]);
        }}
        if (headCoord && headMarker) {{
          headMarker.setLngLat(headCoord);
          centroidText.textContent = `Trọng tâm: ${{headCoord[1].toFixed(2)}}°N, ${{headCoord[0].toFixed(2)}}°E`;
        }}
      }}
    }}

    // Update KPI & Ranking Bars
    const sorted = [];
    for (let i = 0; i < nProv; i++) {{
      sorted.push({{ pid: i, val: curVals[i] }});
    }}
    sorted.sort((a, b) => {{
      if (a.val === null && b.val === null) return a.pid - b.pid;
      if (a.val === null) return 1;
      if (b.val === null) return -1;
      return b.val - a.val;
    }});

    const rowHeight = Math.max(21, Math.floor((rankingContainer.clientHeight || 299) / nProv));
    const maxForBar = globalMax > 0 ? globalMax : 1;

    sorted.forEach((item, rankIdx) => {{
      const pid = item.pid;
      const v = item.val;
      const row = rankRows[pid];
      const inRange = v !== null && v >= filterMin && v <= filterMax;
      latestRanks[pid] = v !== null ? rankIdx + 1 : null;

      row.el.style.transform = `translateY(${{rankIdx * rowHeight}}px)`;
      row.el.classList.toggle("selected", selectedPid === pid);
      row.el.classList.toggle("dimmed", !inRange);
      row.posEl.textContent = v !== null ? rankIdx + 1 : "—";
      row.valEl.textContent = formatNumber(v);

      const norm = v !== null ? normalizeVal(v) : 0;
      const pctW = v !== null ? Math.max(2, (v / maxForBar) * 100) : 0;
      row.fillEl.style.width = `${{Math.min(100, pctW).toFixed(1)}}%`;
      row.fillEl.style.background = v !== null ? samplePalette(norm) : "#cbd5e1";
    }});

    // Regional KPI
    const aggVal = aggCnt > 0 ? (isSumAgg ? aggSum : aggSum / aggCnt) : null;
    document.getElementById("kpi-agg-label").textContent = isSumAgg ? "Tổng toàn vùng" : "Trung bình vùng";
    document.getElementById("kpi-agg-val").textContent = aggVal !== null ? `${{formatNumber(aggVal)}} ${{DATA.unit}}` : "—";

    const agg0 = regionalSeries[0];
    const aggDeltaEl = document.getElementById("kpi-agg-delta");
    if (aggVal !== null && agg0 > 0) {{
      const pct = ((aggVal - agg0) / agg0) * 100;
      const sign = pct >= 0 ? "+" : "";
      aggDeltaEl.textContent = `${{sign}}${{pct.toFixed(1)}}% so với ${{minYear}}`;
      aggDeltaEl.className = `kpi-delta ${{pct >= 0.2 ? "delta-up" : pct <= -0.2 ? "delta-down" : "delta-flat"}}`;
    }} else {{
      aggDeltaEl.textContent = "—";
      aggDeltaEl.className = "kpi-delta delta-flat";
    }}

    const topItem = sorted[0];
    if (topItem && topItem.val !== null) {{
      document.getElementById("kpi-top-name").textContent = provinces[topItem.pid].name;
      document.getElementById("kpi-top-val").textContent = `${{formatNumber(topItem.val)}} ${{DATA.unit}}`;
    }} else {{
      document.getElementById("kpi-top-name").textContent = "—";
      document.getElementById("kpi-top-val").textContent = "—";
    }}

    // Sparkline Playhead
    const xPos = spX(tYear);
    const idx0 = Math.min(nYears - 2, Math.max(0, Math.floor(tYear - minYear)));
    const frac = tYear - (minYear + idx0);
    const spInterp = regionalSeries[idx0] * (1 - frac) + regionalSeries[idx0 + 1] * frac;
    spHeadLine.setAttribute("x1", xPos.toFixed(1));
    spHeadLine.setAttribute("x2", xPos.toFixed(1));
    spHeadDot.setAttribute("cx", xPos.toFixed(1));
    spHeadDot.setAttribute("cy", spY(spInterp).toFixed(1));

    if (hoveredPid !== null) renderTooltip(hoveredPid);
  }}

  // 60fps requestAnimationFrame Loop
  let lastTs = null;
  function tick(ts) {{
    if (lastTs === null) lastTs = ts;
    const dt = Math.min(0.1, (ts - lastTs) / 1000);
    lastTs = ts;

    if (isPlaying) {{
      let nextTime = currentTime + dt * speed;
      if (nextTime >= maxYear) {{
        if (loopEnabled) {{
          nextTime = minYear;
        }} else {{
          nextTime = maxYear;
          pause();
        }}
      }}
      currentTime = nextTime;
      updateFrame(currentTime);
    }}
    requestAnimationFrame(tick);
  }}

  syncPlayButton();
  updateFrame(currentTime);
  requestAnimationFrame(tick);
}})();
</script>
</body>
</html>
"""
