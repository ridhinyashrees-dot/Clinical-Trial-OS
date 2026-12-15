"""The Agent 3 terminal view must print Agent 2's result exactly as demo_pipeline.py does."""
import subprocess
import sys
from pathlib import Path

from agent2.schemas import PatientInfo
from agent3.terminal_view import render_pipeline_report
from integration.pipeline import discover_and_screen

ROOT = Path(__file__).resolve().parents[2]


def _body(text: str) -> str:
    start = text.index("========== PIPELINE RESULTS")
    return text[start:text.index("Demo completed.")].strip()


def test_matches_demo_pipeline_output_character_for_character(real_repo):
    answers = "DEMO-002\n30\nfemale\nasthma\n\nyes\n"
    run = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/demo_pipeline.py")],
                         input=answers, capture_output=True, text=True, encoding="utf-8",
                         cwd=ROOT, timeout=120)
    assert run.returncode == 0, run.stderr
    report = discover_and_screen(real_repo, PatientInfo(
        patient_id="DEMO-002", age=30, sex="female", diagnosis="asthma",
        medications=[], medication_history_complete=True))
    assert render_pipeline_report(report).strip() == _body(run.stdout.replace("\r", ""))


def test_shows_agent2_fields_patients_results_come_from(real_repo):
    report = discover_and_screen(real_repo, PatientInfo(patient_id="X", age=30, sex="Female", diagnosis="Asthma"))
    text = render_pipeline_report(report)
    assert "Agent 2 - Screening" in text and "Status: needs_more_information" in text
    assert "Manual review criteria:" in text and "Software prototype only" in text
