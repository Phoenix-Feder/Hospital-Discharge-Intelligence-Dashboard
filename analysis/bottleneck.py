"""
Bottleneck analysis: descriptive statistics for every workflow stage
duration, ranked to highlight the biggest operational bottlenecks.
"""

from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd

from analysis.preprocessing import DURATION_PAIRS, PATIENT_FLOW_PAIR, FINANCIAL_FLOW_PAIR, duration_col_name
from utils.stats import robust_stats


def _stats_for_series(series: pd.Series) -> Dict:
    clean = series.dropna()
    clean = clean[clean >= 0]  # exclude negative/invalid durations from stats
    n = len(clean)
    if n == 0:
        return {
            "count": 0, "mean": None, "median": None, "min": None, "max": None,
            "std": None, "variance": None, "p90": None, "p95": None, "p99": None,
            "missing_pct": 100.0,
            "q1": None, "q3": None, "iqr": None, "lower_fence": None, "upper_fence": None,
            "iqr_outlier_count": 0, "iqr_outlier_pct": None, "robust_mean": None,
        }
    total_len = len(series)
    iqr_info = robust_stats(clean)
    return {
        "count": n,
        "mean": round(float(clean.mean()), 1),
        "median": round(float(clean.median()), 1),
        "min": round(float(clean.min()), 1),
        "max": round(float(clean.max()), 1),
        "std": round(float(clean.std()), 1) if n > 1 else 0.0,
        "variance": round(float(clean.var()), 1) if n > 1 else 0.0,
        "p90": round(float(clean.quantile(0.90)), 1),
        "p95": round(float(clean.quantile(0.95)), 1),
        "p99": round(float(clean.quantile(0.99)), 1),
        "missing_pct": round(((total_len - n) / total_len) * 100, 1) if total_len else 0.0,
        # IQR (Tukey fence) statistics for more precise, distribution-agnostic
        # spread/outlier analysis than mean/std alone.
        "q1": iqr_info["q1"],
        "q3": iqr_info["q3"],
        "iqr": iqr_info["iqr"],
        "lower_fence": iqr_info["lower_fence"],
        "upper_fence": iqr_info["upper_fence"],
        "iqr_outlier_count": iqr_info["outlier_count"],
        "iqr_outlier_pct": iqr_info["outlier_pct"],
        "robust_mean": iqr_info["robust_mean"],
    }


def bottleneck_table(df: pd.DataFrame, colmap: Dict) -> List[Dict]:
    """Build the full ranked bottleneck stats table across all detected stage pairs."""
    rows = []
    skip_pairs = {(PATIENT_FLOW_PAIR[0], PATIENT_FLOW_PAIR[1])}
    for from_key, to_key, label in DURATION_PAIRS:
        # Skip the patient-flow summary row here; it's shown separately as a KPI card.
        if (from_key, to_key) in skip_pairs:
            continue
        col = duration_col_name(from_key, to_key)
        if col not in df.columns:
            continue
        stats = _stats_for_series(df[col])
        if stats["count"] == 0:
            continue
        stats["stage"] = label
        stats["pair_key"] = f"{from_key}->{to_key}"
        rows.append(stats)

    # Rank by median delay (primary bottleneck signal)
    rows.sort(key=lambda r: r["median"] or 0, reverse=True)
    for i, row in enumerate(rows, start=1):
        row["rank"] = i
    return rows


def summary_flow_stats(df: pd.DataFrame, colmap: Dict) -> Dict:
    """
    Overall patient-flow and financial-completion summary statistics.
    Both are measured relative to T0 (Planned Discharge Intimation Time)
    per the discharge-workflow business rule.
    """
    from_col_patient = duration_col_name(*PATIENT_FLOW_PAIR[:2])
    from_col_financial = duration_col_name(*FINANCIAL_FLOW_PAIR[:2])
    return {
        "patient_flow": _stats_for_series(df[from_col_patient]) if from_col_patient in df.columns else None,
        "financial_flow": _stats_for_series(df[from_col_financial]) if from_col_financial in df.columns else None,
    }


def highlight_bottlenecks(rows: List[Dict]) -> Dict:
    """Pick out the single biggest bottleneck by different criteria."""
    if not rows:
        return {}
    by_median = max(rows, key=lambda r: r["median"] or 0)
    by_variability = max(rows, key=lambda r: r["std"] or 0)
    by_outlier = max(rows, key=lambda r: r["max"] or 0)
    by_impact = max(rows, key=lambda r: (r["median"] or 0) * (r["count"] or 0))
    by_iqr_outliers = max(rows, key=lambda r: r["iqr_outlier_pct"] or 0)
    return {
        "largest_median_delay": by_median,
        "largest_variability": by_variability,
        "largest_outlier": by_outlier,
        "largest_impact": by_impact,
        "most_iqr_outliers": by_iqr_outliers,
    }
