
from agent2.criteria_parser import parse_trial_criteria


def test_parse_inclusion_not_taking_medication():
    result = parse_trial_criteria(
        ["Patient must not be taking prednisolone"],
        []
    )

    criterion = result.inclusion_criteria[0]

    assert criterion.category == "medication"
    assert criterion.parameter == "prednisolone"
    assert criterion.operator == "not_contains"


def test_parse_exclusion_medication():
    result = parse_trial_criteria(
        [],
        ["Patient taking prednisolone"]
    )

    criterion = result.exclusion_criteria[0]

    assert criterion.category == "medication"
    assert criterion.parameter == "prednisolone"
    assert criterion.operator == "contains"


def test_unsupported_criterion_goes_to_manual_review():
    result = parse_trial_criteria(
        ["Patient must have no history of cancer"],
        []
    )

    assert result.inclusion_criteria[0].category == "manual_review"
