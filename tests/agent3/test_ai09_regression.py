"""Regression checks for the reported conversation failures; synthetic data only."""
from agent3 import PatientCommunicationAgent
from api.agent3_state import encode_state, decode_state
import agent3.agent as agent_module


def test_explicit_age_correction_rescreens_and_persists(real_repo, monkeypatch):
    agent = PatientCommunicationAgent(real_repo)
    agent.handle("I am a 35-year-old female from Chennai diagnosed with asthma.")
    assert agent.state.age == 35
    calls = []
    original = agent_module.discover_and_screen
    def tracked(repo, patient, **kwargs):
        calls.append(patient.age)
        return original(repo, patient, **kwargs)
    monkeypatch.setattr(agent_module, "discover_and_screen", tracked)
    reply = agent.handle("Actually, my age is 36, not 35.")
    assert agent.state.age == 36
    assert calls == [36]
    assert reply.rescreened
    assert decode_state(encode_state(agent.state)).age == 36


def test_trial_explanation_contains_grounded_details(real_repo, fake_backend):
    agent = PatientCommunicationAgent(real_repo, fake_backend(
        explanation="Would you like to continue screening?"))
    agent.handle("I am a 35-year-old female from Chennai diagnosed with asthma.")
    agent.handle("Find suitable trials for me.")
    trial_id = agent.state.displayed_trial_ids[0]
    item = next(r for r in agent.state.report.reports if r.trial_id == trial_id)
    reply = agent.handle("Explain the first trial.")
    assert agent.state.focus_trial_id == trial_id
    assert trial_id in reply.message
    assert item.trial_title in reply.message
    assert "synthetic" in reply.message.lower()
