
import re

from agent2.schemas import TrialCriterion, TrialCriteria
from agent2.rules.lab_values import SUPPORTED_LAB_UNITS, normalize_lab_unit
from agent2.rules.drug_classes import (
    DRUG_CLASS_ALIASES,
    DRUG_CLASS_MAP,
    SUPPORTED_MEDICATION_NAMES,
)


_KNOWN_MEDICATION_TERMS = (
    SUPPORTED_MEDICATION_NAMES
    | set(DRUG_CLASS_MAP.values())
    | set(DRUG_CLASS_ALIASES)
    | {"salbutamol"}
)


def _is_medication_target(text: str, require_known_term: bool) -> bool:
    target = text.casefold().strip()
    if target in _KNOWN_MEDICATION_TERMS:
        return True
    if require_known_term:
        return False
    # Permit an explicitly named, single-token medicine without claiming any
    # class equivalence. Multiword natural-language phrases remain unresolved.
    return bool(re.fullmatch(r"[a-z0-9][a-z0-9.+/-]*", target))


_UNAVAILABLE_CRITERIA_TEXTS = {
    "not specified",
    "criteria not specified",
    "not available",
    "eligibility criteria are unavailable in this record",
    "eligibility criteria are unavailable in this record; manual review is required",
    "manual review is required",
}


def is_unavailable_criteria_text(text: str | None) -> bool:
    """Recognize empty/source-placeholder text, not clinical criteria."""
    normalized = re.sub(r"\s+", " ", (text or "").casefold()).strip()
    if not normalized:
        return True
    return normalized.rstrip(" .;:") in _UNAVAILABLE_CRITERIA_TEXTS


def _contains_duration_requirement(text: str) -> bool:
    """Keep stated durations out of lab, diagnosis, and medication parsing."""
    return bool(re.search(
        r"\b(?:for\s+(?:(?:at\s+least|at\s+most|more\s+than|less\s+than|"
        r"over|under|a\s+minimum\s+of|the\s+(?:past|last|previous)|"
        r"a\s+(?:period|duration)\s+of)\s+)?|duration\s+of\s+)"
        r"\d+(?:\.\d+)?\s*(?:days?|weeks?|months?|years?|hours?|hrs?)\b",
        text,
        flags=re.IGNORECASE,
    ))


def parse_age_criteria(text: str, prefix: str) -> list[TrialCriterion]:
    """Extract supported age conditions from natural-language text."""

    criteria = []
    # Normalize common Unicode dash characters for matching only. Keep `text`
    # unchanged in each criterion description so reports retain source wording.
    dash_variants = "\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe58\ufe63\uff0d"
    normalized = text.translate(str.maketrans({char: "-" for char in dash_variants})).lower()

    # PatientInfo currently records age in whole years. Do not silently treat
    # month-valued trial limits as years or claim precision the patient data lacks.
    range_with_units = re.search(
        r"\bage\s+(?:(?:between|from)\s+)?"
        r"\d+(?:\.\d+)?\s*(?P<low_unit>months?|years?)?\s*"
        r"(?:to|and|[-])\s*\d+(?:\.\d+)?\s*"
        r"(?P<high_unit>months?|years?)\b",
        normalized,
    )
    if range_with_units and "month" in (
        (range_with_units.group("low_unit") or "")
        + (range_with_units.group("high_unit") or "")
    ):
        return []

    # Example: age between 18 and 65
    # Example: age from 18 to 65
    range_match = None
    if range_with_units:
        range_match = re.search(
            r"age\s+(?:between\s+)?(\d+(?:\.\d+)?)"
            r"\s*(?:to|and|[-–—])\s*(\d+(?:\.\d+)?)",
            normalized,
        )
    if range_with_units and not range_match:
        range_match = re.search(
            r"age\s+from\s+(\d+(?:\.\d+)?)\s+to\s+(\d+(?:\.\d+)?)",
            normalized,
        )

    if range_match:
        minimum = float(range_match.group(1))
        maximum = float(range_match.group(2))

        criteria.append(
            TrialCriterion(
                criterion_id=f"{prefix}_AGE_MIN",
                description=text,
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
                description=text,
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
        (r"minimum age\s*(?:of)?\s*(\d+(?:\.\d+)?)", ">="),
        (r"maximum age\s*(?:of)?\s*(\d+(?:\.\d+)?)", "<="),
        (r"age\s*(?:>=|at least|minimum of)\s*(\d+(?:\.\d+)?)", ">="),
        (r"age\s*(?:<=|at most|maximum of)\s*(\d+(?:\.\d+)?)", "<="),
        (r"age\s*(?:>|over|older than)\s*(\d+(?:\.\d+)?)", ">"),
        (r"age\s*(?:<|under|younger than)\s*(\d+(?:\.\d+)?)", "<"),
        (r"age\s*(?:=|of)\s*(\d+(?:\.\d+)?)", "="),
    ]

    for pattern, operator in patterns:
        match = re.search(pattern, normalized)

        if match:
            if not re.match(r"\s*years?\b", normalized[match.end():]):
                continue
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

    # Current medication lists cannot establish prior exposure or washout.
    # Leave these clauses to the manual-review fallback in parse_trial_criteria.
    if re.search(r"\b(?:previous(?:ly)?|prior|past|historical|history of use|washout|discontinued|former(?:ly)?)\b",
                 normalized):
        return []

    if criterion_type == "inclusion":
        patterns = [
            (r"\b(?:must not be taking|must not take|not currently taking|not taking|should not take)\s+(.+)", "not_contains", False),
            (r"\b(?:must be taking|must take|currently taking|taking)\s+(.+)", "contains", False),
        ]

    else:
        patterns = [
            (r"\b(?:must not be taking|must not take|not currently taking|not taking|should not take)\s+(.+)", "not_contains", False),
            (r"\bno(?: current)? use of\s+(.+)", "not_contains", True),
            (r"\b(?:must be taking|taking)\s+(.+)", "contains", False),
            (r"\buse of\s+(.+)", "contains", True),
            (r"\busing\s+(.+)", "contains", True),
        ]

    for pattern, operator, require_known_term in patterns:
        match = re.search(pattern, normalized)

        if match:
            medication = match.group(1).strip().rstrip(".,;")

            if medication and _is_medication_target(medication, require_known_term):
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


def parse_sex_criteria(text: str, prefix: str) -> list[TrialCriterion]:
    """Parse only explicit female-only or male-only participant statements."""
    normalized = re.sub(r"\s+", " ", text.casefold()).strip().rstrip(".,;:")
    patterns = (
        (r"\b(?:female|females|women|woman)\s+(?:(?:sex|participants?|subjects?|patients?)\s+)?only\b", "female"),
        (r"\bonly\s+(?:female|females|women|woman)\s+(?:participants?|subjects?|patients?)?\b", "female"),
        (r"\b(?:male|males|men|man)\s+(?:(?:sex|participants?|subjects?|patients?)\s+)?only\b", "male"),
        (r"\bonly\s+(?:male|males|men|man)\s+(?:participants?|subjects?|patients?)?\b", "male"),
    )
    for pattern, target in patterns:
        if re.search(pattern, normalized):
            return [TrialCriterion(
                criterion_id=f"{prefix}_SEX",
                description=text,
                category="sex",
                parameter=target,
                operator="equals",
            )]
    return []


def parse_diagnosis_criteria(text: str, prefix: str) -> list[TrialCriterion]:
    """Parse literal positive diagnosis statements; do not infer disease absence."""
    match = re.fullmatch(
        r"\s*(?:(?:patient|participant)\s+)?(?:is\s+)?"
        r"(?:diagnosed\s+with|has\s+a\s+diagnosis\s+of|diagnosis\s+of)\s+"
        r"([A-Za-z][A-Za-z0-9 /().-]*?)\s*[.,;]?\s*",
        text,
        flags=re.IGNORECASE,
    )
    if not match:
        return []
    diagnosis = match.group(1).strip()
    if not diagnosis:
        return []
    return [TrialCriterion(
        criterion_id=f"{prefix}_DX",
        description=text,
        category="diagnosis",
        parameter=diagnosis,
        operator="equals",
    )]


def parse_lab_criteria(text: str, prefix: str) -> list[TrialCriterion]:
    """Parse a single numeric lab comparison only when its unit is explicit."""
    match = re.fullmatch(
        r"\s*(?:patient(?:'s)?\s+)?"
        r"(?P<parameter>[A-Za-z][A-Za-z0-9 _()/.-]*?)\s*:?[ \t]+"
        r"(?P<operator>>=|<=|>|<|=|must\s+be\s+at\s+least|"
        r"must\s+be\s+at\s+most|at\s+least|at\s+most|above|below)\s*"
        r"(?P<value>\d+(?:\.\d+)?)\s*"
        r"(?P<unit>[A-Za-zµμ%][A-Za-z0-9µμ/%^._-]*)\s*",
        text,
        flags=re.IGNORECASE,
    )
    if not match:
        return []
    unit = normalize_lab_unit(match.group("unit"))
    if unit not in SUPPORTED_LAB_UNITS:
        return []
    operator = {
        "must be at least": ">=", "at least": ">=",
        "must be at most": "<=", "at most": "<=",
        "above": ">", "below": "<"
    }.get(match.group("operator").casefold(), match.group("operator"))
    return [TrialCriterion(
        criterion_id=f"{prefix}_LAB",
        description=text,
        category="lab",
        parameter=match.group("parameter").strip().casefold(),
        operator=operator,
        value=float(match.group("value")),
        unit=unit,
    )]




def parse_trial_criteria(
    inclusion_texts: list[str],
    exclusion_texts: list[str],
) -> TrialCriteria:

    inclusion_criteria = []
    exclusion_criteria = []

    def clauses(text: str) -> list[str]:
        # Semicolons and line breaks separate clauses. Number labels are
        # removed while preserving the wording of each condition.
        pieces = re.split(r"[;\n]+", text)
        result = []
        for piece in pieces:
            piece = re.sub(r"^\s*\d+\s*[.)]\s*", "", piece).strip()
            if piece:
                result.append(piece)
        return result

    def parse_group(texts, tag, kind):
        output = []
        for index, text in enumerate(texts, start=1):
            if is_unavailable_criteria_text(text):
                continue
            split_clauses = clauses(text)
            for clause_index, clause in enumerate(split_clauses, start=1):
                if is_unavailable_criteria_text(clause):
                    continue
                base = f"{tag}{index}"
                if len(split_clauses) > 1:
                    base += f"_C{clause_index}"
                has_duration = _contains_duration_requirement(clause)
                has_logic_connector = bool(re.search(r"\b(?:and|or)\b", clause, flags=re.IGNORECASE))
                age_range_and = bool(re.fullmatch(
                    r"\s*age\s+between\s+\d+(?:\.\d+)?\s+and\s+\d+(?:\.\d+)?"
                    r"(?:\s+years?)?\s*[.,;]?\s*", clause, flags=re.IGNORECASE))
                # Do not silently discard one side of a natural-language AND/OR.
                # The sole accepted conjunction here is the standard "between X and Y" age form.
                can_parse = not has_duration and (not has_logic_connector or age_range_and)
                parsed = parse_age_criteria(clause, base) if can_parse else []
                if not parsed and can_parse:
                    parsed = parse_sex_criteria(clause, base)
                if not parsed and can_parse:
                    parsed = parse_diagnosis_criteria(clause, base)
                if not parsed and can_parse:
                    parsed = parse_lab_criteria(clause, base)
                if not parsed and can_parse:
                    parsed = parse_medication_criteria(clause, base, kind)
                if parsed:
                    output.extend(parsed)
                else:
                    output.append(TrialCriterion(
                        criterion_id=base,
                        description=clause,
                        category="manual_review",
                    ))
        return output

    inclusion_criteria = parse_group(inclusion_texts, "INC", "inclusion")
    exclusion_criteria = parse_group(exclusion_texts, "EXC", "exclusion")

    return TrialCriteria(
        inclusion_criteria=inclusion_criteria,
        exclusion_criteria=exclusion_criteria,
    )
