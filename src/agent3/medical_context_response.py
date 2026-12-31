"""Read-only responses grounded in saved patient information."""

from __future__ import annotations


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

    wants_profile = any(
        word in query
        for word in (
            "age",
            "gender",
            "profile",
        )
    )

    if not any((
        wants_medications,
        wants_records,
        wants_reports,
        wants_profile,
    )):
        return None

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

    parts.append(
        "Please confirm that these details are accurate and "
        "up to date before using them for preliminary trial screening."
    )

    return "\n".join(parts)