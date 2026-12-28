
from agent2.schemas import PatientInfo
from agent2.screening import screen_patient
from agent3.memory import build_patient_info
from integration.criteria_mapper import map_trial_criteria
from integration.pipeline import _combined_report
from agent1.tools import (
    TrialIdInput,
    get_trial_details,
    validate_trial_source,
)


PENDING_STATUSES = (
    "application_submitted",
    "pending_crc_review",
    "information_required",
)


def save_screening_profile(store, state, patient_id):
    info = build_patient_info(state)

    data = info.model_dump(mode="json")
    data["patient_id"] = patient_id
    data["updated_at"] = store.now()
    data["source"] = "patient_confirmed_agent3"
    data["verification_status"] = "patient_reported"

    store.db.screening_profiles.update_one(
        {"patient_id": patient_id},
        {"$set": data},
        upsert=True
    )

    return data


def screen_application(store, repo, application):
    if application["status"] not in PENDING_STATUSES:
        return None

    patient_id = application["patient_id"]
    trial_id = application["trial_id"]

    stored = store.db.screening_profiles.find_one(
        {"patient_id": patient_id},
        {"_id": 0}
    )

    if not stored:
        return None

    info = PatientInfo.model_validate({
        key: value
        for key, value in stored.items()
        if key in PatientInfo.model_fields
    })

    if not info.diagnosis or info.age is None:
        return None

    details = get_trial_details(
        repo,
        TrialIdInput(trial_id=trial_id)
    )

    source = validate_trial_source(
        repo,
        TrialIdInput(trial_id=trial_id)
    )

    inclusion, exclusion = map_trial_criteria(
        details.trial
    )

    screening = screen_patient(
        patient=info,
        inclusion_texts=inclusion,
        exclusion_texts=exclusion
    )

    combined = _combined_report(
        details,
        source,
        None,
        [],
        screening
    )

    report = combined.model_dump(mode="json")

    report.update({
        "report_id": store.new_id("SCR"),
        "application_id": application["application_id"],
        "patient_id": patient_id,
        "created_at": store.now(),
        "source": "agent2",
        "input_verification": "patient_reported",
        "final_decision_required": True
    })

    result = store.db.applications.update_one(
        {
            "application_id": application["application_id"],
            "patient_id": patient_id,
            "trial_id": trial_id,
            "status": {"$in": list(PENDING_STATUSES)},
            "updated_at": application["updated_at"]
        },
        {
            "$set": {
                "screening_status": report["screening_status"],
                "screening_report": report,
                "screened_at": store.now(),
                "updated_at": store.now()
            }
        }
    )

    if result.modified_count != 1:
        return None

    return report


def rescreen_patient_applications(
    store,
    repo,
    patient_id
):
    applications = list(
        store.db.applications.find(
            {
                "patient_id": patient_id,
                "status": {"$in": list(PENDING_STATUSES)}
            },
            {"_id": 0}
        )
    )

    reports = []

    for application in applications:
        report = screen_application(
            store,
            repo,
            application
        )

        if report:
            reports.append(report)

    return reports
