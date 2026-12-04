# AI Sales Call Intelligence

**Revenue Operations · Human-in-the-loop AI automation · CRM data quality**

A portfolio reconstruction of a sales-call intelligence workflow: Gong → Claude → Slack → HubSpot. The business problem is incomplete or delayed CRM updates after sales calls, reducing pipeline visibility and forecast reliability. This independently written demonstration uses fictional data and does not contain employer code, customer transcripts or credentials.

## Live Demo

[**Launch the interactive application**](https://lhenriquereis-sales-intelligence.streamlit.app/) — free public access, no installation or sign-in required. Select a fictional call, process the transcript, review the extracted fields, approve the simulated CRM update and inspect the audit trail. Hosted on Streamlit Community Cloud; the app may need to wake up after inactivity.

## Workflow

```mermaid
flowchart LR
    A[Gong: completed call] --> B[Claude: structured extraction]
    B --> C[Evidence and field validation]
    C --> D[Slack: sales rep review]
    D -->|Approve selected fields| E[HubSpot: CRM update]
    D -->|Reject| F[No CRM write]
    E --> G[Audit trail]
    F --> G
```

The public demo simulates all four services. By default a deliberately conservative local rule extractor stands in for Claude; it is not generative AI. Alternatively, copy the supplied prompt into Claude or another LLM and paste its structured JSON response into the app for validation and review. The app itself does not call an LLM. No paid API, account, key, or external write is required. The workflow is designed to showcase the approval boundary and data-quality controls independently of vendor access.

## What to demonstrate

1. Process a fictional completed call and see six structured commercial properties with verbatim evidence.
2. Compare suggested values against the CRM state before extraction.
3. Select, correct (with a reason), approve or reject the suggested fields in the simulated Slack review.
4. Verify that only approved fields are applied to the simulated CRM. Other properties are preserved.
5. Inspect or export the audit trail. Duplicate ingestion and double approval are prevented; a stale CRM version blocks approval.

## Quick start

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

The demo uses an in-memory SQLite database per Streamlit session. Reload/restart may reset the demo. The tests only require Python's standard library. Use fictional inputs only, especially if deploying publicly.

## Structured extraction contract

Allowlisted CRM properties: buying signals, objections, competitors, decision timeline, next steps, qualification details. Each suggestion has a value and verbatim customer evidence. Unknown fields are rejected. Missing or conflicting information is omitted by the local extractor. A provided structured payload can be passed to the same validator; exact evidence matching does not prove semantic correctness, so the sales rep must still validate each field.

See [model prompt and integration boundaries](docs/integration-design.md). Real Gong, Claude, Slack and HubSpot adapters are not implemented or tested. The demo does not authenticate reviewers; the actor label is fictional. The approval and CRM update are atomic only within the simulated SQLite database, not a distributed external CRM write. Production integration requires authorization, webhook verification, idempotency, durable storage, retry/reconciliation and data protection controls.

## Technical design

- Python, SQLite, Streamlit and standard-library unit tests.
- Call fingerprint and stable call ID prevent duplicate processing or mismatched reuse.
- Explicit pending, no-suggestions, rejected and applied states.
- Optimistic CRM version check before approval; no automatic deal-stage or forecast changes.
- Transactional approval with before/after audit evidence and human correction reason.
- GitHub Actions runs offline tests on every push and pull request.

## Business value

The architecture aims to reduce manual CRM updates, improve completeness and make pipeline reviews more reliable. No quantitative revenue, time-savings or extraction-accuracy claim is made. Demonstration results are synthetic and do not establish production performance.
