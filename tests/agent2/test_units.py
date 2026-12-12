
from agent2.rules.lab_values import evaluate_lab_value
from agent2.schemas import (
    TrialCriterion,
    EvaluationStatus,
)


def create_lab_criterion():
    return TrialCriterion(
        criterion_id="LAB001",
        description="Hemoglobin must be at least 12 g/dL",
        category="lab",
        parameter="hemoglobin",
        operator=">=",
        value=12,
        unit="g/dL",
    )


def test_lab_value_met():
    result = evaluate_lab_value(
        {"hemoglobin": 13},
        create_lab_criterion(),
        {"hemoglobin": "g/dL"}
    )

    assert result.status == EvaluationStatus.MET


def test_lab_value_not_met():
    result = evaluate_lab_value(
        {"hemoglobin": 10},
        create_lab_criterion(),
        {"hemoglobin": "g/dL"}
    )

    assert result.status == EvaluationStatus.NOT_MET


def test_missing_lab_value():
    result = evaluate_lab_value(
        {},
        create_lab_criterion()
    )

    assert result.status == EvaluationStatus.UNKNOWN


def test_missing_lab_data():
    result = evaluate_lab_value(
        None,
        create_lab_criterion()
    )

    assert result.status == EvaluationStatus.UNKNOWN


def test_lab_value_boundary():
    result = evaluate_lab_value(
        {"hemoglobin": 12},
        create_lab_criterion(),
        {"hemoglobin": "g/dL"}
    )

    assert result.status == EvaluationStatus.MET


def test_unsupported_lab_operator():
    criterion = create_lab_criterion()
    criterion.operator = "!="

    result = evaluate_lab_value(
        {"hemoglobin": 13},
        criterion,
        {"hemoglobin": "g/dL"}
    )

    assert result.status == EvaluationStatus.UNKNOWN

def test_lab_unit_mismatch():
    result = evaluate_lab_value(
        {"hemoglobin": 13},
        create_lab_criterion(),
        {"hemoglobin": "mmol/L"}
    )

    assert result.status == EvaluationStatus.UNKNOWN


def test_missing_patient_lab_unit():
    result = evaluate_lab_value(
        {"hemoglobin": 13},
        create_lab_criterion(),
        {}
    )

    assert result.status == EvaluationStatus.UNKNOWN
