from agent2.criteria_parser import parse_trial_criteria
from agent2.schemas import EvaluationStatus, PatientInfo, ScreeningStatus
from agent2.screening import screen_patient
from integration.criteria_mapper import map_trial_criteria
from conftest import trial_row


def test_diagnosis_duration_is_manual_review_not_lab():
    for text in (
        "Doctor-diagnosed asthma for at least 6 months",
        "Diagnosed with asthma for the past 6 months",
    ):
        criteria = parse_trial_criteria([text], []).inclusion_criteria
        assert len(criteria) == 1
        assert criteria[0].category == "manual_review"
        result = screen_patient(PatientInfo(age=42), [text], [])
        assert result.evaluations[0].status is EvaluationStatus.UNKNOWN
        assert result.manual_review_required is True


def test_inhaler_duration_is_manual_review_not_medication_or_lab():
    text = "Inhaler use for at least 3 months"
    criterion = parse_trial_criteria([text], []).inclusion_criteria[0]
    assert criterion.category == "manual_review"


def test_household_cooking_duration_is_manual_review_not_lab():
    text = "Primary household cook for at least 5 years"
    criterion = parse_trial_criteria([text], []).inclusion_criteria[0]
    assert criterion.category == "manual_review"


def test_numeric_blood_eosinophil_threshold_still_parses_as_lab():
    patient = PatientInfo(
        age=42,
        lab_values={"blood eosinophils": 350},
        lab_units={"blood eosinophils": "cells/uL"},
    )
    result = screen_patient(patient, ["Blood eosinophils above 300 cells/uL"], [])
    assert result.evaluations[0].status is EvaluationStatus.MET
    assert result.evaluations[0].required_value == "> 300.0 cells/ul"


def test_numeric_vitamin_d_threshold_still_parses_as_lab():
    patient = PatientInfo(
        age=42,
        lab_values={"vitamin d": 15},
        lab_units={"vitamin d": "ng/mL"},
    )
    result = screen_patient(patient, ["Vitamin D below 20 ng/mL"], [])
    assert result.evaluations[0].status is EvaluationStatus.MET


def test_mapper_returns_no_fake_criterion_for_missing_source_fields(load):
    repo = load(trials=[trial_row(inclusion_criteria="", exclusion_criteria="")])
    inclusion, exclusion = map_trial_criteria(repo.get("SYN-TR-901"))
    assert inclusion == [""]
    assert exclusion == [""]


def test_missing_inclusion_criteria_is_reported_without_fake_trial_criterion():
    result = screen_patient(PatientInfo(age=30), [""], ["Age at least 100 years"])
    assert result.status is ScreeningStatus.NEEDS_MORE_INFORMATION
    assert result.manual_review_required is True
    assert result.manual_review_criteria == []
    assert any("Inclusion criteria are unavailable" in item for item in result.missing_information)
    assert any(item.criterion_id == "INC_MISSING_CRITERIA" for item in result.evaluations)


def test_missing_exclusion_criteria_is_reported_without_fake_trial_criterion():
    result = screen_patient(PatientInfo(age=30), ["Age at least 18 years"], [""])
    assert result.status is ScreeningStatus.NEEDS_MORE_INFORMATION
    assert result.manual_review_required is True
    assert result.manual_review_criteria == []
    assert any("Exclusion criteria are unavailable" in item for item in result.missing_information)


def test_both_missing_criteria_are_kept_unknown_and_require_review():
    result = screen_patient(PatientInfo(age=30), [""], [""])
    assert result.status is ScreeningStatus.NEEDS_MORE_INFORMATION
    assert result.manual_review_required is True
    assert len(result.evaluations) == 2
    assert all(item.status is EvaluationStatus.UNKNOWN for item in result.evaluations)


def test_empty_not_specified_and_system_placeholder_are_not_trial_criteria():
    for marker in ("", "Not Specified", "Eligibility criteria are unavailable in this record; manual review is required."):
        result = screen_patient(PatientInfo(age=30), [marker], [marker])
        assert result.status is ScreeningStatus.NEEDS_MORE_INFORMATION
        assert result.manual_review_required is True
        assert result.manual_review_criteria == []
        assert len(result.evaluations) == 2


def test_genuine_criteria_with_similar_words_are_not_marked_as_missing():
    text = "Eligibility criteria are unavailable unless diagnosis is confirmed by a physician"
    parsed = parse_trial_criteria([text], []).inclusion_criteria
    assert len(parsed) == 1
    assert parsed[0].category == "manual_review"

