
from agent2.schemas import (
    PatientInfo,
    ScreeningResult,
)
from agent2.criteria_parser import parse_trial_criteria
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

    # Step 2: Identify criteria requiring manual review
    manual_review_items = identify_manual_review_criteria(
        criteria
    )

    # Step 3: Evaluate supported criteria
    result = evaluate_trial(
        patient=patient,
        criteria=criteria,
    )

    # Step 4: Add manual review information
    result.manual_review_required = bool(manual_review_items)
    result.manual_review_criteria = manual_review_items

    return result

