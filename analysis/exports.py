"""
Export helpers: generate downloadable Excel / CSV reports from processed data.
"""

from __future__ import annotations

import io
from typing import Dict, List

import pandas as pd


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue().encode("utf-8")


def build_summary_workbook(
    kpis: Dict,
    bottlenecks: List[Dict],
    dept_ranking: List[Dict],
    doctor_ranking: List[Dict],
    tpa_ranking: List[Dict],
    validation_results: List[Dict],
    insights: List[str],
    recommendations: List[Dict],
) -> bytes:
    """Build a multi-sheet Excel workbook summarizing the full analysis."""
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        pd.DataFrame([kpis]).to_excel(writer, sheet_name="KPIs", index=False)
        if bottlenecks:
            pd.DataFrame(bottlenecks).to_excel(writer, sheet_name="Bottlenecks", index=False)
        if dept_ranking:
            pd.DataFrame(dept_ranking).to_excel(writer, sheet_name="Departments", index=False)
        if doctor_ranking:
            pd.DataFrame(doctor_ranking).to_excel(writer, sheet_name="Doctors", index=False)
        if tpa_ranking:
            pd.DataFrame(tpa_ranking).to_excel(writer, sheet_name="TPA Insurance", index=False)
        if validation_results:
            vr = [{k: v for k, v in r.items() if k != "examples"} for r in validation_results]
            pd.DataFrame(vr).to_excel(writer, sheet_name="Validation", index=False)
        if insights:
            pd.DataFrame({"Insight": insights}).to_excel(writer, sheet_name="Insights", index=False)
        if recommendations:
            pd.DataFrame(recommendations).to_excel(writer, sheet_name="Recommendations", index=False)
    buf.seek(0)
    return buf.getvalue()
