
"""Check that this project folder has the files and modules needed by the agents.

Read-only: no API call is made.
Run: python scripts/check_prerequisites.py
"""

import importlib
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

FILES = [
    "data/raw/indian_respiratory_trials_cleaned.csv",
    "data/raw/trial_sites_cleaned.csv",
    "data/raw/agent3/patient_communications.csv",
    ".env.example",
]

MODULES = {
    "agent1.repository": ["TrialRepository", "DatasetError"],
    "agent1.tools": [
        "search_trials",
        "filter_trials",
        "get_trial_details",
        "rank_trials",
        "validate_trial_source",
    ],
    "agent1.llm.client": ["create_model", "call_model", "LLMError"],
    "agent1.llm.assistant": ["Assistant"],
    "agent2.screening": ["screen_patient"],
    "agent2.report_formatter": ["format_screening_report"],
    "agent3.agent": ["PatientCommunicationAgent"],
    "integration.pipeline": ["discover_and_screen"],
}


def main():
    problems = []

    # Check required files
    for filename in FILES:
        if not (ROOT / filename).is_file():
            problems.append(f"Missing file: {filename}")

    # Check required modules and their expected names
    for module_name, expected_names in MODULES.items():
        try:
            module = importlib.import_module(module_name)

            for name in expected_names:
                if not hasattr(module, name):
                    problems.append(
                        f"{module_name} does not contain: {name}"
                    )

        except Exception as exc:
            problems.append(
                f"Cannot import {module_name}: "
                f"{type(exc).__name__}: {exc}"
            )

    # Load API key from project root .env
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        problems.append(
            "python-dotenv is missing. Install it using: "
            "python -m pip install python-dotenv"
        )

    if not os.getenv("GEMINI_API_KEY"):
        problems.append("GEMINI_API_KEY is not set in .env")

    if problems:
        print("\nNOT READY:")
        for problem in problems:
            print(f"  - {problem}")
        return 1

    print("\nREADY: Required files, modules and API key are available.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
