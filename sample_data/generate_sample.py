"""
Generates a realistic synthetic hospital discharge workflow dataset for
testing/demo purposes. Run: python sample_data/generate_sample.py
"""

import os
import random
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

random.seed(42)
np.random.seed(42)

DEPARTMENTS = ["Cardiology", "Orthopedics", "General Medicine", "Neurology", "Oncology", "Pediatrics", "Nephrology"]
DOCTORS = [f"Dr. {name}" for name in [
    "Sharma", "Iyer", "Khan", "Mehta", "Rao", "Gupta", "Singh", "Reddy", "Kapoor", "Nair",
    "Bose", "Chatterjee", "Verma", "Joshi", "Pillai"
]]
INSURERS = ["MediAssist TPA", "Star Health", "ICICI Lombard", "Paramount TPA", "Self Pay", "HDFC Ergo", "Vidal Health"]
PAYMENT_TYPES = ["Insurance", "Cashless", "Self Pay", "Corporate"]
UNITS = ["Unit A", "Unit B", "Unit C"]
NURSING_STATIONS = ["Station 1", "Station 2", "Station 3", "Station 4"]
DOC_TYPES = ["IPD", "Day Care"]

N = 650


def rand_minutes(mean, sd, low=1, high=None):
    val = max(low, np.random.normal(mean, sd))
    if high:
        val = min(val, high)
    return val


rows = []
start_date = datetime(2025, 1, 1)

for i in range(N):
    admission = start_date + timedelta(days=random.randint(0, 180), hours=random.randint(0, 23))
    los_days = max(1, np.random.gamma(2.2, 1.4))
    discharge_date = admission + timedelta(days=los_days)

    t0 = discharge_date - timedelta(hours=random.randint(2, 20))
    t1 = t0 + timedelta(minutes=rand_minutes(45, 30, 1))
    t2 = t1 + timedelta(minutes=rand_minutes(70, 45, 1))          # nursing clearance (parallel-ish)
    t3 = t1 + timedelta(minutes=rand_minutes(40, 25, 1))          # billing ack (parallel-ish)
    t4 = t1 + timedelta(minutes=rand_minutes(55, 35, 1))          # pharmacy clearance (parallel-ish)
    t5 = t3 + timedelta(minutes=rand_minutes(90, 60, 1))          # bill preparation
    t6 = t5 + timedelta(minutes=rand_minutes(50, 30, 1))          # final bill prep
    t6b = t6 + timedelta(minutes=rand_minutes(30, 20, 1))         # sent for approval
    # Insurance-dependent approval delay
    insurer = random.choice(INSURERS)
    approval_mean = {"Self Pay": 15, "Cashless": 60}.get(insurer, 180)
    if insurer in ("MediAssist TPA", "Paramount TPA"):
        approval_mean = 260
    t6c = t6b + timedelta(minutes=rand_minutes(approval_mean, approval_mean * 0.6, 1))
    t7 = t6c + timedelta(minutes=rand_minutes(35, 20, 1))
    t8 = t7 + timedelta(minutes=rand_minutes(40, 60, 1))          # bill settlement (can be after or before T9)
    t9 = t7 + timedelta(minutes=rand_minutes(50, 30, 1))          # bed release
    t10 = t9 + timedelta(minutes=rand_minutes(35, 20, 1))         # housekeeping

    dept = random.choice(DEPARTMENTS)
    dept_bias = {"Cardiology": 1.3, "Oncology": 1.4, "Neurology": 1.2}.get(dept, 1.0)
    if dept_bias != 1.0:
        extra = timedelta(minutes=rand_minutes(60 * (dept_bias - 1), 30))
        t6c += extra
        t7 += extra
        t9 += extra
        t10 += extra

    amount = round(np.random.gamma(3.0, 15000), -2)

    # Inject some data-quality issues on purpose
    row_id = f"IP{20250000 + i}"
    if random.random() < 0.02:
        row_id = f"IP{20250000 + (i % 50)}"  # duplicate IPID

    missing_field = random.random()
    doctor_val = random.choice(DOCTORS)

    record = {
        "IPID": row_id,
        "Patient ID": row_id,
        "Doctor Name": doctor_val,
        "Department Name": dept,
        "Company Name": insurer,
        "Payment By": random.choice(PAYMENT_TYPES),
        "Amount": amount,
        "ALOS": round(los_days, 1),
        "Unit": random.choice(UNITS),
        "Nursing Station": random.choice(NURSING_STATIONS),
        "Document Type": random.choice(DOC_TYPES),
        "Admission Date": admission,
        "Discharge Date": discharge_date,
        "Planned Discharge Intimation Time": t0,
        "Discharge Intimation DateTime": t1,
        "Nursing Clearance": t2,
        "Discharge Intimation Acknowledgement": t3,
        "Pharmacy Clearance": t4,
        "Bill Preparation": t5,
        "Final Bill Preparation": t6,
        "Record Sent for Approval": t6b,
        "Final Approval / Denial": t6c,
        "Discharge from System": t7,
        "Bill Settlement & Discharge Slip Handover": t8,
        "Bed Release Updation": t9,
        "Housekeeping Cleaning": t10,
    }

    # Randomly null out ~5% of a few fields to simulate real-world gaps
    if random.random() < 0.05:
        record["Pharmacy Clearance"] = pd.NaT
    if random.random() < 0.03:
        record["Housekeeping Cleaning"] = pd.NaT

    rows.append(record)

df = pd.DataFrame(rows)
out_path = os.path.join(os.path.dirname(__file__), "sample_discharge_data.xlsx")
df.to_excel(out_path, index=False, engine="openpyxl")
print(f"Wrote {len(df)} rows to {out_path}")
