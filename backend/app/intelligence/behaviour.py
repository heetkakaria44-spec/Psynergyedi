"""Statistical and temporal behavioural analytics engine.

Operates on recorded wellness data (mood, stress, sleep, emotions, assessments,
interventions, check-ins, and consented journal entries) using NumPy and Pandas.
Never fabricates missing records or treats missing values as zero.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
import pandas as pd

MIN_TREND_DISTINCT_DATES = 3
MIN_CORRELATION_PAIRS = 5

DEFAULT_PATTERN_THRESHOLDS = {
    "low_mood_score": 2,
    "low_mood_min_count": 3,
    "high_stress_score": 4,
    "high_stress_min_count": 3,
    "low_sleep_hours": 6.0,
    "low_sleep_min_count": 3,
    "high_variability_std": 1.2,
    "dominant_emotion_min_share": 0.4,
    "dominant_emotion_min_count": 3,
}


def _parse_timestamp(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def _to_numeric_or_none(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        num = float(value)
        if np.isnan(num) or np.isinf(num):
            return None
        return num
    except (TypeError, ValueError):
        return None


def _build_mood_dataframe(
    mood_history: list[dict[str, Any]] | None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> pd.DataFrame:
    columns = ["timestamp", "date", "mood_score", "stress_level", "sleep_hours", "emotion"]
    if not mood_history:
        return pd.DataFrame(columns=columns)

    rows: list[dict[str, Any]] = []
    for entry in mood_history:
        if not isinstance(entry, dict):
            continue
        ts = _parse_timestamp(entry.get("created_at") or entry.get("timestamp"))
        if ts is None:
            continue
        if start_date and ts < start_date:
            continue
        if end_date and ts > end_date:
            continue

        mood = _to_numeric_or_none(
            entry.get("score") if entry.get("score") is not None else entry.get("mood_score")
        )
        stress = _to_numeric_or_none(entry.get("stress_level"))
        sleep = _to_numeric_or_none(entry.get("sleep_hours"))
        emotion = entry.get("emotion")
        emotion_clean = str(emotion).strip().lower() if isinstance(emotion, str) and emotion.strip() else None

        rows.append(
            {
                "timestamp": ts,
                "date": ts.date(),
                "mood_score": mood,
                "stress_level": stress,
                "sleep_hours": sleep,
                "emotion": emotion_clean,
            }
        )

    if not rows:
        return pd.DataFrame(columns=columns)

    df = pd.DataFrame(rows).sort_values("timestamp").reset_index(drop=True)
    return df


def compute_descriptive_statistics(df: pd.DataFrame) -> dict[str, Any]:
    """Compute descriptive statistics and data completeness without imputing zeros."""
    total_entries = int(len(df))
    if total_entries == 0:
        return {
            "total_entries": 0,
            "valid_mood_count": 0,
            "valid_stress_count": 0,
            "valid_sleep_count": 0,
            "missing_mood_count": 0,
            "missing_stress_count": 0,
            "missing_sleep_count": 0,
            "average_mood": None,
            "median_mood": None,
            "mood_variability_std": None,
            "average_stress": None,
            "average_sleep_hours": None,
            "emotion_distribution": {},
        }

    mood_series = df["mood_score"].dropna()
    stress_series = df["stress_level"].dropna()
    sleep_series = df["sleep_hours"].dropna()

    valid_mood_count = int(len(mood_series))
    valid_stress_count = int(len(stress_series))
    valid_sleep_count = int(len(sleep_series))

    avg_mood = round(float(mood_series.mean()), 2) if valid_mood_count > 0 else None
    median_mood = round(float(mood_series.median()), 2) if valid_mood_count > 0 else None
    mood_std = (
        round(float(mood_series.std(ddof=1)), 2)
        if valid_mood_count >= 2
        else (0.0 if valid_mood_count == 1 else None)
    )

    avg_stress = round(float(stress_series.mean()), 2) if valid_stress_count > 0 else None
    avg_sleep = round(float(sleep_series.mean()), 2) if valid_sleep_count > 0 else None

    emotion_series = df["emotion"].dropna()
    emotion_distribution: dict[str, dict[str, Any]] = {}
    if len(emotion_series) > 0:
        counts = emotion_series.value_counts()
        total_emotions = int(len(emotion_series))
        for emo, cnt in counts.items():
            emotion_distribution[str(emo)] = {
                "count": int(cnt),
                "percentage": round((int(cnt) / total_emotions) * 100.0, 1),
            }

    return {
        "total_entries": total_entries,
        "valid_mood_count": valid_mood_count,
        "valid_stress_count": valid_stress_count,
        "valid_sleep_count": valid_sleep_count,
        "missing_mood_count": total_entries - valid_mood_count,
        "missing_stress_count": total_entries - valid_stress_count,
        "missing_sleep_count": total_entries - valid_sleep_count,
        "average_mood": avg_mood,
        "median_mood": median_mood,
        "mood_variability_std": mood_std,
        "average_stress": avg_stress,
        "average_sleep_hours": avg_sleep,
        "emotion_distribution": emotion_distribution,
    }


def _compute_trend_direction(
    daily_series: pd.Series,
    min_distinct_dates: int = MIN_TREND_DISTINCT_DATES,
    slope_threshold: float = 0.05,
) -> str:
    """Estimate trend direction from daily aggregated values using linear regression slope."""
    clean = daily_series.dropna()
    if len(clean) < min_distinct_dates:
        return "insufficient_data"

    x = np.arange(len(clean), dtype=float)
    y = clean.to_numpy(dtype=float)
    if np.allclose(y, y[0]):
        return "stable"

    slope = float(np.polyfit(x, y, 1)[0])
    if slope > slope_threshold:
        return "increasing"
    if slope < -slope_threshold:
        return "decreasing"
    return "stable"


def compute_temporal_trends(df: pd.DataFrame) -> dict[str, Any]:
    """Compute daily/weekly averages, 7-day rolling mood, and trend directions."""
    if df.empty:
        return {
            "dates": [],
            "daily_mood_averages": [],
            "daily_stress_averages": [],
            "daily_sleep_averages": [],
            "rolling_7d_mood": [],
            "weekly_mood_averages": {},
            "mood_trend": "insufficient_data",
            "stress_trend": "insufficient_data",
            "sleep_trend": "insufficient_data",
            "week_over_week": None,
        }

    daily = (
        df.groupby("date", sort=True)[["mood_score", "stress_level", "sleep_hours"]]
        .mean()
        .reset_index()
    )

    dates = [d.isoformat() for d in daily["date"]]
    daily_mood = [None if pd.isna(v) else round(float(v), 2) for v in daily["mood_score"]]
    daily_stress = [None if pd.isna(v) else round(float(v), 2) for v in daily["stress_level"]]
    daily_sleep = [None if pd.isna(v) else round(float(v), 2) for v in daily["sleep_hours"]]

    rolling_series = daily["mood_score"].rolling(window=7, min_periods=1).mean()
    rolling_7d = [None if pd.isna(v) else round(float(v), 2) for v in rolling_series]

    df_iso = df.copy()
    df_iso["iso_week"] = df_iso["timestamp"].dt.strftime("%Y-W%W")
    weekly_grp = df_iso.groupby("iso_week", sort=True)["mood_score"].mean()
    weekly_mood_averages = {
        str(k): round(float(v), 2) for k, v in weekly_grp.items() if not pd.isna(v)
    }

    mood_trend = _compute_trend_direction(daily["mood_score"])
    stress_trend = _compute_trend_direction(daily["stress_level"])
    sleep_trend = _compute_trend_direction(daily["sleep_hours"])

    # Current 7-day window vs previous 7-day window relative to latest timestamp
    latest_ts = df["timestamp"].max()
    current_start = latest_ts - timedelta(days=7)
    prev_start = latest_ts - timedelta(days=14)
    current_df = df[df["timestamp"] > current_start]
    prev_df = df[(df["timestamp"] > prev_start) & (df["timestamp"] <= current_start)]

    week_over_week = None
    if not current_df.empty and not prev_df.empty:
        curr_mood = current_df["mood_score"].dropna()
        prev_mood = prev_df["mood_score"].dropna()
        curr_stress = current_df["stress_level"].dropna()
        prev_stress = prev_df["stress_level"].dropna()
        week_over_week = {
            "current_week_avg_mood": round(float(curr_mood.mean()), 2) if len(curr_mood) else None,
            "previous_week_avg_mood": round(float(prev_mood.mean()), 2) if len(prev_mood) else None,
            "current_week_avg_stress": round(float(curr_stress.mean()), 2) if len(curr_stress) else None,
            "previous_week_avg_stress": round(float(prev_stress.mean()), 2) if len(prev_stress) else None,
        }

    return {
        "dates": dates,
        "daily_mood_averages": daily_mood,
        "daily_stress_averages": daily_stress,
        "daily_sleep_averages": daily_sleep,
        "rolling_7d_mood": rolling_7d,
        "weekly_mood_averages": weekly_mood_averages,
        "mood_trend": mood_trend,
        "stress_trend": stress_trend,
        "sleep_trend": sleep_trend,
        "week_over_week": week_over_week,
    }


def detect_patterns(
    df: pd.DataFrame,
    stats: dict[str, Any],
    thresholds: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Detect supported behavioural patterns with explicit supporting data."""
    if df.empty:
        return []

    cfg = {**DEFAULT_PATTERN_THRESHOLDS, **(thresholds or {})}
    patterns: list[dict[str, Any]] = []

    mood_series = df["mood_score"].dropna()
    if len(mood_series) > 0:
        low_mood_count = int((mood_series <= cfg["low_mood_score"]).sum())
        if low_mood_count >= cfg["low_mood_min_count"]:
            patterns.append(
                {
                    "type": "repeated_low_mood",
                    "title": "Repeated low mood scores",
                    "description": (
                        f"{low_mood_count} of your {len(mood_series)} recorded mood entries "
                        f"were {cfg['low_mood_score']} or lower."
                    ),
                    "supporting_data": {
                        "low_mood_entries": low_mood_count,
                        "total_mood_entries": int(len(mood_series)),
                        "threshold": cfg["low_mood_score"],
                    },
                }
            )

    stress_series = df["stress_level"].dropna()
    if len(stress_series) > 0:
        high_stress_count = int((stress_series >= cfg["high_stress_score"]).sum())
        if high_stress_count >= cfg["high_stress_min_count"]:
            patterns.append(
                {
                    "type": "recurring_stress",
                    "title": "Repeated high stress entries",
                    "description": (
                        f"{high_stress_count} of your {len(stress_series)} recorded stress scores "
                        f"were {cfg['high_stress_score']} or higher."
                    ),
                    "supporting_data": {
                        "high_stress_entries": high_stress_count,
                        "total_stress_entries": int(len(stress_series)),
                        "threshold": cfg["high_stress_score"],
                    },
                }
            )

    sleep_series = df["sleep_hours"].dropna()
    if len(sleep_series) > 0:
        low_sleep_count = int((sleep_series < cfg["low_sleep_hours"]).sum())
        if low_sleep_count >= cfg["low_sleep_min_count"]:
            patterns.append(
                {
                    "type": "short_sleep_duration",
                    "title": "Repeated shorter sleep duration",
                    "description": (
                        f"{low_sleep_count} of your {len(sleep_series)} recorded sleep entries "
                        f"were under {cfg['low_sleep_hours']} hours."
                    ),
                    "supporting_data": {
                        "short_sleep_entries": low_sleep_count,
                        "total_sleep_entries": int(len(sleep_series)),
                        "threshold_hours": cfg["low_sleep_hours"],
                    },
                }
            )

    mood_std = stats.get("mood_variability_std")
    if mood_std is not None and len(mood_series) >= 3 and mood_std >= cfg["high_variability_std"]:
        patterns.append(
            {
                "type": "elevated_mood_variability",
                "title": "Notable mood variability",
                "description": (
                    f"Recorded mood scores showed a standard deviation of {mood_std} across "
                    f"{len(mood_series)} entries."
                ),
                "supporting_data": {
                    "mood_std": mood_std,
                    "total_mood_entries": int(len(mood_series)),
                },
            }
        )

    emotion_dist = stats.get("emotion_distribution", {})
    for emo, info in emotion_dist.items():
        if (
            info["count"] >= cfg["dominant_emotion_min_count"]
            and (info["percentage"] / 100.0) >= cfg["dominant_emotion_min_share"]
        ):
            patterns.append(
                {
                    "type": "frequent_emotion",
                    "title": f"Frequently recorded emotion: {emo}",
                    "description": (
                        f"'{emo}' appeared in {info['count']} entries ({info['percentage']}% of tagged emotions)."
                    ),
                    "supporting_data": {
                        "emotion": emo,
                        "count": info["count"],
                        "percentage": info["percentage"],
                    },
                }
            )

    return patterns


def compute_associations(
    df: pd.DataFrame,
    min_pairs: int = MIN_CORRELATION_PAIRS,
) -> list[dict[str, Any]]:
    """Compute descriptive Pearson correlations where sufficient non-constant pairs exist."""
    associations: list[dict[str, Any]] = []
    if df.empty:
        return associations

    pairs_to_check = [
        ("sleep_hours", "mood_score", "sleep duration and mood score"),
        ("stress_level", "mood_score", "stress level and mood score"),
    ]

    for col_x, col_y, label in pairs_to_check:
        valid = df[[col_x, col_y]].dropna()
        n = int(len(valid))
        if n < min_pairs:
            associations.append(
                {
                    "pair": f"{col_x}_vs_{col_y}",
                    "paired_observations": n,
                    "correlation": None,
                    "direction": "insufficient_data",
                    "limitation": (
                        f"Only {n} paired observations for {label}; at least {min_pairs} are required."
                    ),
                }
            )
            continue

        x = valid[col_x].to_numpy(dtype=float)
        y = valid[col_y].to_numpy(dtype=float)
        if np.std(x) == 0 or np.std(y) == 0:
            associations.append(
                {
                    "pair": f"{col_x}_vs_{col_y}",
                    "paired_observations": n,
                    "correlation": None,
                    "direction": "constant_input",
                    "limitation": f"Values for {label} were constant; correlation is undefined.",
                }
            )
            continue

        corr = round(float(np.corrcoef(x, y)[0, 1]), 3)
        if corr > 0.2:
            direction = "positive"
        elif corr < -0.2:
            direction = "negative"
        else:
            direction = "weak_or_none"

        associations.append(
            {
                "pair": f"{col_x}_vs_{col_y}",
                "paired_observations": n,
                "correlation": corr,
                "direction": direction,
                "limitation": (
                    "Descriptive correlation only; does not establish causation"
                    + (" (small sample size)." if n < 10 else ".")
                ),
            }
        )

    return associations


def generate_behavioural_analysis(
    mood_history: list[dict[str, Any]] | None = None,
    assessment_history: list[dict[str, Any]] | None = None,
    journal_history: list[dict[str, Any]] | None = None,
    intervention_history: list[dict[str, Any]] | None = None,
    journal_consent: bool = False,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> dict[str, Any]:
    """Run the full descriptive, temporal, pattern, and association analysis."""
    df = _build_mood_dataframe(mood_history, start_date=start_date, end_date=end_date)
    stats = compute_descriptive_statistics(df)
    trends = compute_temporal_trends(df)
    patterns = detect_patterns(df, stats)
    associations = compute_associations(df)

    limitations: list[str] = []
    if stats["total_entries"] == 0:
        limitations.append("No mood entries recorded for the selected period.")
    elif stats["total_entries"] < MIN_TREND_DISTINCT_DATES:
        limitations.append(
            f"Only {stats['total_entries']} entries recorded; at least {MIN_TREND_DISTINCT_DATES} "
            "distinct dates are needed for trend estimation."
        )

    if stats["total_entries"] > 0 and stats["valid_sleep_count"] < MIN_TREND_DISTINCT_DATES:
        limitations.append(
            f"Sleep data was available for {stats['valid_sleep_count']} entries, "
            "which is insufficient for a reliable sleep trend."
        )
    if stats["total_entries"] > 0 and stats["valid_stress_count"] < MIN_TREND_DISTINCT_DATES:
        limitations.append(
            f"Stress data was available for {stats['valid_stress_count']} entries, "
            "which is insufficient for a reliable stress trend."
        )

    insights: list[str] = []
    if stats["average_mood"] is not None:
        insights.append(
            f"Across {stats['valid_mood_count']} mood entries, your average recorded mood was {stats['average_mood']}/5."
        )
    if trends["mood_trend"] in {"increasing", "decreasing", "stable"}:
        insights.append(f"Your recorded mood trend over this period is {trends['mood_trend']}.")
    if stats["average_stress"] is not None:
        insights.append(
            f"Your average recorded stress level was {stats['average_stress']}/5."
        )
    if stats["average_sleep_hours"] is not None:
        insights.append(
            f"Your average recorded sleep duration was {stats['average_sleep_hours']} hours."
        )

    if journal_consent and isinstance(journal_history, list) and journal_history:
        insights.append(
            f"You recorded {len(journal_history)} journal reflection(s) during this context window."
        )
    elif not journal_consent and journal_history:
        limitations.append("Journal content was excluded because journal analysis consent is disabled.")

    if isinstance(intervention_history, list) and intervention_history:
        insights.append(
            f"You completed {len(intervention_history)} wellness intervention(s)."
        )

    if isinstance(assessment_history, list) and assessment_history:
        latest = assessment_history[-1]
        if isinstance(latest, dict) and latest.get("assessment_type"):
            insights.append(
                f"Most recent screening ({str(latest['assessment_type']).upper()}): "
                f"score {latest.get('score')} ({latest.get('severity', 'unknown')})."
            )

    summary = (
        " ".join(insights)
        if insights
        else "Insufficient wellness data to generate behavioural insights yet."
    )

    return {
        "summary": summary,
        "observations_count": stats["total_entries"],
        "mood_trend": trends["mood_trend"],
        "average_mood": stats["average_mood"],
        "average_stress": stats["average_stress"],
        "average_sleep_hours": stats["average_sleep_hours"],
        "emotion_distribution": stats["emotion_distribution"],
        "descriptive_statistics": stats,
        "temporal_trends": trends,
        "patterns": patterns,
        "associations": associations,
        "insights": insights,
        "limitations": limitations,
    }


def generate_weekly_summary(
    mood_history: list[dict[str, Any]] | None = None,
    intervention_history: list[dict[str, Any]] | None = None,
    reference_now: datetime | None = None,
) -> dict[str, Any]:
    """Generate a structured 7-day wellness summary using actual records."""
    now = reference_now or datetime.now(timezone.utc)
    period_start = now - timedelta(days=7)
    analysis = generate_behavioural_analysis(
        mood_history=mood_history,
        intervention_history=intervention_history,
        start_date=period_start,
        end_date=now,
    )

    stats = analysis["descriptive_statistics"]
    distinct_days = 0
    if mood_history:
        df = _build_mood_dataframe(mood_history, start_date=period_start, end_date=now)
        distinct_days = int(df["date"].nunique()) if not df.empty else 0

    lines: list[str] = []
    if distinct_days > 0:
        lines.append(f"You recorded your mood on {distinct_days} day(s) this week.")
    else:
        lines.append("No mood check-ins were recorded in the past seven days.")

    if stats["average_mood"] is not None:
        lines.append(f"Your average mood score was {stats['average_mood']}/5.")
    if stats["average_stress"] is not None:
        lines.append(f"Your average stress score was {stats['average_stress']}/5.")
    if stats["average_sleep_hours"] is not None:
        lines.append(f"Your average recorded sleep was {stats['average_sleep_hours']} hours.")

    suggestions: list[dict[str, Any]] = []
    if stats["average_stress"] is not None and stats["average_stress"] >= 3.5:
        suggestions.append(
            {
                "title": "Short paced breathing break",
                "category": "breathing",
                "reason": "Average weekly stress was elevated.",
            }
        )
    if stats["average_sleep_hours"] is not None and stats["average_sleep_hours"] < 6.5:
        suggestions.append(
            {
                "title": "Evening wind-down reflection",
                "category": "sleep_routine",
                "reason": "Average recorded sleep was under 6.5 hours.",
            }
        )

    return {
        "period_start": period_start.isoformat(),
        "period_end": now.isoformat(),
        "observations_count": analysis["observations_count"],
        "summary": " ".join(lines),
        "weekly_metrics": {
            "distinct_days_logged": distinct_days,
            "average_mood": stats["average_mood"],
            "average_stress": stats["average_stress"],
            "average_sleep_hours": stats["average_sleep_hours"],
            "mood_trend": analysis["mood_trend"],
            "emotion_distribution": analysis["emotion_distribution"],
        },
        "insights": analysis["insights"],
        "patterns": analysis["patterns"],
        "recommendations": suggestions,
        "limitations": analysis["limitations"],
    }
