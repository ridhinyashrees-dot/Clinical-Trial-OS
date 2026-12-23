
from pathlib import Path
import sys

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from agent1.repository import TrialRepository
from agent2.schemas import PatientInfo
from integration.pipeline import discover_and_screen


def main():
    # Ensure consistent UTF-8 output on Windows and other platforms.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    print("\n======================================")

    # Load actual project CSV files
    trials_path = PROJECT_ROOT / "data/raw/indian_respiratory_trials_cleaned.csv"
    sites_path = PROJECT_ROOT / "data/raw/trial_sites_cleaned.csv"

    repo = TrialRepository.from_csv(trials_path, sites_path)

    print(f"\nTrials loaded : {len(repo.all_trials())}")
    print(f"Sites loaded  : {repo.report.sites_loaded}")
    print(f"Data issues   : {len(repo.report.issues)}")

    # Fictional patient input
    print("\n--- Enter Fictional Patient Details ---")

    patient_id = input("Patient ID [DEMO-001]: ").strip() or "DEMO-001"

    age = int(input("Age [30]: ").strip() or "30")

    sex = input("Sex (Male/Female/Unknown) [Female]: ").strip() or "Female"

    disease = input("Disease [Asthma]: ").strip() or "Asthma"

    medication_input = input("Medications (comma separated, optional): ").strip()
    medications = [
        item.strip()
        for item in medication_input.split(",")
        if item.strip()
    ]

    history_input = input(
        "Is medication history complete? (yes/no/unknown) [unknown]: "
    ).strip().lower() or "unknown"

    if history_input == "yes":
        history_complete = True
    elif history_input == "no":
        history_complete = False
    else:
        history_complete = None

    patient = PatientInfo(
        patient_id=patient_id,
        age=age,
        sex=sex,
        diagnosis=disease,
        medications=medications,
        medication_history_complete=history_complete,
    )

    # Run integrated Agent 1 + Agent 2 pipeline
    print("\nRunning Agent 1 and Agent 2...")
    print("--------------------------------------")

    report = discover_and_screen(
        repo=repo,
        patient=patient,
    )

    print("\n========== PIPELINE RESULTS ==========")
    print("Patient ID:", report.patient_id)
    print("Disease:", report.requested_disease)
    print("Trials discovered:", len(report.reports))

    if report.excluded_by_discovery_filters:
        print("\nDiscovery exclusions:")
        for trial_id, reason in report.excluded_by_discovery_filters.items():
            print(f"- {trial_id}: {reason}")

    # Display top 10 ranked trials
    for index, trial in enumerate(report.reports[:10], start=1):
        print(f"\n{'=' * 55}")
        print(f"TRIAL {index}: {trial.trial_id}")
        print("Title:", trial.trial_title)
        print("Disease:", trial.disease)
        print("Source:", trial.trial_source)
        print("Verification:", trial.verification_status)
        print("Source validation:", trial.source_validation_message)

        print("\nAgent 1 - Relevance")
        print("Score:", trial.relevance_score)
        for reason in trial.relevance_reasons:
            print("-", reason)

        print("\nAgent 2 - Screening")
        print("Status:", trial.screening_status.value)
        print("Summary:", trial.screening_summary)

        print("\nInclusion evaluations:")
        for item in trial.inclusion_evaluations:
            print(f"- [{item.status.value}] {item.description}")
            print("  Reason:", item.reason)

        print("\nExclusion evaluations:")
        for item in trial.exclusion_evaluations:
            print(f"- [{item.status.value}] {item.description}")
            print("  Reason:", item.reason)

        _print_medication_evaluations(
            trial.inclusion_evaluations + trial.exclusion_evaluations
        )

        print("\nMissing information:")
        if trial.missing_information:
            for item in trial.missing_information:
                print("-", item)
        else:
            print("None reported")

        print("Manual review required:", trial.manual_review_required)

        if trial.manual_review_requirements:
            print("Manual review criteria:")
            for item in trial.manual_review_requirements:
                print("-", item.description)

    print("\n======================================")
    print("IMPORTANT:")
    print(report.dataset_notice)
    print(report.prototype_notice)
    print("======================================")
    print("\nDemo completed.")


def _print_medication_evaluations(evaluations):
    medication_evaluations = [
        item for item in evaluations if item.medication_match_evidence
    ]
    print("\nMedication-specific evaluations:")
    if not medication_evaluations:
        print("No medication-specific eligibility criteria were supplied for this trial.")
        print("Patient medications were not treated as eligibility restrictions by themselves.")
        return

    for item in medication_evaluations:
        print(f"- [{item.status.value}] {item.description}")
        print("  Match status:", item.status.value)
        print("  Reason:", item.reason)
        print("  Patient medication:", item.patient_value or "Not supplied")
        print("  Criterion:", item.required_value or item.description)
        print("  Manual review required:", item.manual_review_required)
        print("  Matching evidence:")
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
            print("   -", detail)


if __name__ == "__main__":
    main()
