"""
Generic helper utilities: dataframe caching, formatting, filtering.
"""

from __future__ import annotations

import os
import time
import uuid
from typing import Dict, Optional

import pandas as pd


def allowed_file(filename: str, allowed_extensions: set) -> bool:
    """Check whether the uploaded filename has an allowed extension."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed_extensions


def new_session_id() -> str:
    """Generate a unique id used to cache a processed dataframe on disk."""
    return uuid.uuid4().hex


def cache_path(output_folder: str, session_id: str) -> str:
    return os.path.join(output_folder, f"{session_id}.pkl")


def meta_path(output_folder: str, session_id: str) -> str:
    return os.path.join(output_folder, f"{session_id}_meta.pkl")


def save_cache(output_folder: str, session_id: str, df: pd.DataFrame, meta: Dict) -> None:
    df.to_pickle(cache_path(output_folder, session_id))
    pd.to_pickle(meta, meta_path(output_folder, session_id))


def load_cache(output_folder: str, session_id: str) -> Optional[pd.DataFrame]:
    path = cache_path(output_folder, session_id)
    if not os.path.exists(path):
        return None
    return pd.read_pickle(path)


def load_meta(output_folder: str, session_id: str) -> Optional[Dict]:
    path = meta_path(output_folder, session_id)
    if not os.path.exists(path):
        return None
    return pd.read_pickle(path)


def purge_old_cache(output_folder: str, expiry_hours: int) -> None:
    """Remove cached files older than expiry_hours to keep disk usage sane."""
    cutoff = time.time() - expiry_hours * 3600
    if not os.path.isdir(output_folder):
        return
    for fname in os.listdir(output_folder):
        fpath = os.path.join(output_folder, fname)
        try:
            if os.path.isfile(fpath) and os.path.getmtime(fpath) < cutoff:
                os.remove(fpath)
        except OSError:
            pass


def format_minutes(minutes: Optional[float]) -> str:
    """Convert a minute value into a readable 'Xd Xh Xm' style string."""
    if minutes is None or pd.isna(minutes):
        return "N/A"
    minutes = float(minutes)
    sign = "-" if minutes < 0 else ""
    minutes = abs(minutes)
    days = int(minutes // 1440)
    hours = int((minutes % 1440) // 60)
    mins = int(minutes % 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if mins or not parts:
        parts.append(f"{mins}m")
    return sign + " ".join(parts)


def safe_round(value, digits: int = 1):
    try:
        if value is None or pd.isna(value):
            return None
        return round(float(value), digits)
    except (TypeError, ValueError):
        return None


def apply_filters(df: pd.DataFrame, filters: Dict[str, str], colmap: Dict[str, Optional[str]]) -> pd.DataFrame:
    """Apply UI filter selections to the working dataframe."""
    filtered = df.copy()

    def _col(key):
        return colmap.get(key)

    simple_filters = {
        "department": "DEPARTMENT",
        "doctor": "DOCTOR",
        "insurance": "COMPANY",
        "payment_type": "PAYMENT_BY",
        "unit": "UNIT",
        "nursing_station": "NURSING_STATION",
    }

    for form_key, map_key in simple_filters.items():
        value = filters.get(form_key)
        col = _col(map_key)
        if value and value != "All" and col and col in filtered.columns:
            filtered = filtered[filtered[col].astype(str) == value]

    alos_col = _col("ALOS")
    alos_min = filters.get("alos_min")
    alos_max = filters.get("alos_max")
    if alos_col and alos_col in filtered.columns:
        alos_series = pd.to_numeric(filtered[alos_col], errors="coerce")
        if alos_min:
            filtered = filtered[alos_series >= float(alos_min)]
        if alos_max:
            filtered = filtered[alos_series <= float(alos_max)]

    date_col = _col("ADMISSION_DATE") or _col("DISCHARGE_DATE")
    date_from = filters.get("date_from")
    date_to = filters.get("date_to")
    if date_col and date_col in filtered.columns:
        date_series = pd.to_datetime(filtered[date_col], errors="coerce")
        if date_from:
            filtered = filtered[date_series >= pd.to_datetime(date_from)]
        if date_to:
            filtered = filtered[date_series <= pd.to_datetime(date_to)]

    return filtered


def unique_values(df: pd.DataFrame, col: Optional[str]):
    if not col or col not in df.columns:
        return []
    vals = df[col].dropna().astype(str).unique().tolist()
    return sorted(vals)
