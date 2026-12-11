"""Run a small end-to-end demonstration of all five Agent 1 tools."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agent1.repository import TrialRepository  # noqa: E402
from agent1.tools import (  # noqa: E402
    FilterTrialsInput, RankTrialsInput, SearchTrialsInput, TrialIdInput,
    filter_trials, get_trial_details, rank_trials, search_trials,
    validate_trial_source,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    raw = ROOT / "data" / "raw"
    parser.add_argument("--trials", type=Path, default=raw / "indian_respiratory_trials_cleaned.csv")
    parser.add_argument("--sites", type=Path, default=raw / "trial_sites_cleaned.csv")
    parser.add_argument("--disease", default="Asthma")
    parser.add_argument("--age-months", type=int, default=360)
    parser.add_argument("--gender", choices=["Male", "Female", "Both", "Unknown"], default="Female")
    parser.add_argument("--city", default="Vellore")
    parser.add_argument("--state", default="Tamil Nadu")
    args = parser.parse_args()

    repo = TrialRepository.from_csv(args.trials, args.sites)
    found = search_trials(repo, SearchTrialsInput(disease=args.disease))
    print(f"1. search_trials: {found.total} matches for {found.matched_disease}")
    ids = [trial.trial_id for trial in found.trials]

    filtered = filter_trials(repo, ids, FilterTrialsInput(
        age_months=args.age_months, gender=args.gender,
        city=args.city, state=args.state, strict_location=False,
    ))
    print(f"2. filter_trials: {filtered.total} retained; {len(filtered.excluded)} excluded")

    if ids:
        details = get_trial_details(repo, TrialIdInput(trial_id=ids[0]))
        print(f"3. get_trial_details: {details.trial.trial_id}; {len(details.sites)} sites")
        ranked = rank_trials(repo, ids, RankTrialsInput(
            age_months=args.age_months, gender=args.gender,
            city=args.city, state=args.state,
        ))
        if ranked.ranked_trials:
            best = ranked.ranked_trials[0]
            print(f"4. rank_trials: top={best.trial.trial_id}; score={best.score}; group={best.status_group}")
        source = validate_trial_source(repo, TrialIdInput(trial_id=ids[0]))
        print(f"5. validate_trial_source: {source.status}; verified={source.is_verified}")

    print("NOTICE: All records are synthetic, not CTRI registrations, and unverified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
