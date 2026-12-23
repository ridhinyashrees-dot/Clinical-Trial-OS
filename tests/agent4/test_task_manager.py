
import pytest

from src.agent4.task_manager import TaskManager
from src.agent4.schemas import (
    CoordinationRequest,
    CoordinationItem,
    TaskStatus,
)


def create_approved_request():
    return CoordinationRequest(
        patient_id="PAT-001",
        trial_id="SYN-TR-001",
        source_agent="crc",
        approval_status="approved",
        approved_by="CRC-001",
        pending_items=[
            CoordinationItem(
                item_id="ITEM-001",
                description="Collect missing medical document",
                source_agent="agent3",
                priority="high",
            )
        ],
    )


def test_task_creation_after_crc_approval():
    manager = TaskManager()
    request = create_approved_request()

    tasks = manager.create_tasks(request)

    assert len(tasks) == 1
    assert tasks[0].patient_id == "PAT-001"
    assert tasks[0].priority == "high"


def test_task_creation_without_approval_is_blocked():
    manager = TaskManager()

    request = CoordinationRequest(
        patient_id="PAT-001",
        source_agent="agent3",
    )

    with pytest.raises(PermissionError):
        manager.create_tasks(request)


def test_get_task():
    manager = TaskManager()
    tasks = manager.create_tasks(create_approved_request())

    result = manager.get_task(tasks[0].task_id)

    assert result.task_id == tasks[0].task_id


def test_get_patient_tasks():
    manager = TaskManager()
    manager.create_tasks(create_approved_request())

    tasks = manager.get_patient_tasks("PAT-001")

    assert len(tasks) == 1


def test_update_task_status():
    manager = TaskManager()
    tasks = manager.create_tasks(create_approved_request())

    updated = manager.update_status(
        tasks[0].task_id,
        TaskStatus.IN_PROGRESS,
    )

    assert updated.status == "in_progress"


def test_assign_task():
    manager = TaskManager()
    tasks = manager.create_tasks(create_approved_request())

    updated = manager.assign_task(
        tasks[0].task_id,
        "CRC-001",
    )

    assert updated.assigned_to == "CRC-001"
