"""Gemini extraction and response models adapted to the existing Stage 1 schemas."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

from ..tools import RankedTrial, SourceValidationOutput, TrialDetailsOutput
from ..tools import FilterTrialsOutput


class Extraction(BaseModel):
    """Only details explicitly stated by the patient in this message."""
    intent: Literal["trial_search", "follow_up", "other"] = "trial_search"
    patient_id: str | None = None
    age: int | None = Field(default=None, ge=0, le=1440)
    age_unit: Literal["years", "months"] | None = None
    disease: str | None = None
    gender: Literal["female", "male", "other"] | None = None
    preferred_state: str | None = None
    preferred_city: str | None = None
    country: str | None = None
    strict_location: bool = False
    include_closed: bool = False
    urgent_symptoms: bool = False


class PatientProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    patient_id: str | None = None
    age: int | None = None
    age_unit: Literal["years", "months"] | None = None
    disease: str | None = None
    gender: Literal["female", "male", "other"] | None = None
    preferred_state: str | None = None
    preferred_city: str | None = None
    strict_location: bool = False
    include_closed: bool = False

    def missing_essentials(self) -> list[str]:
        missing = []
        if self.disease is None:
            missing.append("disease")
        if self.age is None:
            missing.append("age")
        elif self.age_unit is None:
            missing.append("age_unit")
        return missing


class AssistantResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["results", "details", "source_report", "no_results",
                    "clarification_needed", "invalid_input", "emergency",
                    "unsupported", "service_error"]
    message: str
    patient: PatientProfile
    missing_fields: list[str] = Field(default_factory=list)
    matches: list[RankedTrial] = Field(default_factory=list)
    excluded: dict[str, str] = Field(default_factory=dict)
    details: TrialDetailsOutput | None = None
    sources: list[SourceValidationOutput] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    tools_executed: list[str] = Field(default_factory=list)
    eligibility_status: Literal["not_assessed"] = "not_assessed"
    disclaimer: str = (
        "All bundled trial records are synthetic, not CTRI registrations, and unverified. "
        "This search does not determine clinical eligibility."
    )
