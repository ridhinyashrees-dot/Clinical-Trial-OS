
import re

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
from agent2.manual_review import identify_manual_review_criteria


def _evaluate_sex(patient: PatientInfo, criterion) -> CriterionEvaluation:
    expected = (criterion.parameter or "").strip().casefold()
    supplied = (patient.sex or "").strip().casefold()
    aliases = {"f": "female", "woman": "female", "women": "female",
               "m": "male", "man": "male", "men": "male"}
    expected = aliases.get(expected, expected)
    supplied = aliases.get(supplied, supplied)
    if expected not in {"female", "male"}:
        status, reason = EvaluationStatus.UNKNOWN, "Sex criterion is ambiguous or unsupported."
    elif supplied not in {"female", "male"}:
        status, reason = EvaluationStatus.UNKNOWN, "Patient sex information is missing or unsupported."
    elif supplied == expected:
        status, reason = EvaluationStatus.MET, f"Recorded patient sex matches the {expected}-only criterion."
    else:
        status, reason = EvaluationStatus.NOT_MET, f"Recorded patient sex does not match the {expected}-only criterion."
    return CriterionEvaluation(
        criterion_id=criterion.criterion_id,
        description=criterion.description,
        status=status,
        reason=reason,
        patient_value=patient.sex,
        required_value=expected or None,
    )


def _evaluate_diagnosis(patient: PatientInfo, criterion) -> CriterionEvaluation:
    expected = " ".join(re.sub(r"[^a-z0-9]+", " ", (criterion.parameter or "").casefold()).split())
    supplied = " ".join(re.sub(r"[^a-z0-9]+", " ", (patient.diagnosis or "").casefold()).split())
    if not expected or not supplied:
        status, reason = EvaluationStatus.UNKNOWN, "Patient diagnosis or criterion diagnosis is missing."
    elif supplied == expected:
        status, reason = EvaluationStatus.MET, "Recorded patient diagnosis exactly matches the criterion."
    else:
        # PatientInfo.diagnosis is not an exhaustive disease history. A different
        # primary diagnosis cannot establish that the criterion disease is absent.
        status, reason = EvaluationStatus.UNKNOWN, "Recorded diagnosis differs; the available field cannot establish whether this condition is also present."
    return CriterionEvaluation(
        criterion_id=criterion.criterion_id,
        description=criterion.description,
        status=status,
        reason=reason,
        patient_value=patient.diagnosis,
        required_value=criterion.parameter,
    )


def evaluate_criterion(
    patient: PatientInfo,
    criterion
) -> CriterionEvaluation:

    if criterion.category == "age":
        return evaluate_age(
            patient.age,
            criterion
        )

    elif criterion.category == "sex":
        return _evaluate_sex(patient, criterion)

    elif criterion.category == "diagnosis":
        return _evaluate_diagnosis(patient, criterion)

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
        f"{result.description}: {result.reason}"
        for result in evaluations
        if result.status == EvaluationStatus.UNKNOWN
    ]
    manual_review_criteria = identify_manual_review_criteria(criteria, evaluations)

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
        manual_review_required=bool(manual_review_criteria),
        manual_review_criteria=manual_review_criteria,
        summary=summary,
    )
