# Hospital Discharge Process Analytics Dashboard

A production-ready **Flask-based analytics platform** that transforms
hospital discharge workflow Excel datasets into an interactive dashboard
for operational monitoring and performance analysis. The application
enables healthcare administrators to visualize discharge performance,
identify workflow bottlenecks, analyze operational KPIs, and generate
data-driven insights from uploaded Excel files.

> **Note:** This repository presents the application's features and
> structure while intentionally omitting proprietary analytical
> methodologies and implementation details.

------------------------------------------------------------------------

# Table of Contents

# Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Installation](#installation)
- [Running the Application](#running-the-application)
- [Input Data](#input-data)
- [Output](#output)
- [Deployment](#deployment)
- [Environment Variables](#environment-variables)
- [License](#license)

------------------------------------------------------------------------

# Overview

The application is designed to simplify analysis of hospital discharge
workflows without requiring manual spreadsheet analysis.

Users simply upload an Excel workbook containing discharge records. The
system processes the dataset, validates the uploaded information,
computes workflow metrics, and presents interactive dashboards with
charts, KPIs, rankings, and downloadable reports.

The project has been developed using Flask and follows a modular
architecture to keep data processing, visualization, reporting, and
application logic separated.

------------------------------------------------------------------------

# Features

## Analytics

-   Executive dashboard
-   Workflow performance monitoring
-   Department-wise analytics
-   Doctor performance analysis
-   Specialty comparison
-   Insurance / TPA analysis
-   KPI reporting
-   Bottleneck identification
-   Correlation analysis
-   Outlier detection
-   Operational insights
-   Recommendation summaries

## Data Processing

-   Excel (.xlsx) upload
-   Automatic preprocessing
-   Data validation
-   Missing value handling
-   Duplicate detection
-   Statistical summaries
-   Export support

## User Experience

-   Responsive interface
-   Interactive charts
-   Dynamic filtering
-   Downloadable reports
-   Session-based analysis
-   Light and dark friendly UI

------------------------------------------------------------------------

# Technology Stack

  Layer              Technologies
  ------------------ -----------------------
  Backend            Python, Flask
  Data Processing    Pandas, NumPy
  Visualization      Plotly
  Excel Processing   OpenPyXL
  Frontend           HTML, CSS, JavaScript
  Templates          Jinja2

------------------------------------------------------------------------

# Project Structure

``` text
hospital-discharge-dashboard/
│
├── app.py                  # Flask application entry point
├── config.py               # Configuration settings
├── requirements.txt
├── Procfile
├── runtime.txt
├── README.md
│
├── analysis/               # Core analytics modules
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
│
├── utils/                  # Shared utility functions
│   ├── helpers.py
│   ├── charts.py
│   └── column_mapping.py
│
├── templates/              # HTML templates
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
│   └── partials/
│
├── static/
│   ├── css/
│   ├── js/
│   └── images/
│
├── uploads/                # Temporary uploaded files
├── outputs/                # Generated analysis outputs
└── sample_data/            # Example datasets
```

------------------------------------------------------------------------

# Installation

``` bash
git clone https://github.com/yourusername/hospital-discharge-dashboard.git

cd hospital-discharge-dashboard

python -m venv .venv
```

Activate the environment.

**Windows**

``` bash
.venv\Scripts\activate
```

**Linux/macOS**

``` bash
source .venv/bin/activate
```

Install dependencies.

``` bash
pip install -r requirements.txt
```

------------------------------------------------------------------------

# Running the Application

``` bash
python app.py
```

Open:

    http://localhost:5000

------------------------------------------------------------------------

# Input Data

Upload a Microsoft Excel (`.xlsx`) file containing hospital discharge
workflow information.

The application automatically validates and processes the uploaded
dataset before generating dashboards and reports.

------------------------------------------------------------------------

# Output

The application provides:

-   Interactive dashboards
-   KPI summaries
-   Operational charts
-   Comparative analyses
-   Downloadable reports
-   Executive summaries

------------------------------------------------------------------------

# Deployment

The project can be deployed on:

-   Render
-   Railway
-   Microsoft Azure App Service
-   AWS EC2
-   Any Linux server using Gunicorn

------------------------------------------------------------------------

# Environment Variables

  Variable     Description
  ------------ ----------------------
  SECRET_KEY   Flask session secret
  PORT         Application port

------------------------------------------------------------------------

# License

MIT License.
