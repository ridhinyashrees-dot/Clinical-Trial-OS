import pytest

from agent1.age import derive_age_months
from agent1.schemas import AgeUnitStatus

OK, MISSING, CONFLICT = (AgeUnitStatus.CONFIRMED, AgeUnitStatus.UNIT_MISSING,
                         AgeUnitStatus.CONFLICT)


@pytest.mark.parametrize("text, low, high, expected", [
    ("1) Age 18 to 60 years; 2) x", 18, 60, (216, 731, OK)),
    ("1) Age 2 to 59 months; 2) x", 0, 5, (2, 59, OK)),
    ("1) Age 3 months to 15 years; 2) x", 0, 15, (3, 191, OK)),
    ("1) Age below 15 years; 2) x", 0, 14, (0, 179, OK)),
])
def test_confirmed_units(text, low, high, expected):
    assert derive_age_months(text, low, high) == expected


@pytest.mark.parametrize("text", [
    None, "", "1) Adults with asthma", "1) Age 18 to 60",
    "1) Consent; 2) Age 18 to 60 years",
])
def test_missing_or_ambiguous_unit_is_not_guessed(text):
    assert derive_age_months(text, 18, 60) == (None, None, MISSING)


def test_text_disagreeing_with_columns_is_a_conflict():
    result = derive_age_months("1) Age 18 to 65 years", 18, 60)
    assert result == (None, None, CONFLICT)
