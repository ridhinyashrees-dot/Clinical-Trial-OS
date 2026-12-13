"""Read-only matching against the bundled WHO ATC and RxNorm candidate CSVs.

Only WHO records explicitly marked ``VERIFIED_PAGE_READ`` can establish an
ingredient match. RxNorm rows are retained as pending evidence and never
promoted to verified concepts.
"""

from __future__ import annotations

import csv
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


WHO_VERIFIED_STATUS = "VERIFIED_PAGE_READ"
RXNORM_PENDING_STATUS = "PENDING_LIVE_RXNORM_VERIFICATION"


class MedicationReferenceError(ValueError):
    """The local reference files are missing or do not match their schema."""


def _text_key(value: str | None) -> str:
    text = unicodedata.normalize("NFKC", value or "").casefold().strip()
    return " ".join(re.sub(r"[^\w]+", " ", text, flags=re.UNICODE).split())


def normalize_medication_name(value: str | None) -> str:
    """Normalize names while treating explicit combination separators as orderless."""
    text = unicodedata.normalize("NFKC", value or "").casefold().strip()
    parts = [
        _text_key(part)
        for part in re.split(r"\s*(?:;|,|\+|/|&)\s*|\s+and\s+", text)
        if _text_key(part)
    ]
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    return " + ".join(sorted(parts))


def _is_combination_name(value: str | None) -> bool:
    return bool(re.search(r"[,;+/&]|\s+and\s+", value or "", flags=re.IGNORECASE))


def _read_csv(path: Path, required: set[str]) -> list[dict[str, str]]:
    if not path.is_file():
        raise MedicationReferenceError(f"Medication reference file is missing: {path}")
    try:
        with path.open("r", newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                raise MedicationReferenceError(f"Medication reference CSV has no header: {path}")
            missing = required - set(reader.fieldnames)
            if missing:
                raise MedicationReferenceError(
                    f"Medication reference CSV {path.name} is missing columns: {sorted(missing)}"
                )
            return [
                {key: (value or "").strip() for key, value in row.items() if key}
                for row in reader
            ]
    except OSError as exc:
        raise MedicationReferenceError(f"Could not read medication reference file {path}: {exc}") from exc


@dataclass(frozen=True)
class MedicationReferenceEvidence:
    source_dataset: str
    source_identifier: str
    evidence_role: str
    match_type: str
    verification_status: str
    source_url: str | None = None
    matched_ingredient: str | None = None
    atc_code: str | None = None
    atc_class: str | None = None
    provenance_method: str | None = None
    rxcui: str | None = None


@dataclass(frozen=True)
class MedicationLookup:
    status: str
    input_name: str
    identity_sets: tuple[tuple[str, ...], ...] = ()
    evidence: tuple[MedicationReferenceEvidence, ...] = ()
    records: tuple[dict[str, str], ...] = ()
    match_type: str = "no_reference"
    reason: str = "No exact medication reference was found."
    contains_combination: bool = False


@dataclass(frozen=True)
class MedicationComparison:
    status: str  # matched, confirmed_nonmatch, or unknown
    match_type: str
    matched_ingredient: str | None
    evidence: tuple[MedicationReferenceEvidence, ...]
    reason: str


class MedicationReferenceRepository:
    """In-memory read-only index over the supplied local reference files."""

    def __init__(
        self,
        rxnorm_candidates: list[dict[str, str]],
        atc_records: list[dict[str, str]],
        atc_classes: list[dict[str, str]],
        atc_provenance: list[dict[str, str]],
    ):
        self.rxnorm_candidates = rxnorm_candidates
        self.atc_records = atc_records
        self.atc_classes = atc_classes
        self.atc_provenance = {
            row["source_record_id"]: row for row in atc_provenance
        }
        self._who_name_index: dict[str, dict[str, tuple[dict[str, str], str]]] = {}
        self._rx_name_index: dict[str, list[dict[str, str]]] = {}
        self._class_index: dict[str, list[dict[str, str]]] = {}

        for row in atc_records:
            if row.get("verification_status") != WHO_VERIFIED_STATUS:
                continue
            fields = (
                ("generic_name", "exact_generic"),
                ("medicine_name", "exact_medicine_name"),
                ("brand_name", "verified_brand"),
                ("synonym", "verified_synonym"),
            )
            for field, match_type in fields:
                key = normalize_medication_name(row.get(field))
                if not key:
                    continue
                indexed = self._who_name_index.setdefault(key, {})
                existing = indexed.get(row["source_record_id"])
                if existing is None or self._match_priority(match_type) < self._match_priority(existing[1]):
                    indexed[row["source_record_id"]] = (row, match_type)

        for row in rxnorm_candidates:
            if row.get("verification_status") != RXNORM_PENDING_STATUS:
                continue
            for field in ("drug_name", "ingredient_name"):
                key = normalize_medication_name(row.get(field))
                if key:
                    self._rx_name_index.setdefault(key, []).append(row)

        for row in atc_classes:
            for field in ("class_code", "class_name"):
                key = normalize_medication_name(row.get(field))
                if key:
                    self._class_index.setdefault(key, []).append(row)

    @staticmethod
    def _match_priority(match_type: str) -> int:
        return {
            "exact_generic": 0,
            "exact_medicine_name": 1,
            "exact_ingredient": 2,
            "verified_brand": 3,
            "verified_synonym": 4,
        }.get(match_type, 99)

    @classmethod
    def from_directory(cls, directory: str | Path) -> "MedicationReferenceRepository":
        root = Path(directory)
        who = root / "who_atc_data"
        rx_path = root / "rxnorm_100_combined_candidates (1).csv"
        return cls(
            rxnorm_candidates=_read_csv(rx_path, {
                "record_no", "source_dataset", "rxcui", "drug_name", "ingredient_name",
                "source_name", "source_url", "verification_status",
            }),
            atc_records=_read_csv(who / "atc_records.csv", {
                "source_record_id", "medicine_name", "generic_name", "brand_name",
                "active_ingredient", "synonym", "ATC_code", "source_url",
                "verification_status",
            }),
            atc_classes=_read_csv(who / "atc_classes.csv", {
                "class_code", "class_name", "source_url",
            }),
            atc_provenance=_read_csv(who / "atc_provenance.csv", {
                "source_record_id", "source_url", "method",
            }),
        )

    @classmethod
    def from_project_data(cls) -> "MedicationReferenceRepository":
        project_root = Path(__file__).resolve().parents[2]
        return cls.from_directory(project_root / "data" / "raw" / "medication_reference")

    def _who_evidence(
        self,
        row: dict[str, str],
        match_type: str,
        evidence_role: str,
    ) -> MedicationReferenceEvidence:
        provenance = self.atc_provenance.get(row.get("source_record_id", ""), {})
        return MedicationReferenceEvidence(
            source_dataset=row.get("source_name") or "WHO_ATC",
            source_identifier=row.get("source_record_id", ""),
            evidence_role=evidence_role,
            match_type=match_type,
            verification_status=row.get("verification_status", "NOT_PROVIDED"),
            source_url=row.get("source_url") or None,
            # active_ingredient is locally derived from combination names, not a WHO field.
            matched_ingredient=None,
            atc_code=row.get("ATC_code") or None,
            atc_class=(row.get("ATC_code", "")[:5] or None),
            provenance_method=provenance.get("method") or None,
        )

    def _rx_evidence(
        self,
        row: dict[str, str],
        evidence_role: str,
    ) -> MedicationReferenceEvidence:
        return MedicationReferenceEvidence(
            source_dataset=row.get("source_dataset") or "RxNorm candidate ingredient list",
            source_identifier=f"record_no:{row.get('record_no', '')}",
            evidence_role=evidence_role,
            match_type="unverified_candidate",
            verification_status=row.get("verification_status", RXNORM_PENDING_STATUS),
            source_url=row.get("source_url") or None,
            matched_ingredient=row.get("ingredient_name") or None,
            # The source file has no RxCUI values; never fabricate one.
            rxcui=row.get("rxcui") or None,
        )

    def lookup_medication(
        self,
        name: str,
        *,
        evidence_role: str = "medication_name",
    ) -> MedicationLookup:
        key = normalize_medication_name(name)
        if not key:
            return MedicationLookup("unknown", name, reason="Medication name is empty.")

        who_hits = self._who_name_index.get(key, {})
        if who_hits:
            ordered = sorted(who_hits.values(), key=lambda item: item[0].get("source_record_id", ""))
            records = tuple(row for row, _ in ordered)
            identities = tuple(sorted({
                (normalize_medication_name(row.get("generic_name") or row.get("medicine_name")),)
                for row in records
            }))
            derived_descriptions = {
                normalize_medication_name(row.get("active_ingredient"))
                for row in records if row.get("active_ingredient")
            }
            if len(identities) > 1 or len(derived_descriptions) > 1:
                return MedicationLookup(
                    "ambiguous", name, identities,
                    tuple(self._who_evidence(row, match_type, evidence_role) for row, match_type in ordered),
                    records, "ambiguous_reference_name",
                    "The name resolves to conflicting reference descriptions; ingredient identity is not established.",
                    any(_is_combination_name(row.get("generic_name") or row.get("medicine_name"))
                        for row in records),
                )
            primary_type = ordered[0][1]
            return MedicationLookup(
                "verified", name, identities,
                tuple(self._who_evidence(row, match_type, evidence_role) for row, match_type in ordered),
                records, primary_type,
                "Exact WHO ATC medicine-name match marked VERIFIED_PAGE_READ; no derived ingredient interpretation is asserted.",
                any(_is_combination_name(row.get("generic_name") or row.get("medicine_name"))
                    for row in records),
            )

        rx_hits = self._rx_name_index.get(key, [])
        if rx_hits:
            return MedicationLookup(
                "pending", name,
                evidence=tuple(self._rx_evidence(row, evidence_role) for row in rx_hits),
                match_type="unverified_rxnorm_candidate",
                reason="The name appears only in RxNorm candidate data pending live verification.",
            )

        query_words = set(key.replace(" + ", " ").split())
        partial_records = []
        if len(query_words) > 0 and all(len(word) >= 4 for word in query_words):
            for indexed_key, indexed in self._who_name_index.items():
                indexed_words = set(indexed_key.replace(" + ", " ").split())
                if query_words < indexed_words or indexed_words < query_words:
                    partial_records.extend(indexed.values())
        partial_ids = {}
        for row, match_type in partial_records:
            partial_ids[row["source_record_id"]] = (row, match_type)
        if partial_ids:
            evidence = tuple(
                self._who_evidence(row, "partial_candidate", evidence_role)
                for row, _ in sorted(partial_ids.values(), key=lambda item: item[0].get("source_record_id", ""))
            )
            return MedicationLookup(
                "partial", name, evidence=evidence, match_type="partial_candidate",
                reason="Only a partial token match was found; text similarity does not establish medication identity.",
            )

        return MedicationLookup("unknown", name)

    def lookup_atc_class(self, name_or_code: str) -> list[dict[str, str]]:
        return list(self._class_index.get(normalize_medication_name(name_or_code), []))

    def compare_medications(
        self,
        patient_medication: str,
        trial_medication: str,
    ) -> MedicationComparison:
        patient_lookup = self.lookup_medication(patient_medication, evidence_role="patient_medication")
        trial_classes = self.lookup_atc_class(trial_medication)
        trial_lookup = self.lookup_medication(trial_medication, evidence_role="trial_criterion")
        evidence = list(patient_lookup.evidence) + list(trial_lookup.evidence)

        if patient_lookup.status == "verified" and trial_classes:
            matching_rows = [
                row for row in patient_lookup.records
                if any(row.get("ATC_code", "").startswith(cls["class_code"]) for cls in trial_classes)
            ]
            evidence.extend(
                MedicationReferenceEvidence(
                    source_dataset="WHO_ATC",
                    source_identifier=row["class_code"],
                    evidence_role="trial_criterion_atc_class",
                    match_type="atc_class",
                    verification_status="NOT_PROVIDED_BY_CLASS_FILE",
                    source_url=row.get("source_url") or None,
                    atc_code=row["class_code"],
                    atc_class=row.get("class_name") or None,
                )
                for row in trial_classes
            )
            if matching_rows:
                return MedicationComparison(
                    "matched", "atc_class",
                    None,
                    tuple(evidence),
                    "The patient's verified WHO ATC record belongs to the explicitly requested ATC class.",
                )
            return MedicationComparison(
                "confirmed_nonmatch", "verified_atc_class_nonmatch", None,
                tuple(evidence),
                "The patient's verified WHO ATC records do not belong to the requested ATC class.",
            )

        if patient_lookup.status == "verified" and trial_lookup.status == "verified":
            patient_identities = set(patient_lookup.identity_sets)
            trial_identities = set(trial_lookup.identity_sets)
            if patient_identities & trial_identities:
                if patient_lookup.match_type in {"verified_synonym", "verified_brand"} or trial_lookup.match_type in {"verified_synonym", "verified_brand"}:
                    match_type = "verified_synonym"
                elif patient_lookup.contains_combination or trial_lookup.contains_combination:
                    match_type = "exact_combination_name"
                else:
                    match_type = "exact_generic"
                return MedicationComparison(
                    "matched", match_type, None, tuple(evidence),
                    f"Exact verified medicine-name match ({match_type}); no ingredient composition is inferred.",
                )

            if patient_lookup.contains_combination or trial_lookup.contains_combination:
                return MedicationComparison(
                    "unknown", "derived_combination_ingredient_unverified", None,
                    tuple(evidence),
                    "The medicine name is a combination; ingredient membership is not inferred from the derived active_ingredient field.",
                )
            return MedicationComparison(
                "confirmed_nonmatch", "verified_distinct_ingredients", None,
                tuple(evidence),
                "Both names resolve to verified WHO records with distinct ingredient sets.",
            )

        return MedicationComparison(
            "unknown",
            "unverified_or_ambiguous",
            None,
            tuple(evidence),
            "At least one medication name lacks an exact, unambiguous verified reference match.",
        )


@lru_cache(maxsize=1)
def get_default_medication_reference_repository() -> MedicationReferenceRepository:
    """Load the bundled read-only medication reference files once per process."""
    return MedicationReferenceRepository.from_project_data()
