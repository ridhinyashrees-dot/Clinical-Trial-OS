"""Data models for Agent 3: extracted updates, questions, state and replies."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from integration.pipeline import PipelineReport


class Language(str, Enum):
    EN = "en"
    TA = "ta"
    TANGLISH = "tanglish"


class LabUpdate(BaseModel):
    """A lab value the patient stated. ``name`` None means 'the lab I just asked about'."""

    name: str | None = None
    value: float
    unit: str | None = None


class AnswerUpdate(BaseModel):
    """The patient's answer to one question Agent 3 asked (identified by key)."""

    key: str
    answer: Literal["yes", "no", "unsure"]


class Update(BaseModel):
    """Details found in ONE patient message (LLM structured output or rule-based)."""

    model_config = ConfigDict(extra="ignore")

    intent: Literal["provide_info", "question", "greeting", "other"] = "provide_info"
    age: int | None = Field(default=None, description="Age in whole years, only if stated")
    sex: Literal["female", "male"] | None = None
    disease: str | None = None
    medications: list[str] | None = None
    no_medications: bool = False
    medication_history_complete: bool | None = None
    labs: list[LabUpdate] = Field(default_factory=list)
    answers: list[AnswerUpdate] = Field(default_factory=list)
    declined_keys: list[str] = Field(
        default_factory=list,
        description="Keys of questions the patient says they cannot or will not answer",
    )
    city: str | None = None
    state: str | None = None
    trial_reference: str | None = Field(
        default=None, description="A trial ID such as SYN-TR-029, or an ordinal like 'second'"
    )
    urgent_symptoms: bool = False


@dataclass
class PendingQuestion:
    """A question Agent 3 has asked and is waiting for."""

    key: str            # age | sex | disease | medications | lab:<param> | manual:<norm text>
    kind: str           # essential | structured | lab | manual
    text: str           # criterion description or topic
    group: str = ""     # inclusion | exclusion (manual only)
    param: str | None = None
    unit: str | None = None
    count: int = 1      # in how many focus trials this item appears


@dataclass
class SelfReport:
    """A patient answer Agent 2 cannot use (manual-review item). Kept for the study team."""

    description: str
    group: str
    answer: str  # yes | no | unsure | declined


@dataclass
class ConversationState:
    patient_id: str = "PATIENT-001"
    age: int | None = None
    sex: str | None = None            # "Female" | "Male"
    disease: str | None = None        # canonical Agent 1 disease value
    city: str | None = None
    state_name: str | None = None
    medications: list[str] = field(default_factory=list)
    medication_history_complete: bool | None = None
    lab_values: dict[str, float] = field(default_factory=dict)
    lab_units: dict[str, str] = field(default_factory=dict)
    sex_skipped: bool = False
    language: Language = Language.EN
    self_reported: dict[str, SelfReport] = field(default_factory=dict)
    asked: list[str] = field(default_factory=list)
    answered: set[str] = field(default_factory=set)
    pending: list[PendingQuestion] = field(default_factory=list)
    focus_trial_id: str | None = None
    history: list[tuple[str, str]] = field(default_factory=list)
    report: PipelineReport | None = None
    manual_questions_asked: int = 0
    displayed_trial_ids: list[str] | None = None
    pending_medication_confirmation: str | None = None


@dataclass
class Agent3Reply:
    message: str
    status: str  # screened | rescreened | asked | answer | emergency | info | error
    language: Language
    rescreened: bool = False
    asked_keys: list[str] = field(default_factory=list)
    report: PipelineReport | None = None
