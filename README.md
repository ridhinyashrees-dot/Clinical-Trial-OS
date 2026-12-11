# Clinical Trial OS — Agent 1

## Agent 1: Trial Discovery and Matching

Agent 1 collects patient information through a conversational interface, discovers relevant respiratory clinical trials, ranks matching trials, and provides trial information for the next stage of the system.

**Important:** All bundled trial records are synthetic and unverified. They are not CTRI registrations. Agent 1 supports trial discovery and relevance ranking only; it does not determine clinical eligibility.

## Features

- Conversational patient information extraction using Gemini.
- Incremental patient profile updates across messages.
- Trial discovery, filtering, and relevance ranking.
- Trial details and inclusion/exclusion criteria retrieval.
- Source validation.
- Structured JSON responses for integration with other agents.
- Five reusable Python tools from the original Stage 1 project.

## Project Requirements

- Python 3.10 or later
- Google AI Studio API key
- Internet connection for Gemini API calls

## Setup

### 1. Clone the repository

```powershell
git clone https://github.com/ridhinyashrees-dot/Clinical-Trial-OS.git
cd Clinical-Trial-OS
```

### 2. Create and activate a virtual environment

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

Install the original project dependencies and Gemini adapter dependencies:

```powershell
python -m pip install -r requirements-llm.txt
```

### 4. Configure Gemini API key

Copy the example environment file:

```powershell
Copy-Item .env.example .env
```

Open `.env` and add your own Google AI Studio API key:

```text
GEMINI_API_KEY=your_google_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
```

Use a supported model name for your Google AI Studio account.

**Never commit, upload, or share your `.env` file.**

## Run Agent 1

Start the conversational interface:

```powershell
python scripts/chat.py
```

For structured JSON responses:

```powershell
python scripts/chat.py --json
```

Available commands inside the chat:

- `/reset` — Start a new patient session.
- `/quit` — Exit the application.

Use fictional patient information when testing because messages are sent to Google Gemini.

## Run Tests

Run the complete test suite:

```powershell
python -m pytest -q
```

The project includes the original Stage 1 tests and Gemini adapter tests. Adapter tests use mocked model responses and do not require Gemini API calls.

## Run Data Audit

```powershell
python scripts/audit_data.py
```

## Project Structure

```text
Clinical-Trial-OS/
│
├── data/
│   └── raw/
│       ├── indian_respiratory_trials_cleaned.csv
│       └── trial_sites_cleaned.csv
│
├── scripts/
│   ├── chat.py
│   ├── audit_data.py
│   └── demo_tools.py
│
├── src/
│   └── agent1/
│       ├── tools.py
│       ├── repository.py
│       ├── schemas.py
│       ├── age.py
│       └── llm/
│           ├── assistant.py
│           ├── client.py
│           ├── models.py
│           └── render.py
│
├── tests/
│   └── llm/
│
├── .env.example
├── .gitignore
├── requirements.txt
├── requirements-llm.txt
├── ADAPTER_README.md
└── README.md
```

## Agent 1 Responsibilities

1. Collect patient information from natural-language messages.
2. Extract explicitly stated details such as disease, age, gender, and location.
3. Preserve previously provided information when the patient updates only one field.
4. Search and filter relevant clinical trials.
5. Rank trials by relevance.
6. Retrieve trial details and site information.
7. Validate the available trial source information.
8. Return structured results for downstream agent integration.

## Important Limitations

- Bundled trial records are synthetic and unverified.
- A relevance score is not an eligibility probability.
- Agent 1 does not make clinical eligibility decisions.
- Unknown recruitment or site status must not be treated as Open.
- Gemini API calls require a valid API key, available quota, network access, and a supported model.
- Automated tests do not establish that live Gemini calls will always succeed.

## Multi-Agent Integration

Agent 1 is the trial discovery stage of Clinical Trial OS.

Its structured output can be used by Agent 2 for preliminary eligibility screening. Agent 2 should evaluate the trial criteria and identify missing information without making unsupported clinical decisions.

Agent 3 can use the screening results to communicate with patients and collect missing information. Screening decisions should remain the responsibility of Agent 2.

The exact integration contract should be agreed upon between the agents before connecting their implementations.
