"""
Recommendation engine: converts bottleneck/quality findings into prioritized,
actionable operational recommendations.
"""

from __future__ import annotations

from typing import Dict, List

from utils.helpers import format_minutes


def generate_recommendations(
    bottlenecks: List[Dict],
    dept_ranking: List[Dict],
    doctor_ranking: List[Dict],
    tpa_ranking: List[Dict],
    quality_summary: Dict,
    validation_results: List[Dict],
) -> List[Dict]:
    recs: List[Dict] = []

    def add(priority: str, title: str, detail: str):
        recs.append({"priority": priority, "title": title, "detail": detail})

    # Stage-driven recommendations
    for stage in bottlenecks[:3]:
        if stage["median"] and stage["median"] > 0:
            priority = "High" if stage["rank"] == 1 else ("Medium" if stage["rank"] == 2 else "Low")
            add(
                priority,
                f"Reduce delay at: {stage['stage']}",
                f"This stage has a median delay of {format_minutes(stage['median'])} and a 95th "
                f"percentile of {format_minutes(stage['p95'])}. Investigate root causes "
                f"(staffing, approvals, manual handoffs) and set a target SLA."
            )

    high_variability = [b for b in bottlenecks if b.get("std") and b.get("median") and b["std"] > b["median"]]
    if high_variability:
        stage = high_variability[0]
        add(
            "Medium",
            f"Standardize process for: {stage['stage']}",
            f"Standard deviation ({stage['std']} min) exceeds the median duration, indicating an "
            f"inconsistent process. Standardizing steps and checklists should reduce variability."
        )

    # IQR-driven recommendation: distinguish "systemic delay" (fix the process)
    # from "outlier-driven delay" (investigate specific cases individually).
    high_iqr_outlier_stages = [b for b in bottlenecks if (b.get("iqr_outlier_pct") or 0) >= 8]
    if high_iqr_outlier_stages:
        stage = max(high_iqr_outlier_stages, key=lambda b: b["iqr_outlier_pct"])
        add(
            "Medium",
            f"Case-review extreme delays in: {stage['stage']}",
            f"{stage['iqr_outlier_pct']}% of cases at this stage fall outside the normal IQR range "
            f"(beyond {format_minutes(stage['upper_fence'])}), well above the typical spread. Rather than a "
            f"broad process fix, individually audit these {stage['iqr_outlier_count']} outlier cases to "
            f"identify root causes (e.g. complex approvals, specific doctors/departments, or system delays)."
        )

    # TPA / insurance recommendations
    if tpa_ranking:
        slow_tpa = [t for t in tpa_ranking if t.get("median_approval_minutes")]
        if slow_tpa:
            worst = slow_tpa[0]
            add(
                "High",
                f"Escalate insurance turnaround with {worst['name']}",
                f"Median approval time from {worst['name']} is {format_minutes(worst['median_approval_minutes'])}. "
                f"Engage the TPA relationship manager to negotiate faster SLAs or pre-authorization workflows."
            )

    # Department recommendations
    if dept_ranking:
        worst_dept = dept_ranking[0]
        add(
            "Medium",
            f"Review discharge workflow in {worst_dept['name']}",
            f"{worst_dept['name']} has the highest median discharge delay ({format_minutes(worst_dept['median'])}) "
            f"across {worst_dept['cases']} cases. Conduct a workflow walkthrough with department leadership."
        )

    # Doctor-level coaching recommendation
    if doctor_ranking:
        worst_doc = doctor_ranking[0]
        add(
            "Low",
            f"Coach on discharge planning: {worst_doc['name']}",
            f"'{worst_doc['name']}' shows a notably higher median discharge time "
            f"({format_minutes(worst_doc['median'])}) than peers. Share comparative benchmarks and "
            f"encourage earlier discharge planning/order entry."
        )

    # Billing / manpower recommendation (based on Bill Preparation bottleneck)
    billing_stage = next((b for b in bottlenecks if "Bill Preparation" in b["stage"] and "Final" not in b["stage"]), None)
    if billing_stage and billing_stage["median"] and billing_stage["median"] > 60:
        add(
            "High",
            "Increase billing desk capacity during peak hours",
            f"Bill preparation shows a median delay of {format_minutes(billing_stage['median'])}. "
            f"Consider adding billing staff during peak discharge windows or automating routine bill drafts."
        )

    # Nursing clearance variability
    nursing_stage = next((b for b in bottlenecks if "Nursing Clearance" in b["stage"]), None)
    if nursing_stage and nursing_stage.get("std") and nursing_stage.get("median"):
        if nursing_stage["std"] > nursing_stage["median"] * 0.75:
            add(
                "Medium",
                "Reduce nursing clearance variability",
                f"Nursing clearance shows high variability (std {nursing_stage['std']} min vs. median "
                f"{nursing_stage['median']} min). Standardize clearance checklists and shift handover protocols."
            )

    # Discharge intimation standardization
    intimation_stage = next((b for b in bottlenecks if b.get("pair_key") == "T0->T1"), None)
    if intimation_stage and intimation_stage["median"] and intimation_stage["median"] > 120:
        add(
            "Medium",
            "Standardize discharge intimation timing",
            f"The gap between planned and actual discharge intimation has a median of "
            f"{format_minutes(intimation_stage['median'])}. Encourage clinicians to log intimation "
            f"closer to the planned time to give downstream teams more lead time."
        )

    # Data quality driven recommendation
    if quality_summary.get("stage_completeness_pct", 100) < 90:
        add(
            "Medium",
            "Improve timestamp data capture",
            f"Only {quality_summary['stage_completeness_pct']}% of expected timestamps are captured. "
            f"Reinforce discharge workflow logging compliance through EMR prompts or audits."
        )

    dup = quality_summary.get("duplicates", {})
    if dup.get("duplicate_count", 0) > 0:
        add(
            "Low",
            "Investigate duplicate patient/IPID records",
            f"{dup['duplicate_count']} duplicate patient identifiers were found. Review data-entry "
            f"processes at admission to prevent duplicate IPID creation."
        )

    # Housekeeping recommendation
    hk_stage = next((b for b in bottlenecks if "Housekeeping" in b["stage"]), None)
    if hk_stage and hk_stage["median"] and hk_stage["median"] > 60:
        add(
            "Low",
            "Speed up bed turnaround / housekeeping",
            f"Housekeeping cleaning after bed release has a median of {format_minutes(hk_stage['median'])}, "
            f"delaying bed availability. Consider a dedicated rapid-turnaround housekeeping team for peak hours."
        )

    # Validation-driven recommendation
    high_violation = [v for v in validation_results if v["violation_pct"] >= 10]
    if high_violation:
        v = high_violation[0]
        add(
            "Medium",
            f"Fix process-order breakdown: {v['description']}",
            f"{v['violation_pct']}% of cases violate the expected order for this step. "
            f"Audit the responsible teams' logging practices and reinforce sequential sign-off."
        )

    priority_rank = {"High": 0, "Medium": 1, "Low": 2}
    recs.sort(key=lambda r: priority_rank.get(r["priority"], 3))
    return recs
