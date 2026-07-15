"""
Workflow validation: checks that timestamps follow the expected process
order, and reports violation counts/percentages per stage pair.

Parallel-activity pairs (T2 vs T3, T8 vs T9) are intentionally excluded -
see VALIDATION_PAIRS in preprocessing.py.
"""

from __future__ import annotations

from typing import Dict, List

import pandas as pd

from analysis.preprocessing import VALIDATION_PAIRS


def run_validation(df: pd.DataFrame, colmap: Dict) -> List[Dict]:
    """
    For every adjacent workflow pair that should be sequential, compute the
    number/percentage of records that violate the expected order
    (to_timestamp < from_timestamp).
    """
    results = []
    for from_key, to_key, description in VALIDATION_PAIRS:
        from_col = colmap.get(from_key)
        to_col = colmap.get(to_key)
        if not from_col or not to_col or from_col not in df.columns or to_col not in df.columns:
            continue

        both_present = df[from_col].notna() & df[to_col].notna()
        total_comparable = int(both_present.sum())
        if total_comparable == 0:
            continue

        violation_mask = both_present & (df[to_col] < df[from_col])
        violation_count = int(violation_mask.sum())
        violation_pct = round((violation_count / total_comparable) * 100, 2) if total_comparable else 0.0

        id_col = colmap.get("PATIENT_ID")
        examples = []
        if violation_count:
            sample = df.loc[violation_mask].head(5)
            for _, row in sample.iterrows():
                examples.append({
                    "patient_id": str(row[id_col]) if id_col and id_col in df.columns else "N/A",
                    "from_value": str(row[from_col]),
                    "to_value": str(row[to_col]),
                })

        results.append({
            "pair_key": f"{from_key}->{to_key}",
            "description": description,
            "expected_order": f"{from_key} should occur before {to_key}",
            "total_comparable": total_comparable,
            "violation_count": violation_count,
            "violation_pct": violation_pct,
            "examples": examples,
        })

    results.sort(key=lambda r: r["violation_pct"], reverse=True)
    return results


def get_violation_records(df: pd.DataFrame, colmap: Dict, from_key: str, to_key: str) -> pd.DataFrame:
    """Return the full set of records violating a given stage-order pair (for download)."""
    from_col = colmap.get(from_key)
    to_col = colmap.get(to_key)
    if not from_col or not to_col:
        return pd.DataFrame()
    mask = df[from_col].notna() & df[to_col].notna() & (df[to_col] < df[from_col])
    return df.loc[mask]
