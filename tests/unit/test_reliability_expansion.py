import pytest
from pydantic import ValidationError
from pydantic import ValidationError

from agent1.repository import DatasetError, SITE_COLUMNS, TRIAL_COLUMNS, TrialRepository
from agent1.tools import (
    FilterTrialsInput, RankTrialsInput, SearchTrialsInput,
    filter_trials, rank_trials, search_trials,
)
from conftest import site_row, trial_row


def test_optional_trial_and_site_columns_may_be_absent(load):
    trial = trial_row()
    for name in ("scientific_title", "age_min", "age_max", "trial_registration_date",
                 "study_type", "trial_type", "phase", "inclusion_criteria",
                 "exclusion_criteria", "source_url", "last_verified"):
        trial.pop(name)
    site = site_row()
    for name in ("site_address", "district", "site_pi_name"):
        site.pop(name)

    repo = load(trials=[trial], sites=[site])
    assert repo.get("SYN-TR-901") is not None
    assert repo.get("SYN-TR-901").source_url is None
    assert repo.sites_for("SYN-TR-901")[0].site_address is None


def test_header_only_dataset_is_rejected_as_empty(tmp_path):
    trial_file = tmp_path / "trials.csv"
    site_file = tmp_path / "sites.csv"
    trial_file.write_text(",".join(sorted(TRIAL_COLUMNS)) + "\n")
    site_file.write_text(",".join(sorted(SITE_COLUMNS)) + "\n")
    with pytest.raises(DatasetError) as error:
        TrialRepository.from_csv(trial_file, site_file)
    assert getattr(error.value, "code", None) == "EMPTY_DATASET"


@pytest.mark.parametrize("field,value", [
    ("age_min", "-1"), ("age_min", "not-a-number"),
    ("recruitment_status_india", "Recruiting maybe"),
    ("trial_registration_date", "not-a-date"),
])
def test_invalid_trial_values_are_reported_and_not_loaded(load, field, value):
    repo = load(trials=[trial_row(**{field: value})])
    assert repo.get("SYN-TR-901") is None
    assert any(issue.code == "INVALID_ROW" and issue.severity == "error"
               for issue in repo.report.issues)


def test_conflicting_duplicate_site_is_set_aside(load):
    repo = load(sites=[site_row(), site_row(city="Mumbai")])
    assert repo.sites_for("SYN-TR-901") == []
    assert "DUPLICATE_CONFLICT" in [issue.code for issue in repo.report.issues]
    assert "NO_SITES" in [issue.code for issue in repo.report.issues]


@pytest.mark.parametrize("age,expected", [(18 * 12, 1), (60 * 12, 1), (17 * 12, 0), (61 * 12, 0)])
def test_age_filter_inclusive_boundaries(load, age, expected):
    repo = load()
    result = filter_trials(repo, ["SYN-TR-901"], FilterTrialsInput(age_months=age))
    assert result.total == expected


@pytest.mark.parametrize("gender,expected", [("Female", 1), ("Male", 1), ("Unknown", 1)])
def test_unrestricted_trial_gender_is_not_rejected(load, gender, expected):
    repo = load(trials=[trial_row(gender="Both")])
    assert filter_trials(repo, ["SYN-TR-901"], FilterTrialsInput(gender=gender)).total == expected


def test_gender_mismatch_and_unknown_trial_gender_are_not_positive_matches(load):
    mismatched = load(trials=[trial_row(gender="Female")])
    assert filter_trials(mismatched, ["SYN-TR-901"], FilterTrialsInput(gender="Male")).total == 0
    unknown = load(trials=[trial_row(gender="Unknown")])
    assert filter_trials(unknown, ["SYN-TR-901"], FilterTrialsInput(gender="Female")).total == 0


def test_location_strictness_and_recruitment_filter(load):
    repo = load()
    assert filter_trials(repo, ["SYN-TR-901"], FilterTrialsInput(city="Mumbai")).total == 1
    assert filter_trials(repo, ["SYN-TR-901"], FilterTrialsInput(city="Mumbai", strict_location=True)).total == 0
    from agent1.schemas import RecruitmentStatus
    result = filter_trials(repo, ["SYN-TR-901"], FilterTrialsInput(
        recruitment_statuses=[RecruitmentStatus.COMPLETED]))
    assert result.total == 0


def test_search_is_case_and_whitespace_insensitive_but_not_partial(load):
    repo = load()
    assert search_trials(repo, SearchTrialsInput(disease="  aStHmA ")).total == 1
    with pytest.raises(ValueError):
        search_trials(repo, SearchTrialsInput(disease="asth"))


def test_rank_tie_breaking_is_deterministic_and_no_result_is_empty(load):
    repo = load(trials=[trial_row(trial_id="SYN-TR-902"), trial_row(trial_id="SYN-TR-901")],
                sites=[site_row(trial_id="SYN-TR-902", site_id="SITE902"), site_row()])
    request = RankTrialsInput()
    first = rank_trials(repo, ["SYN-TR-902", "SYN-TR-901"], request)
    second = rank_trials(repo, ["SYN-TR-902", "SYN-TR-901"], request)
    assert [x.trial.trial_id for x in first.ranked_trials] == [x.trial.trial_id for x in second.ranked_trials]
    assert [x.trial.trial_id for x in first.ranked_trials] == ["SYN-TR-901", "SYN-TR-902"]
    assert rank_trials(repo, [], request).ranked_trials == []


def test_synthetic_provenance_never_becomes_verified(load):
    from agent1.tools import TrialIdInput, validate_trial_source
    result = validate_trial_source(load(), TrialIdInput(trial_id="SYN-TR-901"))
    assert result.is_synthetic is True
    assert result.is_verified is False
    assert result.status == "SYNTHETIC_UNVERIFIED"


@pytest.mark.parametrize("query,disease", [
    ("Chronic Obstructive Pulmonary Disease", "COPD"),
    ("TB", "Pulmonary Tuberculosis"),
    ("interstitial lung disease (ILD)", "Interstitial Lung Disease (ILD)"),
])
def test_only_explicit_disease_aliases_are_canonicalized(load, query, disease):
    row = trial_row(disease=disease)
    repo = load(trials=[row])
    result = search_trials(repo, SearchTrialsInput(disease=query))
    assert result.matched_disease == disease
    assert result.total == 1


def test_blank_disease_search_is_rejected(load):
    with pytest.raises(ValidationError):
        SearchTrialsInput(disease="   ")


def test_missing_source_identity_is_reported_not_fabricated(load):
    repo = load(trials=[trial_row(source_name="")])
    assert repo.get("SYN-TR-901") is None
    assert any(issue.code == "INVALID_ROW" for issue in repo.report.issues)


def test_unknown_recruitment_status_is_not_counted_as_open(load):
    from agent1.schemas import RecruitmentStatus
    from agent1.tools import validate_trial_source, TrialIdInput
    repo = load(trials=[trial_row(recruitment_status_india="Unknown")])
    filtered = filter_trials(repo, ["SYN-TR-901"], FilterTrialsInput(
        recruitment_statuses=[RecruitmentStatus.OPEN]))
    ranked = rank_trials(repo, ["SYN-TR-901"], RankTrialsInput())
    source = validate_trial_source(repo, TrialIdInput(trial_id="SYN-TR-901"))
    assert filtered.total == 0
    assert ranked.ranked_trials[0].status_group == "C"
    assert source.status == "SYNTHETIC_UNVERIFIED"
