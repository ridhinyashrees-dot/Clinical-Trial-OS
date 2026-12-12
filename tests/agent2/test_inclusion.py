
from agent2.criteria_parser import parse_trial_criteria


def test_age_range_parsing():
    result = parse_trial_criteria(
        inclusion_texts=["Age between 18 and 65 years"],
        exclusion_texts=[],
    )

    criteria = result.inclusion_criteria

    assert len(criteria) == 2
    assert criteria[0].operator == ">="
    assert criteria[0].value == 18
    assert criteria[1].operator == "<="
    assert criteria[1].value == 65


def test_minimum_age_parsing():
    result = parse_trial_criteria(
        inclusion_texts=["Age at least 18 years"],
        exclusion_texts=[],
    )

    assert result.inclusion_criteria[0].value == 18
    assert result.inclusion_criteria[0].operator == ">="


def test_unrecognized_inclusion_is_preserved():
    result = parse_trial_criteria(
        inclusion_texts=["Patient must have asthma"],
        exclusion_texts=[],
    )

    assert result.inclusion_criteria[0].category == "manual_review"
    assert result.inclusion_criteria[0].description == "Patient must have asthma"
