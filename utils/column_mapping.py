"""
Column detection utilities.

Hospital discharge exports rarely use consistent column names. This module
scores every column in the uploaded workbook against a keyword profile for
each expected workflow stage / dimension and picks the best match, so the
dashboard works without the user having to rename anything.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional

import pandas as pd

# Matches columns that are literally just a stage code with nothing else,
# e.g. "T0", "T6", "T6B", "T6(b)", "T6 - b", "t6c". This covers exports
# (common from reporting tools like Pentaho) that use bare stage codes as
# column headers instead of descriptive names.
_BARE_CODE_RE = re.compile(r"^t(10|[0-9])([bc])?$")

# ---------------------------------------------------------------------------
# Keyword profiles.
#
# Each timestamp stage (T0..T10) and each dimension column is described by:
#   - "include": keywords that MUST all/any be present (see logic below)
#   - "exclude": keywords that disqualify a match (used to separate columns
#                that would otherwise collide, e.g. "Bill Preparation" vs
#                "Final Bill Preparation").
#   - "weight":  bonus score for stronger/more specific keyword hits.
# ---------------------------------------------------------------------------

TIMESTAMP_PROFILES: Dict[str, Dict] = {
    "T0": {
        "label": "Planned Discharge Intimation Time",
        "any": ["planned discharge intimation", "planned intimation"],
        "all": [["planned", "intimation"]],
        "exclude": [],
    },
    "T1": {
        "label": "Discharge Intimation DateTime",
        "any": ["discharge intimation datetime", "discharge intimation time"],
        "all": [["discharge", "intimation"]],
        "exclude": ["planned", "acknowledg"],
    },
    "T2": {
        "label": "Nursing Clearance",
        "any": ["nursing clearance"],
        "all": [["nursing", "clearance"]],
        "exclude": [],
    },
    "T3": {
        "label": "Discharge Intimation Acknowledgement",
        "any": ["intimation acknowledgement", "intimation acknowledgment", "billing acknowledgement"],
        "all": [["acknowledg"]],
        "exclude": [],
    },
    "T4": {
        "label": "Pharmacy Clearance",
        "any": ["pharmacy clearance"],
        "all": [["pharmacy", "clearance"]],
        "exclude": [],
    },
    "T5": {
        "label": "Bill Preparation",
        "any": ["bill preparation"],
        "all": [["bill", "prepar"]],
        "exclude": ["final", "confirmation"],
    },
    "T6": {
        "label": "Final Bill Preparation (after confirmation)",
        "any": ["final bill preparation"],
        "all": [["final", "bill", "prepar"]],
        "exclude": ["sent", "approval"],
    },
    "T6B": {
        "label": "Record Sent for Approval",
        "any": ["sent for approval", "record sent"],
        "all": [["sent", "approval"]],
        "exclude": ["final approval"],
    },
    "T6C": {
        "label": "Final Approval / Denial",
        "any": ["final approval", "approval denial", "approval / denial"],
        "all": [["approval"], ["denial"]],
        "exclude": ["sent"],
    },
    "T7": {
        "label": "Discharge from System",
        "any": ["discharge from system"],
        "all": [["discharge", "system"]],
        "exclude": [],
    },
    "T8": {
        "label": "Bill Settlement & Discharge Slip Handover",
        "any": ["bill settlement", "discharge slip handover", "discharge slip"],
        "all": [["settlement"], ["slip"]],
        "exclude": [],
    },
    "T9": {
        "label": "Bed Release Updation",
        "any": ["bed release"],
        "all": [["bed", "release"]],
        "exclude": [],
    },
    "T10": {
        "label": "Housekeeping Cleaning",
        "any": ["housekeeping cleaning", "housekeeping"],
        "all": [["housekeeping"]],
        "exclude": [],
    },
}

DIMENSION_PROFILES: Dict[str, Dict] = {
    "DOCTOR": {"label": "Doctor Name", "any": ["doctor name", "doctor", "consultant"], "exclude": []},
    "DEPARTMENT": {"label": "Department Name", "any": ["department name", "department", "specialty", "speciality"], "exclude": []},
    "COMPANY": {"label": "Company / Insurance / TPA Name", "any": ["company name", "tpa name", "insurance company", "tpa"], "exclude": []},
    "PAYMENT_BY": {"label": "Payment By", "any": ["payment by", "payment type", "payer type"], "exclude": []},
    "AMOUNT": {"label": "Amount", "any": ["amount", "bill amount", "total amount", "net amount"], "exclude": []},
    "ALOS": {"label": "ALOS", "any": ["alos", "average length of stay", "length of stay"], "exclude": []},
    "UNIT": {"label": "Unit", "any": ["unit"], "exclude": ["units"]},
    "NURSING_STATION": {"label": "Nursing Station", "any": ["nursing station", "ward", "nurse station"], "exclude": []},
    "DOCUMENT_TYPE": {"label": "Document Type", "any": ["document type", "doc type", "document name"], "exclude": []},
    "ADMISSION_DATE": {"label": "Admission Date", "any": ["admission date", "admit date", "date of admission"], "exclude": []},
    "DISCHARGE_DATE": {"label": "Discharge Date", "any": ["discharge date", "date of discharge"], "exclude": []},
    "PATIENT_ID": {"label": "Patient ID / IPID", "any": ["patient id", "ipid", "ip id", "uhid", "mrn"], "exclude": []},
}


def _normalize(name: str) -> str:
    """Lowercase and strip punctuation/extra whitespace for matching."""
    name = str(name).lower()
    name = re.sub(r"[\(\)\[\]_\-\.]", " ", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name


def _score_column(norm_col: str, profile: Dict) -> int:
    """Score a normalized column name against a keyword profile."""
    for kw in profile.get("exclude", []):
        if kw in norm_col:
            return -1

    score = 0
    for phrase in profile.get("any", []):
        if phrase in norm_col:
            score += len(phrase.split()) * 3  # multi-word phrase matches score higher

    for group in profile.get("all", []):
        if all(tok in norm_col for tok in group):
            score += len(group) * 2

    return score


def _bare_code_key(norm_col: str) -> Optional[str]:
    """
    If a normalized column name is JUST a stage code (e.g. 't0', 't6b',
    't6 c', 't6(c)') with nothing else, return the matching internal key
    ("T0".."T10", "T6B", "T6C"). Returns None otherwise.
    """
    compact = re.sub(r"[^a-z0-9]", "", norm_col)
    m = _BARE_CODE_RE.match(compact)
    if not m:
        return None
    number, letter = m.group(1), m.group(2)
    if letter:
        # Only T6 has lettered sub-stages in this schema.
        if number != "6":
            return None
        return f"T6{letter.upper()}"
    return f"T{number}"


def detect_columns(df: pd.DataFrame) -> Dict[str, Optional[str]]:
    """
    Detect which raw dataframe column corresponds to each expected
    workflow-stage / dimension field.

    Returns a mapping of internal key (e.g. "T0", "DOCTOR") -> actual
    column name in df, or None if no confident match was found.
    """
    columns = list(df.columns)
    normalized = {col: _normalize(col) for col in columns}

    mapping: Dict[str, Optional[str]] = {}
    used_columns: List[str] = []

    # --- Pass 1: exact bare stage-code columns (e.g. a column literally
    # named "T0" or "T6b") get matched directly, before any keyword
    # scoring. This handles exports that use bare codes as headers.
    for col in columns:
        key = _bare_code_key(normalized[col])
        if key and key not in mapping:
            mapping[key] = col
            used_columns.append(col)

    all_profiles = {**TIMESTAMP_PROFILES, **DIMENSION_PROFILES}

    # --- Pass 2: keyword/phrase scoring for every remaining key.
    ordered_keys = list(TIMESTAMP_PROFILES.keys()) + list(DIMENSION_PROFILES.keys())

    for key in ordered_keys:
        if key in mapping:
            continue
        profile = all_profiles[key]
        best_col = None
        best_score = 0
        for col in columns:
            if col in used_columns:
                continue
            score = _score_column(normalized[col], profile)
            if score > best_score:
                best_score = score
                best_col = col
        if best_col is not None and best_score > 0:
            mapping[key] = best_col
            used_columns.append(best_col)
        else:
            mapping[key] = None

    return mapping


def get_stage_label(key: str) -> str:
    """Human readable label for a workflow stage key."""
    if key in TIMESTAMP_PROFILES:
        return TIMESTAMP_PROFILES[key]["label"]
    if key in DIMENSION_PROFILES:
        return DIMENSION_PROFILES[key]["label"]
    return key
