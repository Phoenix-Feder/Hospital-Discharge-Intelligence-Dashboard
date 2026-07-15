"""
Shared IQR (Interquartile Range) statistics helper.

Using the IQR method (Tukey's fences) gives a more precise, distribution-
agnostic way to characterize spread and flag outliers than relying on
mean/std alone — especially for hospital workflow durations, which are
almost always right-skewed (many normal cases, a long tail of delays).

This module is the single source of truth for IQR math so bottleneck
analysis, data-quality outlier detection, and case-level outlier tables
all agree with each other.
"""

from __future__ import annotations

from typing import Dict, Optional

import pandas as pd


def iqr_bounds(series: pd.Series, k: float = 1.5) -> Dict[str, Optional[float]]:
    """
    Compute Q1, Q3, IQR, and the lower/upper Tukey fences for a numeric
    series. Returns None values if there isn't enough data to compute
    a meaningful IQR.
    """
    clean = series.dropna()
    if len(clean) < 4:
        return {"q1": None, "q3": None, "iqr": None, "lower_fence": None, "upper_fence": None}

    q1 = float(clean.quantile(0.25))
    q3 = float(clean.quantile(0.75))
    iqr = q3 - q1
    return {
        "q1": round(q1, 1),
        "q3": round(q3, 1),
        "iqr": round(iqr, 1),
        "lower_fence": round(q1 - k * iqr, 1),
        "upper_fence": round(q3 + k * iqr, 1),
    }


def iqr_outlier_mask(series: pd.Series, k: float = 1.5) -> pd.Series:
    """
    Boolean mask (aligned to `series`' index) marking IQR-based outliers.
    Values below the lower fence or above the upper fence are flagged.
    NaNs are never flagged.
    """
    bounds = iqr_bounds(series, k)
    if bounds["lower_fence"] is None:
        return pd.Series(False, index=series.index)
    lower, upper = bounds["lower_fence"], bounds["upper_fence"]
    return series.notna() & ((series < lower) | (series > upper))


def robust_stats(series: pd.Series, k: float = 1.5) -> Dict:
    """
    Full IQR-based robust statistics for a duration series (already
    expected to have negative/invalid values excluded by the caller):
    quartiles, fences, outlier count/percentage, and a "robust mean"
    (mean excluding IQR outliers) that better represents typical-case
    performance than a mean skewed by a handful of extreme delays.
    """
    clean = series.dropna()
    n = len(clean)
    bounds = iqr_bounds(clean, k)

    if bounds["lower_fence"] is None or n == 0:
        return {
            **bounds,
            "outlier_count": 0,
            "outlier_pct": 0.0,
            "robust_mean": round(float(clean.mean()), 1) if n else None,
        }

    mask = iqr_outlier_mask(clean, k)
    outlier_count = int(mask.sum())
    inliers = clean[~mask]

    return {
        **bounds,
        "outlier_count": outlier_count,
        "outlier_pct": round((outlier_count / n) * 100, 1) if n else 0.0,
        "robust_mean": round(float(inliers.mean()), 1) if len(inliers) else None,
    }
