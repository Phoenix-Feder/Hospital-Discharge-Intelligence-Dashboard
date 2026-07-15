"""
Data quality analysis: missingness, duplicate patients, invalid/negative
durations, and stage/timeline completeness scoring.
"""

from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd

from analysis.preprocessing import STAGE_ORDER, DURATION_PAIRS, duration_col_name
from utils.column_mapping import get_stage_label
from utils.stats import iqr_bounds, iqr_outlier_mask


def missing_timestamp_report(df: pd.DataFrame, colmap: Dict) -> List[Dict]:
    """Percentage of missing values for every detected timestamp stage."""
    total = len(df)
    report = []
    for key in STAGE_ORDER:
        col = colmap.get(key)
        if not col or col not in df.columns:
            continue
        missing = int(df[col].isna().sum())
        report.append({
            "stage_key": key,
            "stage_label": get_stage_label(key),
            "missing_count": missing,
            "missing_pct": round((missing / total) * 100, 2) if total else 0.0,
            "present_count": total - missing,
        })
    return report


def duplicate_report(df: pd.DataFrame, colmap: Dict) -> Dict:
    """Duplicate Patient ID / IPID detection."""
    id_col = colmap.get("PATIENT_ID")
    result = {"has_id_column": bool(id_col), "duplicate_count": 0, "duplicate_pct": 0.0, "duplicate_ids": []}
    if id_col and id_col in df.columns:
        total = len(df)
        dup_mask = df[id_col].duplicated(keep=False) & df[id_col].notna()
        dup_count = int(dup_mask.sum())
        result["duplicate_count"] = dup_count
        result["duplicate_pct"] = round((dup_count / total) * 100, 2) if total else 0.0
        result["duplicate_ids"] = df.loc[dup_mask, id_col].astype(str).unique().tolist()[:25]
    return result


def negative_duration_report(df: pd.DataFrame, colmap: Dict) -> List[Dict]:
    """Flag stage-pairs where computed duration is negative (invalid timestamps)."""
    total = len(df)
    report = []
    for from_key, to_key, label in DURATION_PAIRS:
        dur_col = duration_col_name(from_key, to_key)
        if dur_col not in df.columns:
            continue
        series = df[dur_col]
        valid = series.notna()
        if valid.sum() == 0:
            continue
        negative_mask = valid & (series < 0)
        neg_count = int(negative_mask.sum())
        if neg_count == 0:
            continue
        report.append({
            "label": label,
            "negative_count": neg_count,
            "negative_pct": round((neg_count / int(valid.sum())) * 100, 2),
        })
    report.sort(key=lambda r: r["negative_count"], reverse=True)
    return report


def outlier_duration_report(df: pd.DataFrame, colmap: Dict, k: float = 1.5) -> List[Dict]:
    """
    Flag stage-pairs with statistical outliers using the IQR (Tukey fence)
    method: any value below Q1 - k*IQR or above Q3 + k*IQR is flagged.
    This is more precise than a fixed z-score threshold for the
    right-skewed distributions typical of hospital workflow durations.
    """
    report = []
    for from_key, to_key, label in DURATION_PAIRS:
        dur_col = duration_col_name(from_key, to_key)
        if dur_col not in df.columns:
            continue
        series = df[dur_col].dropna()
        series = series[series >= 0]
        if len(series) < 10:
            continue

        bounds = iqr_bounds(series, k)
        if bounds["lower_fence"] is None:
            continue
        mask = iqr_outlier_mask(series, k)
        outlier_count = int(mask.sum())
        if outlier_count == 0:
            continue

        high_count = int((series > bounds["upper_fence"]).sum())
        low_count = int((series < bounds["lower_fence"]).sum())

        report.append({
            "label": label,
            "q1": bounds["q1"],
            "q3": bounds["q3"],
            "iqr": bounds["iqr"],
            "lower_fence": max(bounds["lower_fence"], 0),  # durations can't be negative
            "upper_fence": bounds["upper_fence"],
            "outlier_count": outlier_count,
            "outlier_pct": round((outlier_count / len(series)) * 100, 2),
            "high_outliers": high_count,
            "low_outliers": low_count,
        })
    report.sort(key=lambda r: r["outlier_count"], reverse=True)
    return report


def stage_completeness(df: pd.DataFrame, colmap: Dict) -> float:
    """Overall percentage of expected stage timestamps that are populated."""
    total_cells = 0
    filled_cells = 0
    for key in STAGE_ORDER:
        col = colmap.get(key)
        if not col or col not in df.columns:
            continue
        total_cells += len(df)
        filled_cells += int(df[col].notna().sum())
    if total_cells == 0:
        return 0.0
    return round((filled_cells / total_cells) * 100, 2)


def full_quality_summary(df: pd.DataFrame, colmap: Dict) -> Dict:
    """Aggregate all data-quality checks into one summary dict for the template."""
    return {
        "total_records": len(df),
        "missing_timestamps": missing_timestamp_report(df, colmap),
        "duplicates": duplicate_report(df, colmap),
        "negative_durations": negative_duration_report(df, colmap),
        "outliers": outlier_duration_report(df, colmap),
        "stage_completeness_pct": stage_completeness(df, colmap),
        "detected_stage_count": len([k for k in STAGE_ORDER if colmap.get(k)]),
        "total_stage_count": len(STAGE_ORDER),
    }
