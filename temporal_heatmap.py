import json
from pathlib import Path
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
}


def build_temporal_heatmap_html(payload: dict[str, Any]) -> str:
    """Load the standalone HTML template and inject its runtime payload."""
    template_path = Path(__file__).with_name("temporal_heatmap.html")
    template = template_path.read_text(encoding="utf-8")

    return (
        template
        .replace("__PAYLOAD_JSON__", json.dumps(payload, ensure_ascii=False))
        .replace("__PALETTES_JSON__", json.dumps(PALETTES, ensure_ascii=False))
    )
