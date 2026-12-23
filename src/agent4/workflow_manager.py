
"""Coordinates Agent 4's administrative follow-up workflow."""

from src.agent4.schemas import (
    Agent4Report,
    AppointmentRecord,
    CoordinationRequest,
    DocumentRecord,
    EscalationRecord,
    ReminderRecord,
)
from src.agent4.task_manager import TaskManager
from src.agent4.document_tracker import DocumentTracker
from src.agent4.appointment_manager import AppointmentManager
from src.agent4.reminder_manager import ReminderManager
from src.agent4.escalation_manager import EscalationManager


class Agent4WorkflowManager:
    """Coordinates approved administrative follow-up activities.

    This manager does not make clinical eligibility decisions,
    verify medical documents, or independently authorize CRC actions.
    """

    def __init__(
        self,
        task_manager=None,
        document_tracker=None,
        appointment_manager=None,
        reminder_manager=None,
        escalation_manager=None,
    ):
        self.task_manager = task_manager or TaskManager()
        self.document_tracker = document_tracker or DocumentTracker()
        self.appointment_manager = appointment_manager or AppointmentManager()
        self.reminder_manager = reminder_manager or ReminderManager()
        self.escalation_manager = escalation_manager or EscalationManager()

    def start_coordination(
        self,
        request: CoordinationRequest,
    ) -> Agent4Report:
        """Start coordination only after CRC approval."""

        if request.approval_status != "approved":
            raise PermissionError(
                "CRC approval is required before Agent 4 can start coordination."
            )

        tasks = self.task_manager.create_tasks(request)

        return self.generate_report(
            patient_id=request.patient_id,
            trial_id=request.trial_id,
        )

    def register_document(
        self,
        document: DocumentRecord,
    ) -> DocumentRecord:
        return self.document_tracker.register_document(document)

    def create_appointment(
        self,
        appointment: AppointmentRecord,
    ) -> AppointmentRecord:
        return self.appointment_manager.create_appointment(appointment)

    def create_reminder(
        self,
        reminder: ReminderRecord,
    ) -> ReminderRecord:
        return self.reminder_manager.create_reminder(reminder)

    def create_escalation(
        self,
        escalation: EscalationRecord,
    ) -> EscalationRecord:
        """Create an escalation only for an existing matching task."""

        task = self.task_manager.get_task(escalation.task_id)

        if task.patient_id != escalation.patient_id:
            raise ValueError(
                "Escalation patient ID does not match the task patient ID."
            )

        if task.status in ("completed", "cancelled"):
            raise ValueError(
                "Cannot escalate a completed or cancelled task."
            )

        return self.escalation_manager.create_escalation(escalation)

    def generate_report(
        self,
        patient_id: str,
        trial_id: str | None = None,
    ) -> Agent4Report:
        """Generate a consolidated coordination report."""

        def matches_trial(record):
            return trial_id is None or record.trial_id == trial_id

        return Agent4Report(
            patient_id=patient_id,
            trial_id=trial_id,
            tasks=[
                item
                for item in self.task_manager.get_patient_tasks(patient_id)
                if matches_trial(item)
            ],
            documents=[
                item
                for item in self.document_tracker.get_patient_documents(patient_id)
                if matches_trial(item)
            ],
            appointments=[
                item
                for item in self.appointment_manager.get_patient_appointments(patient_id)
                if matches_trial(item)
            ],
            reminders=self.reminder_manager.get_patient_reminders(patient_id),
            escalations=self.escalation_manager.get_patient_escalations(patient_id),
            execution_status="completed",
        )
