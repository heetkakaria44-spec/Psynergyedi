"""Unit tests for statistical/temporal behavioural analytics and Behavioural Analysis Agent."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.intelligence.agents import behavioural_analysis_agent
from app.intelligence.behaviour import generate_behavioural_analysis, generate_weekly_summary


def _make_entries(scores, stresses=None, sleeps=None, emotions=None, start_day=0):
    base = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
    entries = []
    for idx, score in enumerate(scores):
        entries.append(
            {
                "score": score,
                "stress_level": stresses[idx] if stresses else None,
                "sleep_hours": sleeps[idx] if sleeps else None,
                "emotion": emotions[idx] if emotions else "neutral",
                "created_at": (base + timedelta(days=start_day + idx)).isoformat(),
            }
        )
    return entries


def test_empty_dataset():
    res = generate_behavioural_analysis(mood_history=[])
    assert res["observations_count"] == 0
    assert res["mood_trend"] == "insufficient_data"
    assert res["average_mood"] is None
    assert res["limitations"]


def test_single_observation():
    entries = _make_entries([4], stresses=[2], sleeps=[7.5], emotions=["calm"])
    res = generate_behavioural_analysis(mood_history=entries)
    assert res["observations_count"] == 1
    assert res["average_mood"] == 4.0
    assert res["mood_trend"] == "insufficient_data"


def test_missing_sleep_and_stress_not_treated_as_zero():
    entries = _make_entries([3, 4, 5], stresses=[None, None, None], sleeps=[None, 7.0, None])
    res = generate_behavioural_analysis(mood_history=entries)
    stats = res["descriptive_statistics"]
    assert stats["average_stress"] is None
    assert stats["missing_stress_count"] == 3
    assert stats["average_sleep_hours"] == 7.0
    assert stats["missing_sleep_count"] == 2


def test_mood_trends_stable_increasing_decreasing():
    stable = generate_behavioural_analysis(mood_history=_make_entries([3, 3, 3, 3]))
    assert stable["mood_trend"] == "stable"

    inc = generate_behavioural_analysis(mood_history=_make_entries([1, 2, 3, 4, 5]))
    assert inc["mood_trend"] == "increasing"

    dec = generate_behavioural_analysis(mood_history=_make_entries([5, 4, 3, 2, 1]))
    assert dec["mood_trend"] == "decreasing"


def test_repeated_timestamps_and_rolling_averages():
    ts = "2026-12-05T09:00:00+00:00"
    entries = [
        {"score": 2, "created_at": ts, "emotion": "stressed"},
        {"score": 4, "created_at": ts, "emotion": "calm"},
    ]
    res = generate_behavioural_analysis(mood_history=entries)
    assert res["temporal_trends"]["daily_mood_averages"] == [3.0]
    assert res["temporal_trends"]["rolling_7d_mood"] == [3.0]
    assert res["emotion_distribution"]["stressed"]["percentage"] == 50.0


def test_date_range_filtering():
    entries = _make_entries([1, 2, 4, 5])
    start = datetime(2026, 12, 3, 0, 0, tzinfo=timezone.utc)
    res = generate_behavioural_analysis(mood_history=entries, start_date=start)
    assert res["observations_count"] == 2
    assert res["average_mood"] == 4.5


def test_association_analysis_edges_and_valid():
    # Constant input
    const_entries = _make_entries([3, 3, 3, 3, 3], stresses=[1, 2, 3, 4, 5], sleeps=[7, 7, 7, 7, 7])
    res_const = generate_behavioural_analysis(mood_history=const_entries)
    pairs_const = {a["pair"]: a for a in res_const["associations"]}
    assert pairs_const["stress_level_vs_mood_score"]["direction"] == "constant_input"
    assert pairs_const["sleep_hours_vs_mood_score"]["correlation"] is None

    # Valid negative correlation between stress and mood
    valid_entries = _make_entries([5, 4, 3, 2, 1], stresses=[1, 2, 3, 4, 5], sleeps=[8, 7.5, 7, 6, 5])
    res_valid = generate_behavioural_analysis(mood_history=valid_entries)
    pairs_valid = {a["pair"]: a for a in res_valid["associations"]}
    assert pairs_valid["stress_level_vs_mood_score"]["correlation"] == -1.0
    assert pairs_valid["stress_level_vs_mood_score"]["direction"] == "negative"
    assert "causation" in pairs_valid["stress_level_vs_mood_score"]["limitation"].lower()


def test_journal_consent_enforcement_and_agent():
    journals = [{"emotion": "anxious", "created_at": "2026-12-05T10:00:00+00:00"}]
    no_consent = behavioural_analysis_agent(
        {
            "mood_history": _make_entries([2, 2, 2], stresses=[4, 4, 4]),
            "journal_history": journals,
            "current_preferences": {"journal_analysis_enabled": False},
        }
    )
    ba = no_consent["agent_results"]["behavioural_analysis"]
    assert any("consent is disabled" in lim.lower() for lim in ba["limitations"])
    assert any(p["type"] == "recurring_stress" for p in ba["patterns"])

    with_consent = behavioural_analysis_agent(
        {
            "mood_history": _make_entries([2, 2, 2], stresses=[4, 4, 4]),
            "journal_history": journals,
            "user_context": {"consent": {"journal_analysis_enabled": True}},
        }
    )
    assert any(
        "journal reflection" in ins.lower()
        for ins in with_consent["agent_results"]["behavioural_analysis"]["insights"]
    )


def test_weekly_summary_uses_actual_records():
    now = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)
    entries = _make_entries([2, 3, 2], stresses=[4, 5, 4], sleeps=[5.5, 6.0, 5.5], start_day=3)
    summary = generate_weekly_summary(mood_history=entries, reference_now=now)
    assert summary["observations_count"] == 3
    assert summary["weekly_metrics"]["distinct_days_logged"] == 3
    assert summary["recommendations"]
