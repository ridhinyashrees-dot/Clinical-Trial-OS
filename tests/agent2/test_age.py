
from agent2.rules.age import evaluate_age
from agent2.schemas import (
    TrialCriterion,
    EvaluationStatus,
)


def create_age_criterion(operator, value):
    return TrialCriterion(
        criterion_id="AGE001",
        description="Patient age requirement",
        category="age",
        parameter="age",
        operator=operator,
        value=value,
        unit="years",
    )


def test_age_requirement_met():
    criterion = create_age_criterion(">=", 18)

    result = evaluate_age(45, criterion)

    assert result.status == EvaluationStatus.MET


def test_age_requirement_not_met():
    criterion = create_age_criterion("<=", 65)

    result = evaluate_age(70, criterion)

    assert result.status == EvaluationStatus.NOT_MET


def test_missing_patient_age():
    criterion = create_age_criterion(">=", 18)

    result = evaluate_age(None, criterion)

    assert result.status == EvaluationStatus.UNKNOWN


def test_age_boundary():
    criterion = create_age_criterion("<=", 65)

    result = evaluate_age(65, criterion)

    assert result.status == EvaluationStatus.MET


def test_unsupported_operator():
    criterion = create_age_criterion("!=", 18)

    result = evaluate_age(45, criterion)

    assert result.status == EvaluationStatus.UNKNOWN
