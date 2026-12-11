"""Print a data quality report. Read-only.

Exit code: 0 = clean, 1 = some rows rejected, 2 = dataset could not be loaded.
"""
import argparse
import hashlib
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agent1.repository import DatasetError, TrialRepository  # noqa: E402
from agent1.schemas import RecruitmentStatus  # noqa: E402


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def table(title: str, counts: Counter) -> None:
    print(f"\n{title}")
    for key, n in counts.most_common():
        print(f"  {n:5d}  {key}")


def months_not_whole_years(trial) -> bool:
    """True when the years columns could not express the written limit."""
    if trial.age_min_months is None:
        return False
    return (trial.age_min_months % 12 != 0
            or (trial.age_max_months + 1) % 12 != 0)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    raw = ROOT / "data" / "raw"
    parser.add_argument("--trials", type=Path,
                        default=raw / "indian_respiratory_trials_cleaned.csv")
    parser.add_argument("--sites", type=Path, default=raw / "trial_sites_cleaned.csv")
    args = parser.parse_args()

    try:
        repo = TrialRepository.from_csv(args.trials, args.sites)
    except DatasetError as exc:
        print(f"DATASET ERROR  {exc}")
        return 2

    report, trials = repo.report, repo.all_trials()
    sites = [s for t in trials for s in repo.sites_for(t.trial_id)]

    print("ALL RECORDS ARE SYNTHETIC. Nothing here is verified against CTRI.")
    print(f"\nFile fingerprints: trials {digest(args.trials)}, sites {digest(args.sites)}")
    print(f"Trials loaded: {report.trials_loaded} of {report.trials_read} rows")
    print(f"Sites loaded:  {report.sites_loaded} of {report.sites_read} rows")

    table("Issues by severity and code",
          Counter(f"{i.severity:7s} {i.code}" for i in report.issues))
    for issue in report.errors[:20]:
        print(f"  ERROR {issue.file} {issue.record_id}: {issue.message}")

    table("Disease", Counter(t.disease.value for t in trials))
    table("Gender", Counter(t.gender.value for t in trials))
    table("India recruitment status",
          Counter(t.recruitment_status_india.value for t in trials))
    table("Site recruitment status",
          Counter(s.site_recruitment_status.value for s in sites))
    table("Age unit status", Counter(t.age_unit_status.value for t in trials))
    table("Data quality flag", Counter(t.data_quality_status.value for t in trials))
    table("study_type / phase", Counter(f"{t.study_type} / {t.phase}" for t in trials))

    fractional = [t for t in trials if months_not_whole_years(t)]
    print(f"\nTrials with limits that need months: {len(fractional)}")
    for t in fractional:
        print(f"  {t.trial_id}: columns {t.age_min}-{t.age_max} years -> "
              f"{t.age_min_months}-{t.age_max_months} months")

    open_ids = [t.trial_id for t in trials
                if t.recruitment_status_india.is_confirmed_open]
    with_open_site = sum(
        any(s.site_recruitment_status is RecruitmentStatus.OPEN
            for s in repo.sites_for(i)) for i in open_ids)
    differ = sum(t.recruitment_status_india != t.recruitment_status_global
                 for t in trials)
    print(f"\nOpen trials with at least one site marked open: "
          f"{with_open_site} of {len(open_ids)}")
    print(f"Trials where India and global status differ: {differ}")
    print(f"Trials with a verification date: "
          f"{sum(t.last_verified is not None for t in trials)}")
    print(f"Trials with a source URL: {sum(t.source_url is not None for t in trials)}")

    missing = Counter()
    for t in trials:
        missing.update(column for column, value in t.raw.items()
                       if value.strip().lower() in
                       {"", "not specified", "not available", "unknown"})
    table("Missing values by column (trial file)", missing)
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
