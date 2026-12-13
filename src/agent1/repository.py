"""The only module that reads the CSV files. It never writes to them."""
from collections.abc import Callable
from pathlib import Path

import pandas as pd
from pydantic import ValidationError

from .age import derive_age_months
from .schemas import AgeUnitStatus, LoadIssue, LoadReport, Site, Trial

TRIAL_COLUMNS = {
    "trial_id", "public_title", "disease", "gender",
    "recruitment_status_india", "recruitment_status_global",
    "data_origin", "source_name", "data_quality_status",
}
SITE_COLUMNS = {
    "site_id", "trial_id", "site_name", "city", "state", "country",
    "site_recruitment_status", "data_origin",
}

# Strings that mean "no value". "Not Applicable" is deliberately not here.
_MISSING = {"", "not specified", "not available", "unknown",
            "not applicable (synthetic)", "not verified (synthetic)"}


class DatasetError(Exception):
    """A problem that stops the whole load."""

    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code


def _optional(value: str) -> str | None:
    value = value.strip()
    return None if value.lower() in _MISSING else value


def _read_csv(path: Path, required: set[str]) -> list[dict[str, str]]:
    if not path.is_file():
        raise DatasetError("FILE_NOT_FOUND", str(path))
    try:
        # keep_default_na=False stops pandas turning text such as "NA" into NaN
        frame = pd.read_csv(path, dtype=str, keep_default_na=False,
                            encoding="utf-8-sig")
    except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise DatasetError("UNREADABLE_FILE", f"{path.name}: {exc}") from exc
    if missing := required - set(frame.columns):
        raise DatasetError("MISSING_COLUMNS", f"{path.name}: {sorted(missing)}")
    if frame.empty:
        raise DatasetError("EMPTY_DATASET", path.name)
    return frame.fillna("").to_dict(orient="records")


def _deduplicate(rows: list[dict], key: str, file: str,
                 issues: list[LoadIssue]) -> tuple[list[dict], set[str]]:
    """Keep one copy of identical rows; set aside IDs whose rows disagree."""
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault(row[key].strip(), []).append(row)

    kept, conflicts = [], set()
    for record_id, group in groups.items():
        if all(row == group[0] for row in group):
            kept.append(group[0])
            if len(group) > 1:
                issues.append(LoadIssue(
                    severity="warning", code="DUPLICATE_ROW", file=file,
                    record_id=record_id, message=f"{len(group)} identical rows"))
        else:
            conflicts.add(record_id)
            issues.append(LoadIssue(
                severity="error", code="DUPLICATE_CONFLICT", file=file,
                record_id=record_id, message="rows disagree; all set aside"))
    return kept, conflicts


def _build_trial(row: dict[str, str]) -> Trial:
    age_min = _optional(row.get("age_min", ""))
    age_max = _optional(row.get("age_max", ""))
    inclusion = _optional(row.get("inclusion_criteria", ""))
    fields = {name: _optional(row.get(name, "")) for name in (
        "scientific_title", "study_type", "trial_type", "phase",
        "exclusion_criteria", "source_url")}

    # Validate the raw numbers first so the age derivation gets real integers
    def to_int(value: str | None) -> int | str | None:
        return int(value) if value and value.isdigit() else value

    low, high = to_int(age_min), to_int(age_max)
    min_months, max_months, status = derive_age_months(
        inclusion,
        low if isinstance(low, int) else None,
        high if isinstance(high, int) else None)

    return Trial(
        **fields,
        trial_id=row["trial_id"], public_title=row["public_title"],
        disease=row["disease"].strip(), gender=row["gender"].strip(),
        age_min=low, age_max=high,
        age_min_months=min_months, age_max_months=max_months,
        age_unit_status=status, inclusion_criteria=inclusion,
        recruitment_status_india=row["recruitment_status_india"].strip(),
        recruitment_status_global=row["recruitment_status_global"].strip(),
        recruitment_status_checked_date=_optional(row.get("recruitment_status_checked_date", "")),
        trial_registration_date=_optional(row.get("trial_registration_date", "")),
        data_origin=row["data_origin"], source_name=row["source_name"],
        last_verified=_optional(row.get("last_verified", "")),
        last_verified_raw=row.get("last_verified", ""),
        data_quality_status=row["data_quality_status"].strip(),
        raw=row,
    )


def _build_site(row: dict[str, str]) -> Site:
    data = {name: row.get(name, "") for name in Site.model_fields}
    for name in ("site_address", "district", "site_pi_name"):
        data[name] = _optional(row.get(name, ""))
    data["site_recruitment_status"] = row["site_recruitment_status"].strip()
    data["recruitment_status_checked_date"] = _optional(
        row.get("recruitment_status_checked_date", ""))
    data["country"] = row["country"].strip()
    return Site(**data)


def _validate(rows: list[dict], build: Callable, key: str, file: str,
              issues: list[LoadIssue]) -> list:
    """Build models; a bad row is reported and skipped, never repaired."""
    records = []
    for row in rows:
        try:
            records.append(build(row))
        except ValidationError as exc:
            detail = "; ".join(
                f"{'.'.join(map(str, e['loc'])) or 'record'}: {e['msg']}"
                for e in exc.errors())
            issues.append(LoadIssue(
                severity="error", code="INVALID_ROW", file=file,
                record_id=row[key] or "(blank id)", message=detail))
    return records


class TrialRepository:
    def __init__(self, trials: list[Trial], sites: list[Site],
                 report: LoadReport, conflicting_ids: set[str]):
        self._trials = {t.trial_id: t for t in trials}
        self._sites: dict[str, list[Site]] = {}
        for site in sites:
            self._sites.setdefault(site.trial_id, []).append(site)
        self.report = report
        self.conflicting_ids = frozenset(conflicting_ids)

    @classmethod
    def from_csv(cls, trials_path: str | Path,
                 sites_path: str | Path) -> "TrialRepository":
        trial_rows = _read_csv(Path(trials_path), TRIAL_COLUMNS)
        site_rows = _read_csv(Path(sites_path), SITE_COLUMNS)
        issues: list[LoadIssue] = []

        unique_trials, conflicts = _deduplicate(trial_rows, "trial_id", "trials", issues)
        trials = _validate(unique_trials, _build_trial, "trial_id", "trials", issues)
        unique_sites, _ = _deduplicate(site_rows, "site_id", "sites", issues)
        all_sites = _validate(unique_sites, _build_site, "site_id", "sites", issues)

        known = {t.trial_id for t in trials}
        sites = []
        for site in all_sites:
            if site.trial_id in known:
                sites.append(site)
            else:
                issues.append(LoadIssue(
                    severity="warning", code="ORPHAN_SITE", file="sites",
                    record_id=site.site_id,
                    message=f"trial {site.trial_id} is not loaded"))

        with_sites = {s.trial_id for s in sites}
        for trial in trials:
            problems = []
            if trial.trial_id not in with_sites:
                problems.append(("NO_SITES", "no valid site"))
            if trial.age_unit_status is not AgeUnitStatus.CONFIRMED:
                problems.append((f"AGE_{trial.age_unit_status.value.upper()}",
                                 "age in months left empty"))
            issues.extend(LoadIssue(
                severity="warning", code=code, file="trials",
                record_id=trial.trial_id, message=message)
                for code, message in problems)

        report = LoadReport(
            trials_read=len(trial_rows), trials_loaded=len(trials),
            sites_read=len(site_rows), sites_loaded=len(sites), issues=issues)
        return cls(trials, sites, report, conflicts)

    def get(self, trial_id: str) -> Trial | None:
        return self._trials.get(trial_id)

    def all_trials(self) -> list[Trial]:
        return list(self._trials.values())

    def sites_for(self, trial_id: str) -> list[Site]:
        return list(self._sites.get(trial_id, []))
