
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


# -------------------------------
# ENUMS
# -------------------------------

class AgentSource(str, Enum):
    AGENT2 = "agent2"
    AGENT3 = "agent3"
    CRC = "crc"


class ApprovalStatus(str, Enum):
    PENDING_CRC_APPROVAL = "pending_crc_approval"
    APPROVED = "approved"
    REJECTED = "rejected"


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    WAITING = "waiting"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    OVERDUE = "overdue"


class TaskPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class DocumentStatus(str, Enum):
    NOT_REQUESTED = "not_requested"
    REQUESTED = "requested"
    RECEIVED = "received"
    UNDER_REVIEW = "under_review"
    VERIFIED = "verified"
    REJECTED = "rejected"


class AppointmentStatus(str, Enum):
    REQUESTED = "requested"
    SCHEDULED = "scheduled"
    RESCHEDULE_REQUESTED = "reschedule_requested"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ReminderStatus(str, Enum):
    SCHEDULED = "scheduled"
    SENT = "sent"
    CANCELLED = "cancelled"
    FAILED = "failed"


class EscalationStatus(str, Enum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


# -------------------------------
# COMMON BASE MODEL
# -------------------------------

class Agent4BaseModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        use_enum_values=True,
    )


# -------------------------------
# COORDINATION INPUT
# -------------------------------

class CoordinationItem(Agent4BaseModel):
    item_id: str = Field(min_length=1)
    description: str = Field(min_length=3)
    source_agent: AgentSource
    priority: TaskPriority = TaskPriority.MEDIUM


class CoordinationRequest(Agent4BaseModel):
    patient_id: str = Field(min_length=1)
    trial_id: Optional[str] = None

    source_agent: AgentSource
    approval_status: ApprovalStatus = ApprovalStatus.PENDING_CRC_APPROVAL
    approved_by: Optional[str] = None

    pending_items: list[CoordinationItem] = Field(default_factory=list)

    created_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def validate_approval(self):
        if self.approval_status == ApprovalStatus.APPROVED:
            if not self.approved_by:
                raise ValueError(
                    "CRC identity is required for approved coordination requests"
                )
        return self


# -------------------------------
# FOLLOW-UP TASK
# -------------------------------

class FollowUpTask(Agent4BaseModel):
    task_id: str = Field(min_length=1)
    patient_id: str = Field(min_length=1)
    trial_id: Optional[str] = None

    title: str = Field(min_length=3)
    description: str = ""

    priority: TaskPriority = TaskPriority.MEDIUM
    status: TaskStatus = TaskStatus.PENDING

    assigned_to: Optional[str] = None
    due_at: Optional[datetime] = None

    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


# -------------------------------
# DOCUMENT TRACKING
# -------------------------------

class DocumentRecord(Agent4BaseModel):
    document_id: str = Field(min_length=1)
    patient_id: str = Field(min_length=1)
    trial_id: Optional[str] = None

    document_name: str = Field(min_length=2)
    status: DocumentStatus = DocumentStatus.NOT_REQUESTED

    requested_at: Optional[datetime] = None
    received_at: Optional[datetime] = None

    verified_by: Optional[str] = None
    verified_at: Optional[datetime] = None

    @model_validator(mode="after")
    def validate_verification(self):
        if self.status == DocumentStatus.VERIFIED:
            if not self.verified_by or not self.verified_at:
                raise ValueError(
                    "Verified documents require verifier identity and timestamp"
                )
        return self


# -------------------------------
# APPOINTMENT MANAGEMENT
# -------------------------------

class AppointmentRecord(Agent4BaseModel):
    appointment_id: str = Field(min_length=1)
    patient_id: str = Field(min_length=1)
    trial_id: Optional[str] = None

    appointment_type: str = Field(min_length=2)
    scheduled_at: Optional[datetime] = None

    status: AppointmentStatus = AppointmentStatus.REQUESTED

    location: Optional[str] = None
    assigned_crc: Optional[str] = None

    @model_validator(mode="after")
    def validate_schedule(self):
        if self.status == AppointmentStatus.SCHEDULED:
            if self.scheduled_at is None:
                raise ValueError(
                    "Scheduled appointments require a scheduled date and time"
                )
        return self


# -------------------------------
# REMINDER MANAGEMENT
# -------------------------------

class ReminderRecord(Agent4BaseModel):
    reminder_id: str = Field(min_length=1)
    patient_id: str = Field(min_length=1)

    related_task_id: Optional[str] = None
    message: str = Field(min_length=3)

    scheduled_at: datetime
    status: ReminderStatus = ReminderStatus.SCHEDULED

    created_at: datetime = Field(default_factory=utc_now)


# -------------------------------
# ESCALATION MANAGEMENT
# -------------------------------

class EscalationRecord(Agent4BaseModel):
    escalation_id: str = Field(min_length=1)
    task_id: str = Field(min_length=1)
    patient_id: str = Field(min_length=1)

    reason: str = Field(min_length=3)
    assigned_to: str = Field(min_length=1)

    status: EscalationStatus = EscalationStatus.OPEN

    created_at: datetime = Field(default_factory=utc_now)
    resolved_at: Optional[datetime] = None


# -------------------------------
# AGENT 4 EXECUTION REPORT
# -------------------------------

class Agent4Report(Agent4BaseModel):
    patient_id: str = Field(min_length=1)
    trial_id: Optional[str] = None

    tasks: list[FollowUpTask] = Field(default_factory=list)
    documents: list[DocumentRecord] = Field(default_factory=list)
    appointments: list[AppointmentRecord] = Field(default_factory=list)
    reminders: list[ReminderRecord] = Field(default_factory=list)
    escalations: list[EscalationRecord] = Field(default_factory=list)

    execution_status: str = "completed"
    generated_at: datetime = Field(default_factory=utc_now)
