
from agent2.criteria_parser import parse_trial_criteria


def test_exclusion_age_parsing():
    result = parse_trial_criteria(
        inclusion_texts=[],
        exclusion_texts=["Age under 18 years"],
    )

    criterion = result.exclusion_criteria[0]

    assert criterion.category == "age"
    assert criterion.operator == "<"
    assert criterion.value == 18


def test_unrecognized_exclusion_is_preserved():
    result = parse_trial_criteria(
        inclusion_texts=[],
        exclusion_texts=["History of severe liver disease"],
    )

    criterion = result.exclusion_criteria[0]

    assert criterion.category == "manual_review"
    assert "liver disease" in criterion.description
