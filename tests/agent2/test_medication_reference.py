from agent2.medication_reference import (
    MedicationReferenceRepository,
    RXNORM_PENDING_STATUS,
)
from agent2.rules.medication_history import evaluate_medication_history
from agent2.schemas import EvaluationStatus, TrialCriterion
from agent2.criteria_parser import parse_trial_criteria
from agent2.report_formatter import format_screening_report
from agent2.schemas import PatientInfo
from agent2.screening import screen_patient


def repo():
    return MedicationReferenceRepository.from_project_data()


def criterion(target="salbutamol", operator="contains"):
    return TrialCriterion(criterion_id="MED1", description=f"{operator} {target}",
                          category="medication", parameter=target, operator=operator)


def test_exact_who_medication_match_includes_reference_evidence():
    result = evaluate_medication_history(["Salbutamol"], criterion(), True, repo())
    assert result.status is EvaluationStatus.MET
    assert result.medication_match_evidence
    assert any(item.source_dataset == "WHO_ATC" and item.source_url for item in result.medication_match_evidence)
    assert any(item.verification_status == "VERIFIED_PAGE_READ" for item in result.medication_match_evidence)
    assert all(item.matched_ingredient is None for item in result.medication_match_evidence
               if item.source_dataset == "WHO_ATC")


def test_rxnorm_candidate_remains_pending_and_unknown():
    reference = repo()
    pending = next(row for row in reference.rxnorm_candidates if row.get("drug_name", "").casefold() == "aspirin")
    result = evaluate_medication_history(["aspirin"], criterion(pending["drug_name"]), True, reference)
    assert result.status is EvaluationStatus.UNKNOWN
    assert any(item.verification_status == RXNORM_PENDING_STATUS and item.rxcui is None
               for item in result.medication_match_evidence)


def test_unknown_and_partial_name_do_not_establish_identity():
    reference = repo()
    assert reference.compare_medications("salbutamol inhaler", "salbutamol").status == "unknown"
    result = evaluate_medication_history(["unlisted medicine"], criterion(), True, reference)
    assert result.status is EvaluationStatus.UNKNOWN
    assert result.manual_review_required


def test_incomplete_history_cannot_establish_absence():
    result = evaluate_medication_history(["salbutamol"], criterion("formoterol"), False, repo())
    assert result.status is EvaluationStatus.UNKNOWN
    assert result.manual_review_required


def test_unverified_synonyms_are_not_invented():
    reference = repo()
    assert all(not row.get("synonym") and not row.get("brand_name") for row in reference.atc_records)
    assert reference.lookup_medication("invented brand alias").status == "unknown"


def test_derived_combination_ingredient_does_not_establish_verified_match():
    reference = repo()
    record = next(row for row in reference.atc_records
                  if row.get("active_ingredient") and ";" in row["active_ingredient"])
    ingredient = record["active_ingredient"].split(";")[0].strip()
    result = evaluate_medication_history([record["generic_name"]], criterion(ingredient), True, reference)
    assert result.status is EvaluationStatus.UNKNOWN
    assert result.manual_review_required
    assert all(item.matched_ingredient is None for item in result.medication_match_evidence
               if item.source_dataset == "WHO_ATC")


def test_combination_without_verified_ingredient_mapping_remains_unknown():
    reference = repo()
    combination = next(row["generic_name"] for row in reference.atc_records
                       if row.get("active_ingredient") and "formoterol; budesonide" in row["active_ingredient"])
    comparison = reference.compare_medications(combination, "salbutamol")
    assert comparison.status == "unknown"
    assert comparison.match_type == "derived_combination_ingredient_unverified"
    result = evaluate_medication_history([combination], criterion("salbutamol"), True, reference)
    assert result.status is EvaluationStatus.UNKNOWN
    assert result.manual_review_required


def test_exact_official_combination_name_matches_without_claiming_ingredient():
    reference = repo()
    combination = next(row["generic_name"] for row in reference.atc_records
                       if row.get("generic_name") and "formoterol and budesonide" in row["generic_name"])
    comparison = reference.compare_medications(combination, combination)
    assert comparison.status == "matched"
    assert comparison.match_type == "exact_combination_name"
    assert comparison.matched_ingredient is None
    assert all(item.matched_ingredient is None for item in comparison.evidence
               if item.source_dataset == "WHO_ATC")


def test_duplicate_verified_name_with_distinct_ingredient_sets_is_ambiguous():
    reference = MedicationReferenceRepository(
        rxnorm_candidates=[],
        atc_records=[
            {"source_record_id": "A", "medicine_name": "shared name", "generic_name": "shared name",
             "brand_name": "", "active_ingredient": "ingredient one", "synonym": "",
             "ATC_code": "A01", "source_url": "https://example.test/a", "source_name": "WHO_ATC",
             "verification_status": "VERIFIED_PAGE_READ"},
            {"source_record_id": "B", "medicine_name": "shared name", "generic_name": "shared name",
             "brand_name": "", "active_ingredient": "ingredient two", "synonym": "",
             "ATC_code": "B01", "source_url": "https://example.test/b", "source_name": "WHO_ATC",
             "verification_status": "VERIFIED_PAGE_READ"},
        ],
        atc_classes=[], atc_provenance=[],
    )
    assert reference.lookup_medication("shared name").status == "ambiguous"
    result = evaluate_medication_history(["shared name"], criterion("shared name"), True, reference)
    assert result.status is EvaluationStatus.UNKNOWN
    assert result.manual_review_required


def test_required_and_prohibited_current_medication_criteria():
    inclusion = parse_trial_criteria(["Must be taking salbutamol"], []).inclusion_criteria[0]
    exclusion = parse_trial_criteria([], ["Taking salbutamol"]).exclusion_criteria[0]
    required = evaluate_medication_history(["salbutamol"], inclusion, True, repo())
    prohibited = evaluate_medication_history(["salbutamol"], exclusion, True, repo())
    assert required.status is EvaluationStatus.MET
    assert prohibited.status is EvaluationStatus.MET
    screened = screen_patient(PatientInfo(medications=["salbutamol"], medication_history_complete=True),
                              [], ["Taking salbutamol"])
    assert screened.status.value == "ineligible"


def test_previous_exposure_and_washout_require_manual_review():
    for text in ("No previous use of salbutamol", "Washout of salbutamol for 30 days"):
        parsed = parse_trial_criteria([text], [])
        criterion = parsed.inclusion_criteria[0]
        assert criterion.category == "manual_review"
        direct = evaluate_medication_history(
            ["salbutamol"],
            TrialCriterion(criterion_id="M", description=text, category="medication",
                          parameter="salbutamol", operator="not_contains"),
            True, repo(),
        )
        assert direct.status is EvaluationStatus.UNKNOWN
        assert direct.manual_review_required


def test_screening_report_contains_medication_evidence_and_reason():
    result = screen_patient(PatientInfo(medications=["salbutamol"], medication_history_complete=True),
                           ["Must be taking salbutamol"], [])
    report = format_screening_report(result)
    item = report["criteria_met"][0]
    assert "verified WHO ATC" in item["reason"]
    assert any(e["verification_status"] == "VERIFIED_PAGE_READ"
               for e in item["medication_match_evidence"])
