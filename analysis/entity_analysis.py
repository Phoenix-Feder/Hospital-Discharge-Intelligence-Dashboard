"""
Shared grouping/ranking logic used by department, doctor, specialty and
TPA analysis. Each of those is "group discharge duration by dimension X
and rank by delay" - this module implements that once.
"""

from __future__ import annotations

from typing import Dict, List, Optional

import pandas as pd

from analysis.preprocessing import duration_col_name
from utils.stats import iqr_bounds


def _primary_duration_col(df: pd.DataFrame) -> Optional[str]:
    """
    Pick the best available 'overall discharge duration' column to rank
    entities by. All candidates are anchored at T0 (Planned Discharge
    Intimation Time) per the discharge-workflow business rule - never
    Admission Date, Discharge Date, or ALOS.
    """
    candidates = [
        duration_col_name("T0", "T9"),   # Planned Intimation -> Bed Release (patient flow)
        duration_col_name("T0", "T7"),   # Planned Intimation -> Discharge from System
        duration_col_name("T0", "T6C"),  # Planned Intimation -> Final Approval
    ]
    for c in candidates:
        if c in df.columns and df[c].notna().sum() > 0:
            return c
    return None


def group_ranking(
    df: pd.DataFrame,
    group_col: Optional[str],
    duration_col: Optional[str] = None,
    min_cases: int = 1,
) -> List[Dict]:
    """
    Group by `group_col` and compute case count / median / mean / p95 of the
    given (or auto-selected) duration column, ranked slowest first.
    """
    if not group_col or group_col not in df.columns:
        return []

    dur_col = duration_col or _primary_duration_col(df)
    if not dur_col or dur_col not in df.columns:
        return []

    working = df[[group_col, dur_col]].copy()
    working = working.dropna(subset=[group_col])
    working[group_col] = working[group_col].astype(str).str.strip()
    working = working[working[group_col] != ""]

    grouped = working.groupby(group_col)[dur_col]
    counts = grouped.count()
    eligible = counts[counts >= min_cases].index

    rows = []
    for name in eligible:
        series = working.loc[working[group_col] == name, dur_col].dropna()
        series = series[series >= 0]
        if len(series) == 0:
            continue
        bounds = iqr_bounds(series)
        rows.append({
            "name": name,
            "cases": int(len(series)),
            "median": round(float(series.median()), 1),
            "mean": round(float(series.mean()), 1),
            "p95": round(float(series.quantile(0.95)), 1),
            "variance": round(float(series.var()), 1) if len(series) > 1 else 0.0,
            "q1": bounds["q1"],
            "q3": bounds["q3"],
            "iqr": bounds["iqr"],
        })

    rows.sort(key=lambda r: r["median"], reverse=True)
    for i, row in enumerate(rows, start=1):
        row["rank"] = i
    return rows


def approval_and_settlement_by_tpa(df: pd.DataFrame, company_col: Optional[str]) -> List[Dict]:
    """
    TPA-specific analysis: median approval time and settlement time per
    insurer, both measured cumulatively from T0 (Planned Discharge
    Intimation Time) per the discharge-workflow business rule.
    """
    if not company_col or company_col not in df.columns:
        return []

    approval_col = duration_col_name("T0", "T6C")    # Planned Intimation -> Final Approval
    settlement_col = duration_col_name("T0", "T8")   # Planned Intimation -> Bill Settlement

    working = df[[company_col]].copy()
    working["APPROVAL"] = df[approval_col] if approval_col in df.columns else pd.NA
    working["SETTLEMENT"] = df[settlement_col] if settlement_col in df.columns else pd.NA
    working = working.dropna(subset=[company_col])
    working[company_col] = working[company_col].astype(str).str.strip()
    working = working[working[company_col] != ""]

    rows = []
    for name, grp in working.groupby(company_col):
        approval = pd.to_numeric(grp["APPROVAL"], errors="coerce").dropna()
        approval = approval[approval >= 0]
        settlement = pd.to_numeric(grp["SETTLEMENT"], errors="coerce").dropna()
        settlement = settlement[settlement >= 0]
        if len(approval) == 0 and len(settlement) == 0:
            continue
        rows.append({
            "name": name,
            "cases": int(len(grp)),
            "median_approval_minutes": round(float(approval.median()), 1) if len(approval) else None,
            "median_settlement_minutes": round(float(settlement.median()), 1) if len(settlement) else None,
        })

    rows.sort(key=lambda r: (r["median_approval_minutes"] or 0), reverse=True)
    for i, row in enumerate(rows, start=1):
        row["rank"] = i
    return rows
