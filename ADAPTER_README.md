# Gemini adapter for the existing Stage 1 project

This is an overlay/add-on for the supplied `my_project.zip`. It is not a replacement project.

## What it preserves

- `src/agent1/tools.py` is not changed.
- `src/agent1/repository.py`, `schemas.py`, and `age.py` are not changed.
- The original Stage 1 test suite is not changed.
- Gemini/LangChain wrappers call the existing five Python functions with their actual Pydantic input models.

## What to copy

Extract this ZIP into the root of the existing project, allowing the new `src/agent1/llm/` folder, `scripts/chat.py`, `requirements-llm.txt`, `.env.example`, and `tests/llm/` to be added. It intentionally does not include replacements for existing Stage 1 files.

## Install

From the project root, with the existing virtual environment activated:

```powershell
python -m pip install -r requirements-llm.txt
```

Copy `.env.example` to `.env`, then put the Google AI Studio key in `.env`:

```text
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
```

Never share `.env` or upload it. `.env` is ignored by Git.

## Test

```powershell
python -m pytest -q
```

The original 64 tests should remain passing. The additional `tests/llm/` tests use fake model responses and do not spend Gemini API quota.

## Run

```powershell
python scripts/chat.py
```

Use fictional patient details only because messages are sent to Google Gemini. Type `/reset` for a new patient session and `/quit` to exit.

## Important behavior and limitations

- The fixed new-search pipeline is executed by Python: search, filter, rank, source validation.
- Gemini extracts the patient's stated details and can select tools for follow-up questions; Python invokes the real existing tool functions.
- Trial facts in the response come from tool outputs, not free-form model text.
- Existing Stage 1 filtering semantics are preserved: location is soft unless the patient explicitly requests only that location; recruitment status is not silently restricted to open trials because the existing tool's default is no recruitment-status filter.
- A stated age in years is converted to completed months by multiplying by 12 for the existing tool input. A stated age in months is passed as-is.
- `gender=other` is not mapped to Male/Female, so no gender filter is applied.
- The data bundled with Stage 1 is synthetic and unverified. Agent 1 does not determine clinical eligibility.
- The integration tests do not verify a live Google API call. A real Gemini call requires a valid API key, available quota, network access, and a supported model name.
