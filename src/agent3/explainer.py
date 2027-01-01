"""Plain-language explanation of Agent 2's actual screening results.

Result wording (status sentences, met / not-met / unknown) is produced by code
from the real ``CombinedTrialReport``. A language model may add a short
plain-language summary or answer a follow-up, but its text is rejected unless
it passes ``safety.reply_is_safe``.
"""

from __future__ import annotations

from agent1.repository import TrialRepository
from agent1.tools import TrialIdInput, get_trial_details
from agent2.schemas import EvaluationStatus, ScreeningStatus
from integration.pipeline import CombinedTrialReport, PipelineReport

from .language import STATUS_LABEL
from .llm import Agent3LLMError, LLMBackend
from .safety import reply_is_safe
from .schemas import ConversationState, Language
from .language import t
_PRIORITY = {EvaluationStatus.NOT_MET: 0, EvaluationStatus.UNKNOWN: 1, EvaluationStatus.MET: 2}


def collapse(evaluations):
    """One entry per criterion text; the worst status wins (age ranges yield two checks)."""
    merged: dict[str, object] = {}
    for ev in evaluations:
        current = merged.get(ev.description)
        if current is None or _PRIORITY[ev.status] < _PRIORITY[current.status]:
            merged[ev.description] = ev
    return list(merged.values())


def study_team_count(item: CombinedTrialReport) -> int:
    """Unknown items Agent 2 can never resolve from patient data (manual review)."""
    categories = {c.criterion_id: c.category for c in item.manual_review_requirements}
    count = 0
    for ev in collapse(item.inclusion_evaluations + item.exclusion_evaluations):
        if ev.status is EvaluationStatus.UNKNOWN and categories.get(ev.criterion_id, "manual_review") == "manual_review":
            count += 1
    return count


def trial_sites(repo: TrialRepository, trial_id: str, limit: int = 2) -> str:
    details = get_trial_details(repo, TrialIdInput(trial_id=trial_id))
    ordered = sorted(details.sites, key=lambda s: s.site_recruitment_status.value != "Open to Recruitment")
    return "; ".join(f"{s.site_name}, {s.city}, {s.state} ({s.site_recruitment_status.value})"
                     for s in ordered[:limit])


def trial_block(item: CombinedTrialReport, language: Language, *, index: int | None = None,
                sites: str = "", detail: bool = False) -> list[str]:
    head = f"{index}. " if index else ""
    if not detail:
        lines = [
            f"{head}{item.trial_title}",
            f"   Trial ID: {item.trial_id}",
            "   " + STATUS_LABEL[item.screening_status.value][language],
        ]

        if sites:
            lines.append("   " + t("sites", language, sites=sites))

        return lines
    lines = [f"{head}{item.trial_id}: {item.trial_title}",
             "   " + t("relevance", language, score=item.relevance_score),
             "   " + t("screening_says", language, label=STATUS_LABEL[item.screening_status.value][language]),
             "   " + t(f"status_{item.screening_status.value}", language)]
    for ev in collapse(item.inclusion_evaluations):
        if ev.status is EvaluationStatus.MET:
            lines.append("   " + t("you_meet", language, d=ev.description))
        elif ev.status is EvaluationStatus.NOT_MET:
            lines.append("   " + t("you_do_not_meet", language, d=ev.description))
        elif detail:
            lines.append("   " + t("unknown_item", language, d=ev.description))
    for ev in collapse(item.exclusion_evaluations):
        if ev.status is EvaluationStatus.MET:
            lines.append("   " + t("exclusion_applies", language, d=ev.description))
        elif ev.status is EvaluationStatus.NOT_MET and detail:
            lines.append("   " + t("exclusion_clear", language, d=ev.description))
        elif ev.status is EvaluationStatus.UNKNOWN and detail:
            lines.append("   " + t("unknown_item", language, d=ev.description))
    if not detail:
        n = sum(1 for ev in collapse(item.inclusion_evaluations + item.exclusion_evaluations)
                if ev.status is EvaluationStatus.UNKNOWN)
        if n:
            lines.append("   " + t("unknown_count", language, n=n))
    team = study_team_count(item)
    if team:
        lines.append("   " + t("study_team_only", language, n=team))
    if sites:
        lines.append("   " + t("sites", language, sites=sites))
    return lines


def snapshot(report: PipelineReport | None) -> dict[str, tuple[str, dict[str, str]]]:
    """Trial id -> (screening status, {criterion text: status}) for before/after comparison."""
    out = {}
    if report is None:
        return out
    for item in report.reports:
        crit = {f"{g}:{ev.description}": ev.status.value
                for g, evs in (("inc", collapse(item.inclusion_evaluations)),
                               ("exc", collapse(item.exclusion_evaluations))) for ev in evs}
        out[item.trial_id] = (item.screening_status.value, crit)
    return out


def describe_changes(old: dict, report: PipelineReport, focus_ids: list[str], language: Language) -> list[str]:
    """Plain lines naming what Agent 2's re-screen changed for the focus trials."""
    lines = []
    by_id = {r.trial_id: r for r in report.reports}
    for trial_id in focus_ids:
        item, before = by_id.get(trial_id), old.get(trial_id)
        if item is None or before is None:
            continue
        old_status, old_crit = before
        new_status = item.screening_status.value
        if old_status != new_status:
            lines.append(f"- {trial_id}: {STATUS_LABEL[old_status][language]} -> {STATUS_LABEL[new_status][language]}")
        _, new_crit = snapshot(PipelineReport(patient_id=None, requested_disease="", reports=[item],
                                             excluded_by_discovery_filters={}))[trial_id]
        for key, status in new_crit.items():
            if old_crit.get(key) == "unknown" and status in {"met", "not_met"}:
                desc = key.split(":", 1)[1]
                lines.append("- " + t("criterion_resolved", language, id=trial_id, d=desc)
                             + f" [{status}]")
    return lines

def facts_for_llm(
    state: ConversationState,
    items: list[CombinedTrialReport],
    repo: TrialRepository,
) -> dict:
    """Build a minimized payload for external AI explanations.

    Agent 2 retains the complete patient information locally.
    The external model receives preliminary screening results
    and limited conversation context.

    Never include raw medical records, medication names,
    laboratory values, patient identifiers or uploaded files.
    """

    structured_fields = {
        "age",
        "sex",
        "disease",
        "medications",
        "location",
        "city",
        "state",
    }

    def safe_field_keys(keys):
        return list(
            dict.fromkeys(
                key
                for key in keys
                if key in structured_fields
            )
        )

    trials = []

    for item in items:
        inclusion = collapse(item.inclusion_evaluations)
        exclusion = collapse(item.exclusion_evaluations)

        trials.append(
            {
                "trial_id": item.trial_id,
                "title": item.trial_title,

                "relevance_score_not_eligibility": (
                    item.relevance_score
                ),

                "screening_status_from_agent2": (
                    item.screening_status.value
                ),

                "criteria_met": [
                    evaluation.description
                    for evaluation in inclusion
                    if evaluation.status is EvaluationStatus.MET
                ],

                "criteria_not_met": [
                    evaluation.description
                    for evaluation in inclusion
                    if evaluation.status is EvaluationStatus.NOT_MET
                ],

                "exclusions_that_apply": [
                    evaluation.description
                    for evaluation in exclusion
                    if evaluation.status is EvaluationStatus.MET
                ],

                "not_yet_known": [
                    evaluation.description
                    for evaluation in collapse(
                        item.inclusion_evaluations
                        + item.exclusion_evaluations
                    )
                    if evaluation.status is EvaluationStatus.UNKNOWN
                ][:12],

                "sites": trial_sites(
                    repo,
                    item.trial_id,
                    3,
                ),

                "data_is_synthetic": True,
            }
        )

    allowed_trial_ids = {
        item.trial_id
        for item in items
    }

    return {
        "patient_context": {
            "age_available": state.age is not None,
            "sex_available": state.sex is not None,
            "condition_available": state.disease is not None,
            "location_available": bool(
                state.city or state.state_name
            ),
            "medication_information_available": bool(
                state.medications
            ) or state.medication_history_complete is True,
            "medication_history_complete": (
                state.medication_history_complete
            ),
        },

        "already_answered": safe_field_keys(
            sorted(state.answered)
        ),

        "already_asked": safe_field_keys(
            state.asked
        ),

        "displayed_trial_ids": [
            trial_id
            for trial_id in (
                state.displayed_trial_ids or []
            )
            if trial_id in allowed_trial_ids
        ],

        "trials": trials,

        "clinical_safety": {
            "preliminary_screening_only": True,
            "final_human_review_required": True,
            "automatic_enrollment_allowed": False,
            "synthetic_demo_only": True,
            "omitted_patient_details_must_not_be_inferred": True,
        },
    }


def llm_text(backend: LLMBackend | None, facts: dict, language: Language, question: str | None,
             history: list[tuple[str, str]], items: list[CombinedTrialReport]) -> str | None:
    """Model-written explanation, or None if unavailable or not safe to show."""
    if backend is None:
        return None
    try:
        text = backend.explain(facts, language, question, history)
    except Agent3LLMError:
        return None
    ids = {i.trial_id for i in items}
    any_ineligible = any(i.screening_status is ScreeningStatus.INELIGIBLE for i in items)
    return text if text and reply_is_safe(text, ids, any_ineligible) else None
