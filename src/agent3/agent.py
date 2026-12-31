"""Agent 3 - Patient Communication Agent.

Flow per patient message:
  extract details -> remember them -> (if data changed) ask the existing
  Agent 1 + Agent 2 pipeline to discover and screen again -> explain Agent 2's
  real result in the patient's language -> ask only what is still missing.

Agent 3 never decides eligibility; wording about results comes from Agent 2's
output, and any model-written text is checked before it is shown.
"""

from __future__ import annotations
from .medical_context_response import answer_saved_medical_context
from agent1.repository import TrialRepository
from integration.pipeline import PipelineReport, discover_and_screen

from .explainer import (describe_changes, facts_for_llm, llm_text, snapshot, trial_block, trial_sites)
from .extraction import SUPPORTED_DISEASES, ground, merge_fallback, rule_extract
from .language import FIELD_NAME, answer_word, detect_language, t
from .llm import Agent3LLMError, LLMBackend
from .memory import ChangeSet, apply_update, build_patient_info
from .question_planner import focus_reports, plan_questions
from .safety import emergency_message, is_emergency
from .schemas import Agent3Reply, ConversationState, Language, PendingQuestion, Update

MAX_MESSAGE_CHARS = 2000


class PatientCommunicationAgent:
    def __init__(
    self,
    repo: TrialRepository,
    backend: LLMBackend | None = None,
    patient_id: str = "PATIENT-001",
    medical_context: dict | None = None,
):
      self.repo = repo
      self.backend = backend
      self._patient_id = patient_id
      self._llm_down_noted = False
      self.state = ConversationState(patient_id=patient_id)
      self.medical_context = medical_context
    def reset(self) -> None:
        self.state = ConversationState(patient_id=self._patient_id)
        self._llm_down_noted = False
        self.medical_context = None

    # ------------------------------------------------------------------ public
    def handle(self, text: str) -> Agent3Reply:
        s = self.state
        text = (text or "").strip()
        if not text or len(text) > MAX_MESSAGE_CHARS:
            return self._reply(t("help", s.language), "info")
        s.language = detect_language(text, s.language)
        lang = s.language
        s.history.append(("patient", text))

        if is_emergency(text):
            return self._reply(emergency_message(lang), "emergency")

        update, llm_failed = self._extract(text)
        if update.urgent_symptoms:
           return self._reply(emergency_message(lang), "emergency")

        medical_reply = answer_saved_medical_context(
    text,
    self.medical_context,
)

        if medical_reply is not None:
          return self._reply(
            medical_reply,
           "info",
         )

        previous_snapshot = snapshot(s.report)
        previous_focus = [r.trial_id for r in focus_reports(s.report)]
        previous_pending_keys = {
            q.key for q in s.pending
        }

        previously_answered = set(s.answered)

        changes = apply_update(s, update)

        newly_answered = (
            set(s.answered) - previously_answered
        ) & previous_pending_keys
        parts: list[str] = []
        if llm_failed and not self._llm_down_noted:
            parts.append(t("llm_down", lang))
            self._llm_down_noted = True
        if changes.invalid_age:
            parts.append(t("invalid_age", lang))
        if changes.unsupported_disease:
            parts.append(t("unsupported_disease", lang, list=", ".join(SUPPORTED_DISEASES)))

        missing = [k for k, v in (("item_disease", s.disease), ("item_age", s.age)) if v is None]
        if missing:
            return self._ask_essentials(parts, missing)

        first = s.report is None
        if first or changes.structured:
            return self._screen_and_explain(parts, changes, first, previous_snapshot, previous_focus)

        # Acknowledge any information already processed.
        parts += self._acknowledge(changes)

        ref_item = self._resolve_reference(
            update.trial_reference
        )

                # Continue screening after a pending question is answered.
        if newly_answered or changes.recorded_answers:
            return self._with_questions(
                parts,
                "answer"
            )

        # Handle conversational requests.
        if update.trial_reference or update.intent in {
            "question",
            "greeting",
            "other",
        }:
            answer = self._answer(
                text,
                update,
                ref_item
            )

            if answer:
                parts.append(answer)

            return self._reply(
                "\n\n".join(p for p in parts if p),
                "answer"
            )

        # Information already supplied earlier.
        if not changes.anything and (
            update.age
            or update.sex
            or update.disease
            or update.labs
            or update.medications
            or update.no_medications
        ):
            parts.append(t("already_known", lang))

            return self._reply(
                "\n\n".join(parts),
                "info"
            )

        # Let the model interpret messages that did not
        # produce a structured screening update.
        if not changes.anything and self.backend is not None:
            answer = self._answer(
                text,
                update,
                ref_item
            )

            if answer:
                parts.append(answer)

                return self._reply(
                    "\n\n".join(parts),
                    "answer"
                )

        return self._with_questions(
            parts,
            "answer"
        )
    # ------------------------------------------------------------- extraction
    def _extract(self, text: str) -> tuple[Update, bool]:
        pending = self.state.pending
        rules = rule_extract(text, pending)
        if self.backend is None:
            return rules, False
        try:
            proposed = self.backend.extract(text, pending, self.state.history)
        except Agent3LLMError:
            return rules, True
        update = merge_fallback(ground(proposed, text, pending), rules)
        update.urgent_symptoms = proposed.urgent_symptoms
        if proposed.intent == "other":
            update.intent = rules.intent
        else:
            update.intent = proposed.intent
        return update, False

    # --------------------------------------------------------------- screening
    def _screen_and_explain(self, parts, changes: ChangeSet, first: bool, before, previous_focus) -> Agent3Reply:
        s, lang = self.state, self.state.language
        try:
            report: PipelineReport = discover_and_screen(
                self.repo, build_patient_info(s), city=s.city, state=s.state_name)
        except ValueError:
            s.disease = None
            parts.append(t("unsupported_disease", lang, list=", ".join(SUPPORTED_DISEASES)))
            return self._reply("\n\n".join(parts), "error")
        s.report = report
        focus = focus_reports(report)

        if not report.reports:
            parts.append(t("no_trials", lang))
            return self._reply("\n\n".join(parts), "screened", rescreened=True)

        parts += self._acknowledge(changes, profile=not first)
        if first:
            headings = {
                Language.EN: (
                    "Your details",
                    "Potential clinical trial matches",
                    "Tell me which study you would like to explore, "
                    "using its number (for example, #1).",
                    "No potential matches were found with your current details.",
                ),
                Language.TA: (
                    "உங்கள் விவரங்கள்",
                    "பொருந்தக்கூடிய மருத்துவ ஆய்வுகள் மற்றும் ஆரம்பத் திரையிடல் முடிவுகள்",
                    "நீங்கள் அறிய விரும்பும் ஆய்வின் எண்ணைச் சொல்லுங்கள். உதாரணம்: #1.",
                    "உங்கள் தற்போதைய விவரங்களுக்கு பொருந்தக்கூடிய ஆய்வுகள் கிடைக்கவில்லை.",
                ),
                Language.TANGLISH: (
                    "Unga details",
                    "Ungalukku porundhakoodiya trials – Screening result",
                    "Endha trial pathi therinjukkanum nu number sollunga. Example: #1.",
                    "Unga current details-ku porundhakoodiya trials kidaikkala.",
                ),
            }

            profile_title, trial_title, next_step, no_match = headings[lang]

            parts.append(
                f"{profile_title}\n"
                f"{FIELD_NAME['age'][lang]}: {s.age}\n"
                f"{FIELD_NAME['disease'][lang]}: {s.disease}"
            )

            if focus:
                parts.append(trial_title)

                for i, item in enumerate(focus, 1):
                    parts.append(
                        "\n".join(
                            trial_block(
                                item,
                                lang,
                                index=i,
                                sites=trial_sites(
                                    self.repo,
                                    item.trial_id,
                                    limit=1,
                                ),
                            )
                        )
                    )

                parts.append(next_step)

            else:
                parts.append(no_match)

            if self.backend is not None and focus:
                generated = llm_text(
                    self.backend,
                    facts_for_llm(s, focus, self.repo),
                    lang,
                    None,
                    s.history,
                    focus,
                )

                if generated:
                    parts.append(generated)

            parts.append(t("notice_synthetic", lang))
            parts.append(t("notice_prototype", lang))

            return self._with_questions(
                parts,
                "screened",
                rescreened=True,
            )
        else:
            watched = list(dict.fromkeys(previous_focus + [r.trial_id for r in focus]))
            lines = describe_changes(before, report, watched, lang)
            parts.append(t("changes_header", lang) + "\n" + "\n".join(lines) if lines else t("no_changes", lang))
        return self._with_questions(parts, "rescreened" if not first else "screened", rescreened=True)

    # ---------------------------------------------------------------- answers
    def _resolve_reference(self, ref: str | None):
        if not ref or self.state.report is None:
            return None
        items = focus_reports(self.state.report) or self.state.report.reports
        if ref.startswith("#"):
            n = int(ref[1:])
            return items[n - 1] if 1 <= n <= len(items) else None
        return next((r for r in self.state.report.reports if r.trial_id == ref.upper()), None)

    def _answer(self, text: str, update: Update, item) -> str:
        s, lang = self.state, self.state.language
        if update.trial_reference and item is None:
            return t("trial_not_found", lang)
        shown = [item] if item else (focus_reports(s.report) or (s.report.reports[:3] if s.report else []))
        if item:
            s.focus_trial_id = item.trial_id
        elif s.focus_trial_id and s.report:
            shown = [r for r in s.report.reports if r.trial_id == s.focus_trial_id] or shown
        generated = llm_text(self.backend, facts_for_llm(s, shown, self.repo), lang, text, s.history, shown)
        if generated:
            return generated
        if item:
            block = trial_block(item, lang, sites=trial_sites(self.repo, item.trial_id, 4), detail=True)
            return "\n".join(block) + "\n\n" + t("notice_prototype", lang)
        return t("help", lang)

    def _acknowledge(self, changes: ChangeSet, profile: bool = True) -> list[str]:
        s, lang = self.state, self.state.language
        lines = []
        for field in (changes.structured if profile else []):
            if field == "age":
                lines.append(t("updated", lang, field=FIELD_NAME["age"][lang], value=s.age))
            elif field == "sex":
                lines.append(t("updated", lang, field=FIELD_NAME["sex"][lang], value=s.sex))
            elif field == "disease" and "disease" in changes.previous:
                lines.append(t("updated", lang, field=FIELD_NAME["disease"][lang], value=s.disease))
            elif field == "medications":
                lines.append(t("updated", lang, field=FIELD_NAME["medications"][lang],
                               value=", ".join(s.medications) or "-"))
        for param, value, unit in changes.lab_recorded:
            lines.append(t("recorded_lab", lang, p=param, v=f"{value:g}", u=unit))
        for key in changes.recorded_answers:
            r = s.self_reported[key]
            lines.append(t("recorded_answer", lang, d=r.description, a=answer_word(r.answer, lang)))
        return ["\n".join(lines)] if lines else []

    # --------------------------------------------------------------- questions
    def _ask_essentials(
        self, parts: list[str], missing: list[str]
    ) -> Agent3Reply:

        s, lang = self.state, self.state.language

        key = missing[0]

        prompts = {
            "item_disease": {
                Language.EN: "What respiratory condition have you been diagnosed with?",
                Language.TA: "உங்களுக்கு எந்த சுவாச நோய் கண்டறியப்பட்டுள்ளது?",
                Language.TANGLISH: "Ungalukku enna respiratory condition irukku?",
            },
            "item_age": {
                Language.EN: "May I know your age?",
                Language.TA: "உங்கள் வயது என்ன?",
                Language.TANGLISH: "Unga vayasu enna?",
            },
        }

        parts.append(prompts[key][lang])

        field = "disease" if key == "item_disease" else "age"

        s.pending = [
            PendingQuestion(field, "essential", field)
        ]

        return self._reply(
            "\n\n".join(parts),
            "asked",
            asked_keys=[field],
        )
    def _with_questions(self, parts: list[str], status: str, rescreened: bool = False) -> Agent3Reply:
        s, lang = self.state, self.state.language
        questions = plan_questions(s, s.report)

        if (
            s.sex is None
            and not s.sex_skipped
            and "sex" not in s.asked
            and "sex" not in s.answered
        ):
            questions = [
                q for q in questions if q.key != "sex"
            ]

            questions.insert(
                0, PendingQuestion("sex", "structured", "sex")
            )

        questions = questions[:1]
        if questions:
            texts = self._question_texts(questions)
            lines = [t("ask_header", lang)] + [f"{i}. {txt}" for i, txt in enumerate(texts, 1)]
            if any(q.kind == "manual" for q in questions):
                lines.append(t("manual_note", lang))
            parts.append("\n".join(lines))
            # Keep unanswered lab/sex/medicine questions answerable after a newer batch.
            carried = [q for q in s.pending if q.kind in {"lab", "structured"}
                       and q.key not in s.answered and q.key not in {n.key for n in questions}]
            s.pending = questions + carried
            for q in questions:
                s.asked.append(q.key)
                if q.kind == "manual":
                    s.manual_questions_asked += 1
        elif status == "answer" and not any(p for p in parts):
            parts.append(t("nothing_more", lang))
        return self._reply("\n\n".join(p for p in parts if p), status, rescreened=rescreened,
                           asked_keys=[q.key for q in questions])

    def _question_texts(self, questions: list[PendingQuestion]) -> list[str]:
        lang = self.state.language
        manual = [q for q in questions if q.kind == "manual"]
        rephrased: list[str] = []
        if manual and self.backend is not None and lang is not Language.EN:
            try:
                rephrased = self.backend.rephrase_questions([q.text for q in manual], lang)
            except Agent3LLMError:
                rephrased = []
        phrased = dict(zip((q.key for q in manual), rephrased)) if rephrased else {}
        out = []
        for q in questions:
            if q.kind == "lab":
                out.append(t("q_lab", lang, p=q.param, u=q.unit))
            elif q.key == "sex":
                out.append(t("q_sex", lang))
            elif q.key == "medications":
                out.append(t("q_medications", lang))
            else:
                out.append(phrased.get(q.key) or t("q_manual", lang, d=q.text))
        return out

    # ----------------------------------------------------------------- helpers
    def _reply(self, message: str, status: str, **kwargs) -> Agent3Reply:
        self.state.history.append(("assistant", message))
        return Agent3Reply(message=message, status=status, language=self.state.language,
                           report=self.state.report, **kwargs)
