# Hospital Discharge Process Analytics Dashboard

An automated Flask analytics application that turns a hospital's raw discharge
workflow export (`.xlsx`) into an executive-ready dashboard: bottleneck
detection, workflow validation, data quality checks, department/doctor/TPA
rankings, correlation analysis, outlier case review, and an automated
insights + recommendations engine — with **no coding required** from the
end user.

Built for Hospital CIOs, Medical Superintendents, Quality Teams, Operations
Managers, Revenue Cycle teams, and Department Heads.

---

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Important Business Logic](#important-business-logic)
- [Architecture](#architecture)
- [Folder Structure](#folder-structure)
- [Requirements](#requirements)
- [Installation](#installation)
- [Running Locally](#running-locally)
- [Uploading Data](#uploading-data)
- [Expected Columns](#expected-columns)
- [Screenshots](#screenshots)
- [Deployment](#deployment)
  - [Render](#deploy-on-render)
  - [Railway](#deploy-on-railway)
  - [Azure App Service](#deploy-on-azure-app-service)
  - [AWS EC2](#deploy-on-aws-ec2)
  - [Gunicorn (any Linux host)](#deploy-with-gunicorn-directly)
- [Environment Variables](#environment-variables)
- [Troubleshooting](#troubleshooting)
- [Future Improvements](#future-improvements)
- [License](#license)

---

## Overview

Hospitals capture discharge workflow timestamps (planned intimation,
nursing clearance, pharmacy clearance, billing, insurance approval, bed
release, housekeeping, etc.) but rarely have a way to turn that data into
operational insight without a data analyst manually building pivot tables.

This app automates that entire process:

1. Upload an `.xlsx` export.
2. Column names are automatically detected via keyword matching (no fixed
   schema required).
3. Every workflow duration, KPI, ranking, correlation, and insight is
   computed automatically.
4. Explore results across ten dashboard pages, apply filters, and export a
   summary workbook or the filtered dataset.

No database is used — each upload is cached to disk for the duration of the
browser session and re-used across every page/filter combination.

## Key Features

- **Automatic column detection** — keyword/fuzzy matching maps arbitrarily
  named source columns to the expected T0–T10 workflow stages and
  dimension fields (doctor, department, TPA, payment type, etc.).
- **Workflow validation** — flags records where stages occur out of
  expected order, with violation counts/percentages and CSV download,
  while correctly treating known parallel activities (e.g. Nursing
  Clearance vs. Billing Acknowledgement) as non-violations.
- **Data quality analysis** — missing timestamps, duplicate patient/IPID
  detection, negative-duration anomalies, and statistical outliers (IQR
  method).
- **Bottleneck analysis** — mean/median/min/max/std/variance/P90/P95/P99
  per workflow stage, ranked and highlighted.
- **Executive KPI cards** — patient counts, discharge duration percentiles,
  ALOS, billing, revenue, and headcount metrics.
- **Department / Doctor / Specialty / TPA breakdowns** — ranked tables and
  charts, with a minimum case-count filter for doctor-level analysis to
  avoid statistically noisy results.
- **Correlation analysis** — interactive Plotly heatmap plus a ranked list
  of the stages most correlated with overall discharge duration, with a
  scatter + trendline for the top one.
- **Outlier case explorer** — top-20 slowest cases across four dimensions
  (overall discharge, approval, housekeeping, billing), with a clickable
  modal showing full stage-by-stage timestamps per patient.
- **Insights engine** — 15–25 automatically generated, plain-English
  operational insights per uploaded dataset.
- **Recommendation engine** — prioritized (High/Medium/Low) operational
  recommendations derived from the same statistics.
- **Filters** — department, doctor, insurance/TPA, payment type, unit,
  nursing station, and date range; every page respects the active filter
  set via query parameters.
- **Exports** — a multi-sheet Excel summary workbook, or the filtered raw
  dataset as CSV.
- **Modern, responsive, dark/light UI** — Bootstrap-adjacent hand-built
  design system with a signature "stage rail" motif reflecting the literal
  T0→T10 workflow sequence.

## Important Business Logic

- **The discharge workflow begins at T0** (Planned Discharge Intimation
  Time). Every discharge-workflow duration in this app — bottleneck
  analysis, correlation analysis, department/doctor/TPA rankings, KPI
  calculations, insights, and recommendations — is measured **cumulatively
  from T0**, e.g. *Planned Intimation → Nursing Clearance*, *Planned
  Intimation → Final Approval*, *Planned Intimation → Bed Release*.
- **Admission Date, Discharge Date, and ALOS are hospitalization metrics,
  not discharge-workflow metrics.** They are surfaced only as
  informational metadata (an "Average LOS" KPI card, patient detail
  panels) and are never used to compute discharge delay, bottlenecks,
  correlations, or rankings.
- **Parallel activities are not workflow violations.** Nursing Clearance,
  Billing Acknowledgement, and Pharmacy Clearance may legitimately happen
  in any order relative to one another. Likewise, Bill Settlement may be
  recorded after Bed Release, since insurance settlement can continue
  after a patient has physically left. The validation module does not
  flag these as errors.

## Architecture

```
Excel Upload
    │
    ▼
analysis/preprocessing.py   → column detection, timestamp parsing, T0-relative durations
    │
    ├─ analysis/validation.py        → sequential order checks
    ├─ analysis/data_quality.py      → missingness, duplicates, outliers
    ├─ analysis/bottleneck.py        → per-stage statistics & ranking
    ├─ analysis/entity_analysis.py   → department / doctor / TPA grouping
    ├─ analysis/correlation.py       → correlation matrix & scatter data
    ├─ analysis/outliers.py          → top-N slow case tables
    ├─ analysis/kpi.py               → executive KPI cards
    ├─ analysis/insights.py          → automated insight generation
    ├─ analysis/recommendations.py   → prioritized recommendations
    └─ analysis/exports.py           → Excel/CSV export builders
    │
    ▼
utils/charts.py  → Plotly figure builders (JSON, rendered client-side)
    │
    ▼
Flask routes (app.py) → Jinja templates (templates/) → Bootstrap-style UI
```

Processed data is cached to disk (`outputs/<session_id>.pkl` +
`outputs/<session_id>_meta.pkl`) and referenced via a Flask session cookie,
so every page recomputes its specific analysis against the same cached
dataframe without re-parsing the Excel file or requiring a database.

## Folder Structure

```
hospital-discharge-dashboard/
├── app.py                   # Flask app & all routes
├── config.py                 # App configuration
├── requirements.txt
├── Procfile                  # gunicorn start command (Render/Railway/Heroku-style)
├── runtime.txt                # Python version pin
├── .env.example
├── README.md
├── uploads/                   # Uploaded .xlsx files (transient)
├── outputs/                   # Cached processed dataframes (transient)
├── static/
│   ├── css/style.css
│   ├── js/main.js
│   └── images/
├── templates/
│   ├── layout.html
│   ├── upload.html
│   ├── dashboard.html
│   ├── validation.html
│   ├── data_quality.html
│   ├── departments.html
│   ├── doctors.html
│   ├── specialty.html
│   ├── tpa.html
│   ├── correlation.html
│   ├── outliers.html
│   ├── insights.html
│   ├── error.html
│   └── partials/filter_bar.html
├── analysis/
│   ├── preprocessing.py
│   ├── validation.py
│   ├── data_quality.py
│   ├── bottleneck.py
│   ├── entity_analysis.py
│   ├── correlation.py
│   ├── outliers.py
│   ├── kpi.py
│   ├── insights.py
│   ├── recommendations.py
│   └── exports.py
├── utils/
│   ├── column_mapping.py
│   ├── helpers.py
│   └── charts.py
└── sample_data/
    ├── generate_sample.py
    └── sample_discharge_data.xlsx
```

## Requirements

- Python 3.10+ (tested on 3.12)
- pip

## Installation

```bash
git clone <this-repo-url>
cd hospital-discharge-dashboard

# Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## Running Locally

```bash
python app.py
```

The app starts at **http://localhost:5000**. Open it in a browser, upload
an `.xlsx` file, and you'll be redirected straight to the dashboard.

A ready-to-use synthetic dataset is included at
`sample_data/sample_discharge_data.xlsx` (regenerate it any time with
`python sample_data/generate_sample.py`).

## Uploading Data

1. Go to the home page.
2. Drag & drop (or browse to) an `.xlsx` file containing discharge
   workflow timestamps.
3. Click **Analyze Workflow**.
4. Column detection runs automatically — a flash message reports how many
   workflow/dimension columns were recognized.
5. You're redirected to the Executive Dashboard; use the sidebar to move
   between pages and the filter bar to narrow the analysis.

## Expected Columns

Column names don't need to match exactly — the app fuzzy-matches on
keywords — but the following concepts should exist somewhere in your
export for full functionality:

| Stage | Concept |
|---|---|
| T0 | Planned Discharge Intimation Time |
| T1 | Discharge Intimation DateTime |
| T2 | Nursing Clearance |
| T3 | Discharge Intimation Acknowledgement |
| T4 | Pharmacy Clearance |
| T5 | Bill Preparation |
| T6 | Final Bill Preparation (after confirmation) |
| T6(b) | Record Sent for Approval |
| T6(c) | Final Approval / Denial |
| T7 | Discharge from System |
| T8 | Bill Settlement & Discharge Slip Handover |
| T9 | Bed Release Updation |
| T10 | Housekeeping Cleaning |

Plus dimension columns: Doctor Name, Department Name, Company/TPA Name,
Payment By, Amount, ALOS, Unit, Nursing Station, Document Type, Admission
Date, Discharge Date, and Patient ID / IPID.

Missing columns degrade gracefully — any chart/table that depends on an
undetected column is simply hidden or shows an empty-state message.

## Screenshots

> _Add screenshots of the Executive Dashboard, Bottleneck Analysis, and
> Insights pages here (e.g. `static/images/screenshot-dashboard.png`)._

## Deployment

This app has no database — deployment is just "run the Flask app behind a
production WSGI server."

### Deploy on Render

1. Push this repo to GitHub.
2. In Render, create a **New Web Service** from the repo.
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn app:app --workers 3 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT`
   (already provided in `Procfile`, which Render also auto-detects).
5. Add an environment variable `SECRET_KEY` with a random value.
6. Deploy.

### Deploy on Railway

1. Push this repo to GitHub and create a new Railway project from it.
2. Railway auto-detects the `Procfile`; no extra build config is required.
3. Add a `SECRET_KEY` environment variable in the Railway dashboard.
4. Deploy — Railway assigns the `$PORT` variable automatically.

### Deploy on Azure App Service

```bash
az webapp up \
  --name <your-app-name> \
  --resource-group <your-resource-group> \
  --runtime "PYTHON:3.12" \
  --sku B1
```

Then set the startup command in the Azure portal (Configuration → General
Settings → Startup Command):

```
gunicorn --bind=0.0.0.0 --timeout 120 app:app
```

Set `SECRET_KEY` under Configuration → Application Settings.

### Deploy on AWS EC2

```bash
# On a fresh Ubuntu EC2 instance
sudo apt update && sudo apt install -y python3-venv python3-pip nginx

git clone <this-repo-url>
cd hospital-discharge-dashboard
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Run with gunicorn (use a process manager like systemd or supervisor in production)
gunicorn app:app --workers 3 --threads 4 --timeout 120 --bind 0.0.0.0:8000
```

Put nginx in front of gunicorn as a reverse proxy, and open port 80/443 in
your EC2 security group.

### Deploy with Gunicorn directly

```bash
pip install -r requirements.txt
gunicorn app:app --workers 3 --threads 4 --timeout 120 --bind 0.0.0.0:8000
```

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `SECRET_KEY` | Flask session signing key. Set a long random value in production. | `dev-secret-key-change-in-production` |
| `PORT` | Port for local `python app.py` runs (platforms like Render/Railway inject their own `$PORT` for gunicorn). | `5000` |

## Troubleshooting

- **"Could not process the uploaded file"** — confirm the file is a valid
  `.xlsx`/`.xls` workbook and that the first sheet contains the discharge
  workflow data (not a cover sheet or pivot table).
- **A page shows an empty-state message** — the underlying timestamp or
  dimension column wasn't detected in your file. Check the stage rail on
  the Executive Dashboard to see which stages were/weren't recognized.
- **Session lost after restarting the server** — cached data lives in
  `outputs/`; if you restart the app in a different environment (e.g. a
  redeploy that wipes the filesystem), you'll need to re-upload.
- **Large files timing out on deployment** — increase the gunicorn
  `--timeout` value, or pre-filter very large workbooks before upload
  (default limit is 50MB, configurable in `config.py`).

## Future Improvements

- Persist processed datasets in a lightweight database (SQLite/Postgres)
  instead of session-scoped disk cache, to support multi-user, longer-lived
  dashboards.
- PDF export of the full executive summary (KPIs + charts + insights).
- PNG export of individual Plotly charts.
- Role-based access control for different hospital stakeholder groups.
- Configurable SLA thresholds per stage, feeding directly into the
  recommendation engine's priority scoring.
- Multi-file / trend-over-time analysis (compare month-over-month uploads).

## License

MIT License. See `LICENSE` (add one if distributing publicly) or adapt as
required by your organization.
