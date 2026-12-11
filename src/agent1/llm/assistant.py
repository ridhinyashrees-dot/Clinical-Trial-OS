"""Gemini conversation controller adapted to the unchanged Stage 1 tools."""
import json
import re
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from .client import LLMError, call_model
from .extraction import extract
from .lc_tools import Session, build_tools
from .models import AssistantResponse, PatientProfile

URGENT = re.compile(r"can't breathe|cannot breathe|struggling to breathe|coughing (?:up )?blood|blue lips|unconscious", re.I)
TRIAL_ID = re.compile(r"SYN-TR-\d{3}", re.I)
EMERGENCY_TEXT = "This may be an emergency. Call 112 (India) or go to the nearest hospital now. Do not wait for a clinical trial."
FOLLOW_UP_PROMPT = """You answer follow-up questions about trial results already shown.
Use the available tools for every trial fact. Never invent trial details, IDs,
recruitment status, or eligibility. Never say the patient is eligible. The
program will construct the answer from actual tool outputs. Known IDs: {ids}."""


class Assistant:
    def __init__(self, model, repo):
        self.model, self.repo = model, repo
        self.reset()

    def reset(self):
        self.session = Session(self.repo)
        self.tools = {tool.name: tool for tool in build_tools(self.session)}
        self.pending = None
        self.gender_asked = False
        self.questions_asked = 0

    def handle(self, text: str) -> AssistantResponse:
        
        self.session.log = []
        text = text.strip()
        if not text:
            return self._reply("invalid_input", "Please type a message.")
        if len(text) > 2000:
            return self._reply("invalid_input", "Please keep your message under 2000 characters.")
        if URGENT.search(text):
            return self._reply("emergency", EMERGENCY_TEXT)
        self.session.allowed_ids.update(x.upper() for x in TRIAL_ID.findall(text))
        try:
            found = extract(self.model, text, self.pending)
            if found.urgent_symptoms:
                return self._reply("emergency", EMERGENCY_TEXT)
            if found.country and found.country.casefold() not in {"india", "indian"}:
                return self._reply("invalid_input", "This project currently searches the India dataset only.")
            if found.age is not None:
                maximum = 120 if found.age_unit == "years" else 1440
                if found.age < 0 or (found.age_unit and found.age > maximum):
                    return self._reply("invalid_input", "Please provide a valid patient age.")
            changed = self._merge(found)
            
            has_known_results = bool(self.session.ranked)
            if not changed and has_known_results and (TRIAL_ID.search(text) or found.intent == "follow_up"):
                return self._follow_up(text)
            if found.intent == "other" and not changed and not self.pending:
                return self._reply("unsupported", "I help search the respiratory clinical-trial dataset in India. Please tell me the patient's condition and age.")
            return self._search()
        except LLMError as exc:
            return self._reply("service_error", str(exc))

    def _merge(self, found) -> bool:
        old = self.session.profile
        if found.patient_id and old.patient_id and found.patient_id != old.patient_id:
            self.reset()
            old = self.session.profile
        updates = {}
        for name in PatientProfile.model_fields:
            value = getattr(found, name, None)
            if value is not None:
                updates[name] = value
        if found.age is not None:
            updates["age_unit"] = found.age_unit
        if found.preferred_city or found.preferred_state:
            updates["preferred_city"] = found.preferred_city
            updates["preferred_state"] = found.preferred_state
        updated = PatientProfile.model_validate(old.model_dump() | updates)
        changed = updated != old
        self.session.profile = updated
        if changed:
            self.session.clear_results()
        return changed

    def _reply(self, status, message, **extra):
        return AssistantResponse(status=status, message=message,
                                 patient=self.session.profile.model_copy(),
                                 tools_executed=[name for name, _ in self.session.log], **extra)

    def _ask(self, missing):
        labels = {
            "disease": "the respiratory condition diagnosed",
            "age": "the patient's age",
            "age_unit": "whether the age is in years or months",
            "gender": "the patient's gender (optional; you may skip it)",
        }
        self.pending = "Please clarify: " + "; ".join(labels[item] for item in missing) + "."
        self.questions_asked += 1
        return self._reply("clarification_needed", self.pending, missing_fields=missing)

    def _run(self, name, **args):
        before = len(self.session.log)
        returned = self.tools[name].invoke(args)
        if len(self.session.log) > before:
            return self.session.log[-1][1]
        try:
            return json.loads(returned)
        except (TypeError, json.JSONDecodeError):
            return {"status": "error", "message": "Tool returned an invalid response."}

    @staticmethod
    def _failed(result):
        return isinstance(result, dict) and result.get("status") == "error"

    def _search(self):
        missing = self.session.profile.missing_essentials()
        if self.session.profile.gender is None and not self.gender_asked:
            missing.append("gender")
            self.gender_asked = True
        if missing:
            return self._ask(missing)
        self.pending = None
        search = self._run("search_trials")
        if self._failed(search):
            return self._reply("invalid_input", search.get("message", "Could not search this condition."))
        if search.total == 0:
            return self._reply("no_results", "No trials were found for this condition.")
        filtered = self._run("filter_trials")
        if self._failed(filtered):
            return self._reply("invalid_input", filtered.get("message", "Could not filter the results."))
        if filtered.total == 0:
            return self._reply("no_results", "No trials passed the requested age, gender, and location filters.", excluded=filtered.excluded)
        ranked = self._run("rank_trials", top_n=5)
        if self._failed(ranked):
            return self._reply("service_error", ranked.get("message", "Could not rank the results."))
        self._run("validate_trial_source")
        sources = [value for name, value in self.session.log if name == "validate_trial_source"]
        return self._reply("results", f"Showing the top {len(self.session.ranked)} ranked results from {ranked.total} filtered trials.", matches=self.session.ranked, excluded=filtered.excluded, sources=sources)

    def _follow_up(self, text):
        known = sorted(self.session.allowed_ids)
        bound = self.model.bind_tools(list(self.tools.values()))
        messages = [SystemMessage(content=FOLLOW_UP_PROMPT.format(ids=", ".join(known))), HumanMessage(content=text)]
        for _ in range(4):
            answer = call_model(lambda: bound.invoke(messages))
            if not getattr(answer, "tool_calls", None):
                break
            messages.append(answer)
            for call in answer.tool_calls:
                tool = self.tools.get(call.get("name"))
                try:
                    output = tool.invoke(call.get("args", {})) if tool else json.dumps({"status": "error", "code": "UNKNOWN_TOOL"})
                except Exception:
                    output = json.dumps({"status": "error", "code": "INVALID_ARGUMENTS"})
                messages.append(ToolMessage(content=str(output), tool_call_id=call["id"]))
        return self._from_log()

    def _from_log(self):
        successful = [(name, value) for name, value in self.session.log if not isinstance(value, dict)]
        detail = next((v for n, v in reversed(successful) if n == "get_trial_details"), None)
        if detail is not None:
            sources = [v for n, v in successful if n == "validate_trial_source"]
            return self._reply("details", f"Full record for {detail.trial.trial_id}.", details=detail, sources=sources)
        ranked = next((v for n, v in reversed(successful) if n == "rank_trials"), None)
        if ranked is not None:
            return self._reply("results", "Updated ranking from the Python trial tools.", matches=self.session.ranked)
        sources = [v for n, v in successful if n == "validate_trial_source"]
        if sources:
            return self._reply("source_report", "Source information returned by the Python validation tool.", sources=sources)
        errors = [v.get("message", "") for _, v in self.session.log if isinstance(v, dict) and v.get("status") == "error"]
        return self._reply("unsupported", errors[-1] if errors else "I can show details or source information for trials already shown, or search again with updated patient details.")
