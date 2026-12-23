"""Pandas statistical analysis and Matplotlib chart generation for HealthWise."""

from __future__ import annotations

import math
import os
from typing import Any

import matplotlib

matplotlib.use("Agg")  # Non-GUI backend for safe Flask rendering

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from database import AGE_GROUPS, AWARENESS_LEVELS

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CHARTS_DIR = os.path.join(BASE_DIR, "static", "charts")

# Palette aligned with the blue / cyan / white glassmorphism theme
PALETTE = {
    "deep_blue": "#0369a1",
    "primary_blue": "#0284c7",
    "sky": "#0ea5e9",
    "cyan": "#06b6d4",
    "light_cyan": "#67e8f9",
    "emerald": "#10b981",
    "amber": "#f59e0b",
    "coral": "#f43f5e",
    "slate_dark": "#0f172a",
    "slate_mid": "#475569",
    "slate_light": "#cbd5e1",
    "bg_card": "#f8fcff",
}


def build_dataframe(rows: list[dict[str, Any]]) -> pd.DataFrame:
    """Convert SQLite rows into an enriched Pandas DataFrame with wellness flags."""
    if not rows:
        return pd.DataFrame(
            columns=[
                "id",
                "submitted_at",
                "age_group",
                "sleep_hours",
                "exercise_days",
                "exercise_minutes",
                "water_liters",
                "fruit_veg_servings",
                "health_awareness",
                "wellness_goal",
                "is_sample",
                "adequate_sleep",
                "active_lifestyle",
                "hydrated",
                "nutritious_diet",
                "healthy_score",
                "is_healthy_lifestyle",
                "exercise_category",
            ]
        )

    df = pd.DataFrame(rows)
    df["sleep_hours"] = df["sleep_hours"].astype(float)
    df["exercise_days"] = df["exercise_days"].astype(int)
    df["exercise_minutes"] = df["exercise_minutes"].astype(int)
    df["water_liters"] = df["water_liters"].astype(float)
    df["fruit_veg_servings"] = df["fruit_veg_servings"].astype(int)
    df["is_sample"] = df["is_sample"].astype(int)

    # Non-diagnostic general wellness benchmarks (educational reference)
    df["adequate_sleep"] = (df["sleep_hours"] >= 7.0) & (df["sleep_hours"] <= 9.0)
    df["active_lifestyle"] = (df["exercise_days"] >= 3) | (df["exercise_minutes"] >= 150)
    df["hydrated"] = df["water_liters"] >= 2.0
    df["nutritious_diet"] = df["fruit_veg_servings"] >= 4

    df["healthy_score"] = (
        df["adequate_sleep"].astype(int)
        + df["active_lifestyle"].astype(int)
        + df["hydrated"].astype(int)
        + df["nutritious_diet"].astype(int)
    )
    df["is_healthy_lifestyle"] = df["healthy_score"] >= 3

    def _categorize_exercise(days: int) -> str:
        if days == 0:
            return "Sedentary (0d)"
        if days <= 2:
            return "Light (1-2d)"
        if days <= 4:
            return "Moderate (3-4d)"
        return "Active (5-7d)"

    df["exercise_category"] = df["exercise_days"].apply(_categorize_exercise)
    return df


def compute_dashboard_metrics(df: pd.DataFrame) -> dict[str, Any]:
    """Compute core KPIs and age-group comparisons from the active DataFrame."""
    total = int(len(df))
    if total == 0:
        return {
            "total": 0,
            "live_count": 0,
            "sample_count": 0,
            "avg_sleep": 0.0,
            "avg_exercise_days": 0.0,
            "avg_exercise_minutes": 0.0,
            "avg_water": 0.0,
            "avg_fruit_veg": 0.0,
            "healthy_lifestyle_pct": 0.0,
            "adequate_sleep_pct": 0.0,
            "active_pct": 0.0,
            "hydrated_pct": 0.0,
            "nutrition_pct": 0.0,
            "high_awareness_pct": 0.0,
            "age_comparison": [],
            "goal_counts": [],
        }

    live_count = int((df["is_sample"] == 0).sum())
    sample_count = int((df["is_sample"] == 1).sum())

    age_rows: list[dict[str, Any]] = []
    for age in AGE_GROUPS:
        sub = df[df["age_group"] == age]
        if len(sub) == 0:
            continue
        age_rows.append(
            {
                "age_group": age,
                "count": int(len(sub)),
                "avg_sleep": round(float(sub["sleep_hours"].mean()), 2),
                "avg_exercise_days": round(float(sub["exercise_days"].mean()), 2),
                "avg_exercise_minutes": round(float(sub["exercise_minutes"].mean()), 1),
                "avg_water": round(float(sub["water_liters"].mean()), 2),
                "avg_fruit_veg": round(float(sub["fruit_veg_servings"].mean()), 1),
                "healthy_pct": round(float(sub["is_healthy_lifestyle"].mean() * 100), 1),
            }
        )

    goal_series = df["wellness_goal"].value_counts()
    goal_counts = [
        {"goal": str(k), "count": int(v), "pct": round(float(v) / total * 100, 1)}
        for k, v in goal_series.items()
    ]

    return {
        "total": total,
        "live_count": live_count,
        "sample_count": sample_count,
        "avg_sleep": round(float(df["sleep_hours"].mean()), 2),
        "avg_exercise_days": round(float(df["exercise_days"].mean()), 2),
        "avg_exercise_minutes": round(float(df["exercise_minutes"].mean()), 1),
        "avg_water": round(float(df["water_liters"].mean()), 2),
        "avg_fruit_veg": round(float(df["fruit_veg_servings"].mean()), 2),
        "healthy_lifestyle_pct": round(float(df["is_healthy_lifestyle"].mean() * 100), 1),
        "adequate_sleep_pct": round(float(df["adequate_sleep"].mean() * 100), 1),
        "active_pct": round(float(df["active_lifestyle"].mean() * 100), 1),
        "hydrated_pct": round(float(df["hydrated"].mean() * 100), 1),
        "nutrition_pct": round(float(df["nutritious_diet"].mean() * 100), 1),
        "high_awareness_pct": round(
            float((df["health_awareness"] == "High").mean() * 100), 1
        ),
        "age_comparison": age_rows,
        "goal_counts": goal_counts,
    }


def _describe_series(series: pd.Series, label: str, unit: str) -> dict[str, Any]:
    """Compute Mean, Median, Mode, Std Dev, Min, Max and plain-language insight."""
    clean = series.dropna()
    mean_val = float(clean.mean())
    median_val = float(clean.median())
    modes = clean.mode()
    mode_val = float(modes.iloc[0]) if len(modes) > 0 else mean_val
    std_val = float(clean.std(ddof=1)) if len(clean) > 1 else 0.0
    min_val = float(clean.min())
    max_val = float(clean.max())

    diff = mean_val - median_val
    if abs(diff) < 0.15:
        shape_note = (
            f"Mean ({mean_val:.2f}) and median ({median_val:.2f}) are very close, "
            "indicating a balanced, roughly symmetric distribution."
        )
    elif diff > 0:
        shape_note = (
            f"Mean ({mean_val:.2f}) is slightly higher than median ({median_val:.2f}), "
            "showing a mild upward pull from higher-end responses."
        )
    else:
        shape_note = (
            f"Mean ({mean_val:.2f}) is lower than median ({median_val:.2f}), "
            "meaning a few lower values pull the average down."
        )

    return {
        "label": label,
        "unit": unit,
        "mean": round(mean_val, 2),
        "median": round(median_val, 2),
        "mode": round(mode_val, 2),
        "std": round(std_val, 2),
        "min": round(min_val, 2),
        "max": round(max_val, 2),
        "note": shape_note,
    }


def _run_sampling_distribution(df: pd.DataFrame) -> dict[str, Any]:
    """Demonstrate the Central Limit Theorem by resampling sleep_hours."""
    values = df["sleep_hours"].dropna().to_numpy(dtype=float)
    n_total = len(values)
    if n_total < 5:
        return {
            "available": False,
            "reason": "At least 5 responses are needed to run the sampling distribution simulation.",
            "sample_means": np.array([]),
            "pop_mean": 0.0,
            "pop_std": 0.0,
        }

    rng = np.random.default_rng(42)
    sample_size = min(12, max(4, n_total // 3))
    num_samples = 500
    samples = rng.choice(values, size=(num_samples, sample_size), replace=True)
    sample_means = samples.mean(axis=1)

    pop_mean = float(np.mean(values))
    pop_std = float(np.std(values, ddof=1)) if n_total > 1 else 0.0
    mean_of_means = float(np.mean(sample_means))
    observed_se = float(np.std(sample_means, ddof=1))
    theoretical_se = float(pop_std / math.sqrt(sample_size))

    return {
        "available": True,
        "n_total": n_total,
        "sample_size": sample_size,
        "num_samples": num_samples,
        "pop_mean": round(pop_mean, 3),
        "pop_std": round(pop_std, 3),
        "mean_of_means": round(mean_of_means, 3),
        "observed_se": round(observed_se, 3),
        "theoretical_se": round(theoretical_se, 3),
        "sample_means": sample_means,
        "explanation": (
            f"We drew {num_samples} random samples of size n = {sample_size} from the "
            f"{n_total} observed sleep durations. The mean of those sample means "
            f"({mean_of_means:.2f} hrs) closely matches the overall mean ({pop_mean:.2f} hrs), "
            f"and the observed spread ({observed_se:.3f}) aligns with the Central Limit Theorem "
            f"formula sigma / sqrt(n) = {theoretical_se:.3f}."
        ),
    }


def _run_welch_test(
    group_a: pd.Series,
    group_b: pd.Series,
    title: str,
    group_a_name: str,
    group_b_name: str,
    metric_name: str,
    null_hyp: str,
    alt_hyp: str,
) -> dict[str, Any]:
    """Run a two-sample Welch's t-test and return plain-English findings."""
    a = group_a.dropna().to_numpy(dtype=float)
    b = group_b.dropna().to_numpy(dtype=float)

    if len(a) < 2 or len(b) < 2:
        return {
            "available": False,
            "title": title,
            "null_hyp": null_hyp,
            "alt_hyp": alt_hyp,
            "group_a_name": group_a_name,
            "group_b_name": group_b_name,
            "n_a": int(len(a)),
            "n_b": int(len(b)),
            "reason": (
                "Both comparison groups need at least 2 observations to perform a t-test."
            ),
        }

    mean_a = float(np.mean(a))
    mean_b = float(np.mean(b))

    # Handle zero-variance edge cases cleanly
    if np.std(a, ddof=1) == 0 and np.std(b, ddof=1) == 0:
        t_stat = 0.0
        p_val = 1.0
    else:
        res = stats.ttest_ind(a, b, equal_var=False)
        t_stat = float(res.statistic) if not np.isnan(res.statistic) else 0.0
        p_val = float(res.pvalue) if not np.isnan(res.pvalue) else 1.0

    alpha = 0.05
    significant = p_val < alpha

    if significant:
        decision = f"Reject H0 (p = {p_val:.4f} < 0.05)"
        plain_english = (
            f"There is statistically significant evidence that {metric_name} differs between "
            f"{group_a_name} (mean = {mean_a:.2f}) and {group_b_name} (mean = {mean_b:.2f}). "
            f"Because the p-value ({p_val:.4f}) is below 0.05, this difference is unlikely due to random chance alone."
        )
    else:
        decision = f"Fail to Reject H0 (p = {p_val:.4f} >= 0.05)"
        plain_english = (
            f"At the 5% significance level, the observed difference in {metric_name} between "
            f"{group_a_name} (mean = {mean_a:.2f}) and {group_b_name} (mean = {mean_b:.2f}) "
            f"is not statistically significant (p = {p_val:.4f}). More data could reveal a subtler pattern."
        )

    return {
        "available": True,
        "title": title,
        "null_hyp": null_hyp,
        "alt_hyp": alt_hyp,
        "group_a_name": group_a_name,
        "group_b_name": group_b_name,
        "n_a": int(len(a)),
        "n_b": int(len(b)),
        "mean_a": round(mean_a, 2),
        "mean_b": round(mean_b, 2),
        "t_stat": round(t_stat, 3),
        "p_value": round(p_val, 4),
        "significant": significant,
        "decision": decision,
        "plain_english": plain_english,
    }


def compute_statistical_analysis(df: pd.DataFrame) -> dict[str, Any]:
    """Compute descriptive statistics, probabilities, CLT sampling, and hypothesis tests."""
    total = int(len(df))
    if total == 0:
        return {
            "has_data": False,
            "total": 0,
            "descriptive": [],
            "proportions": {},
            "probabilities": {},
            "sampling": {"available": False, "reason": "No survey responses available."},
            "hypothesis_tests": [],
        }

    descriptive = [
        _describe_series(df["sleep_hours"], "Daily Sleep Duration", "hrs/day"),
        _describe_series(df["exercise_days"], "Weekly Exercise Frequency", "days/wk"),
        _describe_series(df["exercise_minutes"], "Weekly Exercise Volume", "mins/wk"),
        _describe_series(df["water_liters"], "Daily Water Intake", "L/day"),
        _describe_series(df["fruit_veg_servings"], "Fruit & Vegetable Intake", "servings/day"),
    ]

    # Sleep bands
    sleep_short = float((df["sleep_hours"] < 7.0).mean() * 100)
    sleep_opt = float(((df["sleep_hours"] >= 7.0) & (df["sleep_hours"] <= 9.0)).mean() * 100)
    sleep_long = float((df["sleep_hours"] > 9.0).mean() * 100)

    # Awareness breakdown
    awareness_pcts = {
        lvl: round(float((df["health_awareness"] == lvl).mean() * 100), 1)
        for lvl in AWARENESS_LEVELS
    }

    # Probabilities (empirical & conditional)
    p_healthy = float(df["is_healthy_lifestyle"].mean())
    p_opt_sleep = float(df["adequate_sleep"].mean())
    p_active = float(df["active_lifestyle"].mean())
    p_high_aware = float((df["health_awareness"] == "High").mean())
    p_sleep_and_active = float((df["adequate_sleep"] & df["active_lifestyle"]).mean())

    def _cond_prob_healthy(awareness_val: str) -> float | None:
        sub = df[df["health_awareness"] == awareness_val]
        if len(sub) == 0:
            return None
        return round(float(sub["is_healthy_lifestyle"].mean() * 100), 1)

    p_healthy_given_high = _cond_prob_healthy("High")
    p_healthy_given_mod = _cond_prob_healthy("Moderate")
    p_healthy_given_low = _cond_prob_healthy("Low")

    if p_healthy_given_high is not None and p_healthy_given_low is not None:
        prob_note = (
            f"Respondents reporting High health awareness have a {p_healthy_given_high:.1f}% "
            f"probability of maintaining 3+ healthy habits, compared to {p_healthy_given_low:.1f}% "
            "among Low awareness respondents — illustrating how health literacy relates to daily choices."
        )
    else:
        prob_note = (
            "Conditional probabilities update dynamically as responses across different awareness levels are collected."
        )

    probabilities = {
        "p_healthy_pct": round(p_healthy * 100, 1),
        "p_opt_sleep_pct": round(p_opt_sleep * 100, 1),
        "p_active_pct": round(p_active * 100, 1),
        "p_high_aware_pct": round(p_high_aware * 100, 1),
        "p_sleep_and_active_pct": round(p_sleep_and_active * 100, 1),
        "p_healthy_given_high": p_healthy_given_high,
        "p_healthy_given_mod": p_healthy_given_mod,
        "p_healthy_given_low": p_healthy_given_low,
        "note": prob_note,
    }

    sampling = _run_sampling_distribution(df)

    # Hypothesis Test 1: High Awareness vs Low/Moderate Awareness on Healthy Score (0-4)
    high_grp = df[df["health_awareness"] == "High"]["healthy_score"]
    other_grp = df[df["health_awareness"] != "High"]["healthy_score"]
    ht_awareness = _run_welch_test(
        high_grp,
        other_grp,
        title="Health Awareness vs. Healthy Lifestyle Score (0–4)",
        group_a_name="High Awareness",
        group_b_name="Low / Moderate Awareness",
        metric_name="average healthy habit score",
        null_hyp="H0: Mean healthy habit score is equal across High and Low/Moderate awareness groups.",
        alt_hyp="H1: Mean healthy habit score differs between High and Low/Moderate awareness groups.",
    )

    # Hypothesis Test 2: Physically Active (>=3d) vs Less Active (<3d) on Daily Sleep
    act_grp = df[df["active_lifestyle"]]["sleep_hours"]
    inact_grp = df[~df["active_lifestyle"]]["sleep_hours"]
    ht_sleep = _run_welch_test(
        act_grp,
        inact_grp,
        title="Physical Activity vs. Average Daily Sleep (hrs)",
        group_a_name="Active (>=3 days/wk)",
        group_b_name="Less Active (<3 days/wk)",
        metric_name="average daily sleep duration",
        null_hyp="H0: Mean sleep duration is the same for active and less-active respondents.",
        alt_hyp="H1: Mean sleep duration differs between active and less-active respondents.",
    )

    return {
        "has_data": True,
        "total": total,
        "descriptive": descriptive,
        "proportions": {
            "sleep_short_pct": round(sleep_short, 1),
            "sleep_opt_pct": round(sleep_opt, 1),
            "sleep_long_pct": round(sleep_long, 1),
            "awareness": awareness_pcts,
        },
        "probabilities": probabilities,
        "sampling": sampling,
        "hypothesis_tests": [ht_awareness, ht_sleep],
    }


def _style_ax(ax: plt.Axes, title: str) -> None:
    """Apply consistent clean medical-tech styling to a Matplotlib Axes."""
    ax.set_facecolor("#ffffff")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(PALETTE["slate_light"])
    ax.spines["bottom"].set_color(PALETTE["slate_light"])
    ax.tick_params(colors=PALETTE["slate_mid"], labelsize=9.5)
    ax.set_title(
        title,
        fontsize=12.5,
        fontweight="bold",
        color=PALETTE["slate_dark"],
        pad=14,
        loc="left",
    )


def _save_empty_chart(path: str, title: str, message: str = "No survey data matches this filter.") -> None:
    """Save a clean placeholder chart when filtered dataset has zero records."""
    fig, ax = plt.subplots(figsize=(6.4, 4.0), dpi=150)
    fig.patch.set_facecolor("#ffffff")
    ax.set_facecolor("#f8fafc")
    ax.text(
        0.5,
        0.55,
        title,
        ha="center",
        va="center",
        fontsize=13,
        fontweight="bold",
        color=PALETTE["slate_dark"],
        transform=ax.transAxes,
    )
    ax.text(
        0.5,
        0.42,
        message,
        ha="center",
        va="center",
        fontsize=10.5,
        color=PALETTE["slate_mid"],
        transform=ax.transAxes,
    )
    ax.axis("off")
    plt.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor="#ffffff")
    plt.close(fig)


def generate_all_charts(df: pd.DataFrame, suffix: str = "") -> dict[str, str]:
    """
    Generate all Matplotlib charts into static/charts/ and return filename mapping.
    Using an optional suffix allows filtered views without clobbering default charts,
    or deterministic names can be refreshed cleanly.
    """
    os.makedirs(CHARTS_DIR, exist_ok=True)
    filenames = {
        "awareness": f"health_awareness{suffix}.png",
        "exercise": f"exercise_habits{suffix}.png",
        "sleep": f"sleep_patterns{suffix}.png",
        "age": f"age_comparison{suffix}.png",
        "lifestyle": f"lifestyle_distribution{suffix}.png",
        "sampling": f"sampling_distribution{suffix}.png",
    }

    paths = {k: os.path.join(CHARTS_DIR, v) for k, v in filenames.items()}

    if len(df) == 0:
        _save_empty_chart(paths["awareness"], "Health Awareness Distribution")
        _save_empty_chart(paths["exercise"], "Weekly Exercise Habits")
        _save_empty_chart(paths["sleep"], "Sleep Duration Patterns")
        _save_empty_chart(paths["age"], "Age-Group Wellness Comparison")
        _save_empty_chart(paths["lifestyle"], "Lifestyle Habit Benchmarks")
        _save_empty_chart(paths["sampling"], "Sampling Distribution (CLT)")
        return filenames

    # 1. Pie / Donut Chart: Health Awareness
    fig, ax = plt.subplots(figsize=(6.2, 4.2), dpi=150)
    fig.patch.set_facecolor("#ffffff")
    counts = [int((df["health_awareness"] == lvl).sum()) for lvl in AWARENESS_LEVELS]
    labels = [f"{lvl}\n({c})" for lvl, c in zip(AWARENESS_LEVELS, counts) if c > 0]
    vals = [c for c in counts if c > 0]
    color_map = {"Low": PALETTE["coral"], "Moderate": PALETTE["sky"], "High": PALETTE["emerald"]}
    colors = [color_map[lvl] for lvl, c in zip(AWARENESS_LEVELS, counts) if c > 0]

    wedges, texts, autotexts = ax.pie(
        vals,
        labels=labels,
        colors=colors,
        autopct="%1.1f%%",
        startangle=135,
        pctdistance=0.76,
        wedgeprops={"width": 0.46, "edgecolor": "#ffffff", "linewidth": 2.5},
        textprops={"fontsize": 9.5, "color": PALETTE["slate_dark"]},
    )
    for at in autotexts:
        at.set_color("#ffffff")
        at.set_fontweight("bold")
        at.set_fontsize(9.5)

    ax.text(
        0,
        0.04,
        f"{len(df)}",
        ha="center",
        va="center",
        fontsize=18,
        fontweight="bold",
        color=PALETTE["slate_dark"],
    )
    ax.text(
        0,
        -0.16,
        "Responses",
        ha="center",
        va="center",
        fontsize=9,
        color=PALETTE["slate_mid"],
    )
    ax.set_title(
        "Health Awareness Distribution",
        fontsize=12.5,
        fontweight="bold",
        color=PALETTE["slate_dark"],
        pad=10,
    )
    plt.tight_layout()
    fig.savefig(paths["awareness"], dpi=150, bbox_inches="tight", facecolor="#ffffff")
    plt.close(fig)

    # 2. Bar Chart: Exercise Habits
    fig, ax = plt.subplots(figsize=(6.4, 4.2), dpi=150)
    fig.patch.set_facecolor("#ffffff")
    _style_ax(ax, "Weekly Physical Activity Habits")
    cats = ["Sedentary (0d)", "Light (1-2d)", "Moderate (3-4d)", "Active (5-7d)"]
    cat_counts = [int((df["exercise_category"] == c).sum()) for c in cats]
    bar_colors = [PALETTE["coral"], PALETTE["amber"], PALETTE["sky"], PALETTE["cyan"]]

    bars = ax.bar(cats, cat_counts, color=bar_colors, width=0.56, zorder=3)
    ax.grid(axis="y", linestyle="--", alpha=0.35, color=PALETTE["slate_light"], zorder=0)
    ax.set_ylabel("Number of Respondents", fontsize=10, color=PALETTE["slate_mid"])
    ax.set_ylim(0, max(cat_counts + [1]) * 1.22)

    for bar, count in zip(bars, cat_counts):
        pct = (count / len(df)) * 100
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + max(cat_counts + [1]) * 0.03,
            f"{count} ({pct:.0f}%)",
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
            color=PALETTE["slate_dark"],
        )
    plt.xticks(fontsize=9)
    plt.tight_layout()
    fig.savefig(paths["exercise"], dpi=150, bbox_inches="tight", facecolor="#ffffff")
    plt.close(fig)

    # 3. Line Chart: Sleep Patterns (Ordered responses + Rolling Trend + Recommended Band)
    fig, ax = plt.subplots(figsize=(6.6, 4.2), dpi=150)
    fig.patch.set_facecolor("#ffffff")
    _style_ax(ax, "Sleep Duration Patterns vs. Recommended Range (7–9 hrs)")

    ordered = df.sort_values(by="id").reset_index(drop=True)
    x_idx = np.arange(1, len(ordered) + 1)
    y_sleep = ordered["sleep_hours"].to_numpy(dtype=float)

    ax.axhspan(7.0, 9.0, color=PALETTE["emerald"], alpha=0.12, label="Recommended (7–9 hrs)")
    ax.axhline(7.0, color=PALETTE["emerald"], linestyle=":", linewidth=1.2, alpha=0.8)
    ax.axhline(9.0, color=PALETTE["emerald"], linestyle=":", linewidth=1.2, alpha=0.8)

    ax.plot(
        x_idx,
        y_sleep,
        marker="o",
        markersize=4.5,
        linewidth=1.5,
        color=PALETTE["sky"],
        alpha=0.75,
        label="Individual Sleep (hrs)",
        zorder=3,
    )

    if len(ordered) >= 5:
        window = min(5, len(ordered))
        rolling = pd.Series(y_sleep).rolling(window=window, min_periods=1).mean()
        ax.plot(
            x_idx,
            rolling,
            linewidth=2.6,
            color=PALETTE["deep_blue"],
            label=f"{window}-Response Moving Avg",
            zorder=4,
        )

    ax.grid(True, linestyle="--", alpha=0.3, color=PALETTE["slate_light"])
    ax.set_xlabel("Survey Entry Sequence", fontsize=10, color=PALETTE["slate_mid"])
    ax.set_ylabel("Sleep Duration (Hours)", fontsize=10, color=PALETTE["slate_mid"])
    ax.set_ylim(max(2.5, float(np.min(y_sleep)) - 1.0), min(12.5, float(np.max(y_sleep)) + 1.2))
    ax.legend(frameon=False, fontsize=8.5, loc="upper right")
    plt.tight_layout()
    fig.savefig(paths["sleep"], dpi=150, bbox_inches="tight", facecolor="#ffffff")
    plt.close(fig)

    # 4. Age-Group Comparison Chart (Grouped Bars: Avg Sleep & Avg Exercise Days)
    fig, ax = plt.subplots(figsize=(6.8, 4.2), dpi=150)
    fig.patch.set_facecolor("#ffffff")
    _style_ax(ax, "Age-Group Comparison: Sleep vs. Exercise Days")

    active_ages = [a for a in AGE_GROUPS if (df["age_group"] == a).any()]
    avg_sleeps = [float(df[df["age_group"] == a]["sleep_hours"].mean()) for a in active_ages]
    avg_ex = [float(df[df["age_group"] == a]["exercise_days"].mean()) for a in active_ages]

    x = np.arange(len(active_ages))
    w = 0.36
    b1 = ax.bar(x - w / 2, avg_sleeps, width=w, color=PALETTE["primary_blue"], label="Avg Sleep (hrs/day)", zorder=3)
    b2 = ax.bar(x + w / 2, avg_ex, width=w, color=PALETTE["cyan"], label="Avg Exercise (days/wk)", zorder=3)

    ax.grid(axis="y", linestyle="--", alpha=0.35, color=PALETTE["slate_light"], zorder=0)
    ax.set_xticks(x)
    short_labels = ["No Ans." if a == "Prefer not to say" else a for a in active_ages]
    ax.set_xticklabels(short_labels, fontsize=9)
    ax.set_ylabel("Average Value", fontsize=10, color=PALETTE["slate_mid"])
    ax.set_ylim(0, max(avg_sleeps + avg_ex + [8.0]) * 1.25)

    for bar in list(b1) + list(b2):
        h = bar.get_height()
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            h + 0.15,
            f"{h:.1f}",
            ha="center",
            va="bottom",
            fontsize=8.2,
            fontweight="bold",
            color=PALETTE["slate_dark"],
        )

    ax.legend(frameon=False, fontsize=9, loc="upper right")
    plt.tight_layout()
    fig.savefig(paths["age"], dpi=150, bbox_inches="tight", facecolor="#ffffff")
    plt.close(fig)

    # 5. Lifestyle Habit Distribution (Horizontal Benchmark Attainment %)
    fig, ax = plt.subplots(figsize=(6.4, 4.2), dpi=150)
    fig.patch.set_facecolor("#ffffff")
    _style_ax(ax, "Community Lifestyle Habit Benchmarks (%)")

    habits = [
        "Overall Healthy\n(3+ Habits)",
        "Fruit & Veg\n(>=4 servings/d)",
        "Hydration\n(>=2.0 L/day)",
        "Physical Activity\n(>=3 days/wk)",
        "Optimal Sleep\n(7–9 hrs/day)",
    ]
    pcts = [
        float(df["is_healthy_lifestyle"].mean() * 100),
        float(df["nutritious_diet"].mean() * 100),
        float(df["hydrated"].mean() * 100),
        float(df["active_lifestyle"].mean() * 100),
        float(df["adequate_sleep"].mean() * 100),
    ]
    h_colors = [
        PALETTE["emerald"],
        PALETTE["cyan"],
        PALETTE["sky"],
        PALETTE["primary_blue"],
        PALETTE["deep_blue"],
    ]

    bars = ax.barh(habits, pcts, color=h_colors, height=0.55, zorder=3)
    ax.grid(axis="x", linestyle="--", alpha=0.35, color=PALETTE["slate_light"], zorder=0)
    ax.set_xlim(0, 114)
    ax.set_xlabel("Percentage of Respondents (%)", fontsize=10, color=PALETTE["slate_mid"])

    for bar, p in zip(bars, pcts):
        ax.text(
            min(104, p + 2.0),
            bar.get_y() + bar.get_height() / 2,
            f"{p:.1f}%",
            va="center",
            ha="left",
            fontsize=9.2,
            fontweight="bold",
            color=PALETTE["slate_dark"],
        )

    plt.tight_layout()
    fig.savefig(paths["lifestyle"], dpi=150, bbox_inches="tight", facecolor="#ffffff")
    plt.close(fig)

    # 6. Sampling Distribution Chart (Central Limit Theorem Demonstration)
    sampling = _run_sampling_distribution(df)
    if not sampling["available"]:
        _save_empty_chart(
            paths["sampling"],
            "Sampling Distribution of Mean Sleep",
            sampling["reason"],
        )
    else:
        fig, ax = plt.subplots(figsize=(6.8, 4.2), dpi=150)
        fig.patch.set_facecolor("#ffffff")
        _style_ax(
            ax,
            f"Sampling Distribution of Mean Sleep (500 Samples, n={sampling['sample_size']})",
        )
        means = sampling["sample_means"]
        ax.hist(
            means,
            bins=18,
            density=True,
            color=PALETTE["sky"],
            alpha=0.72,
            edgecolor="#ffffff",
            linewidth=1.2,
            label="Sample Means Histogram",
            zorder=2,
        )

        mu = sampling["pop_mean"]
        se = max(0.05, sampling["theoretical_se"])
        x_curve = np.linspace(min(means) - 0.2, max(means) + 0.2, 200)
        y_curve = stats.norm.pdf(x_curve, mu, se)
        ax.plot(
            x_curve,
            y_curve,
            color=PALETTE["deep_blue"],
            linewidth=2.3,
            label="Theoretical Normal (CLT)",
            zorder=4,
        )
        ax.axvline(
            mu,
            color=PALETTE["emerald"],
            linestyle="--",
            linewidth=2.0,
            label=f"Observed Mean = {mu:.2f}h",
            zorder=5,
        )
        ax.grid(True, linestyle="--", alpha=0.3, color=PALETTE["slate_light"])
        ax.set_xlabel("Sample Mean Sleep Duration (Hours)", fontsize=10, color=PALETTE["slate_mid"])
        ax.set_ylabel("Probability Density", fontsize=10, color=PALETTE["slate_mid"])
        ax.legend(frameon=False, fontsize=8.8, loc="upper right")
        plt.tight_layout()
        fig.savefig(paths["sampling"], dpi=150, bbox_inches="tight", facecolor="#ffffff")
        plt.close(fig)

    return filenames
