

from typing import Optional

from agent2.schemas import (
    TrialCriterion,
    CriterionEvaluation,
    EvaluationStatus,
)


def evaluate_age(
    patient_age: Optional[float],
    criterion: TrialCriterion,
) -> CriterionEvaluation:
    """Evaluate patient age against one trial age criterion."""

    if patient_age is None:
        return CriterionEvaluation(
            criterion_id=criterion.criterion_id,
            description=criterion.description,
            status=EvaluationStatus.UNKNOWN,
            reason="Patient age is missing.",
        )

    if criterion.category != "age" or criterion.value is None:
        return CriterionEvaluation(
            criterion_id=criterion.criterion_id,
            description=criterion.description,
            status=EvaluationStatus.UNKNOWN,
            reason="Invalid or unsupported age criterion.",
        )

    required_age = criterion.value
    operator = criterion.operator

    comparisons = {
        ">=": patient_age >= required_age,
        "<=": patient_age <= required_age,
        ">": patient_age > required_age,
        "<": patient_age < required_age,
        "=": patient_age == required_age,
    }

    if operator not in comparisons:
        return CriterionEvaluation(
            criterion_id=criterion.criterion_id,
            description=criterion.description,
            status=EvaluationStatus.UNKNOWN,
            reason=f"Unsupported comparison operator: {operator}",
        )

    passed = comparisons[operator]

    return CriterionEvaluation(
        criterion_id=criterion.criterion_id,
        description=criterion.description,
        status=(
            EvaluationStatus.MET
            if passed
            else EvaluationStatus.NOT_MET
        ),
        reason=(
            f"Patient age {patient_age} satisfies "
            f"the requirement {operator} {required_age}."
            if passed
            else f"Patient age {patient_age} does not satisfy "
            f"the requirement {operator} {required_age}."
        ),
        patient_value=str(patient_age),
        required_value=f"{operator} {required_age}",
    )
