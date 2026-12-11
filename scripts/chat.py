"""Run the Gemini-powered Agent 1 terminal chat. Use fictional patient data only."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agent1.llm.assistant import Assistant  # noqa: E402
from agent1.llm.client import LLMError, create_model  # noqa: E402
from agent1.llm.render import render  # noqa: E402
from agent1.repository import DatasetError, TrialRepository  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print structured JSON responses")
    args = parser.parse_args()
    try:
        repo = TrialRepository.from_csv(
            ROOT / "data/raw/indian_respiratory_trials_cleaned.csv",
            ROOT / "data/raw/trial_sites_cleaned.csv")
        assistant = Assistant(create_model(), repo)
    except (LLMError, DatasetError) as exc:
        print(f"Cannot start: {exc}")
        return 1
    print("Use fictional patient details only: messages are sent to Google Gemini.")
    print("Commands: /reset (new patient), /quit")
    while True:
        try:
            text = input("\nYou: ")
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if text.strip().casefold() == "/quit":
            return 0
        if text.strip().casefold() == "/reset":
            assistant.reset()
            print("Started a new patient session.")
            continue
        response = assistant.handle(text)
        print(response.model_dump_json(indent=2) if args.json else render(response))


if __name__ == "__main__":
    raise SystemExit(main())
