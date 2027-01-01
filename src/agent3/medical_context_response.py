from __future__ import annotations
import re
import hashlib
import json


def medication_snapshot(context, patient_id):
    """Bind confirmation to the exact current, displayed medication records."""
    if not context or context.get("patient_id") != patient_id:
        return None
    rows = context.get("current_medications", [])
    if not rows or len(rows) > 20:
        return None
    if any(r.get("status") != "current" or not isinstance(r.get("medicine_name"), str) or not r["medicine_name"].strip() for r in rows):
        return None
    payload = json.dumps([patient_id, rows], sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest(), list(dict.fromkeys(r["medicine_name"].strip() for r in rows))


def requests_current_medications(text):
    query = text.casefold()
    return (any(x in query for x in ("saved", "medications page", "already entered", "in my records"))
            and any(x in query for x in ("medication", "medicine", "dosage", "frequency"))
            and not any(x in query for x in ("history", "all medications", "previous", "past", "report", "scan", "uploaded", "document")))


def answer_saved_medical_context(
    text: str,
    context: dict | None,
) -> str | None:

    if context is None:
        return None

    query = text.casefold()

    saved_data_requested = any(
        phrase in query
        for phrase in (
            "saved",
            "uploaded",
            "medications page",
            "medical records page",
            "scans & reports",
            "scans and reports",
            "in my profile",
            "in my records",
            "already entered",
        )
    )

    if not saved_data_requested:
        return None

    wants_medications = any(
        word in query
        for word in (
            "medication",
            "medicine",
            "dosage",
            "frequency",
            "prescription",
        )
    )

    wants_records = any(
        word in query
        for word in (
            "condition",
            "medical record",
            "diagnosis",
            "medical history",
            "disease",
            "allerg",
        )
    )

    wants_reports = any(
        word in query
        for word in (
            "report",
            "scan",
            "uploaded",
            "document",
        )
    )

    wants_profile = bool(re.search(r"\b(?:age|gender|profile)\b", query))

    if not any((
        wants_medications,
        wants_records,
        wants_reports,
        wants_profile,
    )):
        return None

    if wants_reports and re.search(r"\b(?:values?|contents?|inside|read|extract)\b", query):
        return "I can see saved report metadata, but I have not read the uploaded file contents and cannot provide test values from them."

    parts = [
        "Here is the information currently saved "
        "in your patient account."
    ]

    if wants_profile:
        profile = context.get("profile", {})

        age = profile.get("age")
        gender = profile.get("gender") or profile.get("sex")

        parts.append(
            "\nPatient profile:\n"
            f"- Age: {age if age is not None else 'Not recorded'}\n"
            f"- Gender: {gender or 'Not recorded'}"
        )

    if wants_records:
        records = context.get("medical_records", [])

        categories = set()
        if re.search(r"\b(?:conditions?|diagnos(?:is|es)|diseases?)\b", query):
            categories.add("condition")
        if "allerg" in query:
            categories.add("allergy")
        if categories and "medical history" not in query and "all medical records" not in query:
            records = [record for record in records if record.get("category") in categories]
        lines = ["\nSaved medical records:"]

        if not records:
            lines.append("No medical records are saved.")

        for record in records[:20]:
            lines.append(
                f"- {record.get('title') or 'Unnamed record'}"
                f" | Status: {record.get('status') or 'Unknown'}"
                f" | Verification: "
                f"{record.get('verification_status') or 'Unknown'}"
            )

        if len(records) > 20:
            lines.append("Showing the latest 20 records.")

        parts.append("\n".join(lines))

    if wants_medications:
        include_history = any(
            phrase in query
            for phrase in (
                "medication history",
                "all medications",
                "previous medications",
                "past medications",
            )
        )

        medications = context.get(
            "medications" if include_history
            else "current_medications",
            [],
        )

        lines = [
            "\nSaved medication history:"
            if include_history
            else "\nSaved current medications:"
        ]

        if not medications:
            lines.append(
                "No matching medication records are saved."
            )

        for medication in medications[:20]:
            lines.extend([
                f"- Medicine: "
                f"{medication.get('medicine_name') or 'Not recorded'}",

                f"  Dosage: "
                f"{medication.get('dosage') or 'Not recorded'}",

                f"  Frequency: "
                f"{medication.get('frequency') or 'Not recorded'}",

                f"  Route: "
                f"{medication.get('route') or 'Not recorded'}",

                f"  Status: "
                f"{medication.get('status') or 'Unknown'}",

                f"  Verification: "
                f"{medication.get('verification_status') or 'Unknown'}",
            ])

        if len(medications) > 20:
            lines.append("Showing the latest 20 matching records.")

        parts.append("\n".join(lines))

    if wants_reports:
        reports = context.get("personal_reports", [])

        lines = ["\nUploaded medical reports:"]

        if not reports:
            lines.append("No medical reports are uploaded.")

        for report in reports[:20]:
            lines.extend([
                f"- Report: "
                f"{report.get('report_name') or report.get('title') or 'Unnamed report'}",

                f"  Category: "
                f"{report.get('category') or 'Not recorded'}",

                f"  Report date: "
                f"{report.get('report_date') or 'Not recorded'}",

                f"  Verification: "
                f"{report.get('verification_status') or 'Unknown'}",
            ])

        if len(reports) > 20:
            lines.append("Showing the latest 20 reports.")

        lines.append(
            "I can identify uploaded reports, but I have "
            "not read their contents or verified their results."
        )

        parts.append("\n".join(lines))

    parts.append(
        "\nThis information comes from your saved records. "
        "It is not a clinical verification or treatment recommendation."
    )

    parts.append("These records are not automatically used for screening.")

    return "\n".join(parts)
