
from agent2.schemas import (
    PatientInfo,
    TrialCriteria,
    CriterionEvaluation,
    ScreeningResult,
    ScreeningStatus,
    EvaluationStatus,
)

from agent2.rules.age import evaluate_age
from agent2.rules.medication_history import evaluate_medication_history
from agent2.rules.lab_values import evaluate_lab_value


def evaluate_criterion(
    patient: PatientInfo,
    criterion
) -> CriterionEvaluation:

    if criterion.category == "age":
        return evaluate_age(
            patient.age,
            criterion
        )

    elif criterion.category == "medication":
        return evaluate_medication_history(
            patient.medications,
            criterion,
            patient.medication_history_complete
        )

    elif criterion.category == "lab":
        return evaluate_lab_value(
            patient.lab_values,
            criterion,
            patient.lab_units
        )

    return CriterionEvaluation(
        criterion_id=criterion.criterion_id,
        description=criterion.description,
        status=EvaluationStatus.UNKNOWN,
        reason=f"Unsupported criterion category: {criterion.category}",
    )



def evaluate_trial(
    patient: PatientInfo,
    criteria: TrialCriteria
) -> ScreeningResult:

    inclusion_results = [
        evaluate_criterion(patient, criterion)
        for criterion in criteria.inclusion_criteria
    ]

    exclusion_results = [
        evaluate_criterion(patient, criterion)
        for criterion in criteria.exclusion_criteria
    ]

    evaluations = inclusion_results + exclusion_results

    # A failed inclusion criterion makes the patient ineligible.
    if any(
        result.status == EvaluationStatus.NOT_MET
        for result in inclusion_results
    ):
        status = ScreeningStatus.INELIGIBLE

    # Meeting an exclusion criterion makes the patient ineligible.
    elif any(
        result.status == EvaluationStatus.MET
        for result in exclusion_results
    ):
        status = ScreeningStatus.INELIGIBLE

    # Unknown criteria require additional information or manual review.
    elif any(
        result.status == EvaluationStatus.UNKNOWN
        for result in evaluations
    ):
        status = ScreeningStatus.NEEDS_MORE_INFORMATION

    else:
        status = ScreeningStatus.ELIGIBLE

    missing_information = [
        result.description
        for result in evaluations
        if result.status == EvaluationStatus.UNKNOWN
    ]

    if status == ScreeningStatus.ELIGIBLE:
        summary = "Patient meets all evaluated trial criteria."

    elif status == ScreeningStatus.INELIGIBLE:
        summary = (
            "Patient does not meet at least one trial eligibility "
            "requirement or meets an exclusion criterion."
        )

    else:
        summary = (
            "More patient information or manual review is required "
            "to complete screening."
        )

    return ScreeningResult(
        patient_id=patient.patient_id,
        status=status,
        evaluations=evaluations,
        missing_information=missing_information,
        summary=summary,
    )
