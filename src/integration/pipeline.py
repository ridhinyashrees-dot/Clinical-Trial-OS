"""Connect Agent 1 discovery and ranking with Agent 2's screening function."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from agent1.repository import TrialRepository
from agent1.tools import (
    FilterTrialsInput,
    RankTrialsInput,
    SearchTrialsInput,
    TrialIdInput,
    TrialDetailsOutput,
    SourceValidationOutput,
    filter_trials,
    get_trial_details,
    rank_trials,
    search_trials,
    validate_trial_source,
)
from agent2.schemas import (
    CriterionEvaluation,
    PatientInfo,
    ScreeningResult,
    ScreeningStatus,
    TrialCriterion,
)
from agent2.screening import screen_patient

from .criteria_mapper import map_trial_criteria


class CombinedTrialReport(BaseModel):
    """Discovery relevance and prototype screening, reported independently."""

    model_config = ConfigDict(extra="forbid")

    trial_id: str
    trial_title: str
    disease: str
    trial_source: str
    verification_status: str
    source_validation_message: str
    relevance_score: int | None
    relevance_reasons: list[str]
    screening_status: ScreeningStatus
    screening_summary: str
    inclusion_evaluations: list[CriterionEvaluation]
    exclusion_evaluations: list[CriterionEvaluation]
    missing_information: list[str]
    manual_review_required: bool
    manual_review_requirements: list[TrialCriterion]
    synthetic_data_notice: str = (
        "Bundled trial and site records are synthetic; they are not CTRI registrations "
        "or verified clinical trials."
    )
    prototype_notice: str = (
        "Software prototype only; screening output is not a clinical decision or "
        "a determination of clinical eligibility."
    )


class PipelineReport(BaseModel):
    """Output for one patient discovery-and-screening request."""

    model_config = ConfigDict(extra="forbid")

    patient_id: str | None
    requested_disease: str
    reports: list[CombinedTrialReport]
    excluded_by_discovery_filters: dict[str, str]
    dataset_notice: str = (
        "Bundled trial and site records are synthetic; they are not CTRI registrations "
        "or verified clinical trials."
    )
    prototype_notice: str = (
        "Software prototype only; screening output is not a clinical decision system."
    )


def _agent1_gender(sex: str | None) -> str | None:
    if not sex:
        return None
    value = sex.strip().casefold()
    if value in {"male", "m"}:
        return "Male"
    if value in {"female", "f"}:
        return "Female"
    return "Unknown"


def _criterion_evaluations(result: ScreeningResult, prefix: str) -> list[CriterionEvaluation]:
    return [item for item in result.evaluations if item.criterion_id.startswith(prefix)]


def _combined_report(
    details: TrialDetailsOutput,
    source: SourceValidationOutput,
    relevance_score: int | None,
    relevance_reasons: list[str],
    screening: ScreeningResult,
) -> CombinedTrialReport:
    trial = details.trial
    return CombinedTrialReport(
        trial_id=trial.trial_id,
        trial_title=trial.public_title,
        disease=trial.disease.value,
        trial_source=f"{trial.source_name} ({trial.data_origin})",
        verification_status=source.status,
        source_validation_message=source.message,
        relevance_score=relevance_score,
        relevance_reasons=relevance_reasons,
        screening_status=screening.status,
        screening_summary=screening.summary,
        inclusion_evaluations=_criterion_evaluations(screening, "INC"),
        exclusion_evaluations=_criterion_evaluations(screening, "EXC"),
        missing_information=screening.missing_information,
        manual_review_required=screening.manual_review_required,
        manual_review_requirements=screening.manual_review_criteria,
    )


def discover_and_screen(
    repo: TrialRepository,
    patient: PatientInfo,
    *,
    disease: str | None = None,
    city: str | None = None,
    state: str | None = None,
    include_related: bool = False,
    strict_location: bool = False,
) -> PipelineReport:
    """Discover, filter, rank, retrieve and screen trials for a supplied patient.

    The patient diagnosis can be overridden with ``disease``. Age is converted
    from Agent 2's integer years to Agent 1's month-based filtering input.
    Discovery filters and scores indicate relevance only; screening always uses
    the complete trial detail record and Agent 2's existing ``screen_patient``.
    """
    requested_disease = (disease or patient.diagnosis or "").strip()
    if not requested_disease:
        raise ValueError("A disease must be provided directly or in PatientInfo.diagnosis.")

    age_months = patient.age * 12 if patient.age is not None else None
    gender = _agent1_gender(patient.sex)
    search = search_trials(
        repo, SearchTrialsInput(disease=requested_disease, include_related=include_related)
    )
    filtered = filter_trials(
        repo,
        [trial.trial_id for trial in search.trials],
        FilterTrialsInput(
            # Keep records with an unconfirmed age range in the candidate set;
            # they may still carry usable full criteria for Agent 2 to review.
            # The existing ranker still uses age when it can confirm a match.
            age_months=None,
            gender=gender,
            city=city,
            state=state,
            strict_location=strict_location,
        ),
    )
    ranked = rank_trials(
        repo,
        [item.trial.trial_id for item in filtered.trials],
        RankTrialsInput(age_months=age_months, gender=gender, city=city, state=state),
    )

    reports = []
    for ranked_trial in ranked.ranked_trials:
        trial_id = ranked_trial.trial.trial_id
        details = get_trial_details(repo, TrialIdInput(trial_id=trial_id))
        source = validate_trial_source(repo, TrialIdInput(trial_id=trial_id))
        inclusion_texts, exclusion_texts = map_trial_criteria(details.trial)
        screening = screen_patient(
            patient=patient,
            inclusion_texts=inclusion_texts,
            exclusion_texts=exclusion_texts,
        )
        reports.append(_combined_report(
            details,
            source,
            ranked_trial.score,
            ranked_trial.reasons,
            screening,
        ))

    return PipelineReport(
        patient_id=patient.patient_id,
        requested_disease=requested_disease,
        reports=reports,
        excluded_by_discovery_filters=filtered.excluded,
    )
