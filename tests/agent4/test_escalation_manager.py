
import pytest

from src.agent4.escalation_manager import EscalationManager
from src.agent4.schemas import (
    EscalationRecord,
    EscalationStatus,
)


def create_escalation():
    return EscalationRecord(
        escalation_id="ESC-001",
        task_id="TASK-001",
        patient_id="PAT-001",
        reason="Patient document submission is delayed.",
        assigned_to="CRC-001",
    )


def test_create_escalation():
    manager = EscalationManager()

    result = manager.create_escalation(create_escalation())

    assert result.escalation_id == "ESC-001"
    assert result.status == EscalationStatus.OPEN


def test_duplicate_escalation_rejected():
    manager = EscalationManager()
    manager.create_escalation(create_escalation())

    with pytest.raises(ValueError):
        manager.create_escalation(create_escalation())


def test_get_escalation():
    manager = EscalationManager()
    manager.create_escalation(create_escalation())

    result = manager.get_escalation("ESC-001")

    assert result.patient_id == "PAT-001"


def test_get_patient_escalations():
    manager = EscalationManager()
    manager.create_escalation(create_escalation())

    results = manager.get_patient_escalations("PAT-001")

    assert len(results) == 1


def test_get_open_escalations():
    manager = EscalationManager()
    manager.create_escalation(create_escalation())

    results = manager.get_open_escalations()

    assert len(results) == 1


def test_acknowledge_escalation():
    manager = EscalationManager()
    manager.create_escalation(create_escalation())

    result = manager.acknowledge_escalation("ESC-001")

    assert result.status == EscalationStatus.ACKNOWLEDGED


def test_resolve_escalation():
    manager = EscalationManager()
    manager.create_escalation(create_escalation())

    result = manager.resolve_escalation("ESC-001")

    assert result.status == EscalationStatus.RESOLVED
    assert result.resolved_at is not None


def test_resolved_escalation_cannot_be_resolved_again():
    manager = EscalationManager()
    manager.create_escalation(create_escalation())

    manager.resolve_escalation("ESC-001")

    with pytest.raises(ValueError):
        manager.resolve_escalation("ESC-001")
