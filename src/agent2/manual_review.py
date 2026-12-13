
from agent2.schemas import TrialCriteria, TrialCriterion


SUPPORTED_CATEGORIES = {
    "age",
    "medication",
    "lab",
    "sex",
    "diagnosis",
}


def identify_manual_review_criteria(
    criteria: TrialCriteria,
    evaluations=None,
) -> list[TrialCriterion]:
    """
    Identify criteria that require human review.

    Unsupported or unrecognized criteria must not
    be automatically treated as clinically evaluated.
    """

    all_criteria = (
        criteria.inclusion_criteria
        + criteria.exclusion_criteria
    )

    manual_review_items = []
    unknown_ids = {
        item.criterion_id
        for item in (evaluations or [])
        if getattr(item.status, "value", item.status) == "unknown"
    }

    for criterion in all_criteria:
        if criterion.category not in SUPPORTED_CATEGORIES or criterion.criterion_id in unknown_ids:
            manual_review_items.append(criterion)

    return manual_review_items
