"""
Plotly chart builders. Every function returns a JSON string (via
plotly.utils.PlotlyJSONEncoder) ready to be embedded in a template and
rendered client-side with Plotly.js.
"""

from __future__ import annotations

import json
from typing import Dict, List

import plotly.graph_objects as go
import plotly.utils

HOSPITAL_COLORS = {
    "primary": "#0f6e6e",
    "secondary": "#2a9d8f",
    "accent": "#e76f51",
    "warn": "#e9c46a",
    "danger": "#e63946",
    "muted": "#6c757d",
}


def _to_json(fig: go.Figure) -> str:
    fig.update_layout(
        template="plotly_white",
        margin=dict(l=40, r=20, t=50, b=40),
        font=dict(family="Inter, Segoe UI, sans-serif", size=12),
        legend=dict(orientation="h", y=-0.2),
    )
    return json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)


def bottleneck_bar_chart(rows: List[Dict]) -> str:
    labels = [r["stage"] for r in rows]
    medians = [r["median"] for r in rows]
    fig = go.Figure(go.Bar(
        x=medians, y=labels, orientation="h",
        marker_color=HOSPITAL_COLORS["primary"],
        text=[f"{m:.0f} min" for m in medians],
        textposition="outside",
    ))
    fig.update_layout(title="Median Delay by Workflow Stage (minutes)", height=max(350, 32 * len(labels)))
    fig.update_yaxes(autorange="reversed")
    return _to_json(fig)


def ranking_bar_chart(rows: List[Dict], title: str, top_n: int = 10) -> str:
    subset = rows[:top_n]
    labels = [r["name"] for r in subset]
    medians = [r["median"] for r in subset]
    fig = go.Figure(go.Bar(
        x=medians, y=labels, orientation="h",
        marker_color=HOSPITAL_COLORS["accent"],
        text=[f"{m:.0f} min ({r['cases']} cases)" for m, r in zip(medians, subset)],
        textposition="outside",
    ))
    fig.update_layout(title=title, height=max(350, 34 * len(labels)))
    fig.update_yaxes(autorange="reversed")
    return _to_json(fig)


def correlation_heatmap(labels: List[str], matrix: List[List[float]]) -> str:
    fig = go.Figure(go.Heatmap(
        z=matrix, x=labels, y=labels,
        colorscale="RdYlGn_r", zmid=0,
        text=[[f"{v:.2f}" for v in row] for row in matrix],
        texttemplate="%{text}",
    ))
    fig.update_layout(title="Stage Duration Correlation Matrix", height=600)
    return _to_json(fig)


def scatter_with_trendline(x: List[float], y: List[float], x_label: str, y_label: str) -> str:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="markers", marker=dict(color=HOSPITAL_COLORS["secondary"], size=6, opacity=0.6), name="Cases"))
    try:
        import numpy as np
        if len(x) > 1:
            coeffs = np.polyfit(x, y, 1)
            x_sorted = sorted(x)
            trend_y = [coeffs[0] * xi + coeffs[1] for xi in x_sorted]
            fig.add_trace(go.Scatter(x=x_sorted, y=trend_y, mode="lines", line=dict(color=HOSPITAL_COLORS["danger"], width=2), name="Trend"))
    except Exception:
        pass
    fig.update_layout(title=f"{x_label} vs {y_label}", xaxis_title=x_label, yaxis_title=y_label, height=450)
    return _to_json(fig)


def missing_values_chart(rows: List[Dict]) -> str:
    labels = [r["stage_label"] for r in rows]
    missing_pct = [r["missing_pct"] for r in rows]
    fig = go.Figure(go.Bar(
        x=labels, y=missing_pct, marker_color=HOSPITAL_COLORS["warn"],
        text=[f"{m}%" for m in missing_pct], textposition="outside",
    ))
    fig.update_layout(title="Missing Timestamp % by Stage", yaxis_title="% Missing", height=420)
    fig.update_xaxes(tickangle=-35)
    return _to_json(fig)


def distribution_box_chart(df, dur_cols: List[str], labels: List[str]) -> str:
    fig = go.Figure()
    for col, label in zip(dur_cols, labels):
        if col in df.columns:
            series = df[col].dropna()
            series = series[(series >= 0) & (series < series.quantile(0.99) if len(series) > 20 else series.max() + 1)]
            fig.add_trace(go.Box(y=series, name=label, marker_color=HOSPITAL_COLORS["primary"]))
    fig.update_layout(title="Duration Distribution by Stage", height=500, showlegend=False)
    fig.update_xaxes(tickangle=-35)
    return _to_json(fig)


def kpi_gauge(value: float, title: str, max_value: float) -> str:
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=value,
        title={"text": title},
        gauge={"axis": {"range": [0, max_value]}, "bar": {"color": HOSPITAL_COLORS["primary"]}},
    ))
    fig.update_layout(height=280)
    return _to_json(fig)


def department_pie_chart(rows: List[Dict], title: str = "Case Distribution") -> str:
    labels = [r["name"] for r in rows]
    values = [r["cases"] for r in rows]
    fig = go.Figure(go.Pie(labels=labels, values=values, hole=0.4))
    fig.update_layout(title=title, height=420)
    return _to_json(fig)
