
from enum import Enum
import math
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator


# 1. Patient Information
class PatientInfo(BaseModel):
    patient_id: Optional[str] = None
    age: Optional[int] = Field(default=None, gt=0, le=120)
    sex: Optional[str] = None
    diagnosis: Optional[str] = None

    medications: list[str] = Field(default_factory=list)
    medication_history_complete: Optional[bool] = None

    lab_values: dict[str, float] = Field(default_factory=dict)
    lab_units: dict[str, str] = Field(default_factory=dict)

    @field_validator("lab_values")
    @classmethod
    def lab_values_must_be_finite(cls, values: dict[str, float]) -> dict[str, float]:
        if any(not math.isfinite(value) for value in values.values()):
            raise ValueError("laboratory values must be finite numbers")
        return values


# 2. Individual Trial Criterion
class TrialCriterion(BaseModel):
    criterion_id: str
    description: str
    category: str
    parameter: Optional[str] = None
    operator: Optional[str] = None
    value: Optional[float] = None
    unit: Optional[str] = None


# 3. Trial Inclusion and Exclusion Criteria
class TrialCriteria(BaseModel):
    inclusion_criteria: list[TrialCriterion] = Field(
        default_factory=list
    )

    exclusion_criteria: list[TrialCriterion] = Field(
        default_factory=list
    )


# 4. Criterion Evaluation Status
class EvaluationStatus(str, Enum):
    MET = "met"
    NOT_MET = "not_met"
    UNKNOWN = "unknown"


class MedicationMatchEvidence(BaseModel):
    patient_medication: Optional[str] = None
    trial_medication_criterion: Optional[str] = None
    source_dataset: str
    source_identifier: str
    evidence_role: str
    match_type: str
    verification_status: str
    source_url: Optional[str] = None
    matched_ingredient: Optional[str] = None
    atc_code: Optional[str] = None
    atc_class: Optional[str] = None
    provenance_method: Optional[str] = None
    rxcui: Optional[str] = None


# 5. Individual Criterion Evaluation
class CriterionEvaluation(BaseModel):
    criterion_id: str
    description: str
    status: EvaluationStatus
    reason: str
    patient_value: Optional[str] = None
    required_value: Optional[str] = None
    medication_match_evidence: list[MedicationMatchEvidence] = Field(default_factory=list)
    manual_review_required: bool = False

    @model_validator(mode="after")
    def unknown_requires_manual_review(self):
        """UNKNOWN means the criterion is unresolved under Agent 2's review policy."""
        if self.status is EvaluationStatus.UNKNOWN:
            self.manual_review_required = True
        return self


# 6. Final Screening Status
class ScreeningStatus(str, Enum):
    ELIGIBLE = "eligible"
    INELIGIBLE = "ineligible"
    NEEDS_MORE_INFORMATION = "needs_more_information"


# 7. Final Screening Result

class ScreeningResult(BaseModel):
    patient_id: Optional[str] = None
    status: ScreeningStatus
    evaluations: list[CriterionEvaluation] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    manual_review_required: bool = False
    manual_review_criteria: list[TrialCriterion] = Field(default_factory=list)
    summary: str

    @model_validator(mode="after")
    def unresolved_results_require_manual_review(self):
        """Keep aggregate review state aligned with criterion-level uncertainty."""
        if (self.manual_review_criteria
                or any(item.manual_review_required or item.status is EvaluationStatus.UNKNOWN
                       for item in self.evaluations)):
            self.manual_review_required = True
        return self
