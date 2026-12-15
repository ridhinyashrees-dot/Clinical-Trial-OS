# Agent 3 - Patient Communication Agent

Agent 3 talks to the patient in **English, Tamil or Tanglish**, explains what Agent 1 found and what
Agent 2's screening actually returned, asks only for what is still missing, remembers the answers, and
asks the existing pipeline to **re-screen** whenever information that Agent 2 can use changes.

**Agent 3 never decides eligibility.** Result wording comes from Agent 2's real output. Any text written
by the language model is checked and discarded if it claims eligibility or names a trial that was not shown.

Agent 1 and Agent 2 (and `src/integration`) are **not modified**. Agent 3 only imports their public
interfaces: `integration.pipeline.discover_and_screen`, `agent1.tools.get_trial_details`,
`agent2.schemas.PatientInfo`, and Agent 1's `create_model` / `call_model` (same `.env`, same Gemini key).

## Run

```powershell
python scripts/agent3_chat.py            # uses Gemini via your existing .env (same as Agent 1)
python scripts/agent3_chat.py --offline  # no language model; built-in wording and rule-based extraction
```

Each time the patient is screened or re-screened, Agent 2's result is printed in the same format as
`scripts/demo_pipeline.py`, followed by Agent 3's plain-language message. Commands: `/agent2`, `/reset`, `/quit`.
For Tamil in Windows PowerShell use Windows Terminal (UTF-8).

Example: `I am a 30 year old woman with asthma` -> then `my vitamin D is 15 ng/mL` re-screens and
SYN-TR-029's vitamin D criterion changes from unknown to met (as reported by Agent 2).

## What Agent 2 can and cannot use

Agent 2 evaluates only **age, sex, diagnosis, medications and lab values**. Every other criterion
(consent, pregnancy, smoking, kidney disease, ...) is `manual_review`. So:

- Age / sex / disease / medicines / lab answers are sent to Agent 2 and trigger a re-screen.
- Answers to manual-review questions are remembered (never asked twice) and labelled "for the study team",
  but they cannot change Agent 2's result, and Agent 3 says so. At most 3 are asked per turn and 5 per session;
  consent/compliance paperwork items are not asked proactively.

## Files (all new)

| File | Purpose |
|---|---|
| `src/agent3/agent.py` | `PatientCommunicationAgent.handle(text)` - orchestrates the whole turn |
| `src/agent3/schemas.py` | Conversation state, extracted `Update`, pending questions, reply |
| `src/agent3/extraction.py` | Rule-based extraction + grounding of model output against the patient's actual words |
| `src/agent3/memory.py` | Merges updates, detects real changes, builds `PatientInfo` for Agent 2 |
| `src/agent3/question_planner.py` | Chooses questions from Agent 2's unresolved items; dedupes; limits |
| `src/agent3/explainer.py` | Plain-language rendering of Agent 2 results; safe use of model text; before/after diff |
| `src/agent3/language.py` | Language detection and fixed English/Tamil/Tanglish text |
| `src/agent3/safety.py` | Emergency detection (3 languages) and the eligibility-claim guard |
| `src/agent3/llm.py` | Thin adapter over Agent 1's Gemini client (lazy imports) |
| `src/agent3/terminal_view.py` | Prints Agent 2 results exactly like `demo_pipeline.py` |
| `scripts/agent3_chat.py` | Terminal chat |
| `tests/agent3/` | Unit tests, full-flow tests on the real dataset, golden test against `demo_pipeline.py` |

## Tests

```powershell
python -m pytest -q            # everything (Agent 1, Agent 2, Agent 3)
python -m pytest -q tests/agent3
```

Agent 3 tests use a scripted fake model; no API calls. Live Gemini behaviour (extraction/explanations in
Tamil) should be tried once with your key. Fixed Tamil/Tanglish wording should be reviewed by a native speaker.

Synthetic data and prototype notices are shown to the patient, as in Agent 1/2.
