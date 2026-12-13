import pytest

from agent1.tools import RankTrialsInput, TrialIdInput, rank_trials, validate_trial_source
from agent2.criteria_parser import parse_trial_criteria
from agent2.rules.lab_values import evaluate_lab_value, normalize_lab_unit
from agent2.schemas import EvaluationStatus, TrialCriterion

from conftest import site_row, trial_row


@pytest.mark.parametrize("dash", ["-", "\u2013", "\u2014"])
def test_age_range_dash_variants_parse_and_preserve_original_description(dash):
    text = f"Age 18{dash}65 years"
    criteria = parse_trial_criteria([text], []).inclusion_criteria

    assert [(item.operator, item.value) for item in criteria] == [(">=", 18), ("<=", 65)]
    assert [item.description for item in criteria] == [text, text]


def test_age_range_without_explicit_unit_remains_manual_review():
    criterion = parse_trial_criteria(["Age between 45 and 70"], []).inclusion_criteria
    assert len(criterion) == 1
    assert criterion[0].category == "manual_review"
    assert criterion[0].description == "Age between 45 and 70"


@pytest.mark.parametrize("unit", ["umol/L", "\u03bcmol/L", "\u00b5mol/L"])
def test_lab_parser_normalizes_ascii_and_unicode_micro_spellings(unit):
    text = f"Creatinine >= 50 {unit}"
    criterion = parse_trial_criteria([text], []).inclusion_criteria[0]
    assert criterion.category == "lab"
    assert criterion.unit == "umol/l"


@pytest.mark.parametrize("patient_unit,criterion_unit", [
    ("umol/L", "\u03bcmol/l"),
    ("\u00b5mol/L", "umol/l"),
    ("\u03bcmol/L", "\u00b5mol/l"),
    ("\u03bcmol / L", "umol/l"),
])
def test_equivalent_micro_unit_spellings_compare_without_conversion(patient_unit, criterion_unit):
    criterion = TrialCriterion(
        criterion_id="LAB", description="Creatinine threshold", category="lab",
        parameter="creatinine", operator=">=", value=50, unit=criterion_unit,
    )
    evaluation = evaluate_lab_value(
        {"creatinine": 55}, criterion, {"creatinine": patient_unit}
    )
    assert normalize_lab_unit(patient_unit) == normalize_lab_unit(criterion_unit)
    assert evaluation.status is EvaluationStatus.MET


def test_incompatible_or_unknown_lab_units_remain_unknown_with_review():
    criterion = TrialCriterion(
        criterion_id="LAB", description="Creatinine threshold", category="lab",
        parameter="creatinine", operator=">=", value=50, unit="umol/L",
    )
    for unit in ("mg/dL", "widgets"):
        evaluation = evaluate_lab_value(
            {"creatinine": 55}, criterion, {"creatinine": unit}
        )
        assert evaluation.status is EvaluationStatus.UNKNOWN
        assert evaluation.manual_review_required is True


def test_missing_recruitment_check_dates_are_not_inferred_from_other_dates(load):
    repo = load(trials=[trial_row()], sites=[site_row()])
    trial = repo.get("SYN-TR-901")
    site = repo.sites_for("SYN-TR-901")[0]
    assert trial.trial_registration_date is not None
    assert trial.last_verified is None
    assert trial.recruitment_status_checked_date is None
    assert site.recruitment_status_checked_date is None
    source = validate_trial_source(repo, TrialIdInput(trial_id=trial.trial_id))
    assert source.recruitment_status_india is trial.recruitment_status_india
    assert source.recruitment_status_checked_date is None

    ranked = rank_trials(repo, [trial.trial_id], RankTrialsInput())
    assert any("freshness cannot be established" in reason
               for reason in ranked.ranked_trials[0].reasons)


def test_valid_trial_and_site_recruitment_check_dates_are_preserved(load):
    repo = load(
        trials=[trial_row(recruitment_status_checked_date="2026-03-14")],
        sites=[site_row(recruitment_status_checked_date="2026-03-15")],
    )
    trial = repo.get("SYN-TR-901")
    site = repo.sites_for("SYN-TR-901")[0]
    assert trial.recruitment_status_india.value == "Open to Recruitment"
    assert trial.recruitment_status_checked_date.isoformat() == "2026-03-14"
    assert site.site_recruitment_status.value == "Unknown"
    assert site.recruitment_status_checked_date.isoformat() == "2026-03-15"
    source = validate_trial_source(repo, TrialIdInput(trial_id=trial.trial_id))
    assert source.recruitment_status_india is trial.recruitment_status_india
    assert source.recruitment_status_checked_date == trial.recruitment_status_checked_date

    ranked = rank_trials(repo, [trial.trial_id], RankTrialsInput())
    reasons = ranked.ranked_trials[0].reasons
    assert any("India recruitment status check date: 2026-03-14" in reason for reason in reasons)
    assert any("site recruitment status is Unknown; Site recruitment status check date: 2026-03-15" in reason
               for reason in reasons)


@pytest.mark.parametrize("record", ["trial", "site"])
def test_invalid_recruitment_check_dates_are_reported_not_repaired(load, record):
    if record == "trial":
        repo = load(trials=[trial_row(recruitment_status_checked_date="not-a-date")])
        assert repo.get("SYN-TR-901") is None
    else:
        repo = load(sites=[site_row(recruitment_status_checked_date="not-a-date")])
        assert repo.sites_for("SYN-TR-901") == []
    assert any(issue.code == "INVALID_ROW" and issue.file == record + "s"
               for issue in repo.report.issues)
