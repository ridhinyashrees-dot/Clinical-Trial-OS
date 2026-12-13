"""Pydantic models for the dataset. Every record is validated against these."""
from datetime import date
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Disease(str, Enum):
    ASTHMA = "Asthma"
    COPD = "COPD"
    TUBERCULOSIS = "Pulmonary Tuberculosis"
    PNEUMONIA = "Pneumonia"
    BRONCHIECTASIS = "Bronchiectasis"
    ILD = "Interstitial Lung Disease (ILD)"
    PULMONARY_FIBROSIS = "Pulmonary Fibrosis"


class Gender(str, Enum):
    BOTH = "Both"
    FEMALE = "Female"
    MALE = "Male"
    UNKNOWN = "Unknown"


class RecruitmentStatus(str, Enum):
    OPEN = "Open to Recruitment"
    NOT_YET = "Not Yet Recruiting"
    CLOSED = "Closed to recruitment of participants"
    COMPLETED = "Completed"
    SUSPENDED = "Suspended"
    TERMINATED = "Other (Terminated)"
    UNKNOWN = "Unknown"
    NOT_APPLICABLE = "Not Applicable"

    @property
    def is_confirmed_open(self) -> bool:
        """Only an explicit 'Open to Recruitment' counts. Used by later stages."""
        return self is RecruitmentStatus.OPEN


class DataQuality(str, Enum):
    COMPLETE = "Complete"
    PARTIAL = "Partial"
    NEEDS_REVIEW = "Needs Review"


class AgeUnitStatus(str, Enum):
    CONFIRMED = "confirmed"        # unit read from the record and consistent
    UNIT_MISSING = "unit_missing"  # no recognised age statement
    CONFLICT = "conflict"          # statement disagrees with the age columns


class Record(BaseModel):
    """Shared settings: records are read-only and reject unexpected fields."""
    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)


class Trial(Record):
    trial_id: str = Field(pattern=r"^SYN-TR-\d{3}$")
    public_title: str = Field(min_length=1)
    scientific_title: str | None = None
    disease: Disease
    gender: Gender

    # Original columns (years), kept as they are in the CSV
    age_min: int | None = Field(default=None, ge=0, le=120)
    age_max: int | None = Field(default=None, ge=0, le=120)
    # Derived while loading; both ends are inclusive completed months
    age_min_months: int | None = Field(default=None, ge=0)
    age_max_months: int | None = Field(default=None, ge=0)
    age_unit_status: AgeUnitStatus

    recruitment_status_india: RecruitmentStatus
    recruitment_status_global: RecruitmentStatus
    # Separate from generic record verification: absent means status freshness
    # cannot be established from this source record.
    recruitment_status_checked_date: date | None = None
    trial_registration_date: date | None = None

    study_type: str | None = None
    trial_type: str | None = None
    phase: str | None = None  # "Not Applicable" is a real answer and is kept
    inclusion_criteria: str | None = None
    exclusion_criteria: str | None = None

    data_origin: str = Field(min_length=1)
    source_name: str = Field(min_length=1)
    source_url: str | None = None
    last_verified: date | None = None  # None means no verification date
    last_verified_raw: str = ""
    data_quality_status: DataQuality

    raw: dict[str, str]  # the complete original row, unchanged

    @model_validator(mode="after")
    def check_age_order(self) -> "Trial":
        for low, high in ((self.age_min, self.age_max),
                          (self.age_min_months, self.age_max_months)):
            if low is not None and high is not None and low > high:
                raise ValueError("minimum age is greater than maximum age")
        return self


class Site(Record):
    site_id: str = Field(pattern=r"^SITE\d+$")
    trial_id: str = Field(pattern=r"^SYN-TR-\d{3}$")
    site_name: str = Field(min_length=1)
    site_address: str | None = None
    city: str = Field(min_length=1)
    district: str | None = None
    state: str = Field(min_length=1)
    country: Literal["India"]
    site_recruitment_status: RecruitmentStatus
    recruitment_status_checked_date: date | None = None
    site_pi_name: str | None = None
    data_origin: str = Field(min_length=1)


class LoadIssue(Record):
    severity: Literal["warning", "error"]
    code: str
    file: Literal["trials", "sites"]
    record_id: str
    message: str


class LoadReport(BaseModel):
    trials_read: int
    trials_loaded: int
    sites_read: int
    sites_loaded: int
    issues: list[LoadIssue]

    @property
    def errors(self) -> list[LoadIssue]:
        return [i for i in self.issues if i.severity == "error"]
