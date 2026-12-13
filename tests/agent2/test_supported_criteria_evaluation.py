import pytest

from agent2.schemas import EvaluationStatus, PatientInfo, ScreeningStatus
from agent2.screening import screen_patient


def screen(patient, inclusion, exclusion=None):
    return screen_patient(patient, inclusion, exclusion or [])


def test_sex_restriction_matches_mismatch_and_missing_value():
    female_trial = ["Female participants only"]
    assert screen(PatientInfo(age=34, sex="F"), female_trial).evaluations[0].status is EvaluationStatus.MET
    assert screen(PatientInfo(age=34, sex="Male"), female_trial).evaluations[0].status is EvaluationStatus.NOT_MET

    missing = screen(PatientInfo(age=34), female_trial)
    assert missing.evaluations[0].status is EvaluationStatus.UNKNOWN
    assert missing.manual_review_required is True
    assert missing.missing_information


def test_age_range_inside_outside_and_missing_age():
    within = screen(PatientInfo(age=45), ["Age between 18 and 65 years"])
    assert all(item.status is EvaluationStatus.MET for item in within.evaluations)

    outside = screen(PatientInfo(age=70), ["Age 18-65 years"])
    assert outside.status is ScreeningStatus.INELIGIBLE
    assert any(item.status is EvaluationStatus.NOT_MET for item in outside.evaluations)

    missing = screen(PatientInfo(), ["Age at least 18 years"])
    assert missing.evaluations[0].status is EvaluationStatus.UNKNOWN
    assert missing.manual_review_required is True


def test_adults_only_is_not_given_an_invented_cutoff():
    result = screen(PatientInfo(age=30), ["Adults only"])
    assert result.evaluations[0].status is EvaluationStatus.UNKNOWN
    assert result.manual_review_required is True


def test_literal_diagnosis_match_and_nonmatch_remains_unknown():
    matching = screen(PatientInfo(age=30, diagnosis="ASTHMA"), ["Diagnosed with asthma"])
    assert matching.evaluations[0].status is EvaluationStatus.MET

    different = screen(PatientInfo(age=30, diagnosis="COPD"), ["Diagnosed with asthma"])
    assert different.evaluations[0].status is EvaluationStatus.UNKNOWN
    assert different.manual_review_required is True

    missing = screen(PatientInfo(age=30), ["Diagnosed with asthma"])
    assert missing.evaluations[0].status is EvaluationStatus.UNKNOWN


def test_medication_present_or_absence_with_incomplete_history():
    present = screen(
        PatientInfo(age=30, medications=["Prednisolone"], medication_history_complete=False),
        ["Patient must be taking prednisolone"],
    )
    assert present.evaluations[0].status is EvaluationStatus.MET

    incomplete = screen(
        PatientInfo(age=30, medications=[], medication_history_complete=False),
        ["Patient must not be taking prednisolone"],
    )
    assert incomplete.evaluations[0].status is EvaluationStatus.UNKNOWN
    assert incomplete.manual_review_required is True


@pytest.mark.parametrize(
    "value, expected",
    [(13, EvaluationStatus.MET), (10, EvaluationStatus.NOT_MET), (12, EvaluationStatus.MET)],
)
def test_lab_threshold_above_below_and_equal(value, expected):
    patient = PatientInfo(age=30, lab_values={"hemoglobin": value}, lab_units={"hemoglobin": "g/dL"})
    result = screen(patient, ["Hemoglobin must be at least 12 g/dL"])
    assert result.evaluations[0].status is expected


def test_lab_missing_values_and_unknown_or_incompatible_units_remain_unknown():
    criterion = ["Hemoglobin >= 12 g/dL"]
    missing = screen(PatientInfo(age=30), criterion)
    assert missing.evaluations[0].status is EvaluationStatus.UNKNOWN

    incompatible = screen(
        PatientInfo(age=30, lab_values={"hemoglobin": 13}, lab_units={"hemoglobin": "mmol/L"}),
        criterion,
    )
    assert incompatible.evaluations[0].status is EvaluationStatus.UNKNOWN

    unspecified_unit = screen(
        PatientInfo(age=30, lab_values={"hemoglobin": 13}), criterion
    )
    assert unspecified_unit.evaluations[0].status is EvaluationStatus.UNKNOWN

    unknown_unit = screen(
        PatientInfo(age=30, lab_values={"hemoglobin": 13}, lab_units={"hemoglobin": "widgets"}),
        criterion,
    )
    assert unknown_unit.evaluations[0].status is EvaluationStatus.UNKNOWN


def test_ambiguous_conditions_stay_unknown_and_manual_review():
    result = screen(
        PatientInfo(age=30, diagnosis="Asthma"),
        ["No history of severe disease", "Spirometry required", "Adults only"],
    )
    assert all(item.status is EvaluationStatus.UNKNOWN for item in result.evaluations)
    assert result.manual_review_required is True
    assert len(result.manual_review_criteria) == 3


def test_multiple_criteria_and_unresolved_rule_prevent_eligible_status():
    result = screen(
        PatientInfo(age=30, sex="Female"),
        ["Age 18 to 65 years; Female participants only; Diagnosed with asthma"],
        ["Patient taking prednisolone"],
    )
    assert result.status is ScreeningStatus.NEEDS_MORE_INFORMATION
    assert any(item.status is EvaluationStatus.UNKNOWN for item in result.evaluations)
    assert result.manual_review_required is True
    assert result.missing_information


def test_missing_trial_criteria_from_mapper_remain_unknown(load):
    from integration.criteria_mapper import map_trial_criteria
    from conftest import trial_row

    repo = load(trials=[trial_row(inclusion_criteria="", exclusion_criteria="")])
    trial = repo.get("SYN-TR-901")
    inclusion, exclusion = map_trial_criteria(trial)
    result = screen(PatientInfo(age=30), inclusion, exclusion)
    assert result.status is ScreeningStatus.NEEDS_MORE_INFORMATION
    assert result.manual_review_required is True
    assert all(item.status is EvaluationStatus.UNKNOWN for item in result.evaluations)


def test_no_unresolved_criteria_can_be_reported_eligible():
    result = screen(PatientInfo(age=30), ["Age at least 18 years", "Female participants only"])
    assert result.status is ScreeningStatus.NEEDS_MORE_INFORMATION
    assert result.evaluations[-1].status is EvaluationStatus.UNKNOWN
