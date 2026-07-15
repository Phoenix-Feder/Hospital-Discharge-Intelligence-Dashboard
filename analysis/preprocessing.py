"""
Preprocessing pipeline: load the uploaded Excel workbook, detect columns,
parse timestamps, and compute all workflow stage durations.

This module is the foundation every other analysis module builds on.
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from utils.column_mapping import detect_columns, get_stage_label

logger = logging.getLogger(__name__)

# Ordered list of workflow timestamp stage keys, T0 -> T10.
STAGE_ORDER: List[str] = [
    "T0", "T1", "T2", "T3", "T4", "T5", "T6", "T6B", "T6C", "T7", "T8", "T9", "T10"
]

# ---------------------------------------------------------------------------
# IMPORTANT BUSINESS RULE: the discharge workflow begins ONLY when the
# Planned Discharge Intimation Time (T0) is created. Every discharge
# workflow duration is therefore measured relative to T0 (cumulative
# elapsed time from planned intimation to each downstream stage) -
# never from Admission Date, Discharge Date, or ALOS, which are
# hospitalization metrics and are surfaced only as informational
# metadata elsewhere in the app.
# ---------------------------------------------------------------------------

# (from_key, to_key, readable_duration_name). from_key is always "T0".
DURATION_PAIRS: List[Tuple[str, str, str]] = [
    ("T0", "T1", "Planned Intimation -> Discharge Intimation"),
    ("T0", "T2", "Planned Intimation -> Nursing Clearance"),
    ("T0", "T3", "Planned Intimation -> Billing Acknowledgement"),
    ("T0", "T4", "Planned Intimation -> Pharmacy Clearance"),
    ("T0", "T5", "Planned Intimation -> Bill Preparation"),
    ("T0", "T6", "Planned Intimation -> Final Bill Preparation"),
    ("T0", "T6B", "Planned Intimation -> Record Sent for Approval"),
    ("T0", "T6C", "Planned Intimation -> Final Approval"),
    ("T0", "T7", "Planned Intimation -> Discharge from System"),
    ("T0", "T8", "Planned Intimation -> Bill Settlement"),
    ("T0", "T9", "Planned Intimation -> Bed Release"),
    ("T0", "T10", "Planned Intimation -> Housekeeping Cleaning"),
]

# Named summary/overview durations, both anchored at T0 per the business rule.
PATIENT_FLOW_PAIR: Tuple[str, str, str] = ("T0", "T9", "Patient Flow (Planned Intimation -> Bed Release)")
FINANCIAL_FLOW_PAIR: Tuple[str, str, str] = ("T0", "T8", "Financial Completion (Planned Intimation -> Bill Settlement)")

# Pairs used specifically for the workflow-order validation module.
# Note: T2/T3 relative order and T8/T9 relative order are NOT included here
# because they represent legitimate parallel activities, not violations.
VALIDATION_PAIRS: List[Tuple[str, str, str]] = [
    ("T0", "T1", "Planned Intimation before Discharge Intimation"),
    ("T1", "T2", "Discharge Intimation before Nursing Clearance"),
    ("T1", "T3", "Discharge Intimation before Billing Acknowledgement"),
    ("T1", "T4", "Discharge Intimation before Pharmacy Clearance"),
    ("T5", "T6", "Bill Preparation before Final Bill Preparation"),
    ("T6", "T6B", "Final Bill Preparation before Record Sent for Approval"),
    ("T6B", "T6C", "Record Sent before Final Approval"),
    ("T6C", "T7", "Final Approval before Discharge from System"),
    ("T9", "T10", "Bed Release before Housekeeping Cleaning"),
]


def duration_col_name(from_key: str, to_key: str) -> str:
    return f"DUR__{from_key}__{to_key}"


def _detect_header_row(filepath: str, max_scan: int = 10) -> int:
    """
    Real-world hospital exports (e.g. Pentaho reports) often have a report
    title in row 0, with the actual column headers a row or two below.
    Scan the first few rows and pick the first one that looks like a
    header row: mostly non-null, short string-like values across most
    columns (a title row, by contrast, has only one or two non-null cells).
    """
    raw = pd.read_excel(filepath, engine="openpyxl", header=None, nrows=max_scan)
    total_cols = raw.shape[1]
    if total_cols == 0:
        return 0
    for i in range(len(raw)):
        row = raw.iloc[i]
        non_null_ratio = row.notna().sum() / total_cols
        if non_null_ratio >= 0.5:
            return i
    return 0


def load_excel(filepath: str) -> pd.DataFrame:
    """Load the first sheet of an uploaded Excel workbook, auto-detecting the header row."""
    header_row = _detect_header_row(filepath)
    df = pd.read_excel(filepath, engine="openpyxl", header=header_row)
    df.columns = [str(c).strip() for c in df.columns]
    # Drop fully-empty trailing "Unnamed" columns that sometimes appear from stray formatting.
    keep_cols = [c for c in df.columns if not (str(c).startswith("Unnamed:") and df[c].isna().all())]
    df = df[keep_cols]
    return df


def parse_timestamps(df: pd.DataFrame, colmap: Dict[str, Optional[str]]) -> pd.DataFrame:
    """Coerce every detected timestamp column into proper datetime dtype."""
    df = df.copy()
    for key in STAGE_ORDER:
        col = colmap.get(key)
        if col and col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")
    for date_key in ["ADMISSION_DATE", "DISCHARGE_DATE"]:
        col = colmap.get(date_key)
        if col and col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")
    return df


def compute_durations(df: pd.DataFrame, colmap: Dict[str, Optional[str]]) -> pd.DataFrame:
    """
    Compute minutes/hours elapsed for every relevant stage-to-stage pair.
    Negative or implausible durations are kept (not silently dropped) so
    the data-quality module can surface them, but are flagged separately.
    """
    df = df.copy()
    all_pairs = list(DURATION_PAIRS) + [PATIENT_FLOW_PAIR, FINANCIAL_FLOW_PAIR]
    seen_cols = set()
    for from_key, to_key, _label in all_pairs:
        dur_col = duration_col_name(from_key, to_key)
        if dur_col in seen_cols:
            continue
        seen_cols.add(dur_col)
        from_col = colmap.get(from_key)
        to_col = colmap.get(to_key)
        if from_col and to_col and from_col in df.columns and to_col in df.columns:
            delta = (df[to_col] - df[from_col]).dt.total_seconds() / 60.0
            df[dur_col] = delta
        else:
            df[dur_col] = np.nan
    return df


def compute_alos(df: pd.DataFrame, colmap: Dict[str, Optional[str]]) -> pd.DataFrame:
    """
    Derive ALOS (days) from admission/discharge dates if not already present.

    NOTE: ALOS, Admission Date, and Discharge Date are hospitalization
    metrics, not discharge-workflow metrics. The resulting `_ALOS_DAYS`
    column is surfaced ONLY as informational metadata (e.g. a KPI card)
    and must never feed into bottleneck analysis, correlation analysis,
    department/doctor/TPA rankings, or the insights/recommendations
    engines - all of which are anchored at T0.
    """
    df = df.copy()
    alos_col = colmap.get("ALOS")
    if alos_col and alos_col in df.columns:
        df["_ALOS_DAYS"] = pd.to_numeric(df[alos_col], errors="coerce")
    else:
        adm_col = colmap.get("ADMISSION_DATE")
        dis_col = colmap.get("DISCHARGE_DATE")
        if adm_col and dis_col and adm_col in df.columns and dis_col in df.columns:
            df["_ALOS_DAYS"] = (df[dis_col] - df[adm_col]).dt.total_seconds() / 86400.0
        else:
            df["_ALOS_DAYS"] = np.nan
    return df


def process_upload(filepath: str) -> Tuple[pd.DataFrame, Dict]:
    """
    Full preprocessing pipeline for a freshly uploaded Excel file.

    Returns (processed_dataframe, metadata_dict) where metadata contains
    the detected column mapping, detection confidence notes, and row counts.
    """
    raw_df = load_excel(filepath)
    original_row_count = len(raw_df)

    colmap = detect_columns(raw_df)
    df = parse_timestamps(raw_df, colmap)
    df = compute_durations(df, colmap)
    df = compute_alos(df, colmap)

    detected = {k: v for k, v in colmap.items() if v}
    missing = [k for k, v in colmap.items() if not v and k in STAGE_ORDER]

    meta = {
        "colmap": colmap,
        "detected_columns": detected,
        "missing_stage_columns": missing,
        "original_row_count": original_row_count,
        "final_row_count": len(df),
        "stage_labels": {k: get_stage_label(k) for k in STAGE_ORDER},
    }
    logger.info("Processed upload: %s rows, %s stages detected", len(df), len(detected))
    return df, meta


def get_duration_columns_present(meta: Dict) -> List[Tuple[str, str, str, str]]:
    """Return (from_key, to_key, label, column_name) for stages that had both endpoints detected."""
    colmap = meta["colmap"]
    present = []
    for from_key, to_key, label in DURATION_PAIRS:
        if colmap.get(from_key) and colmap.get(to_key):
            present.append((from_key, to_key, label, duration_col_name(from_key, to_key)))
    return present
