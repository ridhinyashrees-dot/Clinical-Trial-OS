
import pytest
from datetime import datetime, timedelta, timezone

from src.agent4.reminder_manager import ReminderManager
from src.agent4.schemas import ReminderRecord, ReminderStatus


def create_reminder(scheduled_at=None):
    return ReminderRecord(
        reminder_id="REM-001",
        patient_id="PAT-001",
        message="Please contact the clinical trial coordinator.",
        scheduled_at=scheduled_at or (
            datetime.now(timezone.utc) + timedelta(days=1)
        ),
    )


def test_create_reminder():
    manager = ReminderManager()
    reminder = manager.create_reminder(create_reminder())

    assert reminder.reminder_id == "REM-001"


def test_duplicate_reminder_rejected():
    manager = ReminderManager()
    manager.create_reminder(create_reminder())

    with pytest.raises(ValueError):
        manager.create_reminder(create_reminder())


def test_get_reminder():
    manager = ReminderManager()
    manager.create_reminder(create_reminder())

    result = manager.get_reminder("REM-001")

    assert result.patient_id == "PAT-001"


def test_get_patient_reminders():
    manager = ReminderManager()
    manager.create_reminder(create_reminder())

    reminders = manager.get_patient_reminders("PAT-001")

    assert len(reminders) == 1


def test_update_reminder_status():
    manager = ReminderManager()
    manager.create_reminder(create_reminder())

    result = manager.update_status(
        "REM-001",
        ReminderStatus.SENT,
    )

    assert result.status == ReminderStatus.SENT


def test_cancel_reminder():
    manager = ReminderManager()
    manager.create_reminder(create_reminder())

    result = manager.cancel_reminder("REM-001")

    assert result.status == ReminderStatus.CANCELLED


def test_get_due_reminders():
    manager = ReminderManager()

    past_reminder = create_reminder(
        datetime.now(timezone.utc) - timedelta(minutes=5)
    )

    future_reminder = ReminderRecord(
        reminder_id="REM-002",
        patient_id="PAT-001",
        message="Future appointment reminder.",
        scheduled_at=datetime.now(timezone.utc) + timedelta(days=2),
    )

    manager.create_reminder(past_reminder)
    manager.create_reminder(future_reminder)

    due = manager.get_due_reminders()

    assert len(due) == 1
    assert due[0].reminder_id == "REM-001"


def test_sent_reminder_cannot_be_modified():
    manager = ReminderManager()
    manager.create_reminder(create_reminder())

    manager.update_status("REM-001", ReminderStatus.SENT)

    with pytest.raises(ValueError):
        manager.cancel_reminder("REM-001")
