"""Render a PipelineReport exactly as ``scripts/demo_pipeline.py`` prints it.

``demo_pipeline.py`` prints inside ``main()`` and cannot be imported, so this
module reproduces the same text. A test runs the real script and compares the
two outputs character for character.
"""

from __future__ import annotations

from integration.pipeline import PipelineReport


def render_pipeline_report(report: PipelineReport, max_trials: int = 10) -> str:
    out: list[str] = []

    def p(*args):
        out.append(" ".join(str(a) for a in args))

    p("\n========== PIPELINE RESULTS ==========")
    p("Patient ID:", report.patient_id)
    p("Disease:", report.requested_disease)
    p("Trials discovered:", len(report.reports))

    if report.excluded_by_discovery_filters:
        p("\nDiscovery exclusions:")
        for trial_id, reason in report.excluded_by_discovery_filters.items():
            p(f"- {trial_id}: {reason}")

    for index, trial in enumerate(report.reports[:max_trials], start=1):
        p(f"\n{'=' * 55}")
        p(f"TRIAL {index}: {trial.trial_id}")
        p("Title:", trial.trial_title)
        p("Disease:", trial.disease)
        p("Source:", trial.trial_source)
        p("Verification:", trial.verification_status)
        p("Source validation:", trial.source_validation_message)

        p("\nAgent 1 - Relevance")
        p("Score:", trial.relevance_score)
        for reason in trial.relevance_reasons:
            p("-", reason)

        p("\nAgent 2 - Screening")
        p("Status:", trial.screening_status.value)
        p("Summary:", trial.screening_summary)

        p("\nInclusion evaluations:")
        for item in trial.inclusion_evaluations:
            p(f"- [{item.status.value}] {item.description}")
            p("  Reason:", item.reason)

        p("\nExclusion evaluations:")
        for item in trial.exclusion_evaluations:
            p(f"- [{item.status.value}] {item.description}")
            p("  Reason:", item.reason)

        _medication_evaluations(p, trial.inclusion_evaluations + trial.exclusion_evaluations)

        p("\nMissing information:")
        if trial.missing_information:
            for item in trial.missing_information:
                p("-", item)
        else:
            p("None reported")

        p("Manual review required:", trial.manual_review_required)

        if trial.manual_review_requirements:
            p("Manual review criteria:")
            for item in trial.manual_review_requirements:
                p("-", item.description)

    p("\n======================================")
    p("IMPORTANT:")
    p(report.dataset_notice)
    p(report.prototype_notice)
    p("======================================")
    return "\n".join(out)


def _medication_evaluations(p, evaluations) -> None:
    medication_evaluations = [item for item in evaluations if item.medication_match_evidence]
    p("\nMedication-specific evaluations:")
    if not medication_evaluations:
        p("No medication-specific eligibility criteria were supplied for this trial.")
        p("Patient medications were not treated as eligibility restrictions by themselves.")
        return

    for item in medication_evaluations:
        p(f"- [{item.status.value}] {item.description}")
        p("  Match status:", item.status.value)
        p("  Reason:", item.reason)
        p("  Patient medication:", item.patient_value or "Not supplied")
        p("  Criterion:", item.required_value or item.description)
        p("  Manual review required:", item.manual_review_required)
        p("  Matching evidence:")
        for evidence in item.medication_match_evidence:
            detail = (
                f"{evidence.source_dataset} / {evidence.source_identifier}: "
                f"{evidence.match_type} ({evidence.verification_status})"
            )
            if evidence.matched_ingredient:
                detail += f", ingredient {evidence.matched_ingredient}"
            if evidence.atc_code:
                detail += f", ATC {evidence.atc_code}"
            if evidence.rxcui:
                detail += f", RxCUI {evidence.rxcui}"
            if evidence.source_url:
                detail += f", {evidence.source_url}"
            p("   -", detail)
