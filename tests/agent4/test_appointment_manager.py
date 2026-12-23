
import pytest
from datetime import datetime, timedelta, timezone

from src.agent4.appointment_manager import AppointmentManager
from src.agent4.schemas import (
    AppointmentRecord,
    AppointmentStatus,
)


def create_appointment():
    return AppointmentRecord(
        appointment_id="APT-001",
        patient_id="PAT-001",
        appointment_type="Screening consultation",
    )


def test_create_appointment():
    manager = AppointmentManager()
    appointment = manager.create_appointment(create_appointment())

    assert appointment.appointment_id == "APT-001"


def test_duplicate_appointment_rejected():
    manager = AppointmentManager()
    manager.create_appointment(create_appointment())

    with pytest.raises(ValueError):
        manager.create_appointment(create_appointment())


def test_get_appointment():
    manager = AppointmentManager()
    manager.create_appointment(create_appointment())

    result = manager.get_appointment("APT-001")

    assert result.patient_id == "PAT-001"


def test_schedule_appointment():
    manager = AppointmentManager()
    manager.create_appointment(create_appointment())

    result = manager.schedule_appointment(
        "APT-001",
        datetime.now(timezone.utc) + timedelta(days=2),
        "CRC-001",
        "Clinical Trial Centre",
    )

    assert result.status == AppointmentStatus.SCHEDULED
    assert result.assigned_crc == "CRC-001"


def test_schedule_rejects_past_date():
    manager = AppointmentManager()
    manager.create_appointment(create_appointment())

    with pytest.raises(ValueError):
        manager.schedule_appointment(
            "APT-001",
            datetime.now(timezone.utc) - timedelta(days=1),
            "CRC-001",
        )


def test_request_reschedule():
    manager = AppointmentManager()
    manager.create_appointment(create_appointment())

    result = manager.request_reschedule("APT-001")

    assert result.status == AppointmentStatus.RESCHEDULE_REQUESTED


def test_cancel_appointment():
    manager = AppointmentManager()
    manager.create_appointment(create_appointment())

    result = manager.cancel_appointment("APT-001")

    assert result.status == AppointmentStatus.CANCELLED


def test_complete_appointment():
    manager = AppointmentManager()
    manager.create_appointment(create_appointment())

    manager.schedule_appointment(
        "APT-001",
        datetime.now(timezone.utc) + timedelta(days=2),
        "CRC-001",
    )

    result = manager.complete_appointment("APT-001")

    assert result.status == AppointmentStatus.COMPLETED


def test_get_patient_appointments():
    manager = AppointmentManager()
    manager.create_appointment(create_appointment())

    appointments = manager.get_patient_appointments("PAT-001")

    assert len(appointments) == 1
