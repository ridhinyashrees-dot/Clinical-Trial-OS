import pytest

from agent1.repository import DatasetError, TrialRepository
from conftest import site_row, trial_row


def codes(repo):
    return [i.code for i in repo.report.issues]


def test_clean_load_and_placeholders(load):
    repo = load()
    trial = repo.get("SYN-TR-901")
    assert codes(repo) == []
    assert (trial.source_url, trial.last_verified, trial.exclusion_criteria) == (
        None, None, None)
    assert trial.raw["source_url"] == "Not Applicable (Synthetic)"


def test_not_applicable_phase_is_kept(load):
    repo = load(trials=[trial_row(phase="Not Applicable")])
    assert repo.get("SYN-TR-901").phase == "Not Applicable"


def test_trial_and_site_status_stay_separate(load):
    repo = load()
    assert repo.get("SYN-TR-901").recruitment_status_india.value == "Open to Recruitment"
    assert repo.sites_for("SYN-TR-901")[0].site_recruitment_status.value == "Unknown"


def test_identical_duplicates_are_merged(load):
    repo = load(trials=[trial_row(), trial_row()])
    assert repo.report.trials_loaded == 1
    assert codes(repo) == ["DUPLICATE_ROW"]


def test_conflicting_duplicates_are_set_aside(load):
    repo = load(trials=[trial_row(), trial_row(public_title="Other")])
    assert repo.get("SYN-TR-901") is None
    assert "SYN-TR-901" in repo.conflicting_ids
    assert "ORPHAN_SITE" in codes(repo)


def test_trial_without_sites_and_orphan_site(load):
    repo = load(sites=[site_row(trial_id="SYN-TR-999")])
    assert set(codes(repo)) == {"ORPHAN_SITE", "NO_SITES"}


def test_unconfirmed_age_is_flagged(load):
    repo = load(trials=[trial_row(inclusion_criteria="1) Adults")])
    assert repo.get("SYN-TR-901").age_min_months is None
    assert codes(repo) == ["AGE_UNIT_MISSING"]


def test_missing_file(tmp_path):
    with pytest.raises(DatasetError) as error:
        TrialRepository.from_csv(tmp_path / "no.csv", tmp_path / "no.csv")
    assert error.value.code == "FILE_NOT_FOUND"


def test_missing_column(load):
    row = trial_row()
    del row["disease"]
    with pytest.raises(DatasetError) as error:
        load(trials=[row])
    assert error.value.code == "MISSING_COLUMNS"


def test_empty_file(tmp_path):
    empty = tmp_path / "empty.csv"
    empty.write_text("")
    with pytest.raises(DatasetError) as error:
        TrialRepository.from_csv(empty, empty)
    assert error.value.code == "UNREADABLE_FILE"
