"""Decide what to ask next, from Agent 2's real unresolved items.

Structured items (age, sex, medicines, lab values) are asked first because
Agent 2 can use them. Items Agent 2 can only send to manual review are asked
sparingly (few per turn, few overall) and are labelled as notes for the study team.
"""

from __future__ import annotations

import re
from collections import OrderedDict

from agent2.schemas import EvaluationStatus, ScreeningStatus
from integration.pipeline import CombinedTrialReport, PipelineReport

from .extraction import normalise
from .schemas import ConversationState, PendingQuestion

FOCUS_TRIALS = 3
MAX_MANUAL_PER_TURN = 3
MAX_MANUAL_TOTAL = 5
MAX_PER_TURN = 4

# Paperwork-type items the study site handles itself; only asked if the patient raises them.
_SITE_PROCESS = re.compile(
    r"informed consent|comply|compliance|another interventional|participation in another|"
    r"reachable by phone|literate|follow-up", re.I)


def focus_reports(report: PipelineReport | None, k: int = FOCUS_TRIALS) -> list[CombinedTrialReport]:
    """Top-ranked trials that Agent 2 has not already ruled out."""
    if report is None:
        return []
    return [r for r in report.reports if r.screening_status is not ScreeningStatus.INELIGIBLE][:k]


def manual_key(description: str) -> str:
    return "manual:" + normalise(description)[:80]


def plan_questions(state: ConversationState, report: PipelineReport | None) -> list[PendingQuestion]:
    focus = focus_reports(report)
    seen = set(state.asked) | state.answered
    structured: "OrderedDict[str, PendingQuestion]" = OrderedDict()
    manual: "OrderedDict[str, PendingQuestion]" = OrderedDict()

    for trial in focus:
        by_id = {c.criterion_id: c for c in trial.manual_review_requirements}
        for group, evaluations in (("inclusion", trial.inclusion_evaluations),
                                   ("exclusion", trial.exclusion_evaluations)):
            for ev in evaluations:
                if ev.status is not EvaluationStatus.UNKNOWN:
                    continue
                crit = by_id.get(ev.criterion_id)
                category = crit.category if crit else None
                if category == "lab" and crit.parameter:
                    key = f"lab:{crit.parameter}"
                    if key not in structured:
                        structured[key] = PendingQuestion(key, "lab", crit.parameter, param=crit.parameter, unit=crit.unit)
                    else:
                        structured[key].count += 1
                elif category == "sex" and state.sex is None and not state.sex_skipped:
                    structured.setdefault("sex", PendingQuestion("sex", "structured", "sex"))
                elif category == "medication" and state.medication_history_complete is None:
                    structured.setdefault("medications", PendingQuestion("medications", "structured", "medications"))
                elif category == "manual_review":
                    key = manual_key(ev.description)
                    if key in manual:
                        manual[key].count += 1
                    else:
                        manual[key] = PendingQuestion(key, "manual", ev.description, group=group)

    questions = [q for k, q in structured.items() if k not in seen]
    budget = max(0, MAX_MANUAL_TOTAL - state.manual_questions_asked)
    candidates = [q for k, q in manual.items() if k not in seen and not _SITE_PROCESS.search(q.text)]
    candidates.sort(key=lambda q: -q.count)  # stable: keeps trial order within equal counts
    questions += candidates[:min(MAX_MANUAL_PER_TURN, budget)]
    return questions[:MAX_PER_TURN]


def study_team_items(report: PipelineReport | None) -> list[str]:
    """Distinct descriptions Agent 2 left for manual review in the focus trials."""
    seen: "OrderedDict[str, str]" = OrderedDict()
    for trial in focus_reports(report):
        for c in trial.manual_review_requirements:
            seen.setdefault(normalise(c.description), c.description)
    return list(seen.values())
