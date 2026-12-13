from agent2.criteria_parser import parse_trial_criteria


def test_age_to_range_parses_minimum_and_maximum():
    result = parse_trial_criteria(["Age 45 to 70 years"], [])
    criteria = result.inclusion_criteria
    assert [(item.operator, item.value) for item in criteria] == [(">=", 45), ("<=", 70)]


def test_hyphenated_age_range_parses_minimum_and_maximum():
    result = parse_trial_criteria(["Age 18-65 years"], [])
    assert [(item.operator, item.value) for item in result.inclusion_criteria] == [(">=", 18), ("<=", 65)]


def test_numbered_compound_inclusion_criteria_are_parsed_separately():
    result = parse_trial_criteria(
        ["1. Age 45 to 70 years; 2) Physician-diagnosed asthma; 3. Written informed consent"], []
    )
    criteria = result.inclusion_criteria
    assert [item.category for item in criteria] == ["age", "age", "manual_review", "manual_review"]
    assert "Physician-diagnosed asthma" == criteria[2].description
    assert "Written informed consent" == criteria[3].description


def test_compound_exclusion_criteria_are_split():
    result = parse_trial_criteria([], ["Pregnancy; history of severe liver disease"])
    criteria = result.exclusion_criteria
    assert len(criteria) == 2
    assert all(item.category == "manual_review" for item in criteria)
    assert "Pregnancy" == criteria[0].description


def test_medication_inside_compound_clause_keeps_existing_behavior():
    result = parse_trial_criteria(
        ["Age at least 18 years; Patient must not be taking prednisolone"], []
    )
    medication = result.inclusion_criteria[1]
    assert medication.category == "medication"
    assert medication.parameter == "prednisolone"
    assert medication.operator == "not_contains"


def test_unsupported_clauses_remain_manual_review():
    result = parse_trial_criteria(
        ["Spirometry required; treatment duration of 12 weeks"], []
    )
    assert all(item.category == "manual_review" for item in result.inclusion_criteria)


def test_generated_criterion_ids_are_unique():
    result = parse_trial_criteria(
        ["Age 45 to 70 years; asthma; consent"],
        ["Pregnancy; taking medication X"],
    )
    ids = [item.criterion_id for item in result.inclusion_criteria + result.exclusion_criteria]
    assert len(ids) == len(set(ids))


def test_single_criterion_ids_and_existing_age_range_behavior_are_compatible():
    result = parse_trial_criteria(["Age between 18 and 65 years"], [])
    assert [item.criterion_id for item in result.inclusion_criteria] == ["INC1_AGE_MIN", "INC1_AGE_MAX"]

