"""Terminal chat with Agent 3 (Patient Communication Agent).

Each time the patient's details are screened or re-screened, Agent 2's result is
printed exactly as scripts/demo_pipeline.py prints it, followed by Agent 3's
plain-language explanation. Use fictional patient details only: with Gemini
enabled, messages are sent to Google Gemini.

Examples:
    python scripts/agent3_chat.py              # Gemini (needs .env, same as Agent 1)
    python scripts/agent3_chat.py --offline    # no language model, built-in wording
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agent1.repository import DatasetError, TrialRepository  # noqa: E402
from agent3 import PatientCommunicationAgent  # noqa: E402
from agent3.llm import GeminiBackend  # noqa: E402
from agent3.terminal_view import render_pipeline_report  # noqa: E402


def _make_backend(offline: bool):
    if offline:
        return None
    try:
        from agent1.llm.client import LLMError, create_model
        return GeminiBackend(create_model())  # Agent 1's existing Gemini configuration
    except ImportError:
        print("Gemini libraries are not installed; running offline. (pip install -r requirements-llm.txt)")
    except Exception as exc:  # LLMError: missing key etc.
        print(f"Language model unavailable ({exc}); running offline with built-in wording.")
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--offline", action="store_true", help="Do not use Gemini")
    parser.add_argument("--hide-agent2", action="store_true", help="Do not print the Agent 2 result block")
    parser.add_argument("--patient-id", default="PATIENT-001")
    args = parser.parse_args()

    for stream in (sys.stdout, sys.stdin):  # Tamil text needs UTF-8 on Windows consoles
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass

    try:
        repo = TrialRepository.from_csv(
            ROOT / "data/raw/indian_respiratory_trials_cleaned.csv",
            ROOT / "data/raw/trial_sites_cleaned.csv")
    except DatasetError as exc:
        print(f"Cannot start: {exc}")
        return 1

    agent = PatientCommunicationAgent(repo, backend=_make_backend(args.offline), patient_id=args.patient_id)
    print("\n======================================")
    print(" AGENT 3 - PATIENT COMMUNICATION")
    print("======================================")
    print(f"Trials loaded : {len(repo.all_trials())}")
    print("Speak English, Tamil or Tanglish. Use fictional details only.")
    print("Commands: /agent2 (show Agent 2 result again), /reset (new patient), /quit")
    print("\nAgent 3: Hello! Tell me about the patient - for example age, sex and the respiratory condition.")

    while True:
        try:
            text = input("\nYou: ")
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        command = text.strip().casefold()
        if command == "/quit":
            return 0
        if command == "/reset":
            agent.reset()
            print("Started a new patient session.")
            continue
        if command == "/agent2":
            if agent.state.report is None:
                print("No screening has run yet.")
            else:
                print(render_pipeline_report(agent.state.report))
            continue

        reply = agent.handle(text)
        if reply.rescreened and reply.report is not None and not args.hide_agent2:
            print(render_pipeline_report(reply.report))
        print("\n-------- Agent 3 --------")
        print(reply.message)


if __name__ == "__main__":
    raise SystemExit(main())
