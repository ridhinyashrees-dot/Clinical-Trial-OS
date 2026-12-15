"""Fixtures for Agent 3 tests: the real bundled dataset and a scripted fake LLM."""
from pathlib import Path

import pytest

from agent1.repository import TrialRepository
from agent3 import PatientCommunicationAgent
from agent3.llm import Agent3LLMError
from agent3.schemas import Update

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def real_repo():
    return TrialRepository.from_csv(
        ROOT / "data/raw/indian_respiratory_trials_cleaned.csv",
        ROOT / "data/raw/trial_sites_cleaned.csv")


class FakeBackend:
    """Scripted stand-in for Gemini. Records calls; never touches the network."""

    def __init__(self, extractions=None, explanation=None, fail=False, rephrase=None):
        self.extractions = list(extractions or [])
        self.explanation = explanation
        self.fail = fail
        self.rephrase = rephrase
        self.explain_calls = []

    def extract(self, text, pending, history):
        if self.fail:
            raise Agent3LLMError("down")
        return self.extractions.pop(0) if self.extractions else Update(intent="other")

    def explain(self, facts, language, user_question, history):
        if self.fail:
            raise Agent3LLMError("down")
        self.explain_calls.append((facts, user_question))
        return self.explanation or ""

    def rephrase_questions(self, items, language):
        if self.fail:
            raise Agent3LLMError("down")
        return self.rephrase(items, language) if self.rephrase else []


@pytest.fixture
def fake_backend():
    return FakeBackend


@pytest.fixture
def offline_agent(real_repo):
    return PatientCommunicationAgent(real_repo, backend=None)
