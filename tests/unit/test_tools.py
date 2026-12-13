import pytest
from pydantic import ValidationError

from agent1.tools import (
    FilterTrialsInput, RankTrialsInput, SearchTrialsInput, TrialIdInput,
    filter_trials, get_trial_details, rank_trials, search_trials,
    validate_trial_source,
)
from conftest import site_row, trial_row


def test_search_exact_disease(load):
    repo = load(trials=[trial_row()], sites=[site_row()])
    result = search_trials(repo, SearchTrialsInput(disease="asthma"))
    assert result.total == 1
    assert result.trials[0].trial_id == "SYN-TR-901"


def test_search_alias_and_related_disease(load):
    repo = load(trials=[trial_row(disease="Pulmonary Fibrosis")], sites=[site_row()])
    assert search_trials(repo, SearchTrialsInput(disease="pulmonary fibrosis")).total == 1
    assert search_trials(repo, SearchTrialsInput(disease="ILD", include_related=True)).total == 1


def test_unknown_disease_rejected(load):
    repo = load()
    with pytest.raises(ValueError):
        search_trials(repo, SearchTrialsInput(disease="Diabetes"))


def test_filter_age_gender_and_location(load):
    repo = load()
    result = filter_trials(repo, ["SYN-TR-901"], FilterTrialsInput(
        age_months=300, gender="Female", city="chennai", state="tamil nadu", strict_location=True))
    assert result.total == 1
    assert len(result.trials[0].matching_sites) == 1


def test_filter_excludes_unknown_age_when_age_requested(load):
    repo = load(trials=[trial_row(inclusion_criteria="1) Adults")])
    result = filter_trials(repo, ["SYN-TR-901"], FilterTrialsInput(age_months=300))
    assert result.total == 0
    assert "unknown" in result.excluded["SYN-TR-901"].lower()


def test_filter_non_strict_location_keeps_but_strict_excludes(load):
    repo = load()
    loose = filter_trials(repo, ["SYN-TR-901"], FilterTrialsInput(city="coimbatore"))
    strict = filter_trials(repo, ["SYN-TR-901"], FilterTrialsInput(city="coimbatore", strict_location=True))
    assert loose.total == 1
    assert strict.total == 0


def test_get_details(load):
    repo = load()
    details = get_trial_details(repo, TrialIdInput(trial_id="SYN-TR-901"))
    assert details.trial.trial_id == "SYN-TR-901"
    assert len(details.sites) == 1
    assert details.source_validation == "SYNTHETIC_UNVERIFIED"


def test_details_missing_id(load):
    repo = load()
    with pytest.raises(LookupError):
        get_trial_details(repo, TrialIdInput(trial_id="SYN-TR-999"))


def test_rank_status_precedes_score(load):
    repo = load(
        trials=[trial_row(trial_id="SYN-TR-901", recruitment_status_india="Completed"),
                trial_row(trial_id="SYN-TR-902", recruitment_status_india="Open to Recruitment")],
        sites=[site_row(trial_id="SYN-TR-901"), site_row(site_id="SITE902", trial_id="SYN-TR-902")],
    )
    result = rank_trials(repo, ["SYN-TR-901", "SYN-TR-902"], RankTrialsInput(city="chennai"))
    assert result.ranked_trials[0].trial.trial_id == "SYN-TR-902"
    assert result.ranked_trials[0].status_group == "A"


@pytest.mark.parametrize("age_years,expected_reason,expected_score", [
    (30, "Age is within the recorded trial age range.", 18),
    (17, "Patient age is outside the recorded trial age range (18–60 years).", 10),
    (61, "Patient age is outside the recorded trial age range (18–60 years).", 10),
])
def test_rank_explains_inside_and_outside_confirmed_age_ranges(
    load, age_years, expected_reason, expected_score
):
    repo = load(trials=[trial_row(inclusion_criteria="1) Age 18 to 60 years")])

    result = rank_trials(
        repo, ["SYN-TR-901"], RankTrialsInput(age_months=age_years * 12)
    )

    ranked = result.ranked_trials[0]
    assert expected_reason in ranked.reasons
    assert ranked.score == expected_score


@pytest.mark.parametrize("trial_changes", [
    {"age_min": "", "age_max": "", "inclusion_criteria": "1) Adults"},
    {"age_min": "18", "age_max": "60", "inclusion_criteria": "1) Age 18 to 65 years"},
])
def test_rank_keeps_unknown_or_ambiguous_age_range_explicitly_unknown(load, trial_changes):
    repo = load(trials=[trial_row(**trial_changes)])

    result = rank_trials(
        repo, ["SYN-TR-901"], RankTrialsInput(age_months=30 * 12)
    )

    assert result.total == 1
    assert result.ranked_trials[0].score == 10
    assert any("trial age range is missing or could not be verified" in reason
               for reason in result.ranked_trials[0].reasons)


def test_rank_reports_missing_patient_age_as_unknown(load):
    result = rank_trials(load(), ["SYN-TR-901"], RankTrialsInput())
    assert "Age match could not be confirmed because patient age was not provided." in result.ranked_trials[0].reasons


def test_source_is_never_claimed_verified(load):
    result = validate_trial_source(load(), TrialIdInput(trial_id="SYN-TR-901"))
    assert result.is_synthetic is True
    assert result.is_verified is False
    assert result.source_url_present is False
    assert result.verification_date_present is False


def test_duplicate_ids_rejected(load):
    repo = load()
    with pytest.raises(ValueError):
        filter_trials(repo, ["SYN-TR-901", "SYN-TR-901"], FilterTrialsInput())


def test_input_validation():
    with pytest.raises(ValidationError):
        SearchTrialsInput(disease="")
    with pytest.raises(ValidationError):
        TrialIdInput(trial_id="CTRI/2025/001")
