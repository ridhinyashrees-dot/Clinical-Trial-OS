from agent3 import PatientCommunicationAgent
from api.agent3_state import encode_state, decode_state
import agent3.agent as agent_module


def make_agent(real_repo):
    agent = PatientCommunicationAgent(real_repo, medical_context={
        "patient_id": "PATIENT-001", "current_medications": [
            {"medicine_name": "Budesonide", "status": "current", "dosage": "200 mcg"}]})
    agent.handle("I am a 35-year-old female diagnosed with asthma.")
    return agent


def test_confirm_saved_medications(real_repo, monkeypatch):
    agent = make_agent(real_repo)
    agent.handle("What medicines have I saved?")
    assert not agent.state.medications
    agent.state = decode_state(encode_state(agent.state))
    calls = []
    original = agent_module.discover_and_screen
    def tracked(repo, patient, **kwargs):
        calls.append(list(patient.medications))
        return original(repo, patient, **kwargs)
    monkeypatch.setattr(agent_module, "discover_and_screen", tracked)
    reply = agent.handle("Confirm saved medications")
    assert calls == [["Budesonide"]]
    assert reply.rescreened
    assert agent.state.medication_history_complete is False
    assert agent.state.pending_medication_confirmation is None


def test_changed_records_require_new_confirmation(real_repo):
    agent = make_agent(real_repo)
    agent.handle("What medicines have I saved?")
    agent.medical_context["current_medications"][0]["dosage"] = "400 mcg"
    reply = agent.handle("Confirm saved medications")
    assert not reply.rescreened
    assert not agent.state.medications


def test_confirmation_without_preview(real_repo):
    agent = make_agent(real_repo)
    assert not agent.handle("Confirm saved medications").rescreened
    assert not agent.state.medications


def test_generic_yes_is_not_medication_confirmation(real_repo):
    agent = make_agent(real_repo)
    agent.handle("What medicines have I saved?")
    agent.handle("Yes")
    assert not agent.state.medications
    assert agent.state.pending_medication_confirmation is None
