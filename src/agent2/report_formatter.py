
from agent2.schemas import (
    ScreeningResult,
    EvaluationStatus,
)


def format_screening_report(
    result: ScreeningResult,
) -> dict:
    """Convert screening results into a structured report."""

    criteria_met = []
    criteria_not_met = []
    criteria_unknown = []

    for evaluation in result.evaluations:

        item = {
            "criterion_id": evaluation.criterion_id,
            "description": evaluation.description,
            "reason": evaluation.reason,
            "patient_value": evaluation.patient_value,
            "required_value": evaluation.required_value,
            "manual_review_required": evaluation.manual_review_required,
            "medication_match_evidence": [item.model_dump() for item in evaluation.medication_match_evidence],
        }

        if evaluation.status == EvaluationStatus.MET:
            criteria_met.append(item)

        elif evaluation.status == EvaluationStatus.NOT_MET:
            criteria_not_met.append(item)

        else:
            criteria_unknown.append(item)

    manual_review_items = [
        {
            "criterion_id": criterion.criterion_id,
            "description": criterion.description,
        }
        for criterion in result.manual_review_criteria
    ]

    return {
        "patient_id": result.patient_id,
        "screening_status": result.status.value,
        "summary": result.summary,
        "criteria_met": criteria_met,
        "criteria_not_met": criteria_not_met,
        "criteria_unknown": criteria_unknown,
        "missing_information": result.missing_information,
        "manual_review_required": result.manual_review_required,
        "manual_review_criteria": manual_review_items,
    }
