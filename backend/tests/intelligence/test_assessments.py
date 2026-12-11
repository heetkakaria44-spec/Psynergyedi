"""Unit tests for PHQ-9 and GAD-7 scoring and Assessment Agent."""

from __future__ import annotations

import pytest

from app.intelligence.agents import assessment_agent
from app.intelligence.assessments import (
    AssessmentValidationError,
    get_assessment_definition,
    list_assessments,
    score_assessment,
)


def test_list_and_get_definitions():
    items = list_assessments()
    assert {i["assessment_type"] for i in items} == {"phq9", "gad7"}

    phq9 = get_assessment_definition("phq9")
    assert len(phq9["questions"]) == 9
    assert len(phq9["answer_options"]) == 4
    assert phq9["reporting_period"] == "Past two weeks"

    gad7 = get_assessment_definition("gad7")
    assert len(gad7["questions"]) == 7


@pytest.mark.parametrize(
    "answers,expected_score,expected_severity",
    [
        ([0] * 9, 0, "minimal"),
        ([1, 1, 1, 1, 0, 0, 0, 0, 0], 4, "minimal"),
        ([1, 1, 1, 1, 1, 0, 0, 0, 0], 5, "mild"),
        ([1] * 8 + [0], 8, "mild"),
        ([2, 2, 2, 2, 1, 0, 0, 0, 0], 9, "mild"),
        ([2, 2, 2, 2, 2, 0, 0, 0, 0], 10, "moderate"),
        ([2, 2, 2, 2, 2, 2, 2, 0, 0], 14, "moderate"),
        ([2, 2, 2, 2, 2, 2, 2, 1, 0], 15, "moderately_severe"),
        ([3, 3, 3, 3, 3, 2, 2, 0, 0], 19, "moderately_severe"),
        ([3, 3, 3, 3, 3, 3, 2, 0, 0], 20, "severe"),
        ([3] * 9, 27, "severe"),
    ],
)
def test_phq9_scoring_boundaries(answers, expected_score, expected_severity):
    result = score_assessment("phq9", answers)
    assert result.score == expected_score
    assert result.severity == expected_severity
    assert "not a clinical diagnosis" in result.interpretation.lower()


@pytest.mark.parametrize(
    "answers,expected_score,expected_severity",
    [
        ([0] * 7, 0, "minimal"),
        ([1, 1, 1, 1, 0, 0, 0], 4, "minimal"),
        ([1, 1, 1, 1, 1, 0, 0], 5, "mild"),
        ([2, 2, 2, 2, 1, 0, 0], 9, "mild"),
        ([2, 2, 2, 2, 2, 0, 0], 10, "moderate"),
        ([2] * 7, 14, "moderate"),
        ([3, 3, 3, 3, 3, 0, 0], 15, "severe"),
        ([3] * 7, 21, "severe"),
    ],
)
def test_gad7_scoring_boundaries(answers, expected_score, expected_severity):
    result = score_assessment("gad7", answers)
    assert result.score == expected_score
    assert result.severity == expected_severity
    assert result.requires_support is False


def test_phq9_item_nine_safety_followup_independent_of_total_score():
    result = score_assessment("phq9", [0, 0, 0, 0, 0, 0, 0, 0, 1])
    assert result.score == 1
    assert result.severity == "minimal"
    assert result.item_nine_flagged is True
    assert result.requires_support is True
    assert any(r["category"] == "safety_support" for r in result.recommendations)


@pytest.mark.parametrize(
    "atype,bad_answers",
    [
        ("phq9", []),
        ("phq9", [0, 1, 2]),
        ("gad7", [0] * 9),
        ("phq9", [-1, 0, 0, 0, 0, 0, 0, 0, 0]),
        ("phq9", [4, 0, 0, 0, 0, 0, 0, 0, 0]),
        ("phq9", [1.5, 0, 0, 0, 0, 0, 0, 0, 0]),
        ("phq9", [True, 0, 0, 0, 0, 0, 0, 0, 0]),
        ("phq9", [False, 0, 0, 0, 0, 0, 0, 0, 0]),
        ("unknown_scale", [0, 1, 2]),
    ],
)
def test_invalid_assessment_submissions(atype, bad_answers):
    with pytest.raises(AssessmentValidationError):
        score_assessment(atype, bad_answers)


def test_assessment_agent_modes():
    # Scoring mode
    res = assessment_agent({"assessment_type": "gad7", "assessment_answers": [1, 1, 1, 1, 1, 0, 0]})
    assert res["agent_results"]["assessment"]["score"] == 5
    assert res["agent_results"]["assessment"]["severity"] == "mild"

    # Questionnaire request without answers
    q_res = assessment_agent({"message": "I would like to take the PHQ-9 screening"})
    assert q_res["agent_results"]["assessment"]["status"] == "questionnaire_ready"
    assert q_res["agent_results"]["assessment"]["assessment_type"] == "phq9"

    # Validation error handled gracefully
    err_res = assessment_agent({"assessment_type": "phq9", "assessment_answers": [1, 2]})
    assert err_res["agent_results"]["assessment"]["status"] == "validation_error"
