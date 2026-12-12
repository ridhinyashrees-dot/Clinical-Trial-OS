
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# 1. Patient Information
class PatientInfo(BaseModel):
    patient_id: Optional[str] = None
    age: int = Field(gt=0, le=120)
    sex: Optional[str] = None
    diagnosis: Optional[str] = None

    medications: list[str] = Field(default_factory=list)
    medication_history_complete: Optional[bool] = None

    lab_values: dict[str, float] = Field(default_factory=dict)
    lab_units: dict[str, str] = Field(default_factory=dict)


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


# 5. Individual Criterion Evaluation
class CriterionEvaluation(BaseModel):
    criterion_id: str
    description: str
    status: EvaluationStatus
    reason: str
    patient_value: Optional[str] = None
    required_value: Optional[str] = None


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
