"""Derive age limits in months, using only units written in the record.

The age columns have no unit. The first inclusion criterion does, so it is the
evidence. If it is missing, unrecognised or disagrees with the columns, both
limits stay None. Nothing is guessed.
"""
import math
import re

from .schemas import AgeUnitStatus

# "Age 18 to 60 years", "Age 2 to 59 months", "Age 3 months to 15 years"
_RANGE = re.compile(r"age (\d+)(?: (years|months))? to (\d+) (years|months)")
# "Age below 15 years"
_BELOW = re.compile(r"age below (\d+) (years|months)")

Result = tuple[int | None, int | None, AgeUnitStatus]
_MISSING: Result = (None, None, AgeUnitStatus.UNIT_MISSING)
_CONFLICT: Result = (None, None, AgeUnitStatus.CONFLICT)


def _first_criterion(text: str) -> str:
    first = text.split(";")[0].strip()
    return re.sub(r"^1\)\s*", "", first).lower()


def _column_agrees(column: int | None, value: int, unit: str, is_max: bool) -> bool:
    """Does the years column match the limit written in the text?"""
    if column is None:
        return True
    if unit == "years":
        return column == value
    # A month limit stored in whole years may have been rounded
    allowed = {value // 12}
    if is_max:
        allowed.add(math.ceil(value / 12))
    return column in allowed


def derive_age_months(inclusion_criteria: str | None,
                      age_min: int | None, age_max: int | None) -> Result:
    """Return (min_months, max_months, status). Both limits are inclusive."""
    if not inclusion_criteria:
        return _MISSING
    text = _first_criterion(inclusion_criteria)

    if match := _RANGE.fullmatch(text):
        low, low_unit, high, high_unit = match.groups()
        low, high = int(low), int(high)
        low_unit = low_unit or high_unit  # "18 to 60 years" shares one unit
        if not (_column_agrees(age_min, low, low_unit, False)
                and _column_agrees(age_max, high, high_unit, True)):
            return _CONFLICT
        min_months = low * 12 if low_unit == "years" else low
        # "up to 60 years" includes the whole 61st year of life: 60y 11m
        max_months = high * 12 + 11 if high_unit == "years" else high
        return min_months, max_months, AgeUnitStatus.CONFIRMED

    if match := _BELOW.fullmatch(text):
        limit, unit = int(match.group(1)), match.group(2)
        months = limit * 12 if unit == "years" else limit
        # The columns hold the last whole year allowed (below 15 -> 14)
        expected = limit - 1 if unit == "years" else (limit - 1) // 12
        if age_min not in (None, 0) or age_max not in (None, expected):
            return _CONFLICT
        return 0, months - 1, AgeUnitStatus.CONFIRMED

    return _MISSING
