
from agent2.schemas import (
    PatientInfo,
    ScreeningStatus,
)
from agent2.screening import screen_patient
from agent2.report_formatter import format_screening_report


def test_format_eligible_screening_report():

    patient = PatientInfo(
        patient_id="P101",
        age=30,
    )

    result = screen_patient(
        patient=patient,
        inclusion_texts=["Age between 18 and 65 years"],
        exclusion_texts=[],
    )

    report = format_screening_report(result)

    assert report["patient_id"] == "P101"
    assert report["screening_status"] == ScreeningStatus.ELIGIBLE.value
    assert len(report["criteria_met"]) == 2
    assert report["manual_review_required"] is False


def test_format_manual_review_report():

    patient = PatientInfo(
        patient_id="P102",
        age=30,
    )

    result = screen_patient(
        patient=patient,
        inclusion_texts=["Patient must have no history of cancer"],
        exclusion_texts=[],
    )

    report = format_screening_report(result)

    assert report["manual_review_required"] is True
    assert len(report["manual_review_criteria"]) == 1
    assert report["screening_status"] == "needs_more_information"
