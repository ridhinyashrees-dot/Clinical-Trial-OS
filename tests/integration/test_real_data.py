"""Checks against your two CSV files in data/raw."""
import hashlib
from pathlib import Path

import pytest

from agent1.repository import TrialRepository

RAW = Path(__file__).resolve().parents[2] / "data" / "raw"
TRIALS = RAW / "indian_respiratory_trials_cleaned.csv"
SITES = RAW / "trial_sites_cleaned.csv"

pytestmark = pytest.mark.skipif(not TRIALS.exists(), reason="real CSVs not present")


def fingerprint():
    return [hashlib.sha256(p.read_bytes()).hexdigest() for p in (TRIALS, SITES)]


@pytest.fixture(scope="module")
def repo():
    before = fingerprint()
    loaded = TrialRepository.from_csv(TRIALS, SITES)
    assert fingerprint() == before, "loading must not modify the CSV files"
    return loaded


def test_everything_loads(repo):
    assert (repo.report.trials_loaded, repo.report.sites_loaded) == (500, 1046)
    assert repo.report.issues == []


@pytest.mark.parametrize("trial_id, months", [
    ("SYN-TR-001", (216, 731)),
    ("SYN-TR-251", (3, 191)),
    ("SYN-TR-252", (6, 155)),
    *[(f"SYN-TR-{n}", (2, 59)) for n in range(311, 321)],
])
def test_age_months(repo, trial_id, months):
    trial = repo.get(trial_id)
    assert (trial.age_min_months, trial.age_max_months) == months


def test_nothing_is_verified(repo):
    assert all(t.last_verified is None and t.source_url is None
               and t.source_name == "Synthetic" for t in repo.all_trials())
