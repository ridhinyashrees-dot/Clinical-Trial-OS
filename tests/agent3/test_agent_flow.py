"""Full Agent 3 flow on the real bundled dataset, through the real Agent 1 + Agent 2 pipeline."""
import re

import pytest

import agent3.agent as agent_module
from agent2.schemas import EvaluationStatus, PatientInfo
from agent3 import PatientCommunicationAgent
from agent3.llm import Agent3LLMError
from agent3.schemas import AnswerUpdate, Language, Update
from integration.pipeline import discover_and_screen

FIRST = "I am a 30 year old woman with asthma"
LAB = "serum 25-hydroxyvitamin d"


def _item(report, trial_id):
    return next(r for r in report.reports if r.trial_id == trial_id)


def _status(item, desc_part):
    return next(e.status for e in item.inclusion_evaluations + item.exclusion_evaluations
                if desc_part in e.description)


# --- Agent 3 consumes Agent 2's actual output ---------------------------------
def test_first_message_runs_real_pipeline_and_reports_agent2_status(offline_agent, real_repo):
    reply = offline_agent.handle(FIRST)
    direct = discover_and_screen(real_repo, PatientInfo(
        patient_id="PATIENT-001", age=30, sex="Female", diagnosis="Asthma"))
    assert reply.rescreened and reply.report is not None
    assert [(r.trial_id, r.screening_status) for r in reply.report.reports] == \
           [(r.trial_id, r.screening_status) for r in direct.reports]
    top = reply.report.reports[0]
    assert top.trial_id in reply.message and top.screening_status.value == "needs_more_information"
    assert "more information needed" in reply.message


def test_never_claims_eligibility_in_any_language(real_repo):
    for text in (FIRST, "எனக்கு 30 வயது, ஆஸ்துமா, நான் பெண்", "enakku 30 vayasu, asthma, naan female"):
        agent = PatientCommunicationAgent(real_repo)
        message = agent.handle(text).message.casefold()
        for phrase in ("you are eligible", "you qualify", "you can join", "you will be accepted"):
            assert phrase not in message


def test_ineligible_trials_are_reported_as_agent2_reports_them(offline_agent):
    reply = offline_agent.handle(FIRST)
    child_trial = _item(reply.report, "SYN-TR-047")  # age band 6-9; Agent 2 says ineligible
    assert child_trial.screening_status.value == "ineligible"
    detail = offline_agent.handle("tell me about SYN-TR-047").message
    assert "not met" in detail.casefold() and "Age 6 to 9 years" in detail


# --- Re-screening --------------------------------------------------------------
def test_lab_answer_triggers_rescreen_that_changes_agent2_result(offline_agent, real_repo):
    first = offline_agent.handle(FIRST)
    assert _status(_item(first.report, "SYN-TR-029"), "25-hydroxyvitamin") is EvaluationStatus.UNKNOWN
    reply = offline_agent.handle("my vitamin D is 15 ng/mL")
    assert reply.rescreened
    assert _status(_item(reply.report, "SYN-TR-029"), "25-hydroxyvitamin") is EvaluationStatus.MET
    direct = discover_and_screen(real_repo, PatientInfo(
        patient_id="PATIENT-001", age=30, sex="Female", diagnosis="Asthma",
        lab_values={LAB: 15.0}, lab_units={LAB: "ng/ml"}))
    assert [r.screening_status for r in reply.report.reports] == [r.screening_status for r in direct.reports]
    assert "now known" in reply.message


def test_high_lab_value_is_reported_not_met_by_agent2(offline_agent):
    offline_agent.handle(FIRST)
    reply = offline_agent.handle("vitamin D 35 ng/mL")
    assert _status(_item(reply.report, "SYN-TR-029"), "25-hydroxyvitamin") is EvaluationStatus.NOT_MET
    assert _item(reply.report, "SYN-TR-029").screening_status.value == "ineligible"
    assert "ineligible" not in reply.message.casefold().replace("not eligible", "")  # no own verdict words


def test_age_change_triggers_rescreen_and_names_status_change(offline_agent):
    offline_agent.handle(FIRST)
    reply = offline_agent.handle("Sorry, I am actually 70 years old")
    assert reply.rescreened and offline_agent.state.age == 70
    assert "SYN-TR-029" in reply.message and "->" in reply.message


def test_restating_known_facts_does_not_rescreen(offline_agent, monkeypatch):
    offline_agent.handle(FIRST)
    calls = []
    real = agent_module.discover_and_screen
    monkeypatch.setattr(agent_module, "discover_and_screen", lambda *a, **k: calls.append(1) or real(*a, **k))
    reply = offline_agent.handle("I am 30 years old")
    assert calls == [] and not reply.rescreened


def test_manual_review_answers_are_remembered_but_do_not_change_agent2(
    offline_agent, monkeypatch
):
    first = offline_agent.handle(FIRST)

    before = [
        (r.trial_id, r.screening_status)
        for r in first.report.reports
    ]

    calls = []
    real = agent_module.discover_and_screen

    monkeypatch.setattr(
        agent_module,
        "discover_and_screen",
        lambda *a, **k: calls.append(1) or real(*a, **k)
    )

    # Answer the initial lab question.
    assert len(first.asked_keys) == 1
    assert first.asked_keys[0].startswith("lab:")

    reply = offline_agent.handle("1 no")

    # Answer two manual questions in separate turns.
    for _ in range(2):
        assert len(reply.asked_keys) == 1

        key = reply.asked_keys[0]

        assert key.startswith("manual:")

        reply = offline_agent.handle("1 no")

        assert key in offline_agent.state.self_reported
        assert offline_agent.state.self_reported[key].answer == "no"

    assert calls == []

    assert len(offline_agent.state.self_reported) == 2

    assert "does not change the result" in reply.message

    assert before == [
        (r.trial_id, r.screening_status)
        for r in reply.report.reports
    ]
# --- Memory / no repeated questions --------------------------------------------
def test_no_question_is_ever_asked_twice(offline_agent):
    offline_agent.handle(FIRST)
    for _ in range(8):
        offline_agent.handle("no to all")
    asked = offline_agent.state.asked
    assert len(asked) == len(set(asked))
    assert offline_agent.state.manual_questions_asked <= 5


def test_answered_lab_is_not_asked_again(offline_agent):
    offline_agent.handle(FIRST)
    offline_agent.handle("vitamin D 15 ng/mL")
    reply = offline_agent.handle("no to all")
    assert "25-hydroxyvitamin" not in reply.message


def test_declining_a_question_stops_it_being_asked(offline_agent):
    offline_agent.handle(FIRST)
    offline_agent.handle("I don't have the vitamin D result")
    assert f"lab:{LAB}" in offline_agent.state.answered
    assert "25-hydroxyvitamin" not in offline_agent.handle("no to all").message


def test_details_given_across_turns_are_combined(offline_agent):
    r1 = offline_agent.handle("I have asthma")
    assert r1.status == "asked" and "age" in r1.message
    r2 = offline_agent.handle("32")
    assert offline_agent.state.age == 32 and r2.rescreened


def test_conversation_context_kept_for_follow_up(offline_agent):
    offline_agent.handle(FIRST)
    offline_agent.handle("tell me about SYN-TR-045")
    assert offline_agent.state.focus_trial_id == "SYN-TR-045"
    assert offline_agent.state.age == 30 and offline_agent.state.disease == "Asthma"


def test_second_trial_reference_by_number(offline_agent):
    offline_agent.handle(FIRST)
    assert "SYN-TR-045" in offline_agent.handle("explain the second trial").message


# --- Safety / errors --------------------------------------------------------------
def test_emergency_gets_urgent_advice_and_keeps_memory(offline_agent):
    offline_agent.handle(FIRST)
    reply = offline_agent.handle("I can't breathe")
    assert reply.status == "emergency" and "112" in reply.message and not reply.rescreened
    assert offline_agent.state.age == 30


@pytest.mark.parametrize("text", ["மூச்சு விட முடியவில்லை", "moochu vida mudiyala"])
def test_emergency_in_tamil_and_tanglish(offline_agent, text):
    reply = offline_agent.handle(text)
    assert reply.status == "emergency" and "112" in reply.message


def test_unsupported_disease_is_explained_not_crashed(offline_agent):
    reply = offline_agent.handle("I am 30 and have diabetes")
    assert reply.status == "asked" and "Asthma" in reply.message and offline_agent.state.report is None


def test_invalid_age(offline_agent):
    assert "valid age" in offline_agent.handle("I am 200 years old with asthma").message


def test_unknown_trial_id(offline_agent):
    offline_agent.handle(FIRST)
    assert "could not find" in offline_agent.handle("what about SYN-TR-999?").message


# --- Languages ---------------------------------------------------------------------
def test_tamil_conversation_replies_in_tamil(real_repo):
    agent = PatientCommunicationAgent(real_repo)
    reply = agent.handle("எனக்கு 30 வயது, ஆஸ்துமா, நான் பெண்")
    assert reply.language is Language.TA and "திரையிடல்" in reply.message
    assert agent.state.age == 30 and agent.state.sex == "Female"
    follow = agent.handle("vitamin D 15 ng/mL")
    assert "SYN-TR-029" in follow.message


def test_tanglish_conversation_replies_in_tanglish(real_repo):
    agent = PatientCommunicationAgent(real_repo)
    reply = agent.handle("enakku 30 vayasu, asthma irukku, naan female")
    assert reply.language is Language.TANGLISH and "Screening result" in reply.message
    assert "SYN-TR-029" in agent.handle("vitamin D 15 ng/mL").message


# --- With a (fake) language model ---------------------------------------------------
def test_llm_text_that_decides_eligibility_is_rejected(real_repo, fake_backend):
    backend = fake_backend(explanation="Great news, you are eligible and you can join SYN-TR-029!")
    reply = PatientCommunicationAgent(real_repo, backend).handle(FIRST)
    assert "you are eligible" not in reply.message.casefold() and "Great news" not in reply.message
    assert backend.explain_calls  # it was asked, and rejected


def test_llm_text_with_invented_trial_is_rejected(real_repo, fake_backend):
    backend = fake_backend(explanation="Try SYN-TR-999, it is perfect.")
    assert "SYN-TR-999" not in PatientCommunicationAgent(real_repo, backend).handle(FIRST).message


def test_safe_llm_summary_is_shown(real_repo, fake_backend):
    backend = fake_backend(explanation="These studies look at asthma care. The checking program needs more information.")
    assert "These studies look at asthma care" in PatientCommunicationAgent(real_repo, backend).handle(FIRST).message


def test_llm_extraction_is_grounded_against_patient_words(real_repo, fake_backend):
    hallucinated = Update(age=99, sex="male", disease="Asthma")
    agent = PatientCommunicationAgent(real_repo, fake_backend(extractions=[hallucinated]))
    reply = agent.handle("I have asthma")
    assert agent.state.age is None and agent.state.sex is None and reply.status == "asked"


def test_llm_maps_answers_to_pending_question_keys(
    real_repo, fake_backend
):
    agent = PatientCommunicationAgent(real_repo)

    first = agent.handle(FIRST)

    assert len(first.asked_keys) == 1
    assert first.asked_keys[0].startswith("lab:")

    # Complete the first question before manual review.
    reply = agent.handle("1 no")

    assert len(reply.asked_keys) == 1

    key = reply.asked_keys[0]

    assert key.startswith("manual:")

    assert any(
        q.key == key and q.kind == "manual"
        for q in agent.state.pending
    )

    agent.backend = fake_backend(
        extractions=[
            Update(
                answers=[
                    AnswerUpdate(
                        key=key,
                        answer="yes"
                    ),
                    AnswerUpdate(
                        key="manual:ghost",
                        answer="no"
                    )
                ]
            )
        ]
    )

    agent.handle(
        "yes to the first one about my asthma treatment"
    )

    assert agent.state.self_reported[key].answer == "yes"

    assert "manual:ghost" not in agent.state.self_reported
def test_llm_failure_falls_back_to_builtin_wording(real_repo, fake_backend):
    agent = PatientCommunicationAgent(real_repo, fake_backend(fail=True))
    reply = agent.handle(FIRST)
    assert reply.rescreened and "SYN-TR-029" in reply.message and "unavailable" in reply.message
    assert "unavailable" not in agent.handle("vitamin D 15 ng/mL").message  # noted once only


def test_reply_message_never_contains_model_leak_markers(offline_agent):
    msg = offline_agent.handle(FIRST).message
    assert not re.search(r"\{[a-z_]+\}", msg)  # no unformatted template fields
