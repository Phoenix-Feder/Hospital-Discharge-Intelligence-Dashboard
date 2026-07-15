"""
Outlier analysis: top-N slowest cases for overall discharge, approval,
housekeeping, and billing stages.
"""

from __future__ import annotations

from typing import Dict, List, Optional

import pandas as pd

from analysis.preprocessing import duration_col_name
from utils.stats import iqr_bounds


def _top_n_for_column(df: pd.DataFrame, colmap: Dict, dur_col: str, n: int = 20) -> List[Dict]:
    if dur_col not in df.columns:
        return []
    id_col = colmap.get("PATIENT_ID")
    dept_col = colmap.get("DEPARTMENT")
    doctor_col = colmap.get("DOCTOR")

    working = df.copy()
    working = working[working[dur_col].notna() & (working[dur_col] >= 0)]

    # IQR fence computed across the full (non-negative) population for this
    # stage, so we can flag exactly which of the top-N cases are true
    # statistical outliers vs. simply "the slowest of a normal spread."
    bounds = iqr_bounds(working[dur_col])
    upper_fence = bounds["upper_fence"]

    working = working.sort_values(dur_col, ascending=False).head(n)

    rows = []
    for idx, row in working.iterrows():
        duration = float(row[dur_col])
        rows.append({
            "row_index": int(idx),
            "patient_id": str(row[id_col]) if id_col and id_col in df.columns and pd.notna(row.get(id_col)) else f"Row {idx}",
            "department": str(row[dept_col]) if dept_col and dept_col in df.columns and pd.notna(row.get(dept_col)) else "N/A",
            "doctor": str(row[doctor_col]) if doctor_col and doctor_col in df.columns and pd.notna(row.get(doctor_col)) else "N/A",
            "duration_minutes": round(duration, 1),
            "is_iqr_outlier": bool(upper_fence is not None and duration > upper_fence),
        })
    return rows


# All outlier tables use durations measured cumulatively from T0
# (Planned Discharge Intimation Time) per the discharge-workflow business
# rule - never Admission Date, Discharge Date, or ALOS.

def top_slowest_discharge(df: pd.DataFrame, colmap: Dict, n: int = 20) -> List[Dict]:
    return _top_n_for_column(df, colmap, duration_col_name("T0", "T9"), n)


def top_approval_delays(df: pd.DataFrame, colmap: Dict, n: int = 20) -> List[Dict]:
    return _top_n_for_column(df, colmap, duration_col_name("T0", "T6C"), n)


def top_housekeeping_delays(df: pd.DataFrame, colmap: Dict, n: int = 20) -> List[Dict]:
    return _top_n_for_column(df, colmap, duration_col_name("T0", "T10"), n)


def top_billing_delays(df: pd.DataFrame, colmap: Dict, n: int = 20) -> List[Dict]:
    return _top_n_for_column(df, colmap, duration_col_name("T0", "T5"), n)


def get_patient_detail(df: pd.DataFrame, colmap: Dict, row_index: int) -> Optional[Dict]:
    """Retrieve full stage-by-stage detail for a single patient record (for the modal view)."""
    if row_index not in df.index:
        return None
    row = df.loc[row_index]
    from analysis.preprocessing import STAGE_ORDER
    from utils.column_mapping import get_stage_label

    stages = []
    for key in STAGE_ORDER:
        col = colmap.get(key)
        if col and col in df.columns:
            val = row.get(col)
            stages.append({
                "stage": get_stage_label(key),
                "timestamp": str(val) if pd.notna(val) else "Missing",
            })

    dims = {}
    for key in ["DOCTOR", "DEPARTMENT", "COMPANY", "PAYMENT_BY", "AMOUNT", "UNIT", "NURSING_STATION", "PATIENT_ID"]:
        col = colmap.get(key)
        if col and col in df.columns:
            val = row.get(col)
            dims[key.title().replace("_", " ")] = str(val) if pd.notna(val) else "N/A"

    return {"stages": stages, "dimensions": dims}
