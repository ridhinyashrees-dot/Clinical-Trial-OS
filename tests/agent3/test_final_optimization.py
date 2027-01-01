from agent3 import PatientCommunicationAgent

from agent3.explainer import facts_for_llm
from agent1.tools import search_trials


def test_direct_trial_search_preserves_matches(real_repo):
    result = search_trials(
        real_repo,
        {
            "disease": "asthma",
            "include_related": False,
        },
    )

    expected = [
        trial.trial_id
        for trial in real_repo.all_trials()
        if trial.disease.value == "Asthma"
    ]

    assert result.total == len(expected)

    assert [
        trial.trial_id
        for trial in result.trials
    ] == expected


def test_existing_discovery_skips_external_extraction(
    real_repo,
):
    agent = PatientCommunicationAgent(real_repo)

    agent.handle(
        "I am a 35-year-old female diagnosed with asthma."
    )

    class UnexpectedBackend:
        def extract(self, *args, **kwargs):
            raise AssertionError(
                "External extraction was unnecessary."
            )

    agent.backend = UnexpectedBackend()

    reply = agent.handle(
        "Find suitable trials for me."
    )

    assert reply.status == "answer"
    assert not reply.rescreened
    assert agent.state.displayed_trial_ids


def test_tamil_discovery_recognition():
    assert PatientCommunicationAgent._is_discovery_request(
        "பொருத்தமான மருத்துவ ஆய்வுகள்"
    )


def test_tanglish_discovery_recognition():
    assert PatientCommunicationAgent._is_discovery_request(
        "Enakku suitable trial edhu?"
    )


def test_structured_payload_omits_raw_patient_values(
    real_repo,
):
    agent = PatientCommunicationAgent(real_repo)

    agent.state.age = 37
    agent.state.sex = "Female"
    agent.state.disease = "Asthma"
    agent.state.medications = ["PRIVATE-DEMO-MEDICINE"]
    agent.state.city = "PRIVATE-DEMO-CITY"

    facts = facts_for_llm(
        agent.state,
        [],
        real_repo,
    )

    serialized = str(facts)

    assert "PRIVATE-DEMO-MEDICINE" not in serialized
    assert "PRIVATE-DEMO-CITY" not in serialized
    assert "Female" not in serialized
    assert "Asthma" not in serialized

    assert facts["patient_context"]["age_available"]
    assert facts["patient_context"]["condition_available"]


def test_saved_context_cannot_cross_patient_boundary(
    real_repo,
):
    agent = PatientCommunicationAgent(
        real_repo,
        patient_id="PATIENT-A",
        medical_context={
            "patient_id": "PATIENT-B",
            "current_medications": [
                {
                    "medicine_name": "PRIVATE-PATIENT-B-MEDICINE",
                    "status": "current",
                }
            ],
        },
    )

    reply = agent.handle(
        "What medicines have I saved?"
    )

    assert "PRIVATE-PATIENT-B-MEDICINE" not in reply.message
    assert not agent.state.medications
    assert agent.state.pending_medication_confirmation is None

def test_gender_correction_rescreens_trials(real_repo):
    agent = PatientCommunicationAgent(real_repo)

    agent.handle(
        "I am a 35-year-old female diagnosed with asthma."
    )

    assert agent.state.sex == "Female"

    reply = agent.handle(
        "Sorry I am not female I am male"
    )

    assert agent.state.sex == "Male"
    assert reply.rescreened is True

    agent.handle("Find suitable trials for me.")

    assert "SYN-TR-059" not in (
        agent.state.displayed_trial_ids or []
    )

    assert all(
        real_repo.get(item.trial_id).gender.value
        != "Female"
        for item in agent.state.report.reports
    )


def test_reverse_gender_correction():
    from agent3.extraction import sex_in

    assert sex_in(
        "I am not male, I am female"
    ) == "female"


def test_negated_gender_is_not_recorded():
    from agent3.extraction import sex_in

    assert sex_in("I am not female") is None
    assert sex_in("I am not male") is None