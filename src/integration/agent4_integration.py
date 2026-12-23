
"""Controlled hand-off from Agent 3 to Agent 4.

Agent 3 provides the latest screening report.
A human/CRC supplies proposed administrative tasks.
Agent 4 starts only after an explicit approval action.

This is a prototype workflow gate, not authenticated CRC authorization.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import uuid4

from agent3.schemas import Agent3Reply

from src.agent4.schemas import (
    Agent4Report,
    AgentSource,
    ApprovalStatus,
    CoordinationItem,
    CoordinationRequest,
)
from src.agent4.workflow_manager import Agent4WorkflowManager


@dataclass(frozen=True)
class PreparedCoordination:
    """Return both the ID and request needed for later approval."""

    request_id: str
    request: CoordinationRequest


class Agent4IntegrationController:
    """Manage the Agent 3 -> CRC -> Agent 4 hand-off."""

    def __init__(self, workflow_manager=None):
        self.workflow_manager = (
            workflow_manager or Agent4WorkflowManager()
        )

        self._requests: dict[str, CoordinationRequest] = {}
        self._request_keys: dict[tuple[str, str], str] = {}
        self._started_requests: dict[str, Agent4Report] = {}

    def prepare_coordination(
        self,
        reply: Agent3Reply,
        trial_id: str,
        pending_items: list[CoordinationItem],
    ) -> PreparedCoordination:
        """Prepare a pending request without starting Agent 4."""

        if reply.report is None:
            raise ValueError(
                "Agent 3 must provide a screening report first."
            )

        report = reply.report

        if not report.patient_id:
            raise ValueError(
                "Patient ID is required for coordination."
            )

        selected_trial = next(
            (
                item
                for item in report.reports
                if item.trial_id == trial_id
            ),
            None,
        )

        if selected_trial is None:
            raise ValueError(
                "The selected trial does not belong to this Agent 3 report."
            )

        if not pending_items:
            raise ValueError(
                "At least one explicitly proposed coordination item is required."
            )

        key = (report.patient_id, trial_id)

        if key in self._request_keys:
            existing_id = self._request_keys[key]
            existing = self._requests[existing_id]

            if existing.approval_status != ApprovalStatus.REJECTED:
                raise ValueError(
                    "A coordination request already exists for this patient and trial."
                )

        request = CoordinationRequest(
            patient_id=report.patient_id,
            trial_id=trial_id,
            source_agent=AgentSource.AGENT3,
            approval_status=ApprovalStatus.PENDING_CRC_APPROVAL,
            pending_items=pending_items,
        )

        request_id = str(uuid4())

        self._requests[request_id] = request
        self._request_keys[key] = request_id

        return PreparedCoordination(
            request_id=request_id,
            request=request,
        )

    def approve_and_start(
        self,
        request_id: str,
        approved_by: str,
    ) -> Agent4Report:
        """Record prototype CRC approval and start Agent 4."""

        request = self._get_request(request_id)

        if request.approval_status != ApprovalStatus.PENDING_CRC_APPROVAL:
            raise ValueError(
                "Only pending coordination requests can be approved."
            )

        if not approved_by or not approved_by.strip():
            raise ValueError("CRC identity is required.")

        approved_request = CoordinationRequest(
            **{
                **request.model_dump(),
                "approval_status": ApprovalStatus.APPROVED,
                "approved_by": approved_by.strip(),
            }
        )

        result = self.workflow_manager.start_coordination(
            approved_request
        )

        self._requests[request_id] = approved_request
        self._started_requests[request_id] = result

        return result

    def reject(
        self,
        request_id: str,
    ) -> CoordinationRequest:
        """Reject a pending request without creating Agent 4 tasks."""

        request = self._get_request(request_id)

        if request.approval_status != ApprovalStatus.PENDING_CRC_APPROVAL:
            raise ValueError(
                "Only pending coordination requests can be rejected."
            )

        rejected_request = CoordinationRequest(
            **{
                **request.model_dump(),
                "approval_status": ApprovalStatus.REJECTED,
                "approved_by": None,
            }
        )

        self._requests[request_id] = rejected_request

        return rejected_request

    def get_request(
        self,
        request_id: str,
    ) -> CoordinationRequest:
        return self._get_request(request_id)

    def get_started_report(
        self,
        request_id: str,
    ) -> Agent4Report | None:
        return self._started_requests.get(request_id)

    def _get_request(
        self,
        request_id: str,
    ) -> CoordinationRequest:
        try:
            return self._requests[request_id]
        except KeyError:
            raise KeyError(
                f"Coordination request not found: {request_id}"
            ) from None
