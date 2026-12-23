"""Downloadable Community Health PDF Report generator using fpdf2."""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any

from fpdf import FPDF


def _safe_text(text: Any) -> str:
    """Sanitize strings for built-in PDF Helvetica font (Latin-1 safe)."""
    s = str(text)
    replacements = {
        "\u2013": "-",
        "\u2014": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2265": ">=",
        "\u2264": "<=",
        "\u2248": "~=",
        "\u03bc": "mu",
        "\u03c3": "sigma",
        "\u2229": "AND",
    }
    for src, dst in replacements.items():
        s = s.replace(src, dst)
    return s.encode("latin-1", errors="replace").decode("latin-1")


class HealthWisePDF(FPDF):
    """Custom styled PDF layout for HealthWise Community Health Reports."""

    def header(self) -> None:
        if self.page_no() == 1:
            return
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(3, 105, 161)
        self.cell(0, 7, "HealthWise - Smart Community Health Analyzer | Community Report", align="L")
        self.set_text_color(100, 116, 139)
        self.cell(0, 7, f"Page {self.page_no()}", align="R", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(203, 213, 225)
        self.line(12, 17, 198, 17)
        self.ln(3)

    def footer(self) -> None:
        self.set_y(-13)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 116, 139)
        self.cell(
            0,
            8,
            "Educational & community wellness summary only. Not a medical diagnosis or disease prediction.",
            align="C",
        )


def _section_heading(pdf: HealthWisePDF, title: str) -> None:
    """Render a clean blue section header bar."""
    pdf.ln(3)
    pdf.set_fill_color(224, 242, 254)
    pdf.set_text_color(3, 105, 161)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8.5, f"  {_safe_text(title)}", fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2.5)
    pdf.set_text_color(15, 23, 42)


def generate_pdf_report(
    output_path: str,
    scope_label: str,
    metrics: dict[str, Any],
    stats_data: dict[str, Any],
    chart_paths: dict[str, str],
) -> str:
    """Build a multi-page Community Health PDF report and return its output path."""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    pdf = HealthWisePDF(orientation="P", unit="mm", format="A4")
    pdf.set_margins(12, 12, 12)
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.add_page()

    # Hero Banner on Page 1
    pdf.set_fill_color(2, 132, 199)
    pdf.rect(12, 12, 186, 28, style="F")
    pdf.set_xy(16, 16)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 17)
    pdf.cell(0, 8, "HealthWise - Community Health Survey Report", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(16)
    pdf.set_font("Helvetica", "", 10)
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    pdf.cell(
        0,
        6,
        _safe_text(f"Generated: {generated_at}  |  Dataset Scope: {scope_label}"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_x(16)
    pdf.set_font("Helvetica", "I", 8.5)
    pdf.cell(
        0,
        5,
        _safe_text(
            f"Records Included: {metrics['total']} total "
            f"({metrics['live_count']} Live Submissions, {metrics['sample_count']} Sample Demo)"
        ),
        new_x="LMARGIN",
        new_y="NEXT",
    )

    pdf.set_y(45)
    pdf.set_text_color(15, 23, 42)

    # Disclaimer Box
    pdf.set_fill_color(240, 249, 255)
    pdf.set_draw_color(14, 165, 233)
    pdf.set_font("Helvetica", "", 9)
    pdf.multi_cell(
        0,
        5,
        _safe_text(
            "Privacy & Ethics Notice: All survey entries are 100% anonymous (no names, phone numbers, "
            "or medical records collected). Sample demonstration entries are clearly separated from live "
            "community responses. Results reflect general lifestyle habits for mathematical & social "
            "awareness, not medical diagnoses."
        ),
        border=1,
        fill=True,
    )

    # Section 1: Key Survey Findings
    _section_heading(pdf, "1. Executive Summary & Survey Findings")

    if metrics["total"] == 0:
        pdf.set_font("Helvetica", "", 10.5)
        pdf.multi_cell(0, 6, "No survey records are available for the selected dataset scope.")
        pdf.output(output_path)
        return output_path

    kpis = [
        ("Total Responses", f"{metrics['total']}"),
        ("Avg Daily Sleep", f"{metrics['avg_sleep']} hrs/day"),
        ("Avg Weekly Exercise", f"{metrics['avg_exercise_days']} days ({metrics['avg_exercise_minutes']} mins)"),
        ("Avg Water Intake", f"{metrics['avg_water']} L/day"),
        ("Avg Fruit & Veg", f"{metrics['avg_fruit_veg']} servings/day"),
        ("Healthy Lifestyle Rate", f"{metrics['healthy_lifestyle_pct']}% (3+ habits met)"),
    ]

    col_w = 90
    for idx, (label, value) in enumerate(kpis):
        x_pos = 12 if idx % 2 == 0 else 106
        if idx % 2 == 0 and idx > 0:
            pdf.ln(13)
        y_pos = pdf.get_y()
        pdf.set_xy(x_pos, y_pos)
        pdf.set_fill_color(248, 250, 252)
        pdf.set_draw_color(203, 213, 225)
        pdf.rect(x_pos, y_pos, col_w, 11, style="DF")
        pdf.set_xy(x_pos + 3, y_pos + 1.5)
        pdf.set_font("Helvetica", "B", 8.5)
        pdf.set_text_color(71, 85, 105)
        pdf.cell(col_w - 6, 4, _safe_text(label), new_x="LEFT", new_y="NEXT")
        pdf.set_x(x_pos + 3)
        pdf.set_font("Helvetica", "B", 10.5)
        pdf.set_text_color(2, 132, 199)
        pdf.cell(col_w - 6, 5, _safe_text(value))
    pdf.ln(15)
    pdf.set_text_color(15, 23, 42)

    # Age-Group Comparison Table
    if metrics["age_comparison"]:
        _section_heading(pdf, "2. Age-Group Lifestyle Comparison")
        headers = ["Age Group", "Count", "Avg Sleep", "Exercise (d/wk)", "Water (L)", "Healthy %"]
        widths = [38, 20, 30, 34, 28, 36]

        pdf.set_fill_color(3, 105, 161)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 9)
        for h, w in zip(headers, widths):
            pdf.cell(w, 7, h, border=1, fill=True, align="C")
        pdf.ln()

        pdf.set_text_color(15, 23, 42)
        pdf.set_font("Helvetica", "", 9)
        for idx, row in enumerate(metrics["age_comparison"]):
            pdf.set_fill_color(248, 250, 252 if idx % 2 == 0 else 255)
            vals = [
                row["age_group"],
                str(row["count"]),
                f"{row['avg_sleep']} hrs",
                f"{row['avg_exercise_days']} d",
                f"{row['avg_water']} L",
                f"{row['healthy_pct']}%",
            ]
            for val, w in zip(vals, widths):
                pdf.cell(w, 6.5, _safe_text(val), border=1, fill=(idx % 2 == 0), align="C")
            pdf.ln()

    # Section 3: Statistical Analysis
    _section_heading(pdf, "3. Mathematical & Statistical Analysis")
    if stats_data.get("has_data"):
        headers = ["Metric", "Mean", "Median", "Mode", "Std Dev", "Range"]
        widths = [54, 24, 24, 24, 26, 34]
        pdf.set_fill_color(14, 165, 233)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 9)
        for h, w in zip(headers, widths):
            pdf.cell(w, 7, h, border=1, fill=True, align="C")
        pdf.ln()

        pdf.set_text_color(15, 23, 42)
        pdf.set_font("Helvetica", "", 8.8)
        for idx, item in enumerate(stats_data["descriptive"]):
            vals = [
                item["label"],
                str(item["mean"]),
                str(item["median"]),
                str(item["mode"]),
                str(item["std"]),
                f"{item['min']} - {item['max']}",
            ]
            pdf.set_fill_color(240, 249, 255)
            for i, (val, w) in enumerate(zip(vals, widths)):
                align = "L" if i == 0 else "C"
                pdf.cell(w, 6.5, _safe_text(val), border=1, fill=(idx % 2 == 0), align=align)
            pdf.ln()

        pdf.ln(3)
        prob = stats_data["probabilities"]
        pdf.set_font("Helvetica", "B", 9.5)
        pdf.cell(0, 6, "Empirical & Conditional Probabilities:", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9.2)
        pdf.multi_cell(
            0,
            5,
            _safe_text(
                f"- P(Healthy Lifestyle, >=3 habits): {prob['p_healthy_pct']}%\n"
                f"- P(Optimal Sleep 7-9h): {prob['p_opt_sleep_pct']}%  |  "
                f"P(Active >=3 days/wk): {prob['p_active_pct']}%\n"
                f"- Joint P(Optimal Sleep AND Active): {prob['p_sleep_and_active_pct']}%\n"
                f"- {prob['note']}"
            ),
        )

        samp = stats_data["sampling"]
        if samp.get("available"):
            pdf.ln(2)
            pdf.set_font("Helvetica", "B", 9.5)
            pdf.cell(0, 6, "Sampling Distribution (Central Limit Theorem):", new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", "", 9.2)
            pdf.multi_cell(0, 5, _safe_text(samp["explanation"]))

        pdf.ln(2)
        pdf.set_font("Helvetica", "B", 9.5)
        pdf.cell(0, 6, "Hypothesis Testing (Welch's Two-Sample t-test, alpha = 0.05):", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9.0)
        for ht in stats_data["hypothesis_tests"]:
            if ht.get("available"):
                pdf.multi_cell(
                    0,
                    5,
                    _safe_text(
                        f"- {ht['title']}: t = {ht['t_stat']}, p = {ht['p_value']} -> {ht['decision']}.\n"
                        f"  {ht['plain_english']}"
                    ),
                )
            else:
                pdf.multi_cell(0, 5, _safe_text(f"- {ht['title']}: {ht['reason']}"))

    # Section 4: Visual Charts Page
    pdf.add_page()
    _section_heading(pdf, "4. Visual Analytics & Distributions")

    chart_order = [
        ("awareness", "Health Awareness Breakdown"),
        ("exercise", "Weekly Physical Activity Habits"),
        ("sleep", "Sleep Duration Patterns"),
        ("age", "Age-Group Wellness Comparison"),
        ("lifestyle", "Lifestyle Habit Benchmarks"),
        ("sampling", "Sampling Distribution (CLT)"),
    ]

    y_start = pdf.get_y()
    for idx, (key, caption) in enumerate(chart_order):
        path = chart_paths.get(key)
        if not path or not os.path.exists(path):
            continue
        col = idx % 2
        if col == 0 and idx > 0 and idx % 4 == 0:
            pdf.add_page()
            y_start = pdf.get_y()
        elif col == 0 and idx > 0:
            y_start += 68

        x_pos = 12 if col == 0 else 107
        pdf.set_xy(x_pos, y_start)
        pdf.set_font("Helvetica", "B", 9)
        pdf.set_text_color(3, 105, 161)
        pdf.cell(90, 5, _safe_text(caption), align="C")
        pdf.image(path, x=x_pos, y=y_start + 5.5, w=90, h=58)

    # Section 5: Community Health Awareness Recommendations
    pdf.add_page()
    _section_heading(pdf, "5. Community Health Awareness Suggestions")
    recommendations = [
        (
            "1. Prioritize Consistent Sleep (7-9 Hours/Night)",
            f"Currently {metrics['adequate_sleep_pct']}% of surveyed respondents meet the 7-9 hour benchmark. "
            "Encouraging consistent sleep schedules and reducing screen exposure 45 minutes before bed supports "
            "daily focus and energy.",
        ),
        (
            "2. Build Achievable Weekly Movement (150+ Minutes / 3+ Days)",
            f"At present, {metrics['active_pct']}% meet regular activity benchmarks. Community walking clubs, "
            "active study breaks, and 30-minute brisk walks 5 days a week help bridge sedentary gaps.",
        ),
        (
            "3. Daily Hydration Awareness (>= 2.0 Liters/Day)",
            f"{metrics['hydrated_pct']}% report drinking 2+ liters daily. Keeping a reusable water bottle visible "
            "and pairing hydration with meals is a simple habit booster.",
        ),
        (
            "4. Increase Fruit & Vegetable Servings (4-5+ Servings/Day)",
            f"Only {metrics['nutrition_pct']}% currently reach 4+ daily servings. Promoting colorful seasonal "
            "produce and balanced school/work lunches strengthens nutritional awareness.",
        ),
        (
            "5. Strengthen Preventive Health Literacy",
            "Data shows higher health awareness consistently aligns with stronger daily wellness habits. "
            "Interactive community workshops and clear, non-alarmist wellness education empower lifelong healthy choices.",
        ),
    ]

    for title, body in recommendations:
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(2, 132, 199)
        pdf.cell(0, 6, _safe_text(title), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(30, 41, 59)
        pdf.multi_cell(0, 5, _safe_text(body))
        pdf.ln(2.5)

    pdf.output(output_path)
    return output_path
