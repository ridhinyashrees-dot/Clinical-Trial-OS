"""Five validated, reusable tools for Agent 1 trial discovery.

All records in the bundled dataset are synthetic. These tools perform data
retrieval and relevance matching only; they do not determine clinical eligibility.
"""
from __future__ import annotations

from datetime import date
from typing import Literal
import re

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .repository import TrialRepository
from .schemas import RecruitmentStatus, Site, Trial


import pandas as pd


def normalize_missing_values(record: dict) -> dict:
    """Convert Pandas missing values to None without inventing data."""
    cleaned = {}

    for key, value in record.items():
        if pd.isna(value):
            cleaned[key] = None
        else:
            cleaned[key] = value

    return cleaned

class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ToolOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SearchTrialsInput(ToolInput):
    disease: str = Field(min_length=2, max_length=100)
    include_related: bool = False


class FilterTrialsInput(ToolInput):
    age_months: int | None = Field(default=None, ge=0, le=1440)
    gender: Literal["Male", "Female", "Both", "Unknown"] | None = None
    city: str | None = Field(default=None, min_length=2, max_length=100)
    state: str | None = Field(default=None, min_length=2, max_length=100)
    strict_location: bool = False
    recruitment_statuses: list[RecruitmentStatus] | None = None

    @field_validator("city", "state")
    @classmethod
    def clean_location(cls, value: str | None) -> str | None:
        return value.strip().casefold() if value else value


class TrialIdInput(ToolInput):
    trial_id: str = Field(pattern=r"^SYN-TR-\d{3}$")


class TrialIdsInput(ToolInput):
    trial_ids: list[str] = Field(default_factory=list)

    @field_validator("trial_ids")
    @classmethod
    def validate_ids(cls, values: list[str]) -> list[str]:
        for value in values:
            if not re.fullmatch(r"SYN-TR-\d{3}", value):
                raise ValueError(f"Invalid synthetic trial ID: {value}")
        return values

    @model_validator(mode="after")
    def reject_duplicates(self):
        if len(self.trial_ids) != len(set(self.trial_ids)):
            raise ValueError("trial_ids contains duplicate IDs")
        return self


class RankTrialsInput(ToolInput):
    age_months: int | None = Field(default=None, ge=0, le=1440)
    gender: Literal["Male", "Female", "Both", "Unknown"] | None = None
    city: str | None = Field(default=None, min_length=2, max_length=100)
    state: str | None = Field(default=None, min_length=2, max_length=100)

    @field_validator("city", "state")
    @classmethod
    def clean_location(cls, value: str | None) -> str | None:
        return value.strip().casefold() if value else value


class SearchTrialsOutput(ToolOutput):
    requested_disease: str
    matched_disease: str
    trials: list[Trial]
    total: int
    dataset_notice: str = "Synthetic records only; not CTRI registrations or verified trials."


class FilteredTrial(ToolOutput):
    trial: Trial
    matching_sites: list[Site]
    reasons: list[str]


class FilterTrialsOutput(ToolOutput):
    trials: list[FilteredTrial]
    excluded: dict[str, str]
    total: int
    dataset_notice: str = "Synthetic records only; not CTRI registrations or verified trials."


class TrialDetailsOutput(ToolOutput):
    trial: Trial
    sites: list[Site]
    source_validation: str
    dataset_notice: str = "Synthetic records only; not CTRI registrations or verified trials."


class RankedTrial(ToolOutput):
    trial: Trial
    score: int = Field(ge=0, le=100)
    status_group: Literal["A", "B", "C", "D"]
    reasons: list[str]
    matching_sites: list[Site]


class RankTrialsOutput(ToolOutput):
    ranked_trials: list[RankedTrial]
    total: int
    score_explanation: str = (
        "A relevance score for sorting search results, not a probability or clinical eligibility decision."
    )
    dataset_notice: str = "Synthetic records only; not CTRI registrations or verified trials."


class SourceValidationOutput(ToolOutput):
    trial_id: str
    data_origin: str
    source_name: str
    source_url_present: bool
    verification_date_present: bool
    recruitment_status_india: RecruitmentStatus | None = None
    recruitment_status_checked_date: date | None = None
    is_synthetic: bool
    is_verified: Literal[False] = False
    status: Literal["SYNTHETIC_UNVERIFIED"] = "SYNTHETIC_UNVERIFIED"
    message: str


DISEASE_ALIASES = {
    "asthma": "Asthma",
    "copd": "COPD",
    "chronic obstructive pulmonary disease": "COPD",
    "pulmonary tuberculosis": "Pulmonary Tuberculosis",
    "tuberculosis": "Pulmonary Tuberculosis",
    "tb": "Pulmonary Tuberculosis",
    "pneumonia": "Pneumonia",
    "bronchiectasis": "Bronchiectasis",
    "ild": "Interstitial Lung Disease (ILD)",
    "interstitial lung disease": "Interstitial Lung Disease (ILD)",
    "interstitial lung disease (ild)": "Interstitial Lung Disease (ILD)",
    "pulmonary fibrosis": "Pulmonary Fibrosis",
}
RELATED_DISEASES = {
    "Pulmonary Fibrosis": {"Interstitial Lung Disease (ILD)"},
    "Interstitial Lung Disease (ILD)": {"Pulmonary Fibrosis"},
}


def _canonical_disease(value: str) -> str:
    canonical = DISEASE_ALIASES.get(value.strip().casefold())
    if not canonical:
        raise ValueError(f"Unsupported disease '{value}'. No disease mapping is defined.")
    return canonical


def _trial_frame(trials: list[Trial]) -> pd.DataFrame:
    """Create a Pandas view of validated records; source CSVs remain untouched."""
    return pd.DataFrame([t.model_dump(mode="python") for t in trials])


def _site_matches(sites: list[Site], city: str | None, state: str | None) -> list[Site]:
    if not city and not state:
        return sites
    matches = []
    for site in sites:
        city_ok = not city or site.city.casefold() == city
        state_ok = not state or site.state.casefold() == state
        if city_ok and state_ok:
            matches.append(site)
    return matches


def _status_check_note(label: str, checked_date) -> str:
    if checked_date is None:
        return f"{label} freshness cannot be established: no check date is provided."
    return f"{label} check date: {checked_date.isoformat()}."


def search_trials(repo: TrialRepository, request: SearchTrialsInput) -> SearchTrialsOutput:
    """Find exact disease matches, optionally including the configured related disease."""
    params = SearchTrialsInput.model_validate(request)
    disease = _canonical_disease(params.disease)
    allowed = {disease}
    if params.include_related:
        allowed.update(RELATED_DISEASES.get(disease, set()))
    frame = _trial_frame(repo.all_trials())
    if frame.empty:
        records = []
    else:
        records = frame.loc[frame["disease"].astype(str).isin(allowed)].to_dict("records")
    trials = [
    Trial.model_validate(normalize_missing_values(row))
    for row in records
]
    return SearchTrialsOutput(
        requested_disease=params.disease,
        matched_disease=disease,
        trials=trials,
        total=len(trials),
    )


def filter_trials(
    repo: TrialRepository,
    trial_ids: list[str],
    request: FilterTrialsInput,
) -> FilterTrialsOutput:
    """Filter discovered trial IDs by age, gender, location and India status."""
    params = FilterTrialsInput.model_validate(request)
    ids = TrialIdsInput(trial_ids=trial_ids).trial_ids

    kept: list[FilteredTrial] = []
    excluded: dict[str, str] = {}
    for trial_id in ids:
        trial = repo.get(trial_id)
        if trial is None:
            excluded[trial_id] = "Trial ID was not found or was set aside due to conflicting duplicate records."
            continue
        reasons: list[str] = []
        if params.age_months is not None:
            if trial.age_min_months is None or trial.age_max_months is None:
                excluded[trial_id] = "Age range is unknown or could not be confirmed from the record."
                continue
            if not trial.age_min_months <= params.age_months <= trial.age_max_months:
                excluded[trial_id] = "Patient age is outside the recorded trial age range."
                continue
            reasons.append("Age is within the recorded trial age range.")
        
        
        if params.gender and params.gender != "Unknown":
            if trial.gender.value not in (params.gender, "Both"):
                excluded[trial_id] = "Gender does not match the recorded trial population."
                continue
            reasons.append("Gender matches the recorded trial population.")
        else:
            if trial.gender.value in ("Male", "Female"):
                reasons.append(
                    "Gender compatibility unknown: patient gender was not provided."
                )
            elif trial.gender.value == "Both":
                reasons.append(
                    "Trial accepts both genders; patient gender was not provided."
                )
            else:
                reasons.append("Trial gender information is unknown.")


        if params.recruitment_statuses is not None:
            if trial.recruitment_status_india not in params.recruitment_statuses:
                excluded[trial_id] = "India recruitment status is not in the requested statuses."
                continue
        reasons.append(f"Recorded India recruitment status: {trial.recruitment_status_india.value}.")
        reasons.append(_status_check_note(
            "India recruitment status", trial.recruitment_status_checked_date))

        all_sites = repo.sites_for(trial_id)
        reasons.extend(
            f"{site.site_name}: site recruitment status is {site.site_recruitment_status.value}; "
            f"{_status_check_note('Site recruitment status', site.recruitment_status_checked_date)}"
            for site in all_sites
        )
        location_requested = bool(params.city or params.state)
        matching_sites = _site_matches(all_sites, params.city, params.state)
        if location_requested and params.strict_location and not matching_sites:
            excluded[trial_id] = "No site matches the requested city/state under strict location filtering."
            continue
        if location_requested and matching_sites:
            reasons.append("At least one site matches the requested location.")
        elif location_requested:
            reasons.append("No exact site location match; retained because strict_location is false.")
        else:
            matching_sites = all_sites
        kept.append(FilteredTrial(trial=trial, matching_sites=matching_sites, reasons=reasons))

    return FilterTrialsOutput(trials=kept, excluded=excluded, total=len(kept))


def get_trial_details(repo: TrialRepository, request: TrialIdInput) -> TrialDetailsOutput:
    """Return one validated trial and its site records, without filling missing fields."""
    params = TrialIdInput.model_validate(request)
    trial = repo.get(params.trial_id)
    if trial is None:
        raise LookupError(f"Trial '{params.trial_id}' was not found or has conflicting duplicate records.")
    validation = validate_trial_source(repo, params)
    return TrialDetailsOutput(
        trial=trial,
        sites=repo.sites_for(params.trial_id),
        source_validation=validation.status,
    )


def _status_group(status: RecruitmentStatus) -> str:
    if status is RecruitmentStatus.OPEN:
        return "A"
    if status is RecruitmentStatus.NOT_YET:
        return "B"
    if status in (RecruitmentStatus.UNKNOWN, RecruitmentStatus.NOT_APPLICABLE):
        return "C"
    return "D"


def _format_confirmed_age_range(min_months: int, max_months: int) -> str:
    """Format verified inclusive month bounds as the source age units imply."""
    if min_months % 12 == 0:
        min_value, min_unit = min_months // 12, "years"
    else:
        min_value, min_unit = min_months, "months"
    if max_months % 12 == 11:
        max_value, max_unit = max_months // 12, "years"
    else:
        max_value, max_unit = max_months, "months"
    if min_unit == max_unit:
        return f"{min_value}–{max_value} {min_unit}"
    return f"{min_value} {min_unit}–{max_value} {max_unit}"


def rank_trials(
    repo: TrialRepository,
    trial_ids: list[str],
    request: RankTrialsInput,
) -> RankTrialsOutput:
    """Rank by status, location, site status and demographic relevance."""
    params = RankTrialsInput.model_validate(request)
    ids = TrialIdsInput(trial_ids=trial_ids).trial_ids

    ranked: list[RankedTrial] = []
    for trial_id in ids:
        trial = repo.get(trial_id)
        if trial is None:
            continue
        group = _status_group(trial.recruitment_status_india)
        score = 0
        reasons = [f"India recruitment status group: {group} ({trial.recruitment_status_india.value})."]
        reasons.append(_status_check_note(
            "India recruitment status", trial.recruitment_status_checked_date))
        sites = repo.sites_for(trial_id)
        reasons.extend(
            f"{site.site_name}: site recruitment status is {site.site_recruitment_status.value}; "
            f"{_status_check_note('Site recruitment status', site.recruitment_status_checked_date)}"
            for site in sites
        )
        matching_sites = _site_matches(sites, params.city, params.state)
        location_sites = matching_sites if (params.city or params.state) else sites
        if params.city or params.state:
            if matching_sites:
                score += 60 if params.city and any(s.city.casefold() == params.city for s in matching_sites) else 30
                reasons.append("A site matches the requested location.")
            else:
                reasons.append("No exact location match found.")
        if location_sites:
            if any(s.site_recruitment_status is RecruitmentStatus.OPEN for s in location_sites):
                score += 25
                reasons.append("At least one considered site is explicitly open to recruitment.")
            elif any(s.site_recruitment_status is RecruitmentStatus.NOT_YET for s in location_sites):
                score += 15
                reasons.append("At least one considered site is not yet recruiting.")
            else:
                score += 10
                reasons.append("Site recruitment status is unknown or not open.")
        if params.age_months is None:
            reasons.append("Age match could not be confirmed because patient age was not provided.")
        elif trial.age_min_months is None or trial.age_max_months is None:
            reasons.append(
                "Age match could not be confirmed because the recorded trial age range is missing or could not be verified."
            )
        elif trial.age_min_months <= params.age_months <= trial.age_max_months:
            score += 8
            reasons.append("Age is within the recorded trial age range.")
        else:
            age_range = _format_confirmed_age_range(
                trial.age_min_months, trial.age_max_months)
            reasons.append(
                f"Patient age is outside the recorded trial age range ({age_range})."
            )
        
        if params.gender and params.gender != "Unknown":
            if trial.gender.value in (params.gender, "Both"):
                score += 7
                reasons.append("Gender matches the recorded trial population.")
            else:
                reasons.append("Gender does not match the recorded trial population.")
        else:
            if trial.gender.value in ("Male", "Female"):
                reasons.append(
                    "Gender compatibility unknown: patient gender was not provided."
                )
            elif trial.gender.value == "Both":
                reasons.append(
                    "Trial accepts both genders; patient gender was not provided."
                )
            else:
                reasons.append("Trial gender information is unknown.")

        ranked.append(RankedTrial(
            trial=trial, score=min(score, 100), status_group=group,
            reasons=reasons, matching_sites=location_sites,
        ))

    ranked.sort(key=lambda item: (
        item.status_group,
        -item.score,
        item.trial.trial_id,
    ))
    return RankTrialsOutput(ranked_trials=ranked, total=len(ranked))


def validate_trial_source(repo: TrialRepository, request: TrialIdInput) -> SourceValidationOutput:
    """Report source metadata honestly; never treat a URL or label as proof."""
    params = TrialIdInput.model_validate(request)
    trial = repo.get(params.trial_id)
    if trial is None:
        raise LookupError(f"Trial '{params.trial_id}' was not found or has conflicting duplicate records.")
    is_synthetic = "synthetic" in trial.data_origin.casefold() or "synthetic" in trial.source_name.casefold()
    return SourceValidationOutput(
        trial_id=trial.trial_id,
        data_origin=trial.data_origin,
        source_name=trial.source_name,
        source_url_present=bool(trial.source_url),
        verification_date_present=trial.last_verified is not None,
        recruitment_status_india=trial.recruitment_status_india,
        recruitment_status_checked_date=trial.recruitment_status_checked_date,
        is_synthetic=is_synthetic,
        is_verified=False,
        status="SYNTHETIC_UNVERIFIED",
        message=("This dataset is synthetic. It is not a CTRI registration and has not been verified."
                 if is_synthetic else
                 "Source metadata is present, but this tool cannot independently verify the trial."),
    )
