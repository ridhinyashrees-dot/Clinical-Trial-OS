
from agent2.schemas import (
    CriterionEvaluation,
    EvaluationStatus,
    PatientInfo,
    ScreeningResult,
    ScreeningStatus,
)
from agent2.criteria_parser import is_unavailable_criteria_text, parse_trial_criteria
from agent2.evaluator import evaluate_trial
from agent2.manual_review import identify_manual_review_criteria


def screen_patient(
    patient: PatientInfo,
    inclusion_texts: list[str],
    exclusion_texts: list[str],
) -> ScreeningResult:

    # Step 1: Parse trial criteria
    criteria = parse_trial_criteria(
        inclusion_texts=inclusion_texts,
        exclusion_texts=exclusion_texts,
    )

    # Step 2: Evaluate parsed criteria; unresolved evaluations also require review.
    result = evaluate_trial(
        patient=patient,
        criteria=criteria,
    )

    # Source-data gaps are reportable UNKNOWN items, not fabricated trial criteria.
    unavailable_sections = []
    for prefix, label, texts in (
        ("INC", "Inclusion", inclusion_texts),
        ("EXC", "Exclusion", exclusion_texts),
    ):
        if texts and all(is_unavailable_criteria_text(text) for text in texts):
            message = f"{label} criteria are unavailable in the source trial record."
            unavailable_sections.append(message)
            result.evaluations.append(CriterionEvaluation(
                criterion_id=f"{prefix}_MISSING_CRITERIA",
                description=message,
                status=EvaluationStatus.UNKNOWN,
                reason=f"No {label.lower()} criteria were provided to screen.",
            ))
            result.missing_information.append(
                f"{message} Manual review is required."
            )

    if unavailable_sections and result.status is ScreeningStatus.ELIGIBLE:
        result.status = ScreeningStatus.NEEDS_MORE_INFORMATION
        result.summary = "Trial criteria are unavailable; manual review is required to complete screening."

    # Step 3: Preserve review requirements for both unsupported and unresolved rules.
    manual_review_items = identify_manual_review_criteria(criteria, result.evaluations)
    result.manual_review_required = bool(manual_review_items or unavailable_sections)
    result.manual_review_criteria = manual_review_items

    return result

