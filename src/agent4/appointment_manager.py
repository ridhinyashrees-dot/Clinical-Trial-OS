
from datetime import datetime, timezone

from src.agent4.schemas import (
    AppointmentRecord,
    AppointmentStatus,
)


class AppointmentManager:
    """Manages administrative patient appointment coordination."""

    def __init__(self):
        self.appointments: dict[str, AppointmentRecord] = {}

    @staticmethod
    def _now():
        return datetime.now(timezone.utc)

    def create_appointment(
        self,
        appointment: AppointmentRecord,
    ) -> AppointmentRecord:
        if appointment.appointment_id in self.appointments:
            raise ValueError(
                f"Appointment already exists: {appointment.appointment_id}"
            )

        self.appointments[appointment.appointment_id] = appointment
        return appointment

    def get_appointment(
        self,
        appointment_id: str,
    ) -> AppointmentRecord:
        appointment = self.appointments.get(appointment_id)

        if appointment is None:
            raise KeyError(
                f"Appointment not found: {appointment_id}"
            )

        return appointment

    def get_patient_appointments(
        self,
        patient_id: str,
    ) -> list[AppointmentRecord]:
        return [
            appointment
            for appointment in self.appointments.values()
            if appointment.patient_id == patient_id
        ]

    def schedule_appointment(
        self,
        appointment_id: str,
        scheduled_at: datetime,
        assigned_crc: str,
        location: str | None = None,
    ) -> AppointmentRecord:

        if scheduled_at.tzinfo is None or scheduled_at.utcoffset() is None:
            raise ValueError("Appointment time must include a timezone.")

        if scheduled_at <= self._now():
            raise ValueError("Appointment must be scheduled in the future.")

        if not assigned_crc.strip():
            raise ValueError("Assigned CRC cannot be empty.")

        appointment = self.get_appointment(appointment_id)

        if appointment.status in (
            AppointmentStatus.COMPLETED,
            AppointmentStatus.CANCELLED,
        ):
            raise ValueError("Cannot schedule a completed or cancelled appointment.")

        appointment.scheduled_at = scheduled_at
        appointment.assigned_crc = assigned_crc.strip()
        appointment.location = location
        appointment.status = AppointmentStatus.SCHEDULED

        return appointment

    def request_reschedule(
        self,
        appointment_id: str,
    ) -> AppointmentRecord:

        appointment = self.get_appointment(appointment_id)

        if appointment.status in (
            AppointmentStatus.COMPLETED,
            AppointmentStatus.CANCELLED,
        ):
            raise ValueError("This appointment cannot be rescheduled.")

        appointment.status = AppointmentStatus.RESCHEDULE_REQUESTED
        return appointment

    def cancel_appointment(
        self,
        appointment_id: str,
    ) -> AppointmentRecord:

        appointment = self.get_appointment(appointment_id)

        if appointment.status == AppointmentStatus.COMPLETED:
            raise ValueError("Completed appointments cannot be cancelled.")

        appointment.status = AppointmentStatus.CANCELLED
        return appointment

    def complete_appointment(
        self,
        appointment_id: str,
    ) -> AppointmentRecord:

        appointment = self.get_appointment(appointment_id)

        if appointment.status != AppointmentStatus.SCHEDULED:
            raise ValueError("Only scheduled appointments can be completed.")

        appointment.status = AppointmentStatus.COMPLETED
        return appointment
