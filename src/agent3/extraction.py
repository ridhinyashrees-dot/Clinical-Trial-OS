"""Turn a patient's free-text message into a grounded ``Update``.

The language model (when available) proposes values; every value is then
checked against the patient's actual words, so nothing is invented. A
rule-based extractor works without any model and fills gaps.
"""

from __future__ import annotations

import re
import unicodedata

from agent1.schemas import Disease
from agent2.rules.lab_values import SUPPORTED_LAB_UNITS, normalize_lab_unit

from .safety import TRIAL_ID
from .schemas import AnswerUpdate, LabUpdate, PendingQuestion, Update

_TAMIL_DIGITS = str.maketrans("௦௧௨௩௪௫௬௭௮௯", "0123456789")

DISEASE_SYNONYMS: dict[str, list[str]] = {
    Disease.ASTHMA.value: ["asthma", "asthuma", "asthama", "ஆஸ்துமா", "ஆஸ்த்மா"],
    Disease.COPD.value: ["copd", "chronic obstructive pulmonary disease", "chronic obstructive"],
    Disease.TUBERCULOSIS.value: ["pulmonary tuberculosis", "tuberculosis", "tb", "kasanoi", "kaasanoi", "காசநோய்"],
    Disease.PNEUMONIA.value: ["pneumonia", "nimoniya", "நிமோனியா"],
    Disease.BRONCHIECTASIS.value: ["bronchiectasis"],
    Disease.ILD.value: ["interstitial lung disease", "ild"],
    Disease.PULMONARY_FIBROSIS.value: ["pulmonary fibrosis", "lung fibrosis", "ipf"],
}
SUPPORTED_DISEASES = [d.value for d in Disease]


def normalise(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.translate(_TAMIL_DIGITS)).casefold()
    return re.sub(r"[^\w\u0B80-\u0BFF]+", " ", value).strip()


def _has_term(text: str, term: str) -> bool:
    if re.search(r"[஀-௿]", term):
        return term in text
    return bool(re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text.casefold()))


def canonical_disease(text: str | None) -> str | None:
    """Map free text to one of Agent 1's disease names, or None."""
    if not text:
        return None
    for canonical, words in DISEASE_SYNONYMS.items():
        if any(_has_term(text, w) for w in sorted(words, key=len, reverse=True)):
            return canonical
    return None


def numbers_in(text: str) -> set[float]:
    text = text.translate(_TAMIL_DIGITS)
    found = {float(v) for v in re.findall(r"\d+(?:\.\d+)?", text)}
    units = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
    tens = "twenty thirty forty fifty sixty seventy eighty ninety".split()
    words = normalise(text).split()
    for i, word in enumerate(words):
        if word in units:
            found.add(float(units.index(word)))
        if word in tens:
            tail = words[i + 1] if i + 1 < len(words) else ""
            found.add(float((tens.index(word) + 2) * 10 + (units.index(tail) if tail in units[1:10] else 0)))
    return found


_FEMALE = re.compile(r"\b(female|woman|women|girl|lady|she|her|ponnu|pengal|penn)\b|பெண்", re.I)
_MALE = re.compile(r"\b(male|man|men|boy|he|his|him|paiyan|aan)\b|ஆண்", re.I)


def sex_in(text: str) -> str | None:
    """Recognize gender statements and explicit corrections."""

    correction = re.search(
        r"\bnot\s+(?:a\s+)?(female|male)"
        r"[\s,.;-]+"
        r"(?:(?:but|actually|rather)\s+)?"
        r"(?:(?:i\s+am|i['’]m)\s+)?"
        r"(?:a\s+)?(female|male)\b",
        text,
        re.IGNORECASE,
    )

    if correction:
        old, new = (
            value.casefold()
            for value in correction.groups()
        )

        if old != new:
            return new

        return None

    female = bool(_FEMALE.search(text))
    male = bool(_MALE.search(text))

    if female and not male:
        if re.search(
            r"\bnot\s+(?:a\s+)?(?:female|woman|girl)\b",
            text,
            re.IGNORECASE,
        ):
            return None

        return "female"

    if male and not female:
        if re.search(
            r"\bnot\s+(?:a\s+)?(?:male|man|boy)\b",
            text,
            re.IGNORECASE,
        ):
            return None

        return "male"

    return None


_YES = r"(?:yes|yeah|yep|yup|y|sure|correct|true|aam|aama|aamam|haan|ஆம்|ஆமாம்)"
_NO = r"(?:no|nope|n|not really|illai|illa|illanga|இல்லை|இல்லைங்க)"
_UNSURE = r"(?:not sure|unsure|don'?t know|do not know|maybe|theriyala|theriyadhu|தெரியவில்லை|தெரியாது)"
_DECLINE = re.compile(
    r"don'?t have|do not have|not available|no result|haven'?t (?:done|got)|skip|prefer not|rather not|"
    r"\billa\b|\billai\b|இல்லை|theriyala|தெரியவில்லை", re.I)
_QUESTION_START = re.compile(
    r"^\s*(what|why|how|where|when|who|which|can|could|is|are|does|do|explain|tell me|enna|eppadi|"
    r"enga|yen|yaar|என்ன|ஏன்|எப்படி|எங்கே|யார்)\b", re.I)
_GREETING = re.compile(r"^\s*(hi|hello|hey|vanakkam|வணக்கம்)\b", re.I)
_ORDINAL = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3}


def _trial_reference(text: str) -> str | None:
    m = TRIAL_ID.search(text)
    if m:
        return m.group(0).upper()
    explicit = re.search(r"(?<!\w)#([1-9][0-9]*)\b", text)
    if explicit:
        return f"#{int(explicit.group(1))}"
    m = re.search(r"\b(first|second|third|1st|2nd|3rd)\s+(?:one|trial|study)\b|\b(?:trial|study|number)\s*#?\s*([1-9])\b", text, re.I)
    if m:
        n = _ORDINAL.get((m.group(1) or "").casefold()) or int(m.group(2))
        return f"#{n}"
    return None



def _corrected_age(text: str) -> int | None:
    """Prefer the explicit replacement in an unambiguous age correction."""
    for pattern in (
        r"\b(?:my\s+)?age\s*(?:is|:|=)\s*(\d{1,3})\s*,?\s*(?:not|instead of)\s*\d{1,3}\b",
        r"\b(?:correction\s*:\s*|actually\s*,?\s*)(?:my\s+age\s+is|i\s+am|i'm)\s+(\d{1,3})\b",
        r"\b(?:correct|change|update)\s+my\s+age\s+(?:from\s+\d{1,3}\s+)?to\s+(\d{1,3})\b",
    ):
        match = re.search(pattern, text.translate(_TAMIL_DIGITS), re.I)
        if match:
            return int(match.group(1))
    return None


def _request_only(text: str) -> bool:
    """Conservative guard for clearly interrogative or discovery-only turns."""
    return bool(re.search(
        r"^\s*(?:what|why|how|where|when|which|can|could|is|are|does|do|explain|tell me|find|show|list|search|recommend)\b"
        r"|\b(?:suitable trial|trial edhu|trial enna)\b.*\b(?:sollunga|sollu)\b",
        text, re.I)) and not bool(re.search(
        r"\b(?:my age is|i am|i'm|i have|i take|i currently take|i was diagnosed with)\b", text, re.I))


def _negated_disease(text: str, disease: str | None) -> bool:
    if not disease or disease not in DISEASE_SYNONYMS:
        return False
    return any(re.search(r"\b(?:do not have|don't have|does not have|no|not|never had|negative for)\s+(?:any\s+)?" + re.escape(word) + r"(?!\w)", text, re.I)
               for word in DISEASE_SYNONYMS[disease])


def _guard_update(update: Update, text: str) -> Update:
    if _request_only(text):
        return Update(intent="question", trial_reference=update.trial_reference,
                      urgent_symptoms=update.urgent_symptoms)
    if _negated_disease(text, update.disease):
        update.disease = None
    corrected = _corrected_age(text)
    if corrected is not None:
        update.age = corrected
        update.intent = "provide_info"
    return update

def _answer_for(token: str) -> str | None:
    token = token.strip().casefold()
    for name, pattern in (("unsure", _UNSURE), ("yes", _YES), ("no", _NO)):
        if re.fullmatch(pattern, token, re.I):
            return name
    return None


def rule_extract(text: str, pending: list[PendingQuestion] | None = None) -> Update:
    """Deterministic extraction that needs no language model."""
    pending = pending or []
    plain = text.translate(_TAMIL_DIGITS)
    update = Update()
    keys = [q.key for q in pending]

    # Age
    months_only = re.search(r"\d+\s*(?:months?|mos?)\b", plain, re.I) and not re.search(r"year|yrs?|வயது|vayasu|vayathu", plain, re.I)
    if not months_only:
        for pattern in (
            r"\b(\d{1,3})\s*[-–—]\s*years?\s*[-–—]\s*old\b",
            r"(\d{1,3})\s*(?:years?|yrs?|y/?o\b|வயது|வயசு|vayasu|vayathu|vayadhu)",
            r"(?:வயது|வயசு|vayasu|vayathu|vayadhu)\s*(?:is|:|-)?\s*(\d{1,3})",
            r"\bage\s*(?:is|:|-)?\s*(\d{1,3})",
            r"\b(?:i am|i'm|im|naan|நான்)\s+(\d{1,3})\b",
        ):
            m = re.search(pattern, plain, re.I)
            if m:
                update.age = int(m.group(1))
                break
        if update.age is None and "age" in keys and re.fullmatch(r"\s*\d{1,3}\s*", plain) and not any(k.startswith("lab:") for k in keys):
            update.age = int(plain.strip())

    update.sex = sex_in(plain)
    update.disease = canonical_disease(plain)
    if update.disease is None and (update.age or update.sex or "disease" in keys):
        # An unsupported condition is passed on so Agent 3 can say so, not silently ignored.
        m = re.search(r"\b(?:have|has|diagnosed with|suffering from)\s+(?!a\b|an\b|the\b|my\b|some\b|any\b|no\b|not\b|been\b)"
                      r"([a-z][a-z' -]{2,30}?)\s*(?:[.,;!?]|$|\band\b|\bsince\b)", plain, re.I)
        if m:
            update.disease = m.group(1).strip()

    # Medications
    if re.search(r"\b(?:no|not taking any|none|nothing)\b.{0,25}\b(?:medic\w*|tablets?|drugs?|pills?)\b|mathirai\s+illa|மருந்து\s*(?:எதுவும்\s*)?இல்லை", plain, re.I):
        update.no_medications = True
    else:
        m = re.search(r"(?:\btaking|\bi take|\bon\b|\busing|medications?\s*(?:are|is|:)|medicines?\s*(?:are|is|:))\s+([a-z][a-z0-9 ,/+\-]*?)(?:\.|;|$|\bbut\b)", plain, re.I)
        if m:
            meds = [x.strip() for x in re.split(r",|\band\b", m.group(1)) if x.strip() and len(x.strip()) > 2]
            if meds:
                update.medications = meds
    if (update.medications or update.no_medications):
        if re.search(r"\b(?:that'?s all|complete|only these|all my medic\w+)\b", plain, re.I):
            update.medication_history_complete = True
        elif re.search(r"\b(?:not complete|incomplete|there are more|also take)\b", plain, re.I):
            update.medication_history_complete = False
        elif update.no_medications:
            update.medication_history_complete = True

    # Labs: "<number> <supported unit>"
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*([A-Za-zµμ%][A-Za-z0-9µμ/%^._]*(?:\s*/\s*[A-Za-z0-9]+)?)", plain):
        unit = normalize_lab_unit(m.group(2))
        if unit in SUPPORTED_LAB_UNITS:
            hint = re.sub(r"[^a-z0-9 \-()]+", " ", plain[max(0, m.start() - 45):m.start()].casefold()).strip()
            update.labs.append(LabUpdate(name=hint or None, value=float(m.group(1)), unit=unit))
    lab_keys = [k for k in keys if k.startswith("lab:")]
    if not update.labs and len(lab_keys) == 1 and re.fullmatch(r"\s*\d+(?:\.\d+)?\s*", plain) and "age" not in keys:
        update.labs.append(LabUpdate(name=None, value=float(plain.strip()), unit=None))

    # Answers to pending questions
    answerable = [q for q in pending if q.kind == "manual"]
    if re.search(r"\b(?:no to all|none of (?:these|them)|all no|ellam illa)\b|எல்லாம் இல்லை", plain, re.I):
        update.answers = [AnswerUpdate(key=q.key, answer="no") for q in answerable]
    else:
        numbered = re.findall(r"(?:^|[\s,;])(\d)\s*[).:\-]?\s*(" + "|".join((_UNSURE, _YES, _NO)) + r")(?!\w)", plain, re.I)
        for number, word in numbered:
            idx = int(number) - 1
            if 0 <= idx < len(pending) and pending[idx].kind == "manual":
                ans = _answer_for(word)
                if ans:
                    update.answers.append(AnswerUpdate(key=pending[idx].key, answer=ans))
        if not update.answers and len(pending) == 1 and pending[0].kind == "manual":
            m = re.match(r"\s*(" + "|".join((_UNSURE, _YES, _NO)) + r")(?!\w)", plain, re.I)
            ans = _answer_for(m.group(1)) if m else None
            if ans:
                update.answers.append(AnswerUpdate(key=pending[0].key, answer=ans))
        # Handle a negative or uncertain reply to a single
    # pending lab question without inventing a lab value.
    if len(pending) == 1 and pending[0].kind == "lab":
        answer_text = re.sub(
            r"^\s*1\s*[).:\-]?\s*",
            "",
            plain
        ).strip()

        answer = _answer_for(answer_text)

        if answer in {"no", "unsure"} and not update.labs:
            if pending[0].key not in update.declined_keys:
                update.declined_keys.append(pending[0].key)
    # Declines for lab / sex questions
    if _DECLINE.search(plain) and not update.labs:
        for q in pending:
            if q.kind in {"lab", "structured"} and q.key in {"sex"} | {k for k in keys if k.startswith("lab:")}:
                if len(pending) == 1 or re.search(r"don'?t have|do not have|skip|prefer not|rather not", plain, re.I):
                    update.declined_keys.append(q.key)

    update.trial_reference = _trial_reference(plain)
    has_info = any([update.age, update.sex, update.disease, update.medications, update.no_medications,
                    update.labs, update.answers, update.declined_keys])
    if _GREETING.match(plain) and not has_info:
        update.intent = "greeting"
    elif "?" in plain or _QUESTION_START.match(plain) or (update.trial_reference and not has_info):
        update.intent = "question"
    elif has_info:
        update.intent = "provide_info"
    else:
        update.intent = "other"
    return _guard_update(update, plain)


def ground(update: Update, text: str, pending: list[PendingQuestion] | None = None) -> Update:
    """Drop anything the model proposed that the patient did not actually write."""
    pending = pending or []
    keys = {q.key for q in pending}
    nums = numbers_in(text)
    plain = normalise(text)
    out = update.model_copy(deep=True)

    months_only = re.search(r"\bmonths?\b|\bmos?\b", plain) and not re.search(r"\byears?\b|\byrs?\b|வயது|vayasu|vayathu", plain)
    out.age = update.age if (update.age is not None and float(update.age) in nums and not months_only) else None
    out.sex = update.sex if update.sex and sex_in(text) == update.sex else None

    disease = None
    if update.disease:
        canon = canonical_disease(update.disease)
        if canon:  # keep only if the patient wrote a word for that very disease
            if any(_has_term(text, w) for w in DISEASE_SYNONYMS[canon]):
                disease = canon
        elif normalise(update.disease) and normalise(update.disease) in plain:
            disease = update.disease.strip()  # written by the patient, but not a supported disease
    out.disease = disease

    if update.medications:
        meds = [m for m in update.medications if normalise(m) and normalise(m) in plain]
        out.medications = meds or None
    out.no_medications = update.no_medications and bool(re.search(r"\bno\b|\bnone\b|\bnot\b|illa|illai|இல்லை|nothing", plain))
    out.medication_history_complete = update.medication_history_complete if (out.medications or out.no_medications) else None
    out.labs = [lab for lab in update.labs if float(lab.value) in nums]
    out.answers = [a for a in update.answers if a.key in keys]
    out.declined_keys = [k for k in update.declined_keys if k in keys]
    out.city = update.city if update.city and normalise(update.city) in plain else None
    out.state = update.state if update.state and normalise(update.state) in plain else None
    ref = update.trial_reference
    out.trial_reference = _trial_reference(text)
    return _guard_update(out, text)


def merge_fallback(primary: Update, rules: Update) -> Update:
    """Use rule-based values where the model returned nothing (age/sex/disease/refs)."""
    out = primary.model_copy(deep=True)
    if rules.trial_reference is not None:
        out.trial_reference = rules.trial_reference
    for name in ("age", "sex", "disease", "trial_reference"):
        if getattr(out, name) is None and getattr(rules, name) is not None:
            setattr(out, name, getattr(rules, name))
    if not out.answers and rules.answers:
        out.answers = rules.answers
    if not out.labs and rules.labs:
        out.labs = rules.labs
    if not out.declined_keys and rules.declined_keys:
        out.declined_keys = rules.declined_keys
    if not out.medications and not out.no_medications and (rules.medications or rules.no_medications):
        out.medications, out.no_medications = rules.medications, rules.no_medications
        out.medication_history_complete = rules.medication_history_complete
    return out
