
import pytest

from src.agent4.document_tracker import DocumentTracker
from src.agent4.schemas import DocumentRecord, DocumentStatus


def create_document():
    return DocumentRecord(
        document_id="DOC-001",
        patient_id="PAT-001",
        document_name="Medical Report",
    )


def test_register_document():
    tracker = DocumentTracker()
    document = tracker.register_document(create_document())

    assert document.document_id == "DOC-001"


def test_duplicate_document_is_rejected():
    tracker = DocumentTracker()
    tracker.register_document(create_document())

    with pytest.raises(ValueError):
        tracker.register_document(create_document())


def test_get_document():
    tracker = DocumentTracker()
    tracker.register_document(create_document())

    result = tracker.get_document("DOC-001")

    assert result.patient_id == "PAT-001"


def test_update_document_to_received():
    tracker = DocumentTracker()
    tracker.register_document(create_document())

    result = tracker.update_status(
        "DOC-001",
        DocumentStatus.RECEIVED,
    )

    assert result.status == "received"
    assert result.received_at is not None


def test_verification_requires_human_reviewer():
    tracker = DocumentTracker()
    tracker.register_document(create_document())

    with pytest.raises(PermissionError):
        tracker.update_status(
            "DOC-001",
            DocumentStatus.VERIFIED,
        )


def test_document_verification():
    tracker = DocumentTracker()
    tracker.register_document(create_document())

    result = tracker.update_status(
        "DOC-001",
        DocumentStatus.VERIFIED,
        verified_by="CRC-001",
    )

    assert result.status == "verified"
    assert result.verified_by == "CRC-001"
    assert result.verified_at is not None


def test_get_patient_documents():
    tracker = DocumentTracker()
    tracker.register_document(create_document())

    documents = tracker.get_patient_documents("PAT-001")

    assert len(documents) == 1


def test_get_missing_documents():
    tracker = DocumentTracker()
    tracker.register_document(create_document())

    documents = tracker.get_missing_documents("PAT-001")

    assert len(documents) == 1
