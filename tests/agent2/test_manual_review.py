
from agent2.schemas import TrialCriterion, TrialCriteria
from agent2.manual_review import identify_manual_review_criteria


def test_manual_review_identifies_unsupported_criteria():

    criterion = TrialCriterion(
        criterion_id="INC001",
        description="Patient must have no history of cancer",
        category="manual_review",
    )

    criteria = TrialCriteria(
        inclusion_criteria=[criterion],
        exclusion_criteria=[],
    )

    result = identify_manual_review_criteria(criteria)

    assert len(result) == 1
    assert result[0].criterion_id == "INC001"


def test_manual_review_ignores_supported_criteria():

    criterion = TrialCriterion(
        criterion_id="AGE001",
        description="Age must be at least 18",
        category="age",
        parameter="age",
        operator=">=",
        value=18,
    )

    criteria = TrialCriteria(
        inclusion_criteria=[criterion],
        exclusion_criteria=[],
    )

    result = identify_manual_review_criteria(criteria)

    assert result == []


def test_manual_review_identifies_multiple_criteria():

    criteria = TrialCriteria(
        inclusion_criteria=[
            TrialCriterion(
                criterion_id="INC001",
                description="No history of cancer",
                category="manual_review",
            )
        ],
        exclusion_criteria=[
            TrialCriterion(
                criterion_id="EXC001",
                description="No severe liver disease",
                category="manual_review",
            )
        ],
    )

    result = identify_manual_review_criteria(criteria)

    assert len(result) == 2
