"""Emergency detection and guards that keep wording from overstating eligibility."""

from __future__ import annotations

import re

from .language import t
from .schemas import Language

TRIAL_ID = re.compile(r"SYN-TR-\d{3}", re.I)

_EMERGENCY = [
    r"can'?t breathe", r"cannot breathe", r"can not breathe", r"struggling to breathe",
    r"unable to breathe", r"gasping", r"coughing (?:up )?blood", r"blue lips", r"lips (?:are |turning )?blue",
    r"unconscious", r"passed out", r"fainted", r"chest pain", r"severe chest",
    r"can'?t (?:speak|talk) (?:in )?(?:full )?sentences?", r"severe (?:asthma|breathless\w*|shortness of breath)",
    r"suicid\w*", r"kill myself", r"want to die",
    # Tamil script
    r"மூச்சு\s*விட\s*முடியவில்லை", r"மூச்சு\s*வர\s*மாட்டேங்குது", r"மூச்சு\s*வரவில்லை",
    r"இரத்தம்\s*(?:துப்ப|இருமல்)", r"ரத்தம்\s*(?:துப்ப|இருமல்)", r"நெஞ்சு\s*வலி", r"மயக்கம்",
    r"உதடு\s*நீல",
    # Tanglish
    r"moochu\s*(?:vida|vara|varala|vara\s*maat\w*)\s*(?:mudiyala|mudiyadhu|mudiyathu|maat\w*|illa)?",
    r"moochu\s*thinaral", r"moochu\s*thiN?aral", r"nenju\s*vali", r"rathath?\w*\s*(?:irumal|thuppu)",
    r"ratham\s*(?:thuppu|irumal)", r"mayakkam\s*(?:varudhu|aachu|aagiduchu)", r"uthadu\s*neela",
]
_EMERGENCY_RE = re.compile("|".join(f"(?:{p})" for p in _EMERGENCY), re.I)
_NEGATION = re.compile(
    r"(?:\bno\b|\bnot\b|\bnever\b|\bwithout\b|\bdon'?t have\b|\bdoes ?n'?t have\b|illai|illa\b|இல்லை)\W+(?:\w+\W+){0,2}$",
    re.I,
)


_NEGATION_AFTER = re.compile(r"^\W*(?:illa\b|illai\b|இல்லை|இல்ல\b|no\b|not\b)", re.I)


def is_emergency(text: str) -> bool:
    """True when the message describes a current emergency symptom (negations are skipped)."""
    for match in _EMERGENCY_RE.finditer(text):
        before = text[max(0, match.start() - 30):match.start()]
        after = text[match.end():match.end() + 12]
        if _NEGATION.search(before) or _NEGATION_AFTER.search(after):
            continue
        return True
    return False


def emergency_message(language: Language) -> str:
    return t("emergency", language)


# --- Eligibility-claim guard -------------------------------------------------

_POSITIVE = re.compile(
    r"\byou\s+(?:are|re|'re)\s+(?:definitely\s+|probably\s+|likely\s+)?eligible\b|\byou\s+qualify\b|"
    r"\byou\s+(?:can|may|will)\s+(?:definitely\s+)?(?:join|enrol\w*|enroll\w*|take part|participate)\b|"
    r"\byou\s+(?:will\s+be|are)\s+(?:accepted|selected|enrolled)\b|\bguarantee\w*\b|"
    r"நீங்கள்\s+தகுதி\s*(?:யானவர்|உள்ளவர்)|\bthaguthi\s+irukku\b|\bthaguthiyaanavar\b",
    re.I,
)
_NEGATIVE = re.compile(
    r"\byou\s+(?:are|re|'re)\s+(?:not\s+eligible|ineligible)\b|\byou\s+(?:do\s*n'?t|do\s+not|cannot|can'?t)\s+qualify\b|"
    r"\byou\s+(?:cannot|can'?t|are\s+not\s+able\s+to)\s+join\b|நீங்கள்\s+தகுதி\s+அற்றவர்",
    re.I,
)


def reply_is_safe(
    text: str,
    allowed_trial_ids: set[str],
    any_ineligible: bool,
) -> bool:
    """Reject unsupported trial IDs and unsafe clinical claims."""

    if not isinstance(text, str) or not text.strip():
        return False

    if _POSITIVE.search(text):
        return False

    if _NEGATIVE.search(text) and not any_ineligible:
        return False

    unsafe_claims = (
        r"\byou(?:\s+are|'re)\s+"
        r"(?:fully|clinically|officially|automatically)\s+eligible\b",

        r"\b(?:i have|i've|we have|we've)\s+"
        r"(?:enrolled|registered|approved|accepted)\s+you\b",

        r"\byour\s+(?:enrollment|eligibility)\s+"
        r"(?:is|has been)\s+(?:confirmed|approved|guaranteed)\b",

        r"\b(?:no|without)\s+(?:doctor|clinical|medical)\s+"
        r"(?:approval|review)\s+(?:is\s+)?(?:needed|required)\b",
    )

    for pattern in unsafe_claims:
        if re.search(pattern, text, re.IGNORECASE):
            return False

    allowed = {
        trial_id.upper()
        for trial_id in allowed_trial_ids
    }

    # Detect both valid-looking and malformed synthetic IDs.
    found = {
        trial_id.upper()
        for trial_id in re.findall(
            r"\bSYN-TR-[A-Z0-9-]+\b",
            text,
            re.IGNORECASE,
        )
    }

    if not found.issubset(allowed):
        return False

    # Our prototype uses synthetic trial IDs only.
    external_ids = re.search(
        r"\bNCT\d{8}\b"
        r"|\bCTRI/\d{4}/\d{2}/\d+\b",
        text,
        re.IGNORECASE,
    )

    if external_ids:
        return False

    return True