# BugRadar AI

## Project Overview

BugRadar AI is a university software engineering project. The Streamlit app is called **BugTracker**. It checks a Python file, helps describe and prioritize potential bugs, and keeps reports in a local SQLite database. It uses a pretrained Gemini model through Google's API. There is no model training step.

## Main Features

- Scan Python text with Ruff. Optionally ask Gemini to review findings and suggest additional logic bugs.
- Generate a report from a description in a single request. Gemini estimates severity, assigns a category, explains the issue and possible cause, and suggests a fix. Missing steps and outcomes should be marked `Unknown`.
- Compare the description with up to five saved reports and show possible duplicate IDs with reasons.
- Search, filter, resolve, reopen and delete reports. View totals and charts by severity and date.
- Ask Gemini for an ordered list of open reports with reasons for the proposed priority.

**Severity** describes the impact of a failure. **Priority** describes how soon to fix it given user impact, workarounds and available business context. A smaller priority number means an earlier place in the selected queue.

| Severity | Working definition |
| --- | --- |
| Critical | Widespread outage, data loss or severe exposure |
| High | A core workflow is blocked without a workaround |
| Medium | Limited disruption with a workaround |
| Low | Cosmetic issue or minor inconvenience |

Ruff-only reports start as `Unrated`. An AI assessment can be provisional when the description lacks context.

## Technology Stack

Python 3.12, Streamlit, SQLite via `sqlite3`, Ruff, pandas for charts, the official `google-genai` SDK, python-dotenv, jsonschema, HTTPX and pytest.

## Project Structure

| File | Purpose |
| --- | --- |
| `app.py` | Three pages, navigation and actions |
| `bug_detector.py` | Upload validation, Ruff invocation and diagnostics |
| `ai_analysis.py` | Gemini requests, candidate selection and response validation |
| `database.py` | Local storage, search, statuses and priority updates |
| `tests/` | Offline tests for the database, scans, AI integration and user interface |
| `evaluate.py` | Small, reproducible evaluation with optional live requests |
| `requirements.txt` | Runtime and test dependencies |
| `.env.example` | Local settings template |

## Installation

From the repository root, optionally create an isolated environment.

```bash
python -m venv .venv
source .venv/bin/activate
```

In Windows PowerShell, activate it with `.\.venv\Scripts\Activate.ps1`.

```bash
python -m pip install -r requirements.txt
```

## API Configuration

Local scanning, saving and report management work without a key. For AI features, create a Gemini API key in [Google AI Studio](https://aistudio.google.com/apikey). Set `GEMINI_API_KEY` in the environment or copy `.env.example` to `.env` and fill in the blank value locally. The app also accepts `GOOGLE_API_KEY` as a fallback.

```dotenv
GEMINI_API_KEY=
GEMINI_MODEL=gemini-flash-latest
```

Choose a Flash model available to your account. Restart Streamlit after changing settings. The machine needs HTTPS access to `generativelanguage.googleapis.com`. Keep credentials out of Git. The local `.env` and `bugs.db` are ignored.

## How to Run

```bash
python -m streamlit run app.py
```

Open the address printed by Streamlit. The app creates `bugs.db` beside `database.py` on first use.

## How to Use

1. **Code analysis** — Upload one UTF-8 `.py` file up to 100 KiB. Choose **Scan Code** for a local Ruff check. For a quick example, use a file containing `print(missing)`. Select a finding and save it. **Analyze with Gemini** sends the entire file and up to ten Ruff diagnostics to Google. The first ten can receive AI assessments. Additional hypotheses appear separately. Saving an enriched version of a previously saved finding creates a separate report.
2. **Bug analyzer** — Enter up to 5,000 characters, including observable behavior and impact. **Show Result** sends the description and up to five candidate excerpts of at most 500 characters each to Gemini. Review the report and possible duplicates, then choose **Save Bug Report**.
3. **Bug reports** — Search descriptions and filter the table. Select an ID to read its details, change status or confirm deletion. **Statistics** covers all reports. **AI Prioritization** sends the selected open IDs, titles, severity, category and up to 600 description characters per report. Choose up to 20 IDs independently of table filters. A successful ranking replaces the previous one. Saving, changing status or deleting a report clears the ranking.

Check source and reports for secrets or private information before using any AI action. Local pattern checks can miss credentials or flag harmless text. Uploaded programs and proposed fixes are never executed by the app. SQLite stores saved findings and suggestions, which can include code excerpts.

## Testing

Run these commands from the repository root.

```bash
python -m pytest -q
python -m ruff check .
python evaluate.py
```

Tests use temporary databases, actual Ruff scans, Streamlit AppTest and prepared Gemini responses. HTTPX intercepts SDK requests in memory. The default evaluation measures Ruff time and checks three examples.

| Example | Expected Ruff result | Review target for Gemini |
| --- | --- | --- |
| Undefined name | F821 | Explain the missing definition and suggest defining the variable |
| Mean of a possibly empty list | No diagnostic | Identify division by zero on line 2 and suggest handling empty input |
| Integer square | No diagnostic | Check for false positives |

To run a live evaluation, enable the API and explicitly opt in. This sends only synthetic examples and can consume API quota.

```bash
python evaluate.py --gemini
```

The script requests three code reviews and four description analyses. The expected description results are data loss (Critical), login outage (High, duplicate #1), export with a workaround (Medium), and a label typo (Low, duplicate #2). Record the model, response times, actual levels and IDs. Check whether each proposed fix addresses the stated cause, handles the edge case and preserves normal behavior. Record missed bugs and false positives separately. These expectations are a review rubric. Live model accuracy has yet to be measured.

## Known Limitations

- Ruff checks selected rule groups (`E9`, `F`, `B`). Passing the scan cannot establish correctness.
- Gemini suggestions may be incomplete or wrong. Review them before making changes. Model availability, cost, response time and quotas depend on the account.
- Duplicate selection uses shared words and can miss paraphrases. The code review requests up to ten additional hypotheses per file.
- The app is designed for local use. All sessions share a single SQLite file. Dates use UTC. Back up the database before removing it.

## Future Improvements

Expand the evaluation cases, compare duplicate detection on paraphrases, and evaluate severity consistency across repeated runs.

## AI Assistance

The student supplied the initial Streamlit design and project requirements. OpenAI Codex assisted with implementation, comments, tests, documentation and debugging. Gemini provides the optional analysis features at runtime. The student should review the implementation and follow their university's disclosure rules before submission.
