from datetime import datetime, timedelta, timezone

import pytest

from src.agent4.workflow_manager import Agent4WorkflowManager
from src.agent4.schemas import (
    AgentSource,
    ApprovalStatus,
    AppointmentRecord,
    CoordinationItem,
    CoordinationRequest,
    DocumentRecord,
    EscalationRecord,
    ReminderRecord,
    TaskPriority,
)


def make_approved_request():
    return CoordinationRequest(
        patient_id="PATIENT-001",
        trial_id="SYN-TR-001",
        source_agent=AgentSource.AGENT3,
        approval_status=ApprovalStatus.APPROVED,
        approved_by="CRC-001",
        pending_items=[
            CoordinationItem(
                item_id="ITEM-001",
                description="Collect patient medical documents",
                source_agent=AgentSource.AGENT3,
                priority=TaskPriority.HIGH,
            )
        ],
    )


def test_pending_request_cannot_start_coordination():
    manager = Agent4WorkflowManager()

    request = CoordinationRequest(
        patient_id="PATIENT-001",
        trial_id="SYN-TR-001",
        source_agent=AgentSource.AGENT3,
    )

    with pytest.raises(PermissionError):
        manager.start_coordination(request)

    assert manager.task_manager.get_patient_tasks("PATIENT-001") == []


def test_rejected_request_cannot_start_coordination():
    manager = Agent4WorkflowManager()

    request = CoordinationRequest(
        patient_id="PATIENT-001",
        trial_id="SYN-TR-001",
        source_agent=AgentSource.AGENT3,
        approval_status=ApprovalStatus.REJECTED,
    )

    with pytest.raises(PermissionError):
        manager.start_coordination(request)


def test_approved_request_creates_tasks_and_report():
    manager = Agent4WorkflowManager()

    report = manager.start_coordination(make_approved_request())

    assert len(report.tasks) == 1
    assert report.tasks[0].patient_id == "PATIENT-001"
    assert report.tasks[0].trial_id == "SYN-TR-001"
    assert report.tasks[0].title == "Collect patient medical documents"
    assert report.execution_status == "completed"


def test_approved_request_without_items_creates_empty_report():
    manager = Agent4WorkflowManager()

    request = make_approved_request()
    request.pending_items = []

    report = manager.start_coordination(request)

    assert report.tasks == []
    assert report.patient_id == "PATIENT-001"


def test_document_registration_appears_in_report():
    manager = Agent4WorkflowManager()

    manager.start_coordination(make_approved_request())

    document = DocumentRecord(
        document_id="DOC-001",
        patient_id="PATIENT-001",
        trial_id="SYN-TR-001",
        document_name="Previous medical report",
    )

    manager.register_document(document)

    report = manager.generate_report("PATIENT-001", "SYN-TR-001")

    assert len(report.documents) == 1
    assert report.documents[0].document_id == "DOC-001"


def test_appointment_and_reminder_appear_in_report():
    manager = Agent4WorkflowManager()

    manager.start_coordination(make_approved_request())

    appointment = AppointmentRecord(
        appointment_id="APT-001",
        patient_id="PATIENT-001",
        trial_id="SYN-TR-001",
        appointment_type="Screening visit",
    )
    manager.create_appointment(appointment)

    reminder = ReminderRecord(
        reminder_id="REM-001",
        patient_id="PATIENT-001",
        related_task_id=None,
        message="Please check your upcoming screening visit.",
        scheduled_at=datetime.now(timezone.utc) + timedelta(days=1),
    )
    manager.create_reminder(reminder)

    report = manager.generate_report("PATIENT-001", "SYN-TR-001")

    assert len(report.appointments) == 1
    assert len(report.reminders) == 1


def test_escalation_requires_matching_existing_task():
    manager = Agent4WorkflowManager()

    report = manager.start_coordination(make_approved_request())
    task_id = report.tasks[0].task_id

    escalation = EscalationRecord(
        escalation_id="ESC-001",
        task_id=task_id,
        patient_id="PATIENT-001",
        reason="Required document has not been received.",
        assigned_to="CRC-001",
    )

    created = manager.create_escalation(escalation)

    assert created.escalation_id == "ESC-001"

    mismatched = EscalationRecord(
        escalation_id="ESC-002",
        task_id=task_id,
        patient_id="PATIENT-999",
        reason="Patient mismatch test.",
        assigned_to="CRC-001",
    )

    with pytest.raises(ValueError, match="patient ID"):
        manager.create_escalation(mismatched)