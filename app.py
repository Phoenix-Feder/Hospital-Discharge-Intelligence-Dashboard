"""
Hospital Discharge Process Analytics Dashboard
================================================
Main Flask application. Wires together the upload pipeline and every
analysis module into a set of dashboard pages.

Run with:
    python app.py
"""

from __future__ import annotations

import logging
import os
from typing import Optional

from flask import (
    Flask, render_template, request, redirect, url_for, flash,
    session, send_file, jsonify, abort
)
from werkzeug.utils import secure_filename

from config import Config
from utils.helpers import (
    allowed_file, new_session_id, save_cache, load_cache, load_meta,
    purge_old_cache, apply_filters, unique_values, safe_round, format_minutes,
)
from utils.charts import (
    bottleneck_bar_chart, ranking_bar_chart, correlation_heatmap,
    scatter_with_trendline, missing_values_chart, distribution_box_chart,
    department_pie_chart,
)

from analysis.preprocessing import process_upload, get_duration_columns_present
from analysis.validation import run_validation, get_violation_records
from analysis.data_quality import full_quality_summary
from analysis.bottleneck import bottleneck_table, summary_flow_stats, highlight_bottlenecks
from analysis.entity_analysis import group_ranking, approval_and_settlement_by_tpa
from analysis.correlation import correlation_matrix, strongest_correlations_with_overall, scatter_data
from analysis.outliers import (
    top_slowest_discharge, top_approval_delays, top_housekeeping_delays,
    top_billing_delays, get_patient_detail,
)
from analysis.kpi import compute_kpis
from analysis.insights import generate_insights
from analysis.recommendations import generate_recommendations
from analysis.exports import dataframe_to_csv_bytes, build_summary_workbook

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("hospital_dashboard")

app = Flask(__name__)
app.config.from_object(Config)
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
os.makedirs(app.config["OUTPUT_FOLDER"], exist_ok=True)


# ---------------------------------------------------------------------------
# Session / cache helpers
# ---------------------------------------------------------------------------

def _get_session_id() -> Optional[str]:
    return session.get("session_id")


def _load_working_data():
    """Load the cached processed dataframe + metadata for the current session."""
    sid = _get_session_id()
    if not sid:
        return None, None
    df = load_cache(app.config["OUTPUT_FOLDER"], sid)
    meta = load_meta(app.config["OUTPUT_FOLDER"], sid)
    return df, meta


def _require_data():
    """Redirect to upload page if no data has been processed yet."""
    df, meta = _load_working_data()
    if df is None or meta is None:
        return None, None, redirect(url_for("upload_page"))
    return df, meta, None


def _filtered_df(df, meta):
    filters = {
        "department": request.args.get("department", "All"),
        "doctor": request.args.get("doctor", "All"),
        "insurance": request.args.get("insurance", "All"),
        "payment_type": request.args.get("payment_type", "All"),
        "unit": request.args.get("unit", "All"),
        "nursing_station": request.args.get("nursing_station", "All"),
        "alos_min": request.args.get("alos_min", ""),
        "alos_max": request.args.get("alos_max", ""),
        "date_from": request.args.get("date_from", ""),
        "date_to": request.args.get("date_to", ""),
    }
    return apply_filters(df, filters, meta["colmap"]), filters


def _filter_options(df, meta):
    colmap = meta["colmap"]
    return {
        "departments": unique_values(df, colmap.get("DEPARTMENT")),
        "doctors": unique_values(df, colmap.get("DOCTOR")),
        "insurers": unique_values(df, colmap.get("COMPANY")),
        "payment_types": unique_values(df, colmap.get("PAYMENT_BY")),
        "units": unique_values(df, colmap.get("UNIT")),
        "nursing_stations": unique_values(df, colmap.get("NURSING_STATION")),
    }


# ---------------------------------------------------------------------------
# Upload routes
# ---------------------------------------------------------------------------

@app.route("/", methods=["GET"])
def upload_page():
    purge_old_cache(app.config["OUTPUT_FOLDER"], app.config["CACHE_EXPIRY_HOURS"])
    has_data = _get_session_id() is not None and load_cache(app.config["OUTPUT_FOLDER"], _get_session_id()) is not None
    return render_template("upload.html", has_data=has_data)


@app.route("/upload", methods=["POST"])
def upload_file():
    if "file" not in request.files:
        flash("No file part in the request.", "danger")
        return redirect(url_for("upload_page"))

    file = request.files["file"]
    if file.filename == "":
        flash("No file selected.", "danger")
        return redirect(url_for("upload_page"))

    if not allowed_file(file.filename, app.config["ALLOWED_EXTENSIONS"]):
        flash("Only .xlsx / .xls files are supported.", "danger")
        return redirect(url_for("upload_page"))

    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    file.save(filepath)

    try:
        df, meta = process_upload(filepath)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed to process uploaded file")
        flash(f"Could not process the uploaded file: {exc}", "danger")
        return redirect(url_for("upload_page"))

    sid = new_session_id()
    meta["source_filename"] = filename
    save_cache(app.config["OUTPUT_FOLDER"], sid, df, meta)
    session["session_id"] = sid

    stage_detected = len(meta["stage_labels"]) - len(meta["missing_stage_columns"])
    stage_total = len(meta["stage_labels"])
    dim_detected = len(meta["detected_columns"]) - stage_detected
    flash(
        f"File processed successfully — {len(df)} records loaded, "
        f"{stage_detected}/{stage_total} workflow stages and {dim_detected} dimension columns detected.",
        "success",
    )
    return redirect(url_for("dashboard"))


# ---------------------------------------------------------------------------
# Dashboard (KPIs + bottleneck overview)
# ---------------------------------------------------------------------------

@app.route("/dashboard")
def dashboard():
    df, meta, redir = _require_data()
    if redir:
        return redir

    fdf, filters = _filtered_df(df, meta)
    colmap = meta["colmap"]

    kpis = compute_kpis(fdf, colmap)
    bottlenecks = bottleneck_table(fdf, colmap)
    flow_stats = summary_flow_stats(fdf, colmap)
    highlights = highlight_bottlenecks(bottlenecks)

    charts = {}
    if bottlenecks:
        charts["bottleneck_bar"] = bottleneck_bar_chart(bottlenecks[:12])
        dur_cols = [get_duration_columns_present(meta)[i][3] for i in range(min(6, len(get_duration_columns_present(meta))))]
        present = get_duration_columns_present(meta)[:6]
        charts["distribution_box"] = distribution_box_chart(fdf, [p[3] for p in present], [p[2] for p in present])

    return render_template(
        "dashboard.html",
        meta=meta, kpis=kpis, bottlenecks=bottlenecks[:10], flow_stats=flow_stats,
        highlights=highlights, charts=charts, filters=filters,
        filter_options=_filter_options(df, meta), format_minutes=format_minutes,
        record_count=len(fdf), total_count=len(df),
    )


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

@app.route("/validation")
def validation_page():
    df, meta, redir = _require_data()
    if redir:
        return redir
    fdf, filters = _filtered_df(df, meta)
    results = run_validation(fdf, meta["colmap"])
    return render_template(
        "validation.html", meta=meta, results=results, filters=filters,
        filter_options=_filter_options(df, meta),
    )


@app.route("/validation/download/<pair_key>")
def download_violations(pair_key):
    df, meta, redir = _require_data()
    if redir:
        return redir
    from_key, to_key = pair_key.split("->")
    records = get_violation_records(df, meta["colmap"], from_key, to_key)
    if records.empty:
        abort(404)
    csv_bytes = dataframe_to_csv_bytes(records)
    from io import BytesIO
    return send_file(
        BytesIO(csv_bytes), mimetype="text/csv", as_attachment=True,
        download_name=f"violations_{from_key}_{to_key}.csv",
    )


# ---------------------------------------------------------------------------
# Data quality
# ---------------------------------------------------------------------------

@app.route("/data-quality")
def data_quality_page():
    df, meta, redir = _require_data()
    if redir:
        return redir
    fdf, filters = _filtered_df(df, meta)
    summary = full_quality_summary(fdf, meta["colmap"])
    charts = {}
    if summary["missing_timestamps"]:
        charts["missing_chart"] = missing_values_chart(summary["missing_timestamps"])
    return render_template(
        "data_quality.html", meta=meta, summary=summary, charts=charts,
        filters=filters, filter_options=_filter_options(df, meta),
    )


# ---------------------------------------------------------------------------
# Department / Doctor / Specialty / TPA analysis
# ---------------------------------------------------------------------------

@app.route("/departments")
def departments_page():
    df, meta, redir = _require_data()
    if redir:
        return redir
    fdf, filters = _filtered_df(df, meta)
    colmap = meta["colmap"]
    ranking = group_ranking(fdf, colmap.get("DEPARTMENT"))
    charts = {}
    if ranking:
        charts["ranking_bar"] = ranking_bar_chart(ranking, "Median Discharge Delay by Department")
        charts["pie"] = department_pie_chart(ranking[:12], "Case Volume by Department")
    return render_template(
        "departments.html", meta=meta, ranking=ranking, charts=charts,
        filters=filters, filter_options=_filter_options(df, meta),
    )


@app.route("/doctors")
def doctors_page():
    df, meta, redir = _require_data()
    if redir:
        return redir
    fdf, filters = _filtered_df(df, meta)
    colmap = meta["colmap"]
    min_cases = app.config["MIN_DOCTOR_CASES"]
    ranking = group_ranking(fdf, colmap.get("DOCTOR"), min_cases=min_cases)
    charts = {}
    if ranking:
        charts["ranking_bar"] = ranking_bar_chart(ranking, f"Top Delayed Doctors (min {min_cases} cases)")
    return render_template(
        "doctors.html", meta=meta, ranking=ranking, min_cases=min_cases, charts=charts,
        filters=filters, filter_options=_filter_options(df, meta),
    )


@app.route("/specialty")
def specialty_page():
    df, meta, redir = _require_data()
    if redir:
        return redir
    fdf, filters = _filtered_df(df, meta)
    colmap = meta["colmap"]
    # "Specialty" typically maps to the same column as Department in most exports;
    # if a distinct specialty-like column isn't present, we reuse Department.
    ranking = group_ranking(fdf, colmap.get("DEPARTMENT"))
    charts = {}
    if ranking:
        charts["ranking_bar"] = ranking_bar_chart(ranking, "Median Delay by Specialty/Department")
    return render_template(
        "specialty.html", meta=meta, ranking=ranking, charts=charts,
        filters=filters, filter_options=_filter_options(df, meta),
    )


@app.route("/tpa")
def tpa_page():
    df, meta, redir = _require_data()
    if redir:
        return redir
    fdf, filters = _filtered_df(df, meta)
    colmap = meta["colmap"]
    ranking = approval_and_settlement_by_tpa(fdf, colmap.get("COMPANY"))
    charts = {}
    if ranking:
        chart_rows = [
            {"name": r["name"], "median": r["median_approval_minutes"] or 0, "cases": r["cases"]}
            for r in ranking
        ]
        charts["ranking_bar"] = ranking_bar_chart(chart_rows, "Median Approval Time by Insurance/TPA")
    return render_template(
        "tpa.html", meta=meta, ranking=ranking, charts=charts,
        filters=filters, filter_options=_filter_options(df, meta),
    )


# ---------------------------------------------------------------------------
# Correlation
# ---------------------------------------------------------------------------

@app.route("/correlation")
def correlation_page():
    df, meta, redir = _require_data()
    if redir:
        return redir
    fdf, filters = _filtered_df(df, meta)
    matrix_data = correlation_matrix(fdf)
    strongest = strongest_correlations_with_overall(fdf)
    charts = {}
    if matrix_data["labels"]:
        charts["heatmap"] = correlation_heatmap(matrix_data["labels"], matrix_data["matrix"])
    if strongest:
        top_stage = strongest[0]["stage"]
        scatter = scatter_data(fdf, top_stage)
        if scatter:
            charts["scatter"] = scatter_with_trendline(scatter["x"], scatter["y"], scatter["x_label"], scatter["y_label"])
    return render_template(
        "correlation.html", meta=meta, strongest=strongest, charts=charts,
        filters=filters, filter_options=_filter_options(df, meta),
    )


# ---------------------------------------------------------------------------
# Outliers
# ---------------------------------------------------------------------------

@app.route("/outliers")
def outliers_page():
    df, meta, redir = _require_data()
    if redir:
        return redir
    fdf, filters = _filtered_df(df, meta)
    colmap = meta["colmap"]
    data = {
        "slowest_discharge": top_slowest_discharge(fdf, colmap),
        "approval_delays": top_approval_delays(fdf, colmap),
        "housekeeping_delays": top_housekeeping_delays(fdf, colmap),
        "billing_delays": top_billing_delays(fdf, colmap),
    }
    return render_template(
        "outliers.html", meta=meta, data=data,
        filters=filters, filter_options=_filter_options(df, meta),
    )


@app.route("/api/patient/<int:row_index>")
def patient_detail_api(row_index):
    df, meta, redir = _require_data()
    if redir:
        return jsonify({"error": "no data"}), 404
    detail = get_patient_detail(df, meta["colmap"], row_index)
    if not detail:
        return jsonify({"error": "not found"}), 404
    return jsonify(detail)


# ---------------------------------------------------------------------------
# Insights & Recommendations
# ---------------------------------------------------------------------------

@app.route("/insights")
def insights_page():
    df, meta, redir = _require_data()
    if redir:
        return redir
    fdf, filters = _filtered_df(df, meta)
    colmap = meta["colmap"]

    kpis = compute_kpis(fdf, colmap)
    bottlenecks = bottleneck_table(fdf, colmap)
    dept_ranking = group_ranking(fdf, colmap.get("DEPARTMENT"))
    doctor_ranking = group_ranking(fdf, colmap.get("DOCTOR"), min_cases=app.config["MIN_DOCTOR_CASES"])
    tpa_ranking = approval_and_settlement_by_tpa(fdf, colmap.get("COMPANY"))
    validation_results = run_validation(fdf, colmap)
    quality_summary = full_quality_summary(fdf, colmap)
    strongest_corr = strongest_correlations_with_overall(fdf)

    insights = generate_insights(
        fdf, colmap, kpis, bottlenecks, dept_ranking, doctor_ranking, tpa_ranking,
        validation_results, quality_summary, strongest_corr,
    )
    recommendations = generate_recommendations(
        bottlenecks, dept_ranking, doctor_ranking, tpa_ranking, quality_summary, validation_results,
    )

    return render_template(
        "insights.html", meta=meta, insights=insights, recommendations=recommendations,
        filters=filters, filter_options=_filter_options(df, meta),
    )


# ---------------------------------------------------------------------------
# Exports
# ---------------------------------------------------------------------------

@app.route("/export/<fmt>")
def export_report(fmt):
    df, meta, redir = _require_data()
    if redir:
        return redir
    fdf, filters = _filtered_df(df, meta)
    colmap = meta["colmap"]

    kpis = compute_kpis(fdf, colmap)
    bottlenecks = bottleneck_table(fdf, colmap)
    dept_ranking = group_ranking(fdf, colmap.get("DEPARTMENT"))
    doctor_ranking = group_ranking(fdf, colmap.get("DOCTOR"), min_cases=app.config["MIN_DOCTOR_CASES"])
    tpa_ranking = approval_and_settlement_by_tpa(fdf, colmap.get("COMPANY"))
    validation_results = run_validation(fdf, colmap)
    quality_summary = full_quality_summary(fdf, colmap)
    strongest_corr = strongest_correlations_with_overall(fdf)
    insights = generate_insights(
        fdf, colmap, kpis, bottlenecks, dept_ranking, doctor_ranking, tpa_ranking,
        validation_results, quality_summary, strongest_corr,
    )
    recommendations = generate_recommendations(
        bottlenecks, dept_ranking, doctor_ranking, tpa_ranking, quality_summary, validation_results,
    )

    from io import BytesIO

    if fmt == "csv":
        csv_bytes = dataframe_to_csv_bytes(fdf)
        return send_file(BytesIO(csv_bytes), mimetype="text/csv", as_attachment=True, download_name="discharge_data_filtered.csv")

    if fmt == "excel":
        xlsx_bytes = build_summary_workbook(
            kpis, bottlenecks, dept_ranking, doctor_ranking, tpa_ranking,
            validation_results, insights, recommendations,
        )
        return send_file(
            BytesIO(xlsx_bytes),
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True, download_name="discharge_analytics_summary.xlsx",
        )

    abort(404)


# ---------------------------------------------------------------------------
# Reset / start over
# ---------------------------------------------------------------------------

@app.route("/reset")
def reset_session():
    session.pop("session_id", None)
    flash("Session cleared. Upload a new file to begin.", "info")
    return redirect(url_for("upload_page"))


@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", code=404, message="Page not found."), 404


@app.errorhandler(500)
def server_error(e):
    logger.exception("Internal server error")
    return render_template("error.html", code=500, message="Something went wrong while processing your request."), 500


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
