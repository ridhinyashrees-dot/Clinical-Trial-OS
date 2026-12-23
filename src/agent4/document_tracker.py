
from datetime import datetime, timezone

from src.agent4.schemas import (
    DocumentRecord,
    DocumentStatus,
)


class DocumentTracker:
    """Tracks patient documents and their review status."""

    def __init__(self):
        self.documents: dict[str, DocumentRecord] = {}

    @staticmethod
    def _now():
        return datetime.now(timezone.utc)

    def register_document(
        self,
        document: DocumentRecord,
    ) -> DocumentRecord:
        """Register a document for tracking."""

        if document.document_id in self.documents:
            raise ValueError(
                f"Document already exists: {document.document_id}"
            )

        self.documents[document.document_id] = document
        return document

    def get_document(
        self,
        document_id: str,
    ) -> DocumentRecord:
        """Retrieve a document by ID."""

        document = self.documents.get(document_id)

        if document is None:
            raise KeyError(
                f"Document not found: {document_id}"
            )

        return document

    def get_patient_documents(
        self,
        patient_id: str,
    ) -> list[DocumentRecord]:
        """Retrieve all documents belonging to a patient."""

        return [
            document
            for document in self.documents.values()
            if document.patient_id == patient_id
        ]

    def update_status(
        self,
        document_id: str,
        new_status: DocumentStatus,
        verified_by: str | None = None,
    ) -> DocumentRecord:
        """Update document status.

        Only an authorized human reviewer should verify a document.
        Agent 4 records the review result; it does not verify
        clinical correctness itself.
        """

        document = self.get_document(document_id)

        if document.status in (
            DocumentStatus.VERIFIED,
            DocumentStatus.REJECTED,
        ):
            raise ValueError(
                "A verified or rejected document cannot be modified."
            )

        if new_status == DocumentStatus.VERIFIED:
            if not verified_by or not verified_by.strip():
                raise PermissionError(
                    "Human reviewer identity is required for verification."
                )

            document.verified_by = verified_by.strip()
            document.verified_at = self._now()

        if new_status == DocumentStatus.REQUESTED:
            document.requested_at = self._now()

        if new_status == DocumentStatus.RECEIVED:
            document.received_at = self._now()

        document.status = new_status

        return document

    def get_pending_documents(
        self,
        patient_id: str,
    ) -> list[DocumentRecord]:
        """Return documents that are not yet verified."""

        return [
            document
            for document in self.get_patient_documents(patient_id)
            if document.status not in (
                DocumentStatus.VERIFIED,
                DocumentStatus.REJECTED,
            )
        ]

    def get_missing_documents(
        self,
        patient_id: str,
    ) -> list[DocumentRecord]:
        """Return documents that have not been received."""

        return [
            document
            for document in self.get_patient_documents(patient_id)
            if document.status in (
                DocumentStatus.NOT_REQUESTED,
                DocumentStatus.REQUESTED,
            )
        ]
