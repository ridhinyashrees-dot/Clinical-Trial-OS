import pytest
from pydantic import ValidationError

from agent2.criteria_parser import parse_trial_criteria
from agent2.evaluator import evaluate_criterion
from agent2.rules.age import evaluate_age
from agent2.rules.lab_values import evaluate_lab_value
from agent2.schemas import (
    EvaluationStatus, PatientInfo, ScreeningStatus, TrialCriterion,
)
from agent2.screening import screen_patient


@pytest.mark.parametrize("age", [0, 121, "not-an-age", 30.5])
def test_patient_schema_rejects_invalid_ages(age):
    with pytest.raises(ValidationError):
        PatientInfo(age=age)


def test_patient_optional_fields_are_not_fabricated():
    patient = PatientInfo()
    assert patient.sex is None and patient.diagnosis is None
    assert patient.age is None and patient.medications == []
    assert patient.lab_values == {} and patient.medication_history_complete is None


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_patient_schema_rejects_nonfinite_laboratory_values(value):
    with pytest.raises(ValidationError):
        PatientInfo(lab_values={"hemoglobin": value})


def test_parser_accepts_simple_gender_diagnosis_and_lab_criteria():
    parsed = parse_trial_criteria(
        ["Female participants only", "Diagnosed with asthma", "Hemoglobin at least 12 g/dL"], []
    ).inclusion_criteria
    assert [item.category for item in parsed] == ["sex", "diagnosis", "lab"]
    assert parsed[0].parameter == "female"
    assert parsed[1].parameter == "asthma"
    assert parsed[2].operator == ">=" and parsed[2].unit == "g/dl"


@pytest.mark.parametrize("text", [
    "Age at least 18 years and female participants only",
    "Age 18 years or female participants only",
    "Age 18 to 65 and female only",
    "Age > 18 and age < 65",
    "Age at least 18 years or diagnosed with asthma",
])
def test_parser_keeps_ambiguous_and_or_clauses_for_manual_review(text):
    parsed = parse_trial_criteria([text], []).inclusion_criteria
    assert len(parsed) == 1
    assert parsed[0].category == "manual_review"


def test_standard_between_age_and_is_still_parsed():
    parsed = parse_trial_criteria(["Age between 18 and 65 years"], []).inclusion_criteria
    assert [item.value for item in parsed] == [18, 65]


@pytest.mark.parametrize("age,operator,threshold,expected", [
    (18, ">=", 18, EvaluationStatus.MET),
    (65, "<=", 65, EvaluationStatus.MET),
    (17, ">=", 18, EvaluationStatus.NOT_MET),
    (66, "<=", 65, EvaluationStatus.NOT_MET),
])
def test_age_evaluation_boundaries(age, operator, threshold, expected):
    criterion = TrialCriterion(criterion_id="AGE", description="age", category="age",
                               parameter="age", operator=operator, value=threshold)
    assert evaluate_age(age, criterion).status is expected


def test_missing_age_is_unknown():
    criterion = TrialCriterion(criterion_id="AGE", description="age", category="age",
                               parameter="age", operator=">=", value=18)
    assert evaluate_age(None, criterion).status is EvaluationStatus.UNKNOWN


def test_nonfinite_or_incompatible_lab_result_is_unknown():
    criterion = TrialCriterion(criterion_id="LAB", description="hemoglobin", category="lab",
                               parameter="hemoglobin", operator=">=", value=12, unit="g/dl")
    nan_result = evaluate_lab_value({"hemoglobin": float("nan")}, criterion, {"hemoglobin": "g/dl"})
    mismatch = evaluate_lab_value({"hemoglobin": 12}, criterion, {"hemoglobin": "mmol/l"})
    assert nan_result.status is EvaluationStatus.UNKNOWN
    assert nan_result.manual_review_required
    assert mismatch.status is EvaluationStatus.UNKNOWN


def test_unentered_condition_is_not_interpreted_as_absent():
    criterion = TrialCriterion(criterion_id="DX", description="diagnosed with asthma",
                               category="diagnosis", parameter="asthma", operator="equals")
    result = evaluate_criterion(PatientInfo(diagnosis="COPD"), criterion)
    assert result.status is EvaluationStatus.UNKNOWN


def test_contradictory_inclusion_criteria_cannot_produce_eligible():
    result = screen_patient(PatientInfo(age=30), ["Age >= 65 years; Age <= 18 years"], [])
    assert result.status is ScreeningStatus.INELIGIBLE
    assert any(item.status is EvaluationStatus.NOT_MET for item in result.evaluations)


def test_missing_criteria_remain_unknown_and_report_manual_review():
    result = screen_patient(PatientInfo(), ["Not Specified"], [])
    assert result.status is ScreeningStatus.NEEDS_MORE_INFORMATION
    assert result.evaluations[0].status is EvaluationStatus.UNKNOWN
    assert result.missing_information
    assert result.manual_review_required
