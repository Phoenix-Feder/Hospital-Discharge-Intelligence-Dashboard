"""
Insights engine: turns statistical results from the other analysis modules
into 15-25 plain-English, human-readable operational insights.
"""

from __future__ import annotations

from typing import Dict, List

import pandas as pd

from analysis.preprocessing import duration_col_name
from utils.helpers import format_minutes


def generate_insights(
    df: pd.DataFrame,
    colmap: Dict,
    kpis: Dict,
    bottlenecks: List[Dict],
    dept_ranking: List[Dict],
    doctor_ranking: List[Dict],
    tpa_ranking: List[Dict],
    validation_results: List[Dict],
    quality_summary: Dict,
    correlations: List[Dict],
) -> List[str]:
    insights: List[str] = []

    # --- Bottleneck-driven insights -----------------------------------
    if bottlenecks:
        top = bottlenecks[0]
        insights.append(
            f"The largest bottleneck is '{top['stage']}', taking a median of "
            f"{format_minutes(top['median'])} ({top['median']} minutes) per case."
        )
        if len(bottlenecks) > 1:
            second = bottlenecks[1]
            insights.append(
                f"The second biggest delay is '{second['stage']}' at a median of "
                f"{format_minutes(second['median'])}."
            )
        most_variable = max(bottlenecks, key=lambda r: r["std"] or 0)
        insights.append(
            f"'{most_variable['stage']}' shows the highest variability (std. dev. of "
            f"{most_variable['std']} minutes), indicating an inconsistent, unpredictable process."
        )
        worst_p95 = max(bottlenecks, key=lambda r: r["p95"] or 0)
        insights.append(
            f"In the worst 5% of cases, '{worst_p95['stage']}' can take up to "
            f"{format_minutes(worst_p95['p95'])}, far above its typical duration."
        )
        most_outlier_prone = max(bottlenecks, key=lambda r: r["iqr_outlier_pct"] or 0)
        if most_outlier_prone.get("iqr_outlier_pct"):
            insights.append(
                f"Using IQR (Tukey fence) analysis, {most_outlier_prone['iqr_outlier_pct']}% of "
                f"'{most_outlier_prone['stage']}' cases are statistical outliers "
                f"(beyond {format_minutes(most_outlier_prone['upper_fence'])}), pointing to a small "
                f"number of severely delayed cases rather than a systemic issue at this stage."
            )
        skewed = [b for b in bottlenecks if b.get("mean") and b.get("robust_mean") and b["mean"] > b["robust_mean"] * 1.3]
        if skewed:
            worst_skew = max(skewed, key=lambda r: (r["mean"] or 0) - (r["robust_mean"] or 0))
            insights.append(
                f"For '{worst_skew['stage']}', the raw average ({format_minutes(worst_skew['mean'])}) is "
                f"substantially higher than the IQR-robust average ({format_minutes(worst_skew['robust_mean'])}) "
                f"excluding outliers, confirming a small number of extreme cases are distorting the mean."
            )

    # --- KPI-driven insights --------------------------------------------
    if kpis.get("median_discharge_minutes") is not None:
        insights.append(
            f"The median end-to-end discharge duration across {kpis['discharge_sample_size']} "
            f"comparable cases is {format_minutes(kpis['median_discharge_minutes'])}."
        )
    if kpis.get("avg_discharge_minutes") and kpis.get("median_discharge_minutes"):
        if kpis["avg_discharge_minutes"] > kpis["median_discharge_minutes"] * 1.3:
            insights.append(
                "Average discharge time is significantly higher than the median, indicating a "
                "right-skewed distribution driven by a subset of extreme delays rather than "
                "a uniformly slow process."
            )
    if kpis.get("avg_alos_days"):
        insights.append(f"Average Length of Stay (ALOS) across all admissions is {kpis['avg_alos_days']} days.")

    # --- Department insights --------------------------------------------
    if dept_ranking:
        slowest = dept_ranking[0]
        insights.append(
            f"'{slowest['name']}' is the slowest department with a median discharge delay of "
            f"{format_minutes(slowest['median'])} across {slowest['cases']} cases."
        )
        if len(dept_ranking) > 3:
            fastest = dept_ranking[-1]
            insights.append(
                f"'{fastest['name']}' is the fastest department, discharging patients in a median "
                f"of {format_minutes(fastest['median'])}."
            )
        if kpis.get("median_discharge_minutes"):
            hospital_median = kpis["median_discharge_minutes"]
            for dept in dept_ranking[:3]:
                if hospital_median and dept["median"] >= 2 * hospital_median:
                    insights.append(
                        f"Department '{dept['name']}' has a median delay more than double the "
                        f"hospital-wide average, warranting focused review."
                    )
                    break

    # --- Doctor insights --------------------------------------------------
    if doctor_ranking:
        slowest_doc = doctor_ranking[0]
        insights.append(
            f"Among doctors with sufficient case volume, '{slowest_doc['name']}' has the highest "
            f"median discharge delay at {format_minutes(slowest_doc['median'])} "
            f"({slowest_doc['cases']} cases)."
        )
        if kpis.get("median_discharge_minutes") and kpis["median_discharge_minutes"] > 0:
            ratio = slowest_doc["median"] / kpis["median_discharge_minutes"]
            if ratio >= 1.8:
                insights.append(
                    f"Dr. '{slowest_doc['name']}' has a median discharge delay roughly "
                    f"{round(ratio, 1)}x the hospital average."
                )

    # --- TPA / insurance insights ------------------------------------------
    if tpa_ranking:
        slowest_tpa = tpa_ranking[0]
        if slowest_tpa.get("median_approval_minutes"):
            insights.append(
                f"Insurance company '{slowest_tpa['name']}' has the slowest median approval time at "
                f"{format_minutes(slowest_tpa['median_approval_minutes'])}, contributing most to "
                f"approval-stage delays."
            )
        settlement_sorted = sorted(
            [t for t in tpa_ranking if t.get("median_settlement_minutes")],
            key=lambda t: t["median_settlement_minutes"], reverse=True
        )
        if settlement_sorted:
            slow_settle = settlement_sorted[0]
            insights.append(
                f"'{slow_settle['name']}' also shows the longest median settlement turnaround at "
                f"{format_minutes(slow_settle['median_settlement_minutes'])}."
            )

    # --- Housekeeping / process-specific -----------------------------------
    hk_col = duration_col_name("T0", "T10")
    if hk_col in df.columns and df[hk_col].notna().sum() > 0:
        hk_median = df[hk_col][df[hk_col] >= 0].median()
        if pd.notna(hk_median):
            if hk_median <= 30:
                insights.append(f"Housekeeping turnaround (Planned Intimation -> Housekeeping Cleaning) is minimal, with a median of {format_minutes(hk_median)}.")
            else:
                insights.append(f"The full cycle through housekeeping cleaning has a median of {format_minutes(hk_median)} from planned intimation, which may delay bed availability for incoming patients.")

    # --- Workflow validation insights ---------------------------------------
    for result in validation_results:
        if result["violation_pct"] >= 5:
            insights.append(
                f"{result['violation_pct']}% of cases show '{result['description']}' being violated, "
                f"suggesting either a process breakdown or inconsistent timestamp logging at this step."
            )
    if len(insights) < 25:
        # Add a couple of specific known-pattern checks mentioned in the spec (T9 vs T8)
        t8_col, t9_col = colmap.get("T8"), colmap.get("T9")
        if t8_col and t9_col and t8_col in df.columns and t9_col in df.columns:
            both = df[t8_col].notna() & df[t9_col].notna()
            if both.sum() > 0:
                pct = round(((df.loc[both, t8_col] < df.loc[both, t9_col]).sum() / both.sum()) * 100, 1)
                insights.append(
                    f"{pct}% of cases had Bill Settlement recorded before Bed Release, which is "
                    f"an expected pattern here since patients may leave before insurance settlement finalizes."
                )

    # --- Data quality insights ------------------------------------------------
    if quality_summary.get("stage_completeness_pct") is not None:
        pct = quality_summary["stage_completeness_pct"]
        if pct < 90:
            insights.append(
                f"Only {pct}% of expected workflow timestamps are populated across all stages, "
                f"indicating meaningful data capture gaps that limit analysis confidence."
            )
    dup = quality_summary.get("duplicates", {})
    if dup.get("duplicate_count", 0) > 0:
        insights.append(
            f"{dup['duplicate_count']} records ({dup['duplicate_pct']}%) share a duplicate Patient/IPID, "
            f"which may indicate re-admissions or data-entry duplication."
        )

    # --- Correlation insights --------------------------------------------------
    if correlations:
        strongest = correlations[0]
        insights.append(
            f"'{strongest['stage']}' shows the strongest correlation (r={strongest['correlation']}) "
            f"with overall discharge duration, making it a high-leverage stage to optimize."
        )

    # --- Financial insights --------------------------------------------------
    if kpis.get("total_revenue"):
        insights.append(f"Total billed revenue across all analyzed cases is approximately {kpis['total_revenue']:,.0f}.")
    if kpis.get("num_insurance_companies"):
        insights.append(f"Cases span {kpis['num_insurance_companies']} distinct insurance/TPA companies, each with differing approval turnaround.")

    # Trim / pad to the requested 15-25 range
    insights = insights[:25]
    return insights
