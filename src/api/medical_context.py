"""Patient-scoped medical context retrieval.

Retrieves patient-reported medical information without
reading uploaded document contents or making clinical decisions.
"""

from __future__ import annotations

from typing import Any


def get_patient_medical_context(
    store,
    patient_id: str,
) -> dict[str, Any]:

    if not isinstance(patient_id, str) or not patient_id.strip():
        raise ValueError("A valid patient ID is required.")

    patient_id = patient_id.strip()

    patient = store.db["patients"].find_one(
        {"patient_id": patient_id},
        {
            "_id": 0,
            "patient_id": 1,
            "age": 1,
            "gender": 1,
            "sex": 1,
        },
    )

    if patient is None:
        raise ValueError("Patient not found.")

    medical_records = list(
        store.db["medical_records"]
        .find(
            {"patient_id": patient_id},
            {
                "_id": 0,
                "record_id": 1,
                "category": 1,
                "title": 1,
                "description": 1,
                "record_date": 1,
                "status": 1,
                "source": 1,
                "verification_status": 1,
                "updated_at": 1,
            },
        )
        .sort("created_at", -1)
    )

    medications = list(
        store.db["medications"]
        .find(
            {"patient_id": patient_id},
            {
                "_id": 0,
                "medication_id": 1,
                "medicine_name": 1,
                "dosage": 1,
                "frequency": 1,
                "route": 1,
                "start_date": 1,
                "end_date": 1,
                "reason": 1,
                "status": 1,
                "notes": 1,
                "source": 1,
                "verification_status": 1,
                "updated_at": 1,
            },
        )
        .sort("created_at", -1)
    )

    reports = list(
        store.db["personal_reports"]
        .find(
            {"patient_id": patient_id},
            {
                "_id": 0,
                "report_id": 1,
                "report_name": 1,
                "title": 1,
                "category": 1,
                "report_date": 1,
                "filename": 1,
                "file_name": 1,
                "source": 1,
                "verification_status": 1,
                "created_at": 1,
            },
        )
        .sort("created_at", -1)
    )

    current_medications = [
        medication
        for medication in medications
        if medication.get("status") == "current"
    ]

    return {
        "patient_id": patient_id,
        "profile": patient,
        "medical_records": medical_records,
        "medications": medications,
        "current_medications": current_medications,
        "personal_reports": reports,
        "summary": {
            "medical_record_count": len(medical_records),
            "medication_count": len(medications),
            "current_medication_count": len(
                current_medications
            ),
            "report_count": len(reports),
        },
        "safety": {
            "patient_reported_information": True,
            "clinical_verification_required": True,
            "report_contents_read": False,
            "automatic_eligibility_decision": False,
        },
    }