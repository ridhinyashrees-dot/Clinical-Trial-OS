import pytest

from agent2.evaluator import evaluate_trial
from agent2.criteria_parser import parse_trial_criteria
from agent2.report_formatter import format_screening_report
from agent2.schemas import (
    CriterionEvaluation, EvaluationStatus, PatientInfo, ScreeningResult,
    ScreeningStatus,
)
from agent2.screening import screen_patient


@pytest.mark.parametrize("patient,inclusion", [
    (PatientInfo(), ["Age at least 18 years"]),
    (PatientInfo(), ["Hemoglobin >= 12 g/dl"]),
    (PatientInfo(medications=["aspirin"], medication_history_complete=True),
     ["Must be taking aspirin"]),
    (PatientInfo(), ["Spirometry required"]),
])
def test_each_unresolved_criterion_marks_item_and_aggregate_for_review(patient, inclusion):
    result = screen_patient(patient, inclusion, [])
    assert len(result.evaluations) == 1
    evaluation = result.evaluations[0]
    assert evaluation.status is EvaluationStatus.UNKNOWN
    assert evaluation.manual_review_required is True
    assert result.manual_review_required is True
    assert evaluation.criterion_id in {c.criterion_id for c in result.manual_review_criteria}

    report = format_screening_report(result)
    assert report["manual_review_required"] is True
    assert report["criteria_unknown"][0]["manual_review_required"] is True


def test_evaluate_trial_sets_aggregate_review_for_unknown_without_screen_wrapper():
    # Re-evaluate the parsed criteria through the lower-level aggregate API.
    criteria = parse_trial_criteria(["Age at least 18 years"], [])
    result = evaluate_trial(PatientInfo(), criteria)
    assert result.status is ScreeningStatus.NEEDS_MORE_INFORMATION
    assert result.evaluations[0].manual_review_required is True
    assert result.manual_review_required is True
    assert result.manual_review_criteria


def test_screening_result_schema_cannot_hide_unknown_manual_review():
    result = ScreeningResult(
        status=ScreeningStatus.NEEDS_MORE_INFORMATION,
        evaluations=[CriterionEvaluation(
            criterion_id="MISSING", description="missing data",
            status=EvaluationStatus.UNKNOWN, reason="missing",
        )],
        summary="more information required",
    )
    assert result.evaluations[0].manual_review_required is True
    assert result.manual_review_required is True
    assert format_screening_report(result)["manual_review_required"] is True


def test_mixed_determinate_and_unknown_results_preserve_each_review_flag():
    result = screen_patient(
        PatientInfo(age=30),
        ["Age >= 18 years; Age <= 20 years; Spirometry required"],
        [],
    )
    assert [item.status for item in result.evaluations] == [
        EvaluationStatus.MET, EvaluationStatus.NOT_MET, EvaluationStatus.UNKNOWN,
    ]
    assert [item.manual_review_required for item in result.evaluations] == [False, False, True]
    assert result.status is ScreeningStatus.INELIGIBLE
    assert result.manual_review_required is True
    assert len(result.manual_review_criteria) == 1
    assert result.manual_review_criteria[0].criterion_id == result.evaluations[2].criterion_id
    formatted = format_screening_report(result)
    assert formatted["criteria_met"][0]["manual_review_required"] is False
    assert formatted["criteria_not_met"][0]["manual_review_required"] is False
    assert formatted["criteria_unknown"][0]["manual_review_required"] is True
    assert formatted["manual_review_required"] is True
