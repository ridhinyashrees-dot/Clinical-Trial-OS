
"""Persistent pre-screening request management for Agent 4.

API callers must authenticate users and validate trial access.
This manager never makes clinical eligibility decisions.
"""

from typing import Literal

from pydantic import BaseModel, Field


class RequestItem(BaseModel):
    kind: Literal["document", "medical_query"]
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=3, max_length=2000)


class PatientRequestManager:

    def __init__(self, store):
        self.store = store

    def create_drafts(self, application, admin_id, items):
        drafts = []

        for item in items:
            now = self.store.now()

            record = {
                "request_id": self.store.new_id("REQ"),
                "application_id": application["application_id"],
                "patient_id": application["patient_id"],
                "trial_id": application["trial_id"],
                "requested_by": admin_id,
                "kind": item.kind,
                "title": item.title,
                "description": item.description,
                "status": "draft",
                "response": None,
                "document_id": None,
                "created_at": now,
                "updated_at": now,
                "confirmed_at": None,
                "responded_at": None,
                "reviewed_at": None,
            }

            self.store.insert("patient_requests", record)
            record.pop("_id", None)
            drafts.append(record)

        return drafts

    def get_request(self, request_id):
        record = self.store.get(
            "patient_requests",
            "request_id",
            request_id,
        )

        if record is None:
            raise KeyError("Request not found.")

        return record

    def notify(self, recipient_id, request, title, message, event):
        notification_id = (
            f'{request["request_id"]}:{event}:{recipient_id}'
        )

        record = {
            "notification_id": notification_id,
            "recipient_user_id": recipient_id,
            "request_id": request["request_id"],
            "patient_id": request["patient_id"],
            "trial_id": request["trial_id"],
            "title": title,
            "message": message,
            "event": event,
            "is_read": False,
            "created_at": self.store.now(),
            "read_at": None,
        }

        # Idempotent notification creation.
        self.store.db.notifications.update_one(
            {"notification_id": notification_id},
            {"$setOnInsert": record},
            upsert=True,
        )

        return self.store.get(
            "notifications",
            "notification_id",
            notification_id,
        )

    def confirm(self, request_id, admin_id, patient_user_id):
        request = self.get_request(request_id)

        if request["requested_by"] != admin_id:
            raise PermissionError("Request ownership mismatch.")

        if request["status"] == "draft":
            now = self.store.now()

            request = self.store.update(
                "patient_requests",
                {
                    "request_id": request_id,
                    "requested_by": admin_id,
                    "status": "draft",
                },
                {
                    "status": "awaiting_response",
                    "confirmed_at": now,
                    "updated_at": now,
                },
            )

            if request is None:
                request = self.get_request(request_id)

        if request["status"] != "awaiting_response":
            raise ValueError("Request cannot be confirmed.")

        self.notify(
            patient_user_id,
            request,
            "Document requested"
            if request["kind"] == "document"
            else "Additional information required",
            request["description"],
            "request_confirmed",
        )

        return request

    def respond(
        self,
        request_id,
        patient_id,
        response=None,
        document_id=None,
    ):
        request = self.get_request(request_id)

        if request["patient_id"] != patient_id:
            raise PermissionError("Patient access denied.")

        if request["status"] == "response_received":
            # Retry notification delivery if necessary.
            self.notify(
                request["requested_by"],
                request,
                "Patient response received",
                request["title"],
                "response_received",
            )
            return request

        if request["status"] != "awaiting_response":
            raise ValueError("Request is not awaiting a response.")

        if request["kind"] == "document":
            if not document_id:
                raise ValueError("A document is required.")

            document = self.store.get(
                "documents",
                "document_id",
                document_id,
            )

            if (
                not document
                or document["patient_id"] != patient_id
                or document["trial_id"] != request["trial_id"]
                or document.get("status") not in {
                    "received",
                    "under_review",
                    "verified",
                }
            ):
                raise ValueError("Invalid document.")

        else:
            if not response or not response.strip():
                raise ValueError("A response is required.")

            if len(response) > 2000:
                raise ValueError("Response is too long.")

            if document_id:
                raise ValueError(
                    "Medical queries require a text response."
                )

        now = self.store.now()

        updated = self.store.update(
            "patient_requests",
            {
                "request_id": request_id,
                "patient_id": patient_id,
                "status": "awaiting_response",
            },
            {
                "response": response,
                "document_id": document_id,
                "status": "response_received",
                "responded_at": now,
                "updated_at": now,
            },
        )

        if updated is None:
            raise ValueError("Request status has changed.")

        self.notify(
            updated["requested_by"],
            updated,
            "Patient response received",
            updated["title"],
            "response_received",
        )

        return updated

    def review(self, request_id, admin_id):
        request = self.get_request(request_id)

        if request["requested_by"] != admin_id:
            raise PermissionError("Request ownership mismatch.")

        now = self.store.now()

        updated = self.store.update(
            "patient_requests",
            {
                "request_id": request_id,
                "requested_by": admin_id,
                "status": "response_received",
            },
            {
                "status": "reviewed",
                "reviewed_at": now,
                "reviewed_by": admin_id,
                "updated_at": now,
            },
        )

        if updated is None:
            raise ValueError("No pending response to review.")

        return updated

    def patient_requests(self, patient_id):
        return self.store.list(
            "patient_requests",
            {
                "patient_id": patient_id,
                "status": {
                    "$in": [
                        "awaiting_response",
                        "response_received",
                        "reviewed",
                    ]
                },
            },
        )

    def admin_requests(self, admin_id, authorized_trials):
        return self.store.list(
            "patient_requests",
            {
                "requested_by": admin_id,
                "trial_id": {"$in": authorized_trials},
            },
        )

    def notifications(self, user_id):
        records = self.store.list(
            "notifications",
            {"recipient_user_id": user_id},
        )

        return {
            "notifications": records,
            "unread_count": sum(
                not record["is_read"]
                for record in records
            ),
        }

    def mark_read(self, notification_id, user_id):
        result = self.store.update(
            "notifications",
            {
                "notification_id": notification_id,
                "recipient_user_id": user_id,
            },
            {
                "is_read": True,
                "read_at": self.store.now(),
            },
        )

        if result is None:
            raise KeyError("Notification not found.")

        return result
