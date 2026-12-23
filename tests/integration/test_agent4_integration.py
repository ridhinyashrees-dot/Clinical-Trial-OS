
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from agent3.schemas import Agent3Reply
from integration.agent4_integration import (
    Agent4IntegrationController,
    PreparedCoordination,
)
from src.agent4.schemas import (
    Agent4Report,
    AgentSource,
    ApprovalStatus,
    CoordinationItem,
    TaskPriority,
)


def make_reply():
    """Create a minimal Agent 3 reply with one trial in its report."""

    report = Mock()
    report.patient_id = "PATIENT-001"
    report.reports = [
        Mock(trial_id="SYN-TR-001"),
    ]

    return Agent3Reply(
        message="Screening completed.",
        status="screened",
        language="english",
        report=report,
    )


def make_pending_items():
    return [
        CoordinationItem(
            item_id="ITEM-001",
            description="Request CRC review of the screening summary.",
            source_agent=AgentSource.AGENT3,
            priority=TaskPriority.MEDIUM,
        )
    ]


def make_controller():
    workflow_manager = Mock()
    workflow_manager.start_coordination.return_value = Agent4Report(
        patient_id="PATIENT-001",
        trial_id="SYN-TR-001",
        tasks=[],
        documents=[],
        appointments=[],
        reminders=[],
        escalations=[],
        execution_status="completed",
    )

    controller = Agent4IntegrationController(
        workflow_manager=workflow_manager
    )

    return controller, workflow_manager


def prepare(controller):
    return controller.prepare_coordination(
        reply=make_reply(),
        trial_id="SYN-TR-001",
        pending_items=make_pending_items(),
    )


def test_prepare_returns_request_id_and_pending_request():
    controller, workflow_manager = make_controller()

    prepared = prepare(controller)

    assert isinstance(prepared, PreparedCoordination)
    assert prepared.request_id
    assert prepared.request.approval_status == (
        ApprovalStatus.PENDING_CRC_APPROVAL
    )
    assert prepared.request.patient_id == "PATIENT-001"
    assert prepared.request.trial_id == "SYN-TR-001"

    workflow_manager.start_coordination.assert_not_called()


def test_prepare_rejects_reply_without_report():
    controller, _ = make_controller()

    reply = Agent3Reply(
        message="No report yet.",
        status="collecting",
        language="english",
        report=None,
    )

    with pytest.raises(ValueError, match="screening report"):
        controller.prepare_coordination(
            reply,
            "SYN-TR-001",
            make_pending_items(),
        )


def test_prepare_rejects_trial_not_in_report():
    controller, _ = make_controller()

    with pytest.raises(ValueError, match="does not belong"):
        controller.prepare_coordination(
            make_reply(),
            "SYN-TR-999",
            make_pending_items(),
        )


def test_prepare_rejects_empty_pending_items():
    controller, _ = make_controller()

    with pytest.raises(ValueError, match="At least one"):
        controller.prepare_coordination(
            make_reply(),
            "SYN-TR-001",
            [],
        )


def test_approval_starts_agent4_with_approved_request():
    controller, workflow_manager = make_controller()

    prepared = prepare(controller)

    result = controller.approve_and_start(
        prepared.request_id,
        approved_by="CRC-001",
    )

    assert result.patient_id == "PATIENT-001"
    workflow_manager.start_coordination.assert_called_once()

    approved_request = (
        workflow_manager.start_coordination.call_args.args[0]
    )

    assert approved_request.approval_status == ApprovalStatus.APPROVED
    assert approved_request.approved_by == "CRC-001"


def test_rejection_does_not_start_agent4():
    controller, workflow_manager = make_controller()

    prepared = prepare(controller)

    rejected = controller.reject(prepared.request_id)

    assert rejected.approval_status == ApprovalStatus.REJECTED
    workflow_manager.start_coordination.assert_not_called()


def test_duplicate_active_request_is_blocked():
    controller, _ = make_controller()

    prepare(controller)

    with pytest.raises(ValueError, match="already exists"):
        prepare(controller)


def test_empty_crc_identity_is_rejected():
    controller, workflow_manager = make_controller()

    prepared = prepare(controller)

    with pytest.raises(ValueError, match="CRC identity"):
        controller.approve_and_start(prepared.request_id, " ")

    workflow_manager.start_coordination.assert_not_called()


def test_rejected_request_cannot_be_approved():
    controller, workflow_manager = make_controller()

    prepared = prepare(controller)
    controller.reject(prepared.request_id)

    with pytest.raises(ValueError, match="Only pending"):
        controller.approve_and_start(
            prepared.request_id,
            approved_by="CRC-001",
        )

    workflow_manager.start_coordination.assert_not_called()


def test_approved_request_cannot_be_approved_twice():
    controller, workflow_manager = make_controller()

    prepared = prepare(controller)

    controller.approve_and_start(
        prepared.request_id,
        approved_by="CRC-001",
    )

    with pytest.raises(ValueError, match="Only pending"):
        controller.approve_and_start(
            prepared.request_id,
            approved_by="CRC-002",
        )

    workflow_manager.start_coordination.assert_called_once()


def test_unknown_request_id_is_rejected():
    controller, _ = make_controller()

    with pytest.raises(KeyError, match="Coordination request not found"):
        controller.get_request("UNKNOWN-REQUEST")


def test_started_report_can_be_retrieved():
    controller, _ = make_controller()

    prepared = prepare(controller)

    result = controller.approve_and_start(
        prepared.request_id,
        approved_by="CRC-001",
    )

    retrieved = controller.get_started_report(prepared.request_id)

    assert retrieved == result


def test_rejected_request_can_be_replaced():
    controller, _ = make_controller()

    first = prepare(controller)
    controller.reject(first.request_id)

    second = prepare(controller)

    assert second.request_id != first.request_id
    assert second.request.approval_status == (
        ApprovalStatus.PENDING_CRC_APPROVAL
    )
