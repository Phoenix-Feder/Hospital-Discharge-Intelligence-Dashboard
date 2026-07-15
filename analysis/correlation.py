"""
Correlation analysis across all duration stages, and correlation of each
stage against overall discharge duration.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import pandas as pd

from analysis.preprocessing import DURATION_PAIRS, duration_col_name


def _duration_frame(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, str]]:
    """Build a clean numeric dataframe of {readable label: duration series}."""
    label_map = {}
    data = {}
    for from_key, to_key, label in DURATION_PAIRS:
        col = duration_col_name(from_key, to_key)
        if col in df.columns and df[col].notna().sum() > 5:
            series = df[col].copy()
            series = series.where(series >= 0)  # exclude negatives from correlation
            data[label] = series
            label_map[label] = col
    return pd.DataFrame(data), label_map


def correlation_matrix(df: pd.DataFrame) -> Dict:
    """Compute a Pearson correlation matrix across all stage durations."""
    frame, _ = _duration_frame(df)
    if frame.shape[1] < 2:
        return {"labels": [], "matrix": []}
    corr = frame.corr(method="pearson", min_periods=5).fillna(0)
    return {
        "labels": corr.columns.tolist(),
        "matrix": corr.round(3).values.tolist(),
    }


def strongest_correlations_with_overall(df: pd.DataFrame, top_n: int = 5) -> List[Dict]:
    """Rank stage durations by correlation strength with overall discharge duration."""
    overall_col = duration_col_name("T0", "T9")
    if overall_col not in df.columns:
        return []

    frame, label_map = _duration_frame(df)
    overall_label = None
    for label, col in label_map.items():
        if col == overall_col:
            overall_label = label
            break
    if overall_label is None or overall_label not in frame.columns:
        return []

    results = []
    for label in frame.columns:
        if label == overall_label:
            continue
        pair = frame[[label, overall_label]].dropna()
        if len(pair) < 5:
            continue
        r = pair[label].corr(pair[overall_label])
        if pd.isna(r):
            continue
        results.append({"stage": label, "correlation": round(float(r), 3)})

    results.sort(key=lambda r: abs(r["correlation"]), reverse=True)
    return results[:top_n]


def scatter_data(df: pd.DataFrame, stage_label: str) -> Optional[Dict]:
    """Return x/y arrays for a scatter plot of a given stage vs. overall duration."""
    overall_col = duration_col_name("T0", "T9")
    frame, label_map = _duration_frame(df)
    if stage_label not in frame.columns or overall_col not in df.columns:
        return None
    overall_label = None
    for label, col in label_map.items():
        if col == overall_col:
            overall_label = label
    if not overall_label:
        return None
    pair = frame[[stage_label, overall_label]].dropna()
    if pair.empty:
        return None
    return {
        "x": pair[stage_label].tolist(),
        "y": pair[overall_label].tolist(),
        "x_label": stage_label,
        "y_label": overall_label,
    }
