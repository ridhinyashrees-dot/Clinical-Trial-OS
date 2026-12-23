
from uuid import uuid4
from datetime import datetime, timezone

from src.agent4.schemas import (
    CoordinationRequest,
    FollowUpTask,
    TaskStatus,
)


class TaskManager:
    """Manages administrative follow-up tasks for Agent 4."""

    def __init__(self):
        self.tasks: dict[str, FollowUpTask] = {}

    @staticmethod
    def _now():
        return datetime.now(timezone.utc)

    def create_tasks(
        self,
        request: CoordinationRequest,
    ) -> list[FollowUpTask]:
        """Create tasks only after CRC approval."""

        if request.approval_status != "approved":
            raise PermissionError(
                "CRC approval is required before creating tasks."
            )

        created_tasks = []

        for item in request.pending_items:
            task = FollowUpTask(
                task_id=f"TASK-{uuid4().hex[:8].upper()}",
                patient_id=request.patient_id,
                trial_id=request.trial_id,
                title=item.description,
                description=f"Requested by {item.source_agent}",
                priority=item.priority,
            )

            self.tasks[task.task_id] = task
            created_tasks.append(task)

        return created_tasks

    def get_task(self, task_id: str) -> FollowUpTask:
        """Retrieve a task using its ID."""

        task = self.tasks.get(task_id)

        if task is None:
            raise KeyError(f"Task not found: {task_id}")

        return task

    def get_patient_tasks(
        self,
        patient_id: str,
    ) -> list[FollowUpTask]:
        """Retrieve all tasks belonging to a patient."""

        return [
            task
            for task in self.tasks.values()
            if task.patient_id == patient_id
        ]

    def update_status(
        self,
        task_id: str,
        new_status: TaskStatus,
    ) -> FollowUpTask:
        """Update the status of an existing task."""

        task = self.get_task(task_id)

        if task.status in (TaskStatus.COMPLETED, TaskStatus.CANCELLED):
            raise ValueError(
                "Completed or cancelled tasks cannot be modified."
            )

        task.status = new_status
        task.updated_at = self._now()

        return task

    def assign_task(
        self,
        task_id: str,
        assigned_to: str,
    ) -> FollowUpTask:
        """Assign a task to a coordinator or CRC."""

        if not assigned_to.strip():
            raise ValueError("Assignee cannot be empty.")

        task = self.get_task(task_id)
        task.assigned_to = assigned_to.strip()
        task.updated_at = self._now()

        return task
