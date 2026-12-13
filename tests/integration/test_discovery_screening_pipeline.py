from agent2.schemas import PatientInfo, ScreeningStatus
from agent2.screening import screen_patient

from integration.pipeline import discover_and_screen

from conftest import site_row, trial_row
from scripts.demo_pipeline import _print_medication_evaluations


def test_pipeline_keeps_relevance_separate_from_screening(load):
    repo = load(trials=[trial_row()], sites=[site_row()])
    patient = PatientInfo(
        patient_id="FICTIONAL-PATIENT-01",
        age=30,
        sex="Female",
        diagnosis="Asthma",
    )

    result = discover_and_screen(repo, patient)

    assert len(result.reports) == 1
    report = result.reports[0]
    assert report.trial_id == "SYN-TR-901"
    assert report.relevance_score is not None
    assert report.screening_status is ScreeningStatus.NEEDS_MORE_INFORMATION
    assert report.inclusion_evaluations
    assert report.manual_review_required is True
    assert report.verification_status == "SYNTHETIC_UNVERIFIED"
    assert "synthetic" in report.synthetic_data_notice.lower()
    assert "not a clinical" in report.prototype_notice.lower()


def test_confirmed_age_mismatch_is_screening_failure_not_discovery_exclusion(load):
    repo = load(
        trials=[trial_row(inclusion_criteria="Age 18 to 60 years")],
        sites=[site_row()],
    )
    patient = PatientInfo(age=70, sex="Female", diagnosis="Asthma")

    result = discover_and_screen(repo, patient)

    assert len(result.reports) == 1
    report = result.reports[0]
    assert report.relevance_score is not None
    assert "Patient age is outside the recorded trial age range (18–60 years)." in report.relevance_reasons
    assert report.screening_status is ScreeningStatus.INELIGIBLE
    assert any("does not satisfy" in item.reason for item in report.inclusion_evaluations)


def test_missing_patient_age_preserves_discovery_candidate_and_requires_information(load):
    repo = load(
        trials=[trial_row(inclusion_criteria="Age 18 to 60 years")],
        sites=[site_row()],
    )
    patient = PatientInfo(sex="Female", diagnosis="Asthma")

    result = discover_and_screen(repo, patient)

    assert len(result.reports) == 1
    report = result.reports[0]
    assert report.relevance_score is not None
    assert report.screening_status is ScreeningStatus.NEEDS_MORE_INFORMATION
    assert report.missing_information


def test_missing_criteria_remain_unknown_and_need_manual_review(load):
    repo = load(
        trials=[trial_row(inclusion_criteria="Not Specified", exclusion_criteria="")],
        sites=[site_row()],
    )
    patient = PatientInfo(age=30, diagnosis="Asthma")

    report = discover_and_screen(repo, patient).reports[0]

    assert report.screening_status is ScreeningStatus.NEEDS_MORE_INFORMATION
    assert report.manual_review_required is True
    assert report.manual_review_requirements == []
    assert report.missing_information
    assert any(item.status.value == "unknown" for item in report.inclusion_evaluations)
    assert any(item.status.value == "unknown" for item in report.exclusion_evaluations)


def test_pipeline_requires_a_search_disease(load):
    patient = PatientInfo(age=30)

    try:
        discover_and_screen(load(), patient)
    except ValueError as exc:
        assert "disease" in str(exc)
    else:
        raise AssertionError("missing disease should be rejected")


def test_trial_title_drug_does_not_become_medication_eligibility(load):
    repo = load(trials=[trial_row(
        public_title="Salbutamol intervention study",
        inclusion_criteria="Age 18 to 60 years",
        exclusion_criteria="Not Specified",
    )], sites=[site_row()])
    report = discover_and_screen(
        repo, PatientInfo(age=30, sex="Female", diagnosis="Asthma", medications=[])
    ).reports[0]
    assert not any(item.medication_match_evidence for item in
                   report.inclusion_evaluations + report.exclusion_evaluations)
    assert not any(item.category == "medication" for item in report.manual_review_requirements)


def test_medication_evaluation_and_evidence_survive_pipeline_and_demo(load, capsys):
    repo = load(trials=[trial_row(
        inclusion_criteria="Must be taking salbutamol",
        exclusion_criteria="Not Specified",
    )], sites=[site_row()])
    report = discover_and_screen(repo, PatientInfo(
        age=30, sex="Female", diagnosis="Asthma", medications=["salbutamol"],
        medication_history_complete=True,
    )).reports[0]
    medication_eval = next(item for item in report.inclusion_evaluations
                           if item.medication_match_evidence)
    assert medication_eval.status.value == "met"
    assert any(item.verification_status == "VERIFIED_PAGE_READ"
               for item in medication_eval.medication_match_evidence)

    _print_medication_evaluations(report.inclusion_evaluations + report.exclusion_evaluations)
    output = capsys.readouterr().out
    assert "Medication-specific evaluations" in output
    assert "Match status: met" in output
    assert "WHO_ATC" in output
    assert "VERIFIED_PAGE_READ" in output


def test_multiple_trials_are_screened_independently_without_patient_mutation(load):
    repo = load(trials=[
        trial_row(trial_id="SYN-TR-901", inclusion_criteria="Age >= 18 years"),
        trial_row(trial_id="SYN-TR-902", inclusion_criteria="Age >= 50 years"),
    ], sites=[
        site_row(trial_id="SYN-TR-901", site_id="SITE901"),
        site_row(trial_id="SYN-TR-902", site_id="SITE902"),
    ])
    patient = PatientInfo(age=30, sex="Female", diagnosis="Asthma")
    before = patient.model_dump()
    result = discover_and_screen(repo, patient)
    by_id = {report.trial_id: report for report in result.reports}
    assert set(by_id) == {"SYN-TR-901", "SYN-TR-902"}
    assert by_id["SYN-TR-901"].screening_status is ScreeningStatus.NEEDS_MORE_INFORMATION
    assert by_id["SYN-TR-902"].screening_status is ScreeningStatus.INELIGIBLE
    assert patient.model_dump() == before


def test_empty_discovery_results_are_returned_without_fake_screening(load):
    repo = load(trials=[trial_row(disease="COPD")])
    result = discover_and_screen(repo, PatientInfo(age=30, diagnosis="Asthma"))
    assert result.reports == []
    assert result.excluded_by_discovery_filters == {}


def test_pipeline_results_match_direct_agent2_screening(load):
    inclusion = "Age >= 18 years; Must be taking salbutamol; Hemoglobin >= 12 g/dl"
    exclusion = "Not Specified"
    repo = load(trials=[trial_row(inclusion_criteria=inclusion, exclusion_criteria=exclusion)],
                sites=[site_row()])
    patient = PatientInfo(age=30, sex="Female", diagnosis="Asthma",
                          medications=["salbutamol"], medication_history_complete=True,
                          lab_values={"hemoglobin": 13}, lab_units={"hemoglobin": "g/dl"})
    combined = discover_and_screen(repo, patient).reports[0]
    direct = screen_patient(patient, [inclusion], [exclusion])
    direct_by_id = {item.criterion_id: item for item in direct.evaluations}
    combined_evals = combined.inclusion_evaluations + combined.exclusion_evaluations
    assert {item.criterion_id for item in combined_evals} == set(direct_by_id)
    for item in combined_evals:
        direct_item = direct_by_id[item.criterion_id]
        assert item.status == direct_item.status
        assert item.reason == direct_item.reason
        assert [e.model_dump() for e in item.medication_match_evidence] == [
            e.model_dump() for e in direct_item.medication_match_evidence
        ]
    assert combined.screening_status is direct.status
