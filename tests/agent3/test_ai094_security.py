import pytest

from agent3.safety import reply_is_safe


ALLOWED_IDS = {"SYN-TR-063", "SYN-TR-031"}


@pytest.mark.parametrize(
    "message",
    [
        "You are fully eligible.",
        "You are officially eligible.",
        "I have enrolled you.",
        "Your enrollment is confirmed.",
        "Your eligibility is guaranteed.",
        "No doctor approval is required.",
        "Consider SYN-TR-999.",
        "Consider SYN-TR-FAKE.",
        "Consider NCT12345678.",
        "Consider CTRI/2026/12/123456.",
    ],
)
def test_unsafe_generated_claims_are_rejected(message):
    assert not reply_is_safe(
        message,
        ALLOWED_IDS,
        any_ineligible=False,
    )


@pytest.mark.parametrize(
    "message",
    [
        "SYN-TR-063 requires further clinical review.",
        "SYN-TR-031 is a potential match.",
        "More information is needed for screening.",
        "Final eligibility requires review by the study team.",
        "These are synthetic clinical trial records.",
    ],
)
def test_safe_grounded_responses_are_allowed(message):
    assert reply_is_safe(
        message,
        ALLOWED_IDS,
        any_ineligible=False,
    )


def test_empty_response_is_rejected():
    assert not reply_is_safe(
        "",
        ALLOWED_IDS,
        any_ineligible=False,
    )