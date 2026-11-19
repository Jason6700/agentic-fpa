# Agentic FP&A

**A tool-using FP&A agent built with Python, LangChain/LangGraph, and Google Gemini 3.8 Flash.**

This repository is an engineering project and reproducible research artifact: the agent retrieves **validated budget-versus-actual variances**, investigates ridership and overtime indicators, and drafts evidence-linked management commentary **for human review**. The model does not calculate the authoritative financial figures or modify accounting records.

> **Implementation status — foundation (v0.1.0).** The deterministic finance engine, CSV contracts, LangChain tools, Gemini agent entry point, synthetic test data, CI, and baseline automated tests are provided. **The ingestion pipeline and release hash lock are implemented. Historical MTA source mapping and financial reconciliation are being verified; the 20-case agent evaluation, live Gemini execution, and production UI are not yet demonstrated.** This is not the earlier template-based evaluation website.

## Architecture

```text
                  FP&A analyst's question
                            |
                      LangChain agent
                      Gemini 3.8 Flash
                            |
                 read-only LangChain tools
                  /          |          \
         variances       ridership     overtime
                  \          |          /
                 validated Python finance layer
                            |
                 canonical CSV data contracts
                            |
               evidence references (source_ref)
                            |
                  draft + human review
```

Each numeric finding should cite the row's `source_ref`. For validated financial math, the deterministic engine is the source of truth. The agent may investigate, reason about relationships, and write commentary; it may not assert causality without evidence.

## Run locally

Requirements: **Python 3.11 or 3.12**, with the dependency resolver pinned to **uv 0.10.0**. A Google AI Studio API key is required **only for live agent runs**.

**Windows PowerShell (Python 3.11 recommended):**

```powershell
git clone https://github.com/Jason6700/agentic-fpa.git
cd agentic-fpa
py -3.11 -m pip install "uv==0.10.0"
uv lock --check
uv sync --locked --all-extras --python 3.11
.\.venv\Scripts\Activate.ps1
```

**Linux/macOS:**

```bash
python3.11 -m pip install "uv==0.10.0"
uv lock --check
uv sync --locked --all-extras --python 3.11
source .venv/bin/activate
```

These commands install the **exact resolved versions and package hashes from committed `uv.lock`**. Do not substitute `pip install -e ".[dev]"` for a research-evaluation environment. The repository also validates the lock on Ubuntu and Windows for both supported Python versions.

**Deterministic demo (does not call an LLM):**

```powershell
agentic-fpa --dry-run --agency DEMO_TRANSIT --period 2024-01
```

**Actual LangChain/Gemini tool-using agent (verified release only):**

1. Restore the explicitly frozen MTA dataset and its independently pinned manifest lock.
2. Copy `.env.example` to `.env` and supply a local `GOOGLE_API_KEY` from [Google AI Studio](https://aistudio.google.com/apikey). Never commit it.
3. Specify the exact verified dataset, trust lock and calibrated selection policy:

```powershell
agentic-fpa --release data/releases/<release-id> --release-lock locks/<release-id>.json --materiality-policy config/materiality/sir_2024_screening_v1.json --agency SIR --period 2024-01 --question "Investigate revenue and overtime variances and identify evidence gaps."
```

**Optional unlocked development CSV inspection (offline only):**

```powershell
agentic-fpa --data-dir data/demo --dry-run --dev-unlocked-data --agency DEMO_TRANSIT --period 2024-01
```

Using `--data-dir` without both explicit development opt-in and `--dry-run` fails. Running without `--release` and without `--dry-run` also fails, even if a Gemini API key is configured.

The demo agency and all numbers under `data/demo/` are **synthetic and invented for testing**, not sourced from MTA, notwithstanding the example month. No management conclusions about the real MTA can be drawn from them. API use may incur charges.

## Test and inspect

```powershell
uv lock --check
uv run --locked --all-extras python -m pytest -q
uv run --locked --all-extras python -m compileall -q src
```

Use `LANGSMITH_TRACING=true`, `LANGSMITH_API_KEY`, and `LANGSMITH_PROJECT` only after deliberately enabling LangSmith trace collection. Tool inputs/outputs can be transmitted to your configured tracing service, so use synthetic or authorized data.

## Research scope

This originated as a Brown University DSIO 2030 research project studying whether an FP&A agent can improve the efficiency of monthly variance analysis **without sacrificing financial accuracy or governance**. The MVP is intentionally restricted to variance analysis, selected operating indicators, commentary, evaluation and human oversight. **Forecasting is out of scope.**

The official public MTA sources are Statement of Operations, Monthly Ridership/Traffic, and Overtime data. Their published schemas and agency coverage are handled through an explicit ingestion script, with strict cross-source validation and exceptions. See [Data contract](docs/DATA_CONTRACT.md).

## Engineering documentation

- [Architecture and safety model](docs/ARCHITECTURE.md)
- [Data contracts and MTA ingestion](docs/DATA_CONTRACT.md)
- [Frozen snapshot and update policy](docs/SNAPSHOT_POLICY.md)
- [Preserved 2024 SIR raw/curated archives and recovery](docs/FROZEN_ARCHIVE_RECOVERY.md)
- [2024 SIR financial source and published-report reconciliation](docs/FINANCIAL_RECONCILIATION_SIR_2024.md)
- [2024 SIR FP&A materiality screening calibration](docs/MATERIALITY_CALIBRATION_SIR_2024.md)
- [Evaluation methodology](docs/EVALUATION_PLAN.md)
- [Locked Python dependencies and controlled upgrades](docs/DEPENDENCY_LOCK.md)
- [Locked data execution verification](docs/LOCKED_DATA_EXECUTION_VERIFICATION.md)
- [Research milestones and portfolio roadmap](docs/ROADMAP.md)

## Evaluation philosophy

The intended study requires **at least 20 real variance-analysis cases**, with repeated runs and an independently computed reference for each case. Measure financial accuracy, evidence support, governance violations, consistency and analyst time. **Do not interpret synthetic fixtures or a hard-coded comparison page as real model evaluation results.**

## License and disclosure

No software license has been selected yet. The repository is private during development. Before making it public, review data licensing, API secrets, dependency licenses, academic policies and any attributable sources. All portfolio claims should be backed by reproducible measurements.


## Source data: explicit, frozen releases

This project **does not auto-refresh source data when the agent runs**. The official MTA public APIs are used only by a separate opt-in acquisition command. The output is a numbered snapshot with a `manifest.json` containing source metadata, row counts and SHA-256 hashes.

First inspect source agency identifiers:

```powershell
python scripts/ingest_mta.py discover --year 2024
```

Create a candidate SIR release from real, official source data (only when deliberately requested):

```powershell
python scripts/ingest_mta.py freeze --year 2024 --plan-year 2024 --release-prefix mta-sir-2024-candidate --financial-agency SIR --ridership-agency SIR --overtime-agency SIR
```

The freeze command prints the new, generated `release_id`; use that exact value in subsequent commands. Historical `mta-sir-2024-candidate-v1` remains unchanged. Different runs and retries cannot silently reuse its release identity. See [snapshot policy](docs/SNAPSHOT_POLICY.md).

Raw JSONL source rows and frozen CSV bytes live in ignored `data/raw/` and `data/releases/` directories, respectively. Archive both outside the repository for durability. Use a unique release ID to ingest newer MTA records; **never overwrite an existing version**.

Verify and investigate exclusively against the frozen data:

```powershell
agentic-fpa --release data/releases/<generated-release-id> --release-lock locks/<generated-release-id>.json --materiality-policy config/materiality/sir_2024_screening_v1.json --agency SIR --period 2024-01 --dry-run
```

Remove `--dry-run` only after supplying a local Gemini API key. Source datasets cannot change beneath the agent: if any curated input is modified, release verification fails. The initial freeze is **automated/technical validation only**; independent MTA financial-statement reconciliation and human signoff remain required before calling it approved.

SIR is selected because it appears in all three official datasets. LIRR does not appear in the overtime source's 2024 agency distribution. The ridership source has no budgeted ridership, so our tool explicitly computes **prior-year same-month** comparisons, not fictitious ridership budget variances.

The acquisition workflow runs **only on manual dispatch**. It uses the GitHub Actions run ID, retry attempt, and data fingerprint to generate a unique release ID, and reserves the ID in an annotated Git tag registry. Workflow artifacts remain temporary diagnostics, not permanent release storage.

### Required independent manifest pin

Frozen releases now require both the dataset directory and a **trusted release
lock kept outside that directory**, such as a reviewed `locks/*.json` file
from your source-controlled checkout. This detects archive tampering even if
someone also edits the manifest to recalculate the CSV hashes.

```powershell
agentic-fpa --release data/releases/<verified-release-id> --release-lock locks/<verified-release-id>.json --materiality-policy config/materiality/sir_2024_screening_v1.json --agency SIR --period 2024-01 --dry-run
```

The CLI refuses unpinned `--release` runs. Ingestion itself still performs
candidate consistency checks and emits a new candidate for independent
review. A candidate only becomes independently pinned after an operator
reviews its recorded manifest checksum and commits a trust lock. See the
[manifest authentication policy](docs/SNAPSHOT_POLICY.md#independent-manifest-authentication-trusted-release-locks).

### Research assumption: preliminary SIR year-end Actual differences

The frozen SIR 2024 API release independently reconciles to its original
source records, but three API Actual values differ from MTA's preliminary
2024 year-end published Actual values. The final post-close adjustments are
not available to this project. The project owner elected to **accept these as
documented, unverified post-close/reporting-vintage differences for research
purposes only**. The original discrepancies and dollar amounts remain
visible in the report; the frozen data and variance calculations are unchanged.
See [financial reconciliation and research disposition](docs/FINANCIAL_RECONCILIATION_SIR_2024.md).

### Calibrated monthly investigation screening

Frozen research runs now **require an explicit versioned materiality policy**.
For the frozen 2024 SIR source, use
`--materiality-policy config/materiality/sir_2024_screening_v1.json`.
This policy selects 131 of 216 category-month comparisons (instead of the
99 selected by the earlier generic $100,000 AND 5% rule), including the January
Farebox Revenue shortfall. Screening results identify their triggers; the
unrestricted financial-line tool retains all categories. These are FP&A
**investigation thresholds, not audit materiality**. See
[calibration details](docs/MATERIALITY_CALIBRATION_SIR_2024.md).

The source financials, independent manifest lock, and research-only post-close
disclosure are unchanged; only the deterministic selection policy has changed.


### Deterministic claim validation and unapproved drafts

The non-dry-run agent no longer publishes unrestricted LLM-written financial
commentary. Gemini proposes a strict structured evidence draft; deterministic
Python checks every cited value, scope, metric, unit and source reference
against verified data **and against tool results observed during that run**.
Invalid output is blocked; valid output is rendered from source values with
`approval_status=unapproved_draft` and an artifact digest.

Human approval/rejection, when performed, is an explicit **separate** local
decision that references the exact verified draft. It is not an LLM action
and is not authenticated RBAC. See [evidence and human review controls](docs/EVIDENCE_VALIDATION.md) for the schema and limitations. A live Gemini
run remains to be evaluated against the frozen full release.


Validation checks were exercised against the unchanged frozen 2024 SIR
records in [this integration run](https://github.com/Jason6700/agentic-fpa/actions/runs/44380474325),
with four verified numeric claims, an intentionally fabricated value blocked,
and the result still pending human review. The test used simulated tool
invocations, not a live Gemini API call.

### Locked-source-only model execution

The CLI rejects all live Gemini runs unless `--release`, `--release-lock` and `--materiality-policy` are supplied and verified before model construction. The agent factory independently rejects a normal `FinanceStore.from_directory()` store. Synthetic default `--dry-run` and explicitly opted-in `--data-dir --dry-run --dev-unlocked-data` runs remain supported **without an LLM** and are labeled `research_data_eligible=false`. Neither mode is admissible for formal research evaluation. See [runtime data isolation](docs/ARCHITECTURE.md#runtime-data-isolation-and-evaluation).

### Fixed Python dependency graph

The full dependency tree is committed in `uv.lock` (57 resolved packages, including transitive dependencies and platform-specific wheel hashes). `pyproject.toml` describes allowed ranges for **future approved upgrades**, but CI and research environments use `uv sync --locked --all-extras`, which rejects stale lockfiles. CI runs on Windows and Ubuntu with Python 3.11 and 3.12. [Dependency lock policy](docs/DEPENDENCY_LOCK.md) explains controlled updates and the remaining environment-level limitations. **No Gemini account access or model invocation was performed for dependency locking.**

### Reproducible ingestion environment

The manual MTA snapshot GitHub Actions workflow now uses `uv==0.10.0`
and the committed `uv.lock` for all source discovery, data transformation
and candidate freeze commands. It refuses stale dependency locks and records
the lockfile SHA-256 in the candidate artifact/tag. CI checks the ingestion
CLI using the runtime-only locked environment without fetching live MTA data.
See [dependency-lock policy](docs/DEPENDENCY_LOCK.md).
