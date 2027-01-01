"""Conversation memory: merge patient updates, track answered questions, build PatientInfo."""

from __future__ import annotations

from dataclasses import dataclass, field
from math import isfinite

from agent2.schemas import PatientInfo

from .extraction import canonical_disease, normalise
from .schemas import ConversationState, LabUpdate, SelfReport, Update


@dataclass
class ChangeSet:
    """What a patient message changed. ``structured`` fields trigger an Agent 2 re-screen."""

    structured: list[str] = field(default_factory=list)
    previous: dict[str, str] = field(default_factory=dict)
    lab_recorded: list[tuple[str, float, str]] = field(default_factory=list)
    recorded_answers: list[str] = field(default_factory=list)
    unsupported_disease: str | None = None
    invalid_age: bool = False
    ambiguous_lab: bool = False

    @property
    def anything(self) -> bool:
        return bool(self.structured or self.recorded_answers)


def _resolve_lab(state: ConversationState, lab: LabUpdate) -> tuple[str, str] | None:
    pending_labs = {q.param: q for q in state.pending if q.kind == "lab" and q.param}
    candidates = list(pending_labs) + [p for p in state.lab_values if p not in pending_labs]
    param = None
    if lab.name:
        hint = set(normalise(lab.name).split())
        scored = sorted(((len(hint & set(normalise(p).split())), p) for p in candidates), reverse=True)
        if scored and scored[0][0] > 0 and (len(scored) == 1 or scored[0][0] > scored[1][0]):
            param = scored[0][1]
    if param is None and not lab.name and len(pending_labs) == 1:
        param = next(iter(pending_labs))
    if param is None:
        return None
    unit = lab.unit or (pending_labs[param].unit if param in pending_labs else state.lab_units.get(param))
    return (param, unit) if unit else None


def apply_update(state: ConversationState, update: Update) -> ChangeSet:
    changes = ChangeSet()

    if update.age is not None:
        if not 1 <= update.age <= 120:
            changes.invalid_age = True
        else:
            if state.age != update.age:
                if state.age is not None:
                    changes.previous["age"] = str(state.age)
                state.age = update.age
                changes.structured.append("age")
            state.answered.add("age")

    if update.sex:
        sex = update.sex.title()
        if state.sex != sex:
            if state.sex:
                changes.previous["sex"] = state.sex
            state.sex = sex
            changes.structured.append("sex")
        state.sex_skipped = False
        state.answered.add("sex")

    if update.disease:
        canon = canonical_disease(update.disease)
        if canon is None:
            changes.unsupported_disease = update.disease
        elif state.disease != canon:
            if state.disease:
                changes.previous["disease"] = state.disease
            state.disease = canon
            changes.structured.append("disease")

    if (update.medications or update.no_medications) and not (update.medications and update.no_medications):
        before = (sorted(m.casefold() for m in state.medications), state.medication_history_complete)
        if update.no_medications:
            state.medications = []
        else:
            known = {m.casefold() for m in state.medications}
            for medication in update.medications:
                medication = medication.strip()
                if medication and medication.casefold() not in known:
                    state.medications.append(medication)
                    known.add(medication.casefold())
            if sorted(m.casefold() for m in state.medications) != before[0]:
                state.medication_history_complete = None
        if update.medication_history_complete is not None:
            state.medication_history_complete = update.medication_history_complete
        if (sorted(m.casefold() for m in state.medications), state.medication_history_complete) != before:
            changes.structured.append("medications")
        state.answered.add("medications")

    for lab in update.labs:
        if not isfinite(lab.value):
            changes.ambiguous_lab = True
            continue
        resolved = _resolve_lab(state, lab)
        if resolved is None:
            changes.ambiguous_lab = True
            continue
        param, unit = resolved
        if state.lab_values.get(param) != lab.value or state.lab_units.get(param) != unit:
            state.lab_values[param], state.lab_units[param] = lab.value, unit
            changes.structured.append(f"lab:{param}")
            changes.lab_recorded.append((param, lab.value, unit))
        state.answered.add(f"lab:{param}")

    if update.city or update.state:
        if (update.city or state.city) != state.city or (update.state or state.state_name) != state.state_name:
            state.city = update.city or state.city
            state.state_name = update.state or state.state_name
            changes.structured.append("location")

    pending = {q.key: q for q in state.pending}
    for key in update.declined_keys:
        q = pending.get(key)
        if not q:
            continue
        state.answered.add(key)
        if key == "sex":
            state.sex_skipped = True
        elif q.kind == "manual":
            state.self_reported[key] = SelfReport(q.text, q.group, "declined")
    for item in update.answers:
        q = pending.get(item.key)
        if q and q.kind == "manual":
            state.self_reported[item.key] = SelfReport(q.text, q.group, item.answer)
            state.answered.add(item.key)
            changes.recorded_answers.append(item.key)

    state.pending = [q for q in state.pending if q.key not in state.answered]
    return changes


def build_patient_info(state: ConversationState) -> PatientInfo:
    """The only data Agent 2 receives: what its own schema supports."""
    return PatientInfo(
        patient_id=state.patient_id,
        age=state.age,
        sex=state.sex,
        diagnosis=state.disease,
        medications=list(state.medications),
        medication_history_complete=state.medication_history_complete,
        lab_values=dict(state.lab_values),
        lab_units=dict(state.lab_units),
    )
