"""Check that this project folder has what the Gemini layer needs. Read-only.

Run it inside YOUR folder. It does not need an API key or LangChain.
"""
import importlib
import inspect
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
TOOLS = ["search_trials", "filter_trials", "get_trial_details", "rank_trials",
         "validate_trial_source"]
FILES = ["data/raw/indian_respiratory_trials_cleaned.csv",
         "data/raw/trial_sites_cleaned.csv", "data/reference/disease_synonyms.json",
         "data/reference/related_diseases.json",
         "data/reference/location_aliases.json", "tests/conftest.py"]
NAMES = {
    "agent1.config": ["ROOT", "TRIALS_CSV", "SITES_CSV", "SYNTHETIC_NOTICE"],
    "agent1.repository": ["TrialRepository", "DatasetError"],
    "agent1.reference": ["normalise", "match_disease"],
    "agent1.tool_schemas": ["ToolResult", "RankedTrial", "ExcludedCounts",
                            "DetailsOutput", "SourceReport"],
    "agent1.tools": TOOLS,
}


def smoke_test() -> list[str]:
    """Call all five tools once, the same way the Gemini layer does."""
    from agent1 import config, tools
    from agent1.repository import TrialRepository
    repo = TrialRepository.from_csv(config.TRIALS_CSV, config.SITES_CSV)
    found = tools.search_trials(repo, {"disease_query": "asthma"})
    filtered = tools.filter_trials(repo, {
        "candidates": found.data.candidates, "age_value": 34, "age_unit": "years",
        "gender": "female", "city": "Chennai", "state": None,
        "location_strict": False, "include_closed": False})
    ranked = tools.rank_trials(repo, {"retained": filtered.data.retained, "top_n": 5})
    trial_id = ranked.data.ranked[0].trial_id
    others = [tools.get_trial_details(repo, {"trial_id": trial_id}),
              tools.validate_trial_source(repo, {"trial_ids": [trial_id]})]
    return [r.error.code for r in (found, filtered, ranked, *others) if r.error]


def main() -> int:
    missing = [f"file {f}" for f in FILES if not (ROOT / f).is_file()]
    for module_name, names in NAMES.items():
        try:
            module = importlib.import_module(module_name)
        except Exception as exc:
            missing.append(f"module {module_name} ({type(exc).__name__}: {exc})")
            continue
        missing += [f"{module_name}.{n}" for n in names if not hasattr(module, n)]
    if not missing:
        from agent1 import tools
        for name in TOOLS:
            params = list(inspect.signature(getattr(tools, name),
                                            follow_wrapped=False).parameters)
            if params != ["repo", "params"]:
                missing.append(f"{name}(repo, params) signature, found {params}")
    if not missing:
        try:
            missing += [f"tool error {c}" for c in smoke_test()]
        except Exception as exc:
            missing.append(f"working tool chain ({type(exc).__name__}: {exc})")
    if missing:
        print("NOT READY. Missing or different:")
        print("\n".join(f"  - {m}" for m in missing))
        return 1
    print("READY: all five tools have the expected interface and run.")
    return 0


if __name__ == "__main__":
    sys.exit(main())