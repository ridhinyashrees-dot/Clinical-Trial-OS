
import re

from agent2.schemas import TrialCriterion, TrialCriteria


def parse_age_criteria(text: str, prefix: str) -> list[TrialCriterion]:
    """Extract supported age conditions from natural-language text."""

    criteria = []
    normalized = text.lower()

    # Example: age between 18 and 65
    # Example: age from 18 to 65
    range_match = re.search(
        r"(?:age\s*)?(?:between|from)\s+(\d+(?:\.\d+)?)"
        r"\s+(?:and|to)\s+(\d+(?:\.\d+)?)",
        normalized,
    )

    if range_match:
        minimum = float(range_match.group(1))
        maximum = float(range_match.group(2))

        criteria.append(
            TrialCriterion(
                criterion_id=f"{prefix}_AGE_MIN",
                description=f"Age must be at least {minimum}",
                category="age",
                parameter="age",
                operator=">=",
                value=minimum,
                unit="years",
            )
        )

        criteria.append(
            TrialCriterion(
                criterion_id=f"{prefix}_AGE_MAX",
                description=f"Age must be at most {maximum}",
                category="age",
                parameter="age",
                operator="<=",
                value=maximum,
                unit="years",
            )
        )

        return criteria

    # Example: age >= 18 or age at least 18
    patterns = [
        (r"age\s*(?:>=|at least|minimum of)\s*(\d+(?:\.\d+)?)", ">="),
        (r"age\s*(?:<=|at most|maximum of)\s*(\d+(?:\.\d+)?)", "<="),
        (r"age\s*(?:>|over|older than)\s*(\d+(?:\.\d+)?)", ">"),
        (r"age\s*(?:<|under|younger than)\s*(\d+(?:\.\d+)?)", "<"),
        (r"age\s*(?:=|of)\s*(\d+(?:\.\d+)?)", "="),
    ]

    for pattern, operator in patterns:
        match = re.search(pattern, normalized)

        if match:
            age_value = float(match.group(1))

            criteria.append(
                TrialCriterion(
                    criterion_id=f"{prefix}_AGE",
                    description=text,
                    category="age",
                    parameter="age",
                    operator=operator,
                    value=age_value,
                    unit="years",
                )
            )

            break

    return criteria


def parse_medication_criteria(
    text: str,
    prefix: str,
    criterion_type: str
) -> list[TrialCriterion]:
    """Extract simple medication criteria from natural-language text."""

    normalized = text.lower().strip()

    if criterion_type == "inclusion":
        patterns = [
            (r"(?:must not be taking|must not take|not taking|should not take)\s+(.+)", "not_contains"),
            (r"(?:must be taking|must take|currently taking|taking)\s+(.+)", "contains"),
        ]

    else:
        patterns = [
            (r"(?:taking|use of|using|must be taking)\s+(.+)", "contains"),
        ]

    for pattern, operator in patterns:
        match = re.search(pattern, normalized)

        if match:
            medication = match.group(1).strip().rstrip(".,;")

            if medication:
                return [
                    TrialCriterion(
                        criterion_id=f"{prefix}_MED",
                        description=text,
                        category="medication",
                        parameter=medication,
                        operator=operator,
                    )
                ]

    return []




def parse_trial_criteria(
    inclusion_texts: list[str],
    exclusion_texts: list[str],
) -> TrialCriteria:

    inclusion_criteria = []
    exclusion_criteria = []

    for index, text in enumerate(inclusion_texts, start=1):

        parsed = parse_age_criteria(text, f"INC{index}")

        if not parsed:
            parsed = parse_medication_criteria(
                text, f"INC{index}", "inclusion"
            )

        if parsed:
            inclusion_criteria.extend(parsed)
        else:
            inclusion_criteria.append(
                TrialCriterion(
                    criterion_id=f"INC{index}",
                    description=text,
                    category="manual_review",
                )
            )

    for index, text in enumerate(exclusion_texts, start=1):

        parsed = parse_age_criteria(text, f"EXC{index}")

        if not parsed:
            parsed = parse_medication_criteria(
                text, f"EXC{index}", "exclusion"
            )

        if parsed:
            exclusion_criteria.extend(parsed)
        else:
            exclusion_criteria.append(
                TrialCriterion(
                    criterion_id=f"EXC{index}",
                    description=text,
                    category="manual_review",
                )
            )

    return TrialCriteria(
        inclusion_criteria=inclusion_criteria,
        exclusion_criteria=exclusion_criteria,
    )
