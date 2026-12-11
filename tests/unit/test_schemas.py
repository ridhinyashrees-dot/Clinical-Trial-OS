import pytest

from agent1.schemas import RecruitmentStatus
from conftest import site_row, trial_row


@pytest.mark.parametrize("changes", [
    {"trial_id": "CTRI/2025/1"},
    {"disease": "Diabetes"},
    {"gender": "F"},
    {"recruitment_status_india": "Recruiting"},
    {"age_min": "-5"},
    {"age_min": "abc"},
    {"age_min": "70", "age_max": "60"},
    {"public_title": ""},
])
def test_bad_trial_row_is_rejected_not_repaired(load, changes):
    bad = trial_row(trial_id="SYN-TR-902") | changes
    repo = load(trials=[trial_row(), bad])
    assert repo.report.trials_loaded == 1
    assert [i.code for i in repo.report.errors] == ["INVALID_ROW"]


def test_site_outside_india_is_rejected(load):
    repo = load(sites=[site_row(country="Nepal")])
    assert repo.report.sites_loaded == 0


@pytest.mark.parametrize("status", list(RecruitmentStatus))
def test_only_open_counts_as_recruiting(status):
    assert status.is_confirmed_open == (status is RecruitmentStatus.OPEN)
