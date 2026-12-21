"""Shared Plotly styling and color helpers for story charts"""

from typing import Any

import pandas as pd
import plotly.graph_objects as go


def base_layout(fig: go.Figure, *, height: int, title: str) -> go.Figure:
    fig.update_layout(
        template="plotly_white",
        height=height,
        title={"text": title, "font": {"size": 16}, "automargin": False},
        margin={"l": 75, "r": 45, "t": 100, "b": 78},
        hovermode=(
            "x unified"
            if any(t.type == "scatter" and getattr(t, "mode", "") != "markers" for t in fig.data)
            else "closest"
        ),
    )
    return fig


def add_line(
    figure: go.Figure,
    data: pd.DataFrame,
    *,
    x: str,
    y: str,
    name: str,
    color: str,
    row: int | None = None,
    col: int | None = None,
    dash: str = "solid",
    customdata: Any = None,
    showlegend: bool = True,
    y_label: str | None = None,
) -> None:
    trace = go.Scatter(
        x=data[x],
        y=data[y],
        mode="lines+markers",
        name=name,
        legendgroup=name,
        showlegend=showlegend,
        line={"color": color, "dash": dash, "width": 2.2},
        marker={"size": 4.5},
        customdata=customdata,
        hovertemplate=(
            f"<b>{name}</b><br>Year: %{{x}}<br>{y_label or name}: %{{y:,.2f}}"
            + ("<br>Provinces with data: %{customdata}" if customdata is not None else "")
            + "<extra></extra>"
        ),
    )
    if row is not None and col is not None:
        figure.add_trace(trace, row=row, col=col)
    else:
        figure.add_trace(trace)


def lerp_hex(c0: str, c1: str, t: float) -> str:
    t = max(0.0, min(1.0, float(t)))
    r0, g0, b0 = int(c0[1:3], 16), int(c0[3:5], 16), int(c0[5:7], 16)
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r = round(r0 + (r1 - r0) * t)
    g = round(g0 + (g1 - g0) * t)
    b = round(b0 + (b1 - b0) * t)
    return f"#{r:02x}{g:02x}{b:02x}"
