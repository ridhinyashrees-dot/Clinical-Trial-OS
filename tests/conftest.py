"""Tiny made-up CSV files for tests, so real data is never edited."""
import pandas as pd
import pytest

from agent1.repository import TrialRepository


def trial_row(**changes) -> dict[str, str]:
    row = {
        "trial_id": "SYN-TR-901", "public_title": "Test trial",
        "scientific_title": "Test trial, scientific", "disease": "Asthma",
        "gender": "Both", "age_min": "18", "age_max": "60",
        "recruitment_status_india": "Open to Recruitment",
        "recruitment_status_global": "Open to Recruitment",
        "trial_registration_date": "2025-01-01", "study_type": "Interventional",
        "trial_type": "Randomized Controlled Trial", "phase": "Phase 3",
        "inclusion_criteria": "1) Age 18 to 60 years; 2) Consent",
        "exclusion_criteria": "Not Specified", "data_origin": "Synthetic Generated",
        "source_name": "Synthetic", "source_url": "Not Applicable (Synthetic)",
        "last_verified": "Not Verified (Synthetic)", "data_quality_status": "Complete",
    }
    return row | changes


def site_row(**changes) -> dict[str, str]:
    row = {
        "site_id": "SITE901", "trial_id": "SYN-TR-901", "site_name": "Test Hospital",
        "site_address": "Not Available", "city": "Chennai", "district": "Chennai",
        "state": "Tamil Nadu", "country": "India",
        "site_recruitment_status": "Unknown", "site_pi_name": "Not Available",
        "data_origin": "Synthetic Generated",
    }
    return row | changes


@pytest.fixture
def load(tmp_path):
    """Write the rows to temporary CSVs and load them."""
    def _load(trials=None, sites=None) -> TrialRepository:
        trials_path, sites_path = tmp_path / "t.csv", tmp_path / "s.csv"
        pd.DataFrame(trials or [trial_row()]).to_csv(trials_path, index=False)
        pd.DataFrame(sites or [site_row()]).to_csv(sites_path, index=False)
        return TrialRepository.from_csv(trials_path, sites_path)
    return _load
