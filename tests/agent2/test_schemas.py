
from agent2.schemas import (
    PatientInfo,
    TrialCriterion,
    TrialCriteria,
    EvaluationStatus,
    CriterionEvaluation,
    ScreeningStatus,
    ScreeningResult,
)


def test_patient_info():
    patient = PatientInfo(
        age=45,
        sex="Male",
        diagnosis="Asthma",
        medications=["Inhaler"],
        lab_values={"hemoglobin": 14.5},
    )

    assert patient.age == 45
    assert patient.diagnosis == "Asthma"


def test_trial_criteria():
    criterion = TrialCriterion(
        criterion_id="INC001",
        description="Age between 18 and 65",
        category="age",
        parameter="age",
        operator="between",
        value=65,
    )

    criteria = TrialCriteria(
        inclusion_criteria=[criterion]
    )

    assert len(criteria.inclusion_criteria) == 1


def test_criterion_evaluation():
    evaluation = CriterionEvaluation(
        criterion_id="INC001",
        description="Age requirement",
        status=EvaluationStatus.MET,
        reason="Patient satisfies the age requirement",
    )

    assert evaluation.status == EvaluationStatus.MET


def test_screening_result():
    result = ScreeningResult(
        patient_id="P001",
        status=ScreeningStatus.ELIGIBLE,
        evaluations=[],
        missing_information=[],
        summary="All evaluated criteria were satisfied.",
    )

    assert result.status == ScreeningStatus.ELIGIBLE
