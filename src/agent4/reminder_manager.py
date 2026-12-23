
from datetime import datetime, timezone

from src.agent4.schemas import (
    ReminderRecord,
    ReminderStatus,
)


class ReminderManager:
    """Manages administrative patient reminders."""

    def __init__(self):
        self.reminders: dict[str, ReminderRecord] = {}

    @staticmethod
    def _now():
        return datetime.now(timezone.utc)

    def create_reminder(
        self,
        reminder: ReminderRecord,
    ) -> ReminderRecord:

        if reminder.reminder_id in self.reminders:
            raise ValueError(
                f"Reminder already exists: {reminder.reminder_id}"
            )

        if reminder.scheduled_at.tzinfo is None:
            raise ValueError("Reminder time must include a timezone.")

        self.reminders[reminder.reminder_id] = reminder
        return reminder

    def get_reminder(
        self,
        reminder_id: str,
    ) -> ReminderRecord:

        reminder = self.reminders.get(reminder_id)

        if reminder is None:
            raise KeyError(f"Reminder not found: {reminder_id}")

        return reminder

    def get_patient_reminders(
        self,
        patient_id: str,
    ) -> list[ReminderRecord]:

        return [
            reminder
            for reminder in self.reminders.values()
            if reminder.patient_id == patient_id
        ]

    def update_status(
        self,
        reminder_id: str,
        new_status: ReminderStatus,
    ) -> ReminderRecord:

        reminder = self.get_reminder(reminder_id)

        if reminder.status in (
            ReminderStatus.SENT,
            ReminderStatus.CANCELLED,
        ):
            raise ValueError(
                "Sent or cancelled reminders cannot be modified."
            )

        reminder.status = new_status
        return reminder

    def get_due_reminders(self) -> list[ReminderRecord]:
        """Return scheduled reminders whose time has arrived."""

        now = self._now()

        return [
            reminder
            for reminder in self.reminders.values()
            if reminder.status == ReminderStatus.SCHEDULED
            and reminder.scheduled_at <= now
        ]

    def cancel_reminder(
        self,
        reminder_id: str,
    ) -> ReminderRecord:

        return self.update_status(
            reminder_id,
            ReminderStatus.CANCELLED,
        )
