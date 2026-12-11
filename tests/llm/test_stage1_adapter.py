"""Adapter tests use fake model responses; they do not call Google."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import pytest
from langchain_core.messages import AIMessage
from agent1.llm.assistant import Assistant
from agent1.llm.models import Extraction
from conftest import site_row, trial_row


class FakeModel:
    def __init__(self, *answers):
        self.answers = list(answers)

    def with_structured_output(self, schema):
        return self

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def extraction(**fields):
    return Extraction(**({"intent": "trial_search"} | fields))


@pytest.fixture
def repo(load):
    return load(trials=[trial_row()], sites=[site_row()])


def test_fixed_pipeline_calls_existing_tools(repo):
    model = FakeModel(extraction(age=34, age_unit="years", gender="female",
                                 disease="asthma", preferred_city="Chennai"))
    assistant = Assistant(model, repo)
    result = assistant.handle("I am a 34 year old woman with asthma in Chennai")
    assert result.status == "results"
    assert result.tools_executed == ["search_trials", "filter_trials", "rank_trials", "validate_trial_source"]
    assert [x.trial.trial_id for x in result.matches] == ["SYN-TR-901"]
    assert result.eligibility_status == "not_assessed"
    assert "synthetic" in result.disclaimer.lower()


def test_missing_age_asks_clarification(repo):
    model = FakeModel(extraction(disease="asthma"))
    assistant = Assistant(model, repo)
    result = assistant.handle("I have asthma")
    assert result.status == "clarification_needed"
    assert "age" in result.missing_fields
    assert result.tools_executed == []


def test_ungrounded_disease_is_removed(repo):
    model = FakeModel(extraction(age=34, age_unit="years", gender="female",
                                 disease="COPD", preferred_city="Mumbai"))
    assistant = Assistant(model, repo)
    result = assistant.handle("I am a 34 year old woman with asthma in Chennai")
    assert result.status == "clarification_needed"
    assert result.patient.disease is None
    assert result.patient.preferred_city is None


def test_emergency_guard_does_not_call_model(repo):
    model = FakeModel()
    assistant = Assistant(model, repo)
    result = assistant.handle("I cannot breathe")
    assert result.status == "emergency"
    assert model.answers == []


def test_model_cannot_add_trial_facts_to_response(repo):
    model = FakeModel(
        extraction(age=34, age_unit="years", gender="female", disease="asthma"),
        extraction(intent="follow_up"),
        AIMessage(content="SYN-TR-555 is eligible and guaranteed to work"),
    )
    assistant = Assistant(model, repo)
    assistant.handle("I am a 34 year old woman with asthma")
    response = assistant.handle("Am I eligible?")
    assert response.status == "unsupported"
    assert "SYN-TR-555" not in response.model_dump_json()
    assert "eligible and guaranteed" not in response.message


def test_follow_up_tool_call_uses_existing_get_details(repo):
    first = extraction(age=34, age_unit="years", gender="female", disease="asthma")
    follow_up = extraction(intent="follow_up")
    tool_request = AIMessage(content="", tool_calls=[{
        "name": "get_trial_details", "args": {"trial_id": "SYN-TR-901"}, "id": "call-1"
    }])
    model = FakeModel(first, follow_up, tool_request, AIMessage(content="done"))
    assistant = Assistant(model, repo)
    assistant.handle("I am a 34 year old woman with asthma")
    response = assistant.handle("Show me SYN-TR-901 details")
    assert response.status == "details"
    assert response.details.trial.trial_id == "SYN-TR-901"
    assert "get_trial_details" in response.tools_executed
