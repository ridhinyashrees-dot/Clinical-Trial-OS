
from typing import Optional

from agent2.schemas import (
    TrialCriterion,
    CriterionEvaluation,
    EvaluationStatus,
)


def evaluate_lab_value(
    patient_lab_values: Optional[dict[str, float]],
    criterion: TrialCriterion,
    patient_lab_units: Optional[dict[str, str]] = None
) -> CriterionEvaluation:
    """Evaluate patient lab values against one supported trial criterion."""

    if patient_lab_values is None:
        return CriterionEvaluation(
            criterion_id=criterion.criterion_id,
            description=criterion.description,
            status=EvaluationStatus.UNKNOWN,
            reason="Patient lab information is missing.",
        )

    if criterion.category != "lab":
        return CriterionEvaluation(
            criterion_id=criterion.criterion_id,
            description=criterion.description,
            status=EvaluationStatus.UNKNOWN,
            reason="Unsupported lab criterion category.",
        )

    if not criterion.parameter or criterion.value is None or not criterion.operator:
        return CriterionEvaluation(
            criterion_id=criterion.criterion_id,
            description=criterion.description,
            status=EvaluationStatus.UNKNOWN,
            reason="Lab criterion needs a parameter, value and operator.",
        )

    parameter = criterion.parameter.strip().lower()

    normalized_values = {
        key.strip().lower(): value
        for key, value in patient_lab_values.items()
    }

    if parameter not in normalized_values:
        return CriterionEvaluation(
            criterion_id=criterion.criterion_id,
            description=criterion.description,
            status=EvaluationStatus.UNKNOWN,
            reason=f"Lab value '{parameter}' is missing.",
        )

    patient_value = normalized_values[parameter]

    normalized_units = {
        key.strip().lower(): unit.strip().lower()
        for key, unit in (patient_lab_units or {}).items()
    }

    patient_unit = normalized_units.get(parameter)
    required_unit = criterion.unit

    if not patient_unit or not required_unit:
        return CriterionEvaluation(
            criterion_id=criterion.criterion_id,
            description=criterion.description,
            status=EvaluationStatus.UNKNOWN,
            reason="Patient lab unit or trial required unit is missing.",
        )

    if patient_unit != required_unit.strip().lower():
        return CriterionEvaluation(
            criterion_id=criterion.criterion_id,
            description=criterion.description,
            status=EvaluationStatus.UNKNOWN,
            reason=(
                f"Unit mismatch: patient unit is {patient_unit}, "
                f"but trial requires {required_unit}."
            ),
            patient_value=f"{patient_value} {patient_unit}",
            required_value=f"{criterion.operator} {criterion.value} {required_unit}",
        )

    required_value = criterion.value

    comparisons = {
        ">=": patient_value >= required_value,
        "<=": patient_value <= required_value,
        ">": patient_value > required_value,
        "<": patient_value < required_value,
        "=": patient_value == required_value,
    }

    if criterion.operator not in comparisons:
        return CriterionEvaluation(
            criterion_id=criterion.criterion_id,
            description=criterion.description,
            status=EvaluationStatus.UNKNOWN,
            reason=f"Unsupported lab operator: {criterion.operator}",
        )

    matched = comparisons[criterion.operator]

    return CriterionEvaluation(
        criterion_id=criterion.criterion_id,
        description=criterion.description,
        status=(
            EvaluationStatus.MET
            if matched
            else EvaluationStatus.NOT_MET
        ),
        reason=(
            f"Patient lab value {patient_value} {patient_unit} satisfies "
            f"the requirement {criterion.operator} {required_value} {required_unit}."
            if matched
            else f"Patient lab value {patient_value} {patient_unit} does not satisfy "
                 f"the requirement {criterion.operator} {required_value} {required_unit}."
        ),
        patient_value=f"{patient_value} {patient_unit}",
        required_value=f"{criterion.operator} {required_value} {required_unit}",
    )

