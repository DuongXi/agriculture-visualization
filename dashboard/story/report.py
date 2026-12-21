"""Static PNG rendering for Plotly/Matplotlib figures and HTML report builder."""

import base64
import html
import io
import zipfile
from pathlib import Path
from typing import Any

import kaleido
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
import plotly.graph_objects as go

from dashboard.story.catalog import build_story_dashboard_catalog


def render_figures_to_png(
    figures: list[go.Figure | Figure],
    *,
    width: int = 1080,
    scale: float = 1.6,
) -> list[bytes]:
    """Render a batch of Plotly figures to static PNG bytes using one Kaleido session"""
    if not figures:
        return []
    images: list[bytes] = []
    started = False
    try:
        if any(isinstance(fig, go.Figure) for fig in figures):
            kaleido.start_sync_server()
            started = True
        for fig in figures:
            if isinstance(fig, go.Figure):
                fig_dict = fig.to_dict()
                h = int((fig_dict.get("layout") or {}).get("height") or 520)
                png_bytes = kaleido.calc_fig_sync(
                    fig_dict,
                    opts={"format": "png", "width": width, "height": h, "scale": scale},
                )
                images.append(png_bytes)
            else:
                buffer = io.BytesIO()
                fig.savefig(buffer, format="png", dpi=160, bbox_inches="tight")
                images.append(buffer.getvalue())
                plt.close(fig)
    finally:
        if started:
            try:
                kaleido.stop_sync_server()
            except Exception:
                pass
    return images


def chart_section(item: dict[str, Any], png_bytes: bytes) -> str:
    b64 = base64.b64encode(png_bytes).decode("ascii")
    alt = html.escape(item["title"])
    chart_html = f'<img class="chart-img" src="data:image/png;base64,{b64}" alt="{alt}" loading="lazy" />'
    return (
        '<section class="story-card">'
        f'<div class="part-badge">{html.escape(item["part"])} · {html.escape(item["category"])}</div>'
        f"<h2>{html.escape(item['title'])}</h2>"
        f'<p class="story-note"><b>Question:</b> {html.escape(item["question"])}</p>'
        f'<p class="story-note"><b>Key finding:</b> {html.escape(item["insight"])}</p>'
        f'<p class="decision-box"><b>Recommended action:</b> {html.escape(item["decision"])}</p>'
        f"{chart_html}"
        f'<p class="caveat">Data caveat: {html.escape(item["caveat"])}</p>'
        "</section>"
    )


def build_report_from_images(
    catalog: list[dict[str, Any]],
    png_list: list[bytes],
) -> str:
    """Assemble standalone HTML report directly from pre-rendered PNG bytes"""
    sections = [chart_section(item, png_bytes) for item, png_bytes in zip(catalog, png_list)]
    return (
        """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Environmental, Economic & Rice Stories: Mekong and Red River Deltas</title>
  <style>
    :root { color-scheme: light; font-family: Inter, "Segoe UI", sans-serif; }
    body { margin: 0; background: #f1f5f9; color: #172033; }
    header { padding: 34px max(22px, calc((100% - 1220px) / 2)); color: white;
      background: linear-gradient(120deg, #064e3b, #0f766e 55%, #1d4ed8); }
    header h1 { margin: 0 0 8px; font-size: clamp(1.6rem, 3.8vw, 2.4rem); }
    header p { max-width: 920px; margin: 0; line-height: 1.6; color: #e2f5ee; }
    main { max-width: 1220px; margin: 24px auto; padding: 0 16px 40px; }
    .story-card { margin: 20px 0; padding: 22px 22px 14px; background: white;
      border: 1px solid #dbe3ec; border-radius: 14px; box-shadow: 0 5px 16px #0f172a0b; }
    .part-badge { display: inline-block; padding: 3px 10px; border-radius: 999px;
      background: #ccfbf1; color: #0f766e; font-size: .78rem; font-weight: 700; margin-bottom: 8px; }
    .story-card h2 { margin: 0 0 8px; font-size: 1.25rem; }
    .story-note { max-width: 1050px; margin: 6px 0; color: #334155; line-height: 1.55; }
    .decision-box { margin: 10px 0 14px; padding: 10px 14px; background: #eff6ff;
      border-left: 4px solid #2563eb; border-radius: 6px; color: #1e3a8a; line-height: 1.5; white-space: pre-line; }
    .chart-img { display: block; width: 100%; height: auto; border: 1px solid #e2e8f0; border-radius: 8px; margin: 8px 0; }
    .caveat { margin: 8px 0 0; font-size: .86rem; color: #64748b; font-style: italic; }
    footer { padding: 10px 0 30px; text-align: center; color: #64748b; font-size: .9rem; }
  </style>
</head>
<body>
  <header>
    <h1>Two Deltas, Two Environmental and Economic Challenges (1995-2024)</h1>
    <p>"""
        + str(len(catalog))
        + """ charts based on available Gold and Silver data on production, climate, events, soils,
    salinity, pesticides, fertilizers and economics to support discussion and policy decisions.</p>
  </header>
  <main>
"""
        + "\n".join(sections)
        + """
  </main>
  <footer>Sources: tables in rice_yield/Gold and rice_yield/Silver, plus boundary files in geo/.</footer>
</body>
</html>
"""
    )


def save_charts_as_png(
    catalog: list[dict[str, Any]],
    png_list: list[bytes],
    output_dir: Path,
) -> list[Path]:
    """Save pre-rendered chart PNGs into output_dir using each chart's id as filename"""
    output_dir = output_dir.expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    saved_paths: list[Path] = []
    for item, png_bytes in zip(catalog, png_list):
        target = output_dir / f"{item['id']}.png"
        target.write_bytes(png_bytes)
        saved_paths.append(target)
    return saved_paths


def build_png_zip(items: list[dict[str, Any]]) -> bytes:
    """Bundle chart items containing 'id' and 'png_bytes' into a ZIP archive in memory"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for item in items:
            zf.writestr(f"{item['id']}.png", item["png_bytes"])
    return buf.getvalue()


def build_report(data: dict[str, Any], *, png_dir: Path | None = None) -> str:
    catalog = build_story_dashboard_catalog(data)
    png_list = render_figures_to_png([item["figure"] for item in catalog])
    if png_dir is not None:
        save_charts_as_png(catalog, png_list, png_dir)
    return build_report_from_images(catalog, png_list)
