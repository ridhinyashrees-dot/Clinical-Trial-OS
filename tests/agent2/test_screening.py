from agent2.screening import screen_patient
from agent2.evaluator import evaluate_trial
from agent2.schemas import (
    PatientInfo,
    TrialCriterion,
    TrialCriteria,
    ScreeningStatus,
)


def create_age_criterion():
    return TrialCriterion(
        criterion_id="AGE001",
        description="Patient must be at least 18 years old",
        category="age",
        parameter="age",
        operator=">=",
        value=18,
    )


def test_patient_eligible():
    patient = PatientInfo(
        patient_id="P001",
        age=30,
    )

    criteria = TrialCriteria(
        inclusion_criteria=[create_age_criterion()],
        exclusion_criteria=[],
    )

    result = evaluate_trial(patient, criteria)

    assert result.status == ScreeningStatus.ELIGIBLE
    assert len(result.evaluations) == 1


def test_patient_ineligible_age():
    patient = PatientInfo(
        patient_id="P002",
        age=16,
    )

    criteria = TrialCriteria(
        inclusion_criteria=[create_age_criterion()],
        exclusion_criteria=[],
    )

    result = evaluate_trial(patient, criteria)

    assert result.status == ScreeningStatus.INELIGIBLE


def test_patient_needs_more_information():
    patient = PatientInfo(
        patient_id="P003",
        age=30,
        lab_values={},
    )

    lab_criterion = TrialCriterion(
        criterion_id="LAB001",
        description="Hemoglobin must be at least 12 g/dL",
        category="lab",
        parameter="hemoglobin",
        operator=">=",
        value=12,
        unit="g/dL",
    )

    criteria = TrialCriteria(
        inclusion_criteria=[lab_criterion],
        exclusion_criteria=[],
    )

    result = evaluate_trial(patient, criteria)

    assert result.status == ScreeningStatus.NEEDS_MORE_INFORMATION
    assert len(result.missing_information) == 1


def test_exclusion_criterion_met():
    patient = PatientInfo(
        patient_id="P004",
        age=30,
        medications=["prednisolone"],
        medication_history_complete=True,
    )

    exclusion_criterion = TrialCriterion(
        criterion_id="MED001",
        description="Patient must not be taking prednisolone",
        category="medication",
        parameter="prednisolone",
        operator="contains",
    )

    criteria = TrialCriteria(
        inclusion_criteria=[create_age_criterion()],
        exclusion_criteria=[exclusion_criterion],
    )

    result = evaluate_trial(patient, criteria)

    assert result.status == ScreeningStatus.INELIGIBLE


def test_screen_patient_workflow_eligible():
    patient = PatientInfo(
        patient_id="P005",
        age=30,
    )

    result = screen_patient(
        patient=patient,
        inclusion_texts=["Age between 18 and 65 years"],
        exclusion_texts=[],
    )

    assert result.status == ScreeningStatus.ELIGIBLE


def test_screen_patient_workflow_ineligible():
    patient = PatientInfo(
        patient_id="P006",
        age=70,
    )

    result = screen_patient(
        patient=patient,
        inclusion_texts=["Age between 18 and 65 years"],
        exclusion_texts=[],
    )

    assert result.status == ScreeningStatus.INELIGIBLE


def test_screen_patient_workflow_manual_review():
    patient = PatientInfo(
        patient_id="P007",
        age=35,
    )

    result = screen_patient(
        patient=patient,
        inclusion_texts=[
            "Patient must have no history of cancer"
        ],
        exclusion_texts=[],
    )

    assert result.status == ScreeningStatus.NEEDS_MORE_INFORMATION
    assert len(result.missing_information) > 0

  
def test_screening_identifies_manual_review():
    patient = PatientInfo(
        patient_id="P008",
        age=35,
    )

    result = screen_patient(
        patient=patient,
        inclusion_texts=[
            "Patient must have no history of cancer"
        ],
        exclusion_texts=[],
    )

    assert result.manual_review_required is True
    assert len(result.manual_review_criteria) == 1
    assert result.status == ScreeningStatus.NEEDS_MORE_INFORMATION
  


