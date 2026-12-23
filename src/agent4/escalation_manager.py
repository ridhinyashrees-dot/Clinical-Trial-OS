
from datetime import datetime, timezone

from src.agent4.schemas import (
    EscalationRecord,
    EscalationStatus,
)


class EscalationManager:
    """Manages administrative escalations for human review."""

    def __init__(self):
        self.escalations: dict[str, EscalationRecord] = {}

    @staticmethod
    def _now():
        return datetime.now(timezone.utc)

    def create_escalation(
        self,
        escalation: EscalationRecord,
    ) -> EscalationRecord:

        if escalation.escalation_id in self.escalations:
            raise ValueError(
                f"Escalation already exists: {escalation.escalation_id}"
            )

        self.escalations[escalation.escalation_id] = escalation
        return escalation

    def get_escalation(
        self,
        escalation_id: str,
    ) -> EscalationRecord:

        escalation = self.escalations.get(escalation_id)

        if escalation is None:
            raise KeyError(
                f"Escalation not found: {escalation_id}"
            )

        return escalation

    def get_patient_escalations(
        self,
        patient_id: str,
    ) -> list[EscalationRecord]:

        return [
            escalation
            for escalation in self.escalations.values()
            if escalation.patient_id == patient_id
        ]

    def get_open_escalations(self) -> list[EscalationRecord]:

        return [
            escalation
            for escalation in self.escalations.values()
            if escalation.status == EscalationStatus.OPEN
        ]

    def acknowledge_escalation(
        self,
        escalation_id: str,
    ) -> EscalationRecord:

        escalation = self.get_escalation(escalation_id)

        if escalation.status != EscalationStatus.OPEN:
            raise ValueError(
                "Only open escalations can be acknowledged."
            )

        escalation.status = EscalationStatus.ACKNOWLEDGED
        return escalation

    def resolve_escalation(
        self,
        escalation_id: str,
    ) -> EscalationRecord:

        escalation = self.get_escalation(escalation_id)

        if escalation.status == EscalationStatus.RESOLVED:
            raise ValueError("Escalation is already resolved.")

        escalation.status = EscalationStatus.RESOLVED
        escalation.resolved_at = self._now()

        return escalation
