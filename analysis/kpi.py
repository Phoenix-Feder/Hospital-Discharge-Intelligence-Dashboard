"""
Executive KPI card calculations.
"""

from __future__ import annotations

from typing import Dict

import pandas as pd

from analysis.preprocessing import duration_col_name
from utils.stats import robust_stats


def compute_kpis(df: pd.DataFrame, colmap: Dict) -> Dict:
    total_patients = len(df)

    overall_col = duration_col_name("T0", "T9")
    overall = df[overall_col].dropna() if overall_col in df.columns else pd.Series(dtype=float)
    overall = overall[overall >= 0]

    iqr_info = robust_stats(overall) if len(overall) else None

    alos = df["_ALOS_DAYS"].dropna() if "_ALOS_DAYS" in df.columns else pd.Series(dtype=float)
    alos = alos[alos >= 0]

    amount_col = colmap.get("AMOUNT")
    amount = pd.to_numeric(df[amount_col], errors="coerce").dropna() if amount_col and amount_col in df.columns else pd.Series(dtype=float)

    dept_col = colmap.get("DEPARTMENT")
    doctor_col = colmap.get("DOCTOR")
    company_col = colmap.get("COMPANY")

    def _nunique(col):
        if col and col in df.columns:
            return int(df[col].dropna().astype(str).str.strip().replace("", pd.NA).dropna().nunique())
        return 0

    return {
        "total_patients": total_patients,
        "avg_discharge_minutes": round(float(overall.mean()), 1) if len(overall) else None,
        "median_discharge_minutes": round(float(overall.median()), 1) if len(overall) else None,
        "p95_discharge_minutes": round(float(overall.quantile(0.95)), 1) if len(overall) else None,
        "longest_discharge_minutes": round(float(overall.max()), 1) if len(overall) else None,
        "shortest_discharge_minutes": round(float(overall.min()), 1) if len(overall) else None,
        # IQR-based robust mean: average discharge duration excluding IQR
        # outliers, for a more precise read on "typical case" performance
        # that isn't skewed by a handful of extreme delays.
        "robust_avg_discharge_minutes": iqr_info["robust_mean"] if iqr_info else None,
        "discharge_outlier_pct": iqr_info["outlier_pct"] if iqr_info else None,
        "avg_alos_days": round(float(alos.mean()), 1) if len(alos) else None,
        "avg_bill_amount": round(float(amount.mean()), 0) if len(amount) else None,
        "total_revenue": round(float(amount.sum()), 0) if len(amount) else None,
        "num_departments": _nunique(dept_col),
        "num_doctors": _nunique(doctor_col),
        "num_insurance_companies": _nunique(company_col),
        "discharge_sample_size": len(overall),
    }
