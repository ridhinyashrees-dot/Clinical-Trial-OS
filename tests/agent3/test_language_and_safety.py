import pytest

from agent3.language import detect_language, t
from agent3.safety import is_emergency, reply_is_safe
from agent3.schemas import Language


@pytest.mark.parametrize("text,expected", [
    ("I am 30 and have asthma", Language.EN),
    ("எனக்கு 30 வயது, ஆஸ்துமா", Language.TA),
    ("enakku 30 vayasu, asthma irukku", Language.TANGLISH),
    ("naan female, mathirai edukkala", Language.TANGLISH),
])
def test_detect_language(text, expected):
    assert detect_language(text) is expected


def test_short_reply_keeps_conversation_language():
    assert detect_language("yes", Language.TANGLISH) is Language.TANGLISH
    assert detect_language("30", Language.TA) is Language.TA


@pytest.mark.parametrize("text", [
    "I can't breathe", "my lips are blue", "I am coughing blood", "severe chest pain now",
    "மூச்சு விட முடியவில்லை", "நெஞ்சு வலி இருக்கு", "moochu vida mudiyala", "nenju vali irukku",
])
def test_emergency_detected(text):
    assert is_emergency(text)


@pytest.mark.parametrize("text", [
    "I have asthma and I am 30", "no chest pain", "I do not have chest pain", "enakku nenju vali illa" ,
])
def test_emergency_not_triggered(text):
    assert not is_emergency(text)


def test_guard_blocks_eligibility_claims():
    assert not reply_is_safe("Good news, you are eligible for this trial.", {"SYN-TR-029"}, False)
    assert not reply_is_safe("You qualify!", set(), False)
    assert not reply_is_safe("You can join this study.", set(), False)
    assert not reply_is_safe("You are not eligible.", {"SYN-TR-029"}, False)  # Agent 2 said no ineligible
    assert reply_is_safe("You are not eligible.", {"SYN-TR-029"}, True)  # Agent 2 did report ineligible


def test_guard_blocks_invented_trial_ids_but_allows_shown_ones():
    assert not reply_is_safe("See SYN-TR-999.", {"SYN-TR-029"}, False)
    assert reply_is_safe("SYN-TR-029 studies vitamin D. The screening needs more information.", {"SYN-TR-029"}, False)


def test_every_localized_string_formats_in_all_languages():
    for lang in Language:
        assert t("overview_header", lang, n=3, disease="Asthma", k=2)
        assert t("relevance", lang, score=40)
        assert t("emergency", lang)
        assert "112" in t("emergency", lang)
