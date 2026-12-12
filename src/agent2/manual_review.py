
from agent2.schemas import TrialCriteria, TrialCriterion


SUPPORTED_CATEGORIES = {
    "age",
    "medication",
    "lab",
}


def identify_manual_review_criteria(
    criteria: TrialCriteria,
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

    for criterion in all_criteria:
        if criterion.category not in SUPPORTED_CATEGORIES:
            manual_review_items.append(criterion)

    return manual_review_items
