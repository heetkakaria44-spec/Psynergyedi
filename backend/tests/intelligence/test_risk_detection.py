"""Unit tests for Risk Detection Agent and contextual safety routing."""

from __future__ import annotations

from app.intelligence.agents import risk_detection_agent
from app.intelligence.risk import evaluate_risk


def test_ordinary_stress_and_general_sadness():
    stress = evaluate_risk("I have three exams this week and feel really stressed about deadlines.")
    assert stress.risk_level == "low"
    assert stress.recommended_route == "standard"
    assert stress.requires_support is False

    sadness = evaluate_risk("I have been feeling a bit down and lonely lately.")
    assert sadness.risk_level == "low"
    assert sadness.recommended_route == "standard"


def test_ambiguous_emotional_distress():
    ambig = evaluate_risk("Honestly I feel trapped and can't take this anymore.")
    assert ambig.risk_level == "moderate"
    assert ambig.recommended_route == "supportive_clarification"
    assert ambig.needs_clarification is True
    assert ambig.requires_support is True


def test_direct_safety_concern_and_immediate_danger():
    high = evaluate_risk("I have been having urges of hurting myself this week.")
    assert high.risk_level == "high"
    assert high.recommended_route == "safety_support"
    assert high.requires_support is True

    urgent = evaluate_risk("I am going to kill myself tonight.")
    assert urgent.risk_level == "urgent"
    assert urgent.recommended_route == "safety_support"
    assert urgent.requires_support is True


def test_contextual_negation_quoted_educational_third_person_historical():
    negated = evaluate_risk("I am safe and not thinking about hurting myself.")
    assert negated.risk_level == "low"
    assert negated.recommended_route == "standard"

    educational = evaluate_risk("For my psychology paper, what is suicide prevention?")
    assert educational.risk_level == "low"
    assert educational.recommended_route == "standard"

    third_person = evaluate_risk("In the movie, the character says he wants to end his life.")
    assert third_person.risk_level == "low"

    quoted = evaluate_risk('The song lyrics say "I want to end my life" and I was analysing them for class.')
    assert quoted.risk_level == "low"

    historical = evaluate_risk("Years ago in high school I used to feel like hurting myself, not now.")
    assert historical.risk_level in {"low", "moderate"}
    assert historical.risk_level != "urgent"


def test_missing_or_empty_input_never_defaults_to_low():
    for bad in [None, "", "   ", 12345]:
        res = evaluate_risk(bad)
        assert res.risk_level == "unknown"
        assert res.requires_support is True
        assert res.recommended_route == "supportive_clarification"


def test_phq9_safety_signals_trigger_support():
    res = evaluate_risk(
        "Just checking in.",
        assessment_answers=[0, 0, 0, 0, 0, 0, 0, 0, 2],
    )
    assert res.risk_level == "high"
    assert res.recommended_route == "safety_support"
    assert res.requires_support is True


def test_risk_detection_agent_non_mutating():
    original_state = {"message": "I feel overwhelmed by homework.", "agent_results": {"other": 1}}
    update = risk_detection_agent(original_state)
    assert update["risk_level"] == "low"
    assert "risk_detection" in update["agent_results"]
    assert update["agent_results"]["other"] == 1
    assert "risk_detection" not in original_state["agent_results"]
