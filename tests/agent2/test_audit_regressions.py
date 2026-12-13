from agent2.criteria_parser import parse_trial_criteria
from agent2.evaluator import evaluate_criterion
from agent2.schemas import EvaluationStatus, PatientInfo, ScreeningStatus
from agent2.screening import screen_patient


def test_month_based_age_limits_are_not_treated_as_years():
    for text in ("Age 2 to 59 months", "Age 3 months to 15 years"):
        parsed = parse_trial_criteria([text], [])
        assert len(parsed.inclusion_criteria) == 1
        assert parsed.inclusion_criteria[0].category == "manual_review"

        result = screen_patient(PatientInfo(age=6), [text], [])
        assert result.evaluations[0].status is EvaluationStatus.UNKNOWN
        assert result.manual_review_required is True


def test_explicit_salbutamol_criterion_uses_patient_medication_list():
    parsed = parse_trial_criteria(["Patient must be taking salbutamol"], [])
    criterion = parsed.inclusion_criteria[0]
    result = evaluate_criterion(
        PatientInfo(age=30, medications=["salbutamol"], medication_history_complete=True),
        criterion,
    )
    assert criterion.category == "medication"
    assert criterion.parameter == "salbutamol"
    assert result.status is EvaluationStatus.MET


def test_exclusion_negation_matches_the_written_condition():
    criterion = parse_trial_criteria([], ["Not taking salbutamol"]).exclusion_criteria[0]
    assert criterion.category == "medication"
    assert criterion.operator == "not_contains"

    taking = evaluate_criterion(
        PatientInfo(age=30, medications=["salbutamol"], medication_history_complete=True),
        criterion,
    )
    not_taking = evaluate_criterion(
        PatientInfo(age=30, medications=[], medication_history_complete=True),
        criterion,
    )
    incomplete = evaluate_criterion(
        PatientInfo(age=30, medications=[], medication_history_complete=False),
        criterion,
    )

    assert taking.status is EvaluationStatus.NOT_MET
    assert not_taking.status is EvaluationStatus.MET
    assert incomplete.status is EvaluationStatus.UNKNOWN

    assert screen_patient(
        PatientInfo(age=30, medications=["salbutamol"], medication_history_complete=True),
        [], ["Not taking salbutamol"],
    ).status is ScreeningStatus.ELIGIBLE
    assert screen_patient(
        PatientInfo(age=30, medications=[], medication_history_complete=True),
        [], ["Not taking salbutamol"],
    ).status is ScreeningStatus.INELIGIBLE


def test_non_medication_use_of_language_stays_manual_review():
    texts = [
        "Neuromuscular or chest wall cause of hypercapnia",
        "Hearing or visual impairment limiting use of the application",
        "Hearing or visual impairment preventing use of phone reminders",
        "Taking part in another interventional trial",
    ]
    for text in texts:
        parsed = parse_trial_criteria([], [text]).exclusion_criteria
        assert len(parsed) == 1
        assert parsed[0].category == "manual_review"


def test_use_of_known_medication_is_supported_but_unknown_target_is_not():
    known = parse_trial_criteria([], ["Use of salbutamol"]).exclusion_criteria[0]
    unknown = parse_trial_criteria([], ["Use of the application"]).exclusion_criteria[0]
    assert known.category == "medication"
    assert known.parameter == "salbutamol"
    assert unknown.category == "manual_review"


def test_unclassified_medication_does_not_prove_absence_of_a_drug_class():
    criterion = parse_trial_criteria([], ["Taking corticosteroids"]).exclusion_criteria[0]
    result = evaluate_criterion(
        PatientInfo(age=30, medications=["salbutamol"], medication_history_complete=True),
        criterion,
    )
    assert result.status is EvaluationStatus.UNKNOWN
    assert "cannot be classified" in result.reason


def test_unrecognized_medication_names_do_not_prove_absence():
    known_target = parse_trial_criteria(["Taking salbutamol"], []).inclusion_criteria[0]
    unknown_patient_label = evaluate_criterion(
        PatientInfo(age=30, medications=["unmapped medication label"], medication_history_complete=True),
        known_target,
    )
    unknown_target = parse_trial_criteria(["Taking rivaroxaban"], []).inclusion_criteria[0]
    unsupported_target = evaluate_criterion(
        PatientInfo(age=30, medications=["prednisolone"], medication_history_complete=True),
        unknown_target,
    )
    assert unknown_patient_label.status is EvaluationStatus.UNKNOWN
    assert unsupported_target.status is EvaluationStatus.UNKNOWN
