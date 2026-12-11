"""PHQ-9 and GAD-7 psychological screening questionnaires and scoring engine.

Note: These instruments are screening tools, not diagnostic instruments.
Results must never be presented as confirmed clinical diagnoses.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


ANSWER_OPTIONS: list[dict[str, Any]] = [
    {"value": 0, "label": "Not at all"},
    {"value": 1, "label": "Several days"},
    {"value": 2, "label": "More than half the days"},
    {"value": 3, "label": "Nearly every day"},
]

PHQ9_QUESTIONS: list[dict[str, Any]] = [
    {"id": 1, "text": "Little interest or pleasure in doing things"},
    {"id": 2, "text": "Feeling down, depressed, or hopeless"},
    {"id": 3, "text": "Trouble falling or staying asleep, or sleeping too much"},
    {"id": 4, "text": "Feeling tired or having little energy"},
    {"id": 5, "text": "Poor appetite or overeating"},
    {
        "id": 6,
        "text": "Feeling bad about yourself — or that you are a failure or have let yourself or your family down",
    },
    {
        "id": 7,
        "text": "Trouble concentrating on things, such as reading the newspaper or watching television",
    },
    {
        "id": 8,
        "text": "Moving or speaking so slowly that other people could have noticed? Or the opposite — being so fidgety or restless that you have been moving around a lot more than usual",
    },
    {
        "id": 9,
        "text": "Thoughts that you would be better off dead, or of hurting yourself in some way",
    },
]

GAD7_QUESTIONS: list[dict[str, Any]] = [
    {"id": 1, "text": "Feeling nervous, anxious, or on edge"},
    {"id": 2, "text": "Not being able to stop or control worrying"},
    {"id": 3, "text": "Worrying too much about different things"},
    {"id": 4, "text": "Trouble relaxing"},
    {"id": 5, "text": "Being so restless that it is hard to sit still"},
    {"id": 6, "text": "Becoming easily annoyed or irritable"},
    {"id": 7, "text": "Feeling afraid, as if something awful might happen"},
]

ASSESSMENT_DEFINITIONS: dict[str, dict[str, Any]] = {
    "phq9": {
        "assessment_type": "phq9",
        "title": "PHQ-9",
        "full_name": "Patient Health Questionnaire-9",
        "description": (
            "A 9-item self-report screening questionnaire for depressive symptoms "
            "over the past two weeks. This is a screening tool, not a clinical diagnosis."
        ),
        "reporting_period": "Past two weeks",
        "question_count": 9,
        "questions": PHQ9_QUESTIONS,
        "answer_options": ANSWER_OPTIONS,
        "source": {
            "name": "Patient Health Questionnaire-9 (PHQ-9)",
            "authors": "Kroenke K, Spitzer RL, Williams JB",
            "year": 2001,
            "reference": "Journal of General Internal Medicine, 16(9), 606-613",
            "attribution": "Developed by Drs. Robert L. Spitzer, Janet B.W. Williams, Kurt Kroenke and colleagues.",
        },
    },
    "gad7": {
        "assessment_type": "gad7",
        "title": "GAD-7",
        "full_name": "Generalized Anxiety Disorder-7",
        "description": (
            "A 7-item self-report screening questionnaire for anxiety symptoms "
            "over the past two weeks. This is a screening tool, not a clinical diagnosis."
        ),
        "reporting_period": "Past two weeks",
        "question_count": 7,
        "questions": GAD7_QUESTIONS,
        "answer_options": ANSWER_OPTIONS,
        "source": {
            "name": "Generalized Anxiety Disorder 7-item (GAD-7) scale",
            "authors": "Spitzer RL, Kroenke K, Williams JB, Lowe B",
            "year": 2006,
            "reference": "Archives of Internal Medicine, 166(10), 1092-1097",
            "attribution": "Developed by Drs. Robert L. Spitzer, Kurt Kroenke, Janet B.W. Williams, and Bernd Lowe.",
        },
    },
}


class AssessmentValidationError(ValueError):
    """Raised when an assessment type or submitted answers are invalid."""


@dataclass(frozen=True)
class AssessmentScoreResult:
    """Structured result from scoring a PHQ-9 or GAD-7 submission."""

    assessment_type: str
    score: int
    severity: str
    interpretation: str
    requires_support: bool
    item_nine_flagged: bool = False
    recommendations: list[dict[str, Any]] = field(default_factory=list)
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "assessment_type": self.assessment_type,
            "score": self.score,
            "severity": self.severity,
            "interpretation": self.interpretation,
            "requires_support": self.requires_support,
            "item_nine_flagged": self.item_nine_flagged,
            "recommendations": list(self.recommendations),
            "timestamp": self.timestamp,
        }


def list_assessments() -> list[dict[str, Any]]:
    """Return summary metadata for all supported screening questionnaires."""
    return [
        {
            "assessment_type": item["assessment_type"],
            "title": item["title"],
            "full_name": item["full_name"],
            "description": item["description"],
            "reporting_period": item["reporting_period"],
            "question_count": item["question_count"],
            "source": item["source"],
        }
        for item in ASSESSMENT_DEFINITIONS.values()
    ]


def get_assessment_definition(assessment_type: str) -> dict[str, Any]:
    """Return the full structured definition for a supported assessment type."""
    normalized = (assessment_type or "").strip().lower()
    if normalized not in ASSESSMENT_DEFINITIONS:
        raise AssessmentValidationError(
            f"Unsupported assessment type '{assessment_type}'. Supported types: phq9, gad7."
        )
    definition = ASSESSMENT_DEFINITIONS[normalized]
    return {
        "assessment_type": definition["assessment_type"],
        "title": definition["title"],
        "description": definition["description"],
        "reporting_period": definition["reporting_period"],
        "questions": [dict(q) for q in definition["questions"]],
        "answer_options": [dict(opt) for opt in definition["answer_options"]],
        "source": dict(definition["source"]),
    }


def validate_answers(assessment_type: str, answers: Any) -> list[int]:
    """Validate submitted answers strictly (rejects bools, floats, out-of-range, wrong length)."""
    normalized = (assessment_type or "").strip().lower()
    if normalized not in ASSESSMENT_DEFINITIONS:
        raise AssessmentValidationError(
            f"Unsupported assessment type '{assessment_type}'. Supported types: phq9, gad7."
        )

    expected_count = ASSESSMENT_DEFINITIONS[normalized]["question_count"]
    if not isinstance(answers, list):
        raise AssessmentValidationError("Answers must be submitted as a list of integers.")

    if len(answers) != expected_count:
        raise AssessmentValidationError(
            f"{normalized.upper()} requires exactly {expected_count} answers, got {len(answers)}."
        )

    validated: list[int] = []
    for idx, value in enumerate(answers, start=1):
        # Reject booleans explicitly because bool is a subclass of int in Python.
        if isinstance(value, bool) or not isinstance(value, int):
            raise AssessmentValidationError(
                f"Answer {idx} must be an integer between 0 and 3."
            )
        if value < 0 or value > 3:
            raise AssessmentValidationError(
                f"Answer {idx} ({value}) is out of range; each answer must be between 0 and 3."
            )
        validated.append(value)

    return validated


def _phq9_severity(score: int) -> str:
    if score <= 4:
        return "minimal"
    if score <= 9:
        return "mild"
    if score <= 14:
        return "moderate"
    if score <= 19:
        return "moderately_severe"
    return "severe"


def _gad7_severity(score: int) -> str:
    if score <= 4:
        return "minimal"
    if score <= 9:
        return "mild"
    if score <= 14:
        return "moderate"
    return "severe"


def _build_assessment_recommendations(
    assessment_type: str,
    severity: str,
    requires_support: bool,
) -> list[dict[str, Any]]:
    recommendations: list[dict[str, Any]] = []

    if requires_support:
        recommendations.append(
            {
                "id": "safety-followup-support",
                "title": "Connect with a trusted person or support resource",
                "description": (
                    "Because item 9 indicated thoughts of self-harm or being better off dead, "
                    "please consider reaching out to a trusted person, a qualified healthcare "
                    "professional, or a verified crisis support line."
                ),
                "category": "safety_support",
                "duration_minutes": 5,
                "reason": "Triggered by a non-zero response on PHQ-9 item 9.",
            }
        )

    if severity in {"minimal", "mild"}:
        recommendations.append(
            {
                "id": f"{assessment_type}-mindful-checkin",
                "title": "Daily mood and routine reflection",
                "description": "Continue gentle self-monitoring, regular sleep, and short grounding or breathing breaks.",
                "category": "mindfulness",
                "duration_minutes": 5,
                "reason": f"General wellness support for {severity} screening range.",
            }
        )
    else:
        recommendations.append(
            {
                "id": f"{assessment_type}-professional-consultation",
                "title": "Consider speaking with a qualified professional",
                "description": (
                    "Higher screening scores can be a helpful prompt to discuss how you have been "
                    "feeling with a licensed healthcare or mental health professional."
                ),
                "category": "professional_support",
                "duration_minutes": 10,
                "reason": f"Screening score falls in the {severity.replace('_', ' ')} range.",
            }
        )
        recommendations.append(
            {
                "id": f"{assessment_type}-paced-breathing",
                "title": "Guided paced breathing",
                "description": "A short, structured breathing exercise to help settle physical tension.",
                "category": "breathing",
                "duration_minutes": 5,
                "reason": "Supportive self-care exercise while exploring next steps.",
            }
        )

    return recommendations


def score_phq9(answers: list[int]) -> AssessmentScoreResult:
    """Score a validated PHQ-9 submission."""
    validated = validate_answers("phq9", answers)
    total = sum(validated)
    severity = _phq9_severity(total)
    item_nine_value = validated[8]
    item_nine_flagged = item_nine_value > 0

    severity_descriptions = {
        "minimal": "Your PHQ-9 screening score is in the minimal range (0-4).",
        "mild": "Your PHQ-9 screening score is in the mild range (5-9).",
        "moderate": "Your PHQ-9 screening score is in the moderate range (10-14).",
        "moderately_severe": "Your PHQ-9 screening score is in the moderately severe range (15-19).",
        "severe": "Your PHQ-9 screening score is in the severe range (20-27).",
    }

    interpretation = (
        f"{severity_descriptions[severity]} "
        "This result reflects self-reported symptoms over the past two weeks and is not a clinical diagnosis."
    )
    if item_nine_flagged:
        interpretation += (
            " You also indicated having thoughts of being better off dead or hurting yourself on item 9. "
            "Regardless of your total score, supportive follow-up with a trusted person or qualified "
            "professional is strongly encouraged."
        )

    return AssessmentScoreResult(
        assessment_type="phq9",
        score=total,
        severity=severity,
        interpretation=interpretation,
        requires_support=item_nine_flagged,
        item_nine_flagged=item_nine_flagged,
        recommendations=_build_assessment_recommendations(
            "phq9", severity, item_nine_flagged
        ),
    )


def score_gad7(answers: list[int]) -> AssessmentScoreResult:
    """Score a validated GAD-7 submission."""
    validated = validate_answers("gad7", answers)
    total = sum(validated)
    severity = _gad7_severity(total)

    severity_descriptions = {
        "minimal": "Your GAD-7 screening score is in the minimal range (0-4).",
        "mild": "Your GAD-7 screening score is in the mild range (5-9).",
        "moderate": "Your GAD-7 screening score is in the moderate range (10-14).",
        "severe": "Your GAD-7 screening score is in the severe range (15-21).",
    }

    interpretation = (
        f"{severity_descriptions[severity]} "
        "This result reflects self-reported anxiety symptoms over the past two weeks and is not a clinical diagnosis."
    )

    return AssessmentScoreResult(
        assessment_type="gad7",
        score=total,
        severity=severity,
        interpretation=interpretation,
        requires_support=False,
        item_nine_flagged=False,
        recommendations=_build_assessment_recommendations("gad7", severity, False),
    )


def score_assessment(assessment_type: str, answers: Any) -> AssessmentScoreResult:
    """Validate and score a supported psychological screening questionnaire."""
    normalized = (assessment_type or "").strip().lower()
    if normalized == "phq9":
        return score_phq9(answers)
    if normalized == "gad7":
        return score_gad7(answers)
    raise AssessmentValidationError(
        f"Unsupported assessment type '{assessment_type}'. Supported types: phq9, gad7."
    )
