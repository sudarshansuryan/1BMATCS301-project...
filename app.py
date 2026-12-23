"""Flask web application for HealthWise – Smart Community Health Analyzer."""

from __future__ import annotations

import csv
import io
import os
import time
from typing import Any

from flask import (
    Flask,
    Response,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from analysis import (
    CHARTS_DIR,
    build_dataframe,
    compute_dashboard_metrics,
    compute_statistical_analysis,
    generate_all_charts,
)
from database import (
    AGE_GROUPS,
    AWARENESS_LEVELS,
    WELLNESS_GOALS,
    clear_live_responses,
    clear_sample_data,
    delete_response,
    get_counts,
    get_responses,
    init_db,
    insert_response,
    reset_sample_data,
)
from report_pdf import generate_pdf_report

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR = os.path.join(BASE_DIR, "data")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("HEALTHWISE_SECRET", "healthwise-local-exhibition-key")


@app.context_processor
def inject_globals() -> dict[str, Any]:
    """Expose shared counts, option lists, and cache-busting token to all templates."""
    return {
        "db_counts": get_counts(),
        "age_groups": AGE_GROUPS,
        "awareness_levels": AWARENESS_LEVELS,
        "wellness_goals": WELLNESS_GOALS,
        "cache_buster": int(time.time()),
    }


def _scope_label(scope: str, counts: dict[str, int]) -> str:
    """Return a clear, transparent label explaining whether demo data is included."""
    if scope == "live":
        return f"Live Community Responses Only ({counts['live_count']} records)"
    if scope == "sample":
        return f"Sample Demo Data Only ({counts['sample_count']} records)"
    return (
        f"Combined View ({counts['live_count']} Live + {counts['sample_count']} Sample Demo)"
    )


def _parse_survey_form(form: Any) -> tuple[dict[str, Any] | None, dict[str, str]]:
    """Validate anonymous survey submission purely on the server side."""
    errors: dict[str, str] = {}

    age_group = (form.get("age_group") or "Prefer not to say").strip()
    if age_group not in AGE_GROUPS:
        errors["age_group"] = "Please select a valid age group option."

    # Sleep hours
    sleep_raw = (form.get("sleep_hours") or "").strip()
    sleep_hours = 0.0
    if not sleep_raw:
        errors["sleep_hours"] = "Please enter your average daily sleep duration."
    else:
        try:
            sleep_hours = float(sleep_raw)
            if not (2.0 <= sleep_hours <= 16.0):
                errors["sleep_hours"] = "Sleep duration must be between 2.0 and 16.0 hours."
        except ValueError:
            errors["sleep_hours"] = "Please enter a valid number for sleep hours (e.g., 7.5)."

    # Exercise days
    ex_days_raw = (form.get("exercise_days") or "").strip()
    exercise_days = 0
    if ex_days_raw == "":
        errors["exercise_days"] = "Please select how many days per week you are physically active."
    else:
        try:
            exercise_days = int(ex_days_raw)
            if not (0 <= exercise_days <= 7):
                errors["exercise_days"] = "Weekly active days must be between 0 and 7."
        except ValueError:
            errors["exercise_days"] = "Active days must be a whole number (0 to 7)."

    # Exercise minutes
    ex_mins_raw = (form.get("exercise_minutes") or "").strip()
    exercise_minutes = 0
    if ex_mins_raw == "":
        if "exercise_days" not in errors and exercise_days == 0:
            exercise_minutes = 0
        else:
            errors["exercise_minutes"] = "Please enter your total weekly active minutes (e.g., 150)."
    else:
        try:
            exercise_minutes = int(ex_mins_raw)
            if not (0 <= exercise_minutes <= 1200):
                errors["exercise_minutes"] = "Weekly minutes must be between 0 and 1200."
            elif "exercise_days" not in errors and exercise_days == 0 and exercise_minutes > 0:
                errors["exercise_minutes"] = "Set active days above 0 if weekly exercise minutes > 0."
        except ValueError:
            errors["exercise_minutes"] = "Exercise minutes must be a whole number (e.g., 150)."

    # Water intake
    water_raw = (form.get("water_liters") or "").strip()
    water_liters = 0.0
    if not water_raw:
        errors["water_liters"] = "Please enter your average daily water intake in liters."
    else:
        try:
            water_liters = float(water_raw)
            if not (0.2 <= water_liters <= 8.0):
                errors["water_liters"] = "Daily water intake must be between 0.2 and 8.0 liters."
        except ValueError:
            errors["water_liters"] = "Please enter a valid number for water intake (e.g., 2.2)."

    # Fruit and vegetable servings
    fv_raw = (form.get("fruit_veg_servings") or "").strip()
    fruit_veg_servings = 0
    if fv_raw == "":
        errors["fruit_veg_servings"] = "Please enter daily fruit & vegetable servings (0 to 15)."
    else:
        try:
            fruit_veg_servings = int(fv_raw)
            if not (0 <= fruit_veg_servings <= 15):
                errors["fruit_veg_servings"] = "Servings per day must be between 0 and 15."
        except ValueError:
            errors["fruit_veg_servings"] = "Servings must be a whole number (e.g., 4)."

    # General health awareness
    awareness = (form.get("health_awareness") or "").strip()
    if awareness not in AWARENESS_LEVELS:
        errors["health_awareness"] = "Please choose your general health awareness level."

    # Optional non-PII wellness goal
    wellness_goal = (form.get("wellness_goal") or "General Awareness").strip()
    if wellness_goal not in WELLNESS_GOALS:
        wellness_goal = "General Awareness"

    if errors:
        return None, errors

    return (
        {
            "age_group": age_group,
            "sleep_hours": round(sleep_hours, 1),
            "exercise_days": exercise_days,
            "exercise_minutes": exercise_minutes,
            "water_liters": round(water_liters, 1),
            "fruit_veg_servings": fruit_veg_servings,
            "health_awareness": awareness,
            "wellness_goal": wellness_goal,
        },
        {},
    )


def _get_filter_params() -> dict[str, str]:
    """Read safe query-string filter parameters."""
    scope = request.args.get("scope", "all")
    if scope not in ("all", "live", "sample"):
        scope = "all"

    age_group = request.args.get("age_group", "all")
    if age_group != "all" and age_group not in AGE_GROUPS:
        age_group = "all"

    awareness = request.args.get("awareness", "all")
    if awareness != "all" and awareness not in AWARENESS_LEVELS:
        awareness = "all"

    search = (request.args.get("search") or "").strip()[:60]
    return {
        "scope": scope,
        "age_group": age_group,
        "awareness": awareness,
        "search": search,
    }


@app.route("/")
def home() -> str:
    """Home page with hero showcase, live stats overview, and project introduction."""
    rows = get_responses(scope="all")
    df = build_dataframe(rows)
    metrics = compute_dashboard_metrics(df)
    counts = get_counts()
    return render_template(
        "index.html",
        active_page="home",
        metrics=metrics,
        scope_label=_scope_label("all", counts),
    )


@app.route("/survey", methods=["GET", "POST"])
def survey() -> Any:
    """Anonymous Health Survey submission and validation."""
    if request.method == "POST":
        cleaned, errors = _parse_survey_form(request.form)
        if errors or cleaned is None:
            flash("Please review the highlighted fields before submitting.", "error")
            return render_template(
                "survey.html",
                active_page="survey",
                errors=errors,
                form_data=request.form,
                submitted=False,
            ), 400

        new_id = insert_response(cleaned, is_sample=0)

        # Regenerate default charts immediately so dashboard & report reflect the new entry
        all_df = build_dataframe(get_responses(scope="all"))
        generate_all_charts(all_df, suffix="")

        flash(
            f"Thank you! Anonymous response #{new_id} was saved and all analytics charts have been updated.",
            "success",
        )
        return redirect(url_for("survey", submitted="1", entry_id=new_id))

    submitted = request.args.get("submitted") == "1"
    entry_id = request.args.get("entry_id")
    return render_template(
        "survey.html",
        active_page="survey",
        errors={},
        form_data={},
        submitted=submitted,
        entry_id=entry_id,
    )


@app.route("/dashboard")
def dashboard() -> str:
    """Analytics Dashboard with filters, KPIs, age comparison, and Matplotlib charts."""
    filters = _get_filter_params()
    rows = get_responses(
        scope=filters["scope"],
        age_group=filters["age_group"],
        awareness=filters["awareness"],
        search=filters["search"],
    )
    df = build_dataframe(rows)
    metrics = compute_dashboard_metrics(df)

    # Use suffix for filtered views so default report charts stay intact, or refresh cleanly
    is_filtered = any(
        [
            filters["scope"] != "all",
            filters["age_group"] != "all",
            filters["awareness"] != "all",
            bool(filters["search"]),
        ]
    )
    suffix = "_filtered" if is_filtered else ""
    chart_files = generate_all_charts(df, suffix=suffix)

    counts = get_counts()
    return render_template(
        "dashboard.html",
        active_page="dashboard",
        metrics=metrics,
        chart_files=chart_files,
        filters=filters,
        is_filtered=is_filtered,
        scope_label=_scope_label(filters["scope"], counts),
    )


@app.route("/statistics")
def statistics() -> str:
    """Mathematical & Statistical Analysis page (Mean/Median/Mode, Probability, CLT, t-test)."""
    scope = request.args.get("scope", "all")
    if scope not in ("all", "live", "sample"):
        scope = "all"

    rows = get_responses(scope=scope)
    df = build_dataframe(rows)
    stats_data = compute_statistical_analysis(df)
    suffix = "_stats_" + scope if scope != "all" else ""
    chart_files = generate_all_charts(df, suffix=suffix)
    counts = get_counts()

    return render_template(
        "statistics.html",
        active_page="statistics",
        stats_data=stats_data,
        chart_files=chart_files,
        scope=scope,
        scope_label=_scope_label(scope, counts),
    )


@app.route("/report")
def report() -> str:
    """Community Health Report preview page with downloadable PDF trigger."""
    scope = request.args.get("scope", "all")
    if scope not in ("all", "live", "sample"):
        scope = "all"

    rows = get_responses(scope=scope)
    df = build_dataframe(rows)
    metrics = compute_dashboard_metrics(df)
    stats_data = compute_statistical_analysis(df)
    suffix = "_report_" + scope if scope != "all" else ""
    chart_files = generate_all_charts(df, suffix=suffix)
    counts = get_counts()

    return render_template(
        "report.html",
        active_page="report",
        metrics=metrics,
        stats_data=stats_data,
        chart_files=chart_files,
        scope=scope,
        scope_label=_scope_label(scope, counts),
    )


@app.route("/report/download")
def download_report() -> Any:
    """Generate and stream a fresh Community Health PDF report."""
    scope = request.args.get("scope", "all")
    if scope not in ("all", "live", "sample"):
        scope = "all"

    rows = get_responses(scope=scope)
    df = build_dataframe(rows)
    metrics = compute_dashboard_metrics(df)
    stats_data = compute_statistical_analysis(df)
    suffix = "_pdf_" + scope
    chart_files = generate_all_charts(df, suffix=suffix)
    chart_paths = {k: os.path.join(CHARTS_DIR, v) for k, v in chart_files.items()}
    counts = get_counts()

    pdf_path = os.path.join(REPORTS_DIR, f"healthwise_community_report_{scope}.pdf")
    generate_pdf_report(
        output_path=pdf_path,
        scope_label=_scope_label(scope, counts),
        metrics=metrics,
        stats_data=stats_data,
        chart_paths=chart_paths,
    )

    return send_file(
        pdf_path,
        as_attachment=True,
        download_name=f"HealthWise_Community_Report_{scope}.pdf",
        mimetype="application/pdf",
    )


@app.route("/tips")
def tips() -> str:
    """Health awareness tips and privacy / ethics information page."""
    return render_template("tips.html", active_page="tips")


@app.route("/about")
def about() -> str:
    """About Project page covering objectives, mathematics, stack, and social impact."""
    return render_template("about.html", active_page="about")


@app.route("/admin", methods=["GET", "POST"])
def admin() -> Any:
    """Admin Dashboard to inspect, search, filter, seed/reset demo data, export, or delete rows."""
    if request.method == "POST":
        action = request.form.get("action", "")

        if action == "delete_row":
            raw_id = request.form.get("response_id", "")
            try:
                rid = int(raw_id)
                if delete_response(rid):
                    flash(f"Response #{rid} was deleted.", "success")
                else:
                    flash(f"Response #{rid} was not found.", "error")
            except ValueError:
                flash("Invalid response ID.", "error")

        elif action == "reset_sample":
            inserted = reset_sample_data()
            flash(
                f"Reset complete: {inserted} clearly labelled sample demo records loaded.",
                "success",
            )

        elif action == "clear_sample":
            removed = clear_sample_data()
            flash(
                f"Removed {removed} sample demo records. Only live user submissions remain.",
                "success",
            )

        elif action == "clear_live":
            confirm = request.form.get("confirm_clear_live")
            if confirm == "yes":
                removed = clear_live_responses()
                flash(f"Cleared {removed} live survey submissions.", "success")
            else:
                flash("Tick the confirmation checkbox before clearing live submissions.", "error")

        # Refresh default charts after any admin mutation
        all_df = build_dataframe(get_responses(scope="all"))
        generate_all_charts(all_df, suffix="")
        return redirect(url_for("admin"))

    filters = _get_filter_params()
    rows = get_responses(
        scope=filters["scope"],
        age_group=filters["age_group"],
        awareness=filters["awareness"],
        search=filters["search"],
    )
    df = build_dataframe(rows)
    metrics = compute_dashboard_metrics(df)
    counts = get_counts()

    return render_template(
        "admin.html",
        active_page="admin",
        rows=rows,
        metrics=metrics,
        filters=filters,
        scope_label=_scope_label(filters["scope"], counts),
    )


@app.route("/admin/export-csv")
def export_csv() -> Response:
    """Export filtered survey responses to CSV (zero PII)."""
    filters = _get_filter_params()
    rows = get_responses(
        scope=filters["scope"],
        age_group=filters["age_group"],
        awareness=filters["awareness"],
        search=filters["search"],
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "id",
            "submitted_at",
            "data_type",
            "age_group",
            "sleep_hours",
            "exercise_days",
            "exercise_minutes",
            "water_liters",
            "fruit_veg_servings",
            "health_awareness",
            "wellness_goal",
        ]
    )
    for r in rows:
        writer.writerow(
            [
                r["id"],
                r["submitted_at"],
                "Sample Demo" if r["is_sample"] else "Live Submission",
                r["age_group"],
                r["sleep_hours"],
                r["exercise_days"],
                r["exercise_minutes"],
                r["water_liters"],
                r["fruit_veg_servings"],
                r["health_awareness"],
                r["wellness_goal"],
            ]
        )

    csv_data = output.getvalue()
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename=healthwise_responses_{filters['scope']}.csv"
        },
    )


@app.errorhandler(404)
def page_not_found(_err: Any) -> tuple[str, int]:
    """Custom 404 error page."""
    return (
        render_template(
            "error.html",
            active_page="",
            code=404,
            title="Page Not Found",
            message="The HealthWise page you requested could not be found.",
        ),
        404,
    )


@app.errorhandler(500)
def internal_error(_err: Any) -> tuple[str, int]:
    """Custom 500 error page."""
    return (
        render_template(
            "error.html",
            active_page="",
            code=500,
            title="Unexpected Server Error",
            message="Something went wrong while processing your request. Please try again.",
        ),
        500,
    )


# Initialize database and pre-generate baseline charts on module load
init_db(seed_demo=True)

if __name__ == "__main__":
    baseline_df = build_dataframe(get_responses(scope="all"))
    generate_all_charts(baseline_df, suffix="")
    app.run(host="127.0.0.1", port=5000, debug=True)
