"""LangChain tools adapting Gemini calls to the unchanged Stage 1 Python tools."""
import json
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field
from .. import tools as stage1
from ..schemas import RecruitmentStatus
from .models import PatientProfile


class Session:
    def __init__(self, repo):
        self.repo = repo
        self.profile = PatientProfile()
        self.allowed_ids: set[str] = set()
        self.log: list[tuple[str, object]] = []
        self.clear_results()

    def clear_results(self):
        self.candidates: list[str] = []
        self.retained: list[str] = []
        self.ranked = []


class NoArgs(BaseModel):
    pass


class RankArgs(BaseModel):
    top_n: int = Field(default=5, ge=1, le=20)


class DetailsArgs(BaseModel):
    trial_id: str


class SourceArgs(BaseModel):
    trial_ids: list[str] = Field(default_factory=list)


def _error(code: str, message: str) -> str:
    return json.dumps({"status": "error", "code": code, "message": message})


def build_tools(session: Session) -> list[StructuredTool]:
    def save(name, result, summary):
        session.log.append((name, result))
        return json.dumps({"status": "ok", **summary})

    def search_trials() -> str:
        try:
            result = stage1.search_trials(session.repo, {
                "disease": session.profile.disease,
                "include_related": False,
            })
        except Exception as exc:
            return _error("SEARCH_FAILED", str(exc))
        session.candidates = [t.trial_id for t in result.trials]
        session.retained, session.ranked = [], []
        return save("search_trials", result, {"total": result.total,
                    "trial_ids": session.candidates})

    def filter_trials() -> str:
        if not session.candidates:
            return _error("CALL_SEARCH_FIRST", "Run search_trials first.")
        profile = session.profile
        age_months = None
        if profile.age is not None:
            age_months = profile.age * (12 if profile.age_unit == "years" else 1)
        gender = {"female": "Female", "male": "Male"}.get(profile.gender)
        try:
            result = stage1.filter_trials(session.repo, session.candidates, {
                "age_months": age_months,
                "gender": gender,
                "city": profile.preferred_city,
                "state": profile.preferred_state,
                "strict_location": profile.strict_location,
                "recruitment_statuses": None,
            })
        except Exception as exc:
            return _error("FILTER_FAILED", str(exc))
        session.retained = [item.trial.trial_id for item in result.trials]
        return save("filter_trials", result, {
            "retained": len(session.retained), "excluded": result.excluded,
            "trial_ids": session.retained})

    def rank_trials(top_n: int = 5) -> str:
        if not session.retained:
            return _error("CALL_FILTER_FIRST", "Run filter_trials first.")
        profile = session.profile
        age_months = None if profile.age is None else profile.age * (12 if profile.age_unit == "years" else 1)
        gender = {"female": "Female", "male": "Male"}.get(profile.gender)
        try:
            result = stage1.rank_trials(session.repo, session.retained, {
                "age_months": age_months, "gender": gender,
                "city": profile.preferred_city, "state": profile.preferred_state,
            })
        except Exception as exc:
            return _error("RANK_FAILED", str(exc))
        session.ranked = result.ranked_trials[:top_n]
        session.allowed_ids.update(x.trial.trial_id for x in session.ranked)
        return save("rank_trials", result, {
            "total": result.total,
            "trial_ids": [x.trial.trial_id for x in session.ranked]})

    def get_trial_details(trial_id: str) -> str:
        trial_id = trial_id.strip().upper()
        if trial_id not in session.allowed_ids:
            return _error("ID_NOT_PROVIDED", "Only use an ID typed by the patient or already shown.")
        try:
            result = stage1.get_trial_details(session.repo, {"trial_id": trial_id})
        except Exception as exc:
            return _error("DETAILS_FAILED", str(exc))
        return save("get_trial_details", result, {"trial_id": trial_id})

    def validate_trial_source(trial_ids: list[str] | None = None) -> str:
        ids = [i.strip().upper() for i in (trial_ids or [])] or [x.trial.trial_id for x in session.ranked]
        if not set(ids).issubset(session.allowed_ids):
            return _error("ID_NOT_PROVIDED", "Only use IDs typed by the patient or already shown.")
        results = []
        for trial_id in ids:
            try:
                result = stage1.validate_trial_source(session.repo, {"trial_id": trial_id})
            except Exception as exc:
                return _error("SOURCE_FAILED", str(exc))
            results.append(result)
            session.log.append(("validate_trial_source", result))
        return json.dumps({"status": "ok", "checked": ids})

    specs = [
        (search_trials, NoArgs, "Search the dataset for the patient's stated condition."),
        (filter_trials, NoArgs, "Filter discovered trials using the validated patient profile."),
        (rank_trials, RankArgs, "Rank filtered trials. Call after filter_trials."),
        (get_trial_details, DetailsArgs, "Get details for a trial ID already shown or typed by the patient."),
        (validate_trial_source, SourceArgs, "Report source and verification metadata for known trial IDs."),
    ]
    return [StructuredTool.from_function(func=fn, name=fn.__name__, args_schema=schema, description=desc)
            for fn, schema, desc in specs]
