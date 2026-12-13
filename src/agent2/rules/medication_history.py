from typing import Optional
import re

from agent2.medication_reference import MedicationReferenceRepository, get_default_medication_reference_repository
from agent2.rules.drug_classes import (DRUG_CLASS_ALIASES, DRUG_CLASS_MAP,
                                       SUPPORTED_MEDICATION_NAMES, medication_matches_target)
from agent2.schemas import CriterionEvaluation, EvaluationStatus, MedicationMatchEvidence, TrialCriterion


def evaluate_medication_history(patient_medications: Optional[list[str]], criterion: TrialCriterion,
                                history_complete: Optional[bool] = None,
                                repository: Optional[MedicationReferenceRepository] = None) -> CriterionEvaluation:
    """Evaluate current medication data against exact local reference evidence."""
    base = dict(criterion_id=criterion.criterion_id, description=criterion.description)
    if criterion.category != "medication" or not criterion.parameter or not criterion.operator:
        return CriterionEvaluation(**base, status=EvaluationStatus.UNKNOWN,
            reason="Medication criterion needs a supported category, target, and operator.", manual_review_required=True)
    if re.search(r"\b(?:previous(?:ly)?|prior|past|historical|history of use|washout|discontinued|former(?:ly)?)\b",
                 criterion.description, flags=re.IGNORECASE):
        return CriterionEvaluation(**base, status=EvaluationStatus.UNKNOWN,
            reason="Previous exposure or washout requirements cannot be evaluated from a current medication list; manual review is required.",
            patient_value=", ".join(patient_medications or []), required_value=criterion.description,
            manual_review_required=True)
    if patient_medications is None:
        return CriterionEvaluation(**base, status=EvaluationStatus.UNKNOWN,
            reason="Patient medication history is missing.", manual_review_required=True)
    if criterion.operator not in {"contains", "not_contains"}:
        return CriterionEvaluation(**base, status=EvaluationStatus.UNKNOWN,
            reason=f"Unsupported medication operator: {criterion.operator}", manual_review_required=True)

    repository = repository or get_default_medication_reference_repository()
    target = criterion.parameter.strip()
    target_lookup = repository.lookup_medication(target, evidence_role="trial_criterion")
    comparisons = [(med, repository.compare_medications(med, target)) for med in patient_medications]
    matched = [(med, comp) for med, comp in comparisons if comp.status == "matched"]
    canonical_target = DRUG_CLASS_ALIASES.get(target.casefold(), target.casefold())
    class_terms = set(DRUG_CLASS_MAP.values())
    legacy_matches = [med for med in patient_medications
                      if medication_matches_target(med, target)
                      and med.strip().casefold() in SUPPORTED_MEDICATION_NAMES
                      and (target.casefold() in SUPPORTED_MEDICATION_NAMES or canonical_target in class_terms)]
    # Keep the prototype's pre-existing explicit mappings operational. They are
    # labeled separately below and are not presented as WHO/RxNorm verification.
    unresolved = any(comp.status == "unknown" for _, comp in comparisons)
    if matched:
        status = EvaluationStatus.MET if criterion.operator == "contains" else EvaluationStatus.NOT_MET
        reason, manual = "Exact medication identity is supported by verified WHO ATC reference evidence.", False
    elif target_lookup.status != "verified" or unresolved or legacy_matches:
        status, reason, manual = EvaluationStatus.UNKNOWN, (
            "Medication cannot be classified from exact, verified local references; the available match is unresolved or legacy-only and manual review is required."), True
    elif history_complete is True:
        status = EvaluationStatus.NOT_MET if criterion.operator == "contains" else EvaluationStatus.MET
        reason, manual = "Medication was not found in the verified, complete current medication list.", False
    else:
        status, reason, manual = EvaluationStatus.UNKNOWN, (
            "Medication was not found, but the current medication list is not confirmed complete."), True

    evidence = []
    for med, comp in comparisons:
        for item in comp.evidence:
            evidence.append(MedicationMatchEvidence(
                patient_medication=med, trial_medication_criterion=target,
                source_dataset=item.source_dataset, source_identifier=item.source_identifier,
                evidence_role=item.evidence_role, match_type=comp.match_type,
                verification_status=item.verification_status, source_url=item.source_url,
                matched_ingredient=item.matched_ingredient, atc_code=item.atc_code,
                atc_class=item.atc_class, provenance_method=item.provenance_method, rxcui=item.rxcui))
    for med in legacy_matches:
        evidence.append(MedicationMatchEvidence(patient_medication=med,
            trial_medication_criterion=target, source_dataset="existing explicit prototype mapping",
            source_identifier=med.strip().casefold(), evidence_role="legacy_compatibility_mapping",
            match_type="explicit_static_medication_or_class_mapping",
            verification_status="NOT_REFERENCE_VERIFIED"))
    if not evidence:
        evidence.extend(MedicationMatchEvidence(
            trial_medication_criterion=target,
            source_dataset=item.source_dataset, source_identifier=item.source_identifier,
            evidence_role=item.evidence_role, match_type=item.match_type,
            verification_status=item.verification_status, source_url=item.source_url,
            matched_ingredient=item.matched_ingredient, atc_code=item.atc_code,
            atc_class=item.atc_class, provenance_method=item.provenance_method, rxcui=item.rxcui)
            for item in target_lookup.evidence)
    if not evidence:
        evidence.append(MedicationMatchEvidence(trial_medication_criterion=target,
            source_dataset="local medication references", source_identifier="none",
            evidence_role="trial_criterion", match_type=target_lookup.match_type,
            verification_status=target_lookup.status.upper()))
    return CriterionEvaluation(**base, status=status, reason=reason,
        patient_value=", ".join(patient_medications), required_value=f"{criterion.operator} {target}",
        medication_match_evidence=evidence, manual_review_required=manual)
