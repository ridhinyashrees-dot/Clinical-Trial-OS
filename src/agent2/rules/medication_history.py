
from typing import Optional

from agent2.rules.drug_classes import medication_matches_target

from agent2.schemas import (
    TrialCriterion,
    CriterionEvaluation,
    EvaluationStatus,
)


def evaluate_medication_history(
    patient_medications: Optional[list[str]],
    criterion: TrialCriterion,
    history_complete: Optional[bool] = None
) -> CriterionEvaluation:
    """Evaluate patient medications against one supported trial criterion."""

    if patient_medications is None:
        return CriterionEvaluation(
            criterion_id=criterion.criterion_id,
            description=criterion.description,
            status=EvaluationStatus.UNKNOWN,
            reason="Patient medication history is missing.",
        )

    if criterion.category != "medication":
        return CriterionEvaluation(
            criterion_id=criterion.criterion_id,
            description=criterion.description,
            status=EvaluationStatus.UNKNOWN,
            reason="Unsupported medication criterion category.",
        )

    target = criterion.parameter

    if not target or not criterion.operator:
        return CriterionEvaluation(
            criterion_id=criterion.criterion_id,
            description=criterion.description,
            status=EvaluationStatus.UNKNOWN,
            reason="Medication criterion needs a target and operator.",
        )

    medications = [med.strip().lower() for med in patient_medications]
    target = target.strip().lower()

    matched = any(
        medication_matches_target(med, target)
        for med in medications
    )

   
    if criterion.operator == "contains":
        if matched:
            status = EvaluationStatus.MET
            reason = "Medication or matching drug class is present in patient history."

        elif history_complete is True:
            status = EvaluationStatus.NOT_MET
            reason = "Medication not found in the verified complete medication history."

        else:
            status = EvaluationStatus.UNKNOWN
            reason = "Medication not found, but medication history is incomplete or unverified."

    elif criterion.operator == "not_contains":
        if matched:
            status = EvaluationStatus.NOT_MET
            reason = "Medication or matching drug class is present in patient history."

        elif history_complete is True:
            status = EvaluationStatus.MET
            reason = "Medication not found in the verified complete medication history."

        else:
            status = EvaluationStatus.UNKNOWN
            reason = "Medication not found, but medication history is incomplete or unverified."

    else:
        return CriterionEvaluation(
            criterion_id=criterion.criterion_id,
            description=criterion.description,
            status=EvaluationStatus.UNKNOWN,
            reason=f"Unsupported medication operator: {criterion.operator}",
        )


    return CriterionEvaluation(
        criterion_id=criterion.criterion_id,
        description=criterion.description,
        status=status,
        reason=(
            reason
            if criterion.operator == "not_contains"
            else (
                f"Medication or drug class '{target}' was found in patient history."
                if matched
                else f"Medication or drug class '{target}' was not found in patient history."
            )
        ),
        patient_value=", ".join(patient_medications),
        required_value=f"{criterion.operator} {target}",
    )


