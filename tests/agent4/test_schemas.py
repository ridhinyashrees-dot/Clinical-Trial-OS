
import pytest
from pydantic import ValidationError

from src.agent4.schemas import (
    CoordinationRequest,
    FollowUpTask,
    DocumentRecord,
    AppointmentRecord,
    Agent4Report,
)


def test_pending_coordination_request_is_valid():
    request = CoordinationRequest(
        patient_id="PAT-001",
        source_agent="agent3",
    )
    assert request.patient_id == "PAT-001"


def test_approved_request_requires_approver():
    with pytest.raises(ValidationError):
        CoordinationRequest(
            patient_id="PAT-001",
            source_agent="agent3",
            approval_status="approved",
        )

def test_follow_up_task_is_valid():
    task = FollowUpTask(
        task_id="TASK-001",
        patient_id="PAT-001",
        title="Contact patient for missing document",
    )
    assert task.patient_id == "PAT-001"
    assert task.task_id == "TASK-001"

def test_verified_document_requires_verification_details():
    with pytest.raises(ValidationError):
        DocumentRecord(
            patient_id="PAT-001",
            document_name="Medical report",
            status="verified",
        )


def test_scheduled_appointment_requires_datetime():
    with pytest.raises(ValidationError):
        AppointmentRecord(
            patient_id="PAT-001",
            status="scheduled",
        )

def test_empty_agent4_report_is_valid():
    report = Agent4Report(
        patient_id="PAT-001",
    )
    assert report.patient_id == "PAT-001"
