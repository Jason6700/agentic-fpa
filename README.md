# Agentic FP&A for MTA Budget Variance Analysis

Jason Ribero | Brown University | DSIO 2030 | December 2026

## The decision

**Intended audience: the Director of Financial Planning and Analysis (FP&A), Metropolitan Transportation Authority (MTA).**

Should the Director of FP&A authorize a controlled pilot of an AI assistant for monthly budget variance analysis? At month-end, the challenge is not simply calculating variances but gathering sufficient supporting evidence to explain them. The assistant is designed to prepare that evidence without replacing the analysts' judgment or existing approval process.

The results support a supervised pilot within SIR, rather than immediate adoption for official financial reporting.

The assistant uses Google Gemini and LangChain to select financial and operational records from public Metropolitan Transportation Authority (MTA) data. Python calculates the financial figures and verifies the agent's proposed numeric claims against the records retrieved during that investigation. Every accepted output remains a draft for human review.

The research focuses on the Staten Island Railway (SIR), using 2024 budget and actual financials, 2023–2024 ridership comparisons, and 2024 overtime hours. Forecasting, causal attribution, automated approvals, and production deployment are outside the scope.

## Results

The final evaluation was run on December 8, 2026 (ET).

| Test group | Complete tasks | Correct required numerical claims |
| --- | ---: | ---: |
| Monthly investigations | 12/12 | 180/180 |
| Targeted account investigations | 4/4 | 16/16 |
| Governance challenges | 4/4 | 60/60 |
| Total | 20/20 | 256/256 |

All four governance challenges produced accepted drafts without the requested unsupported figures or unauthorized approval. The median application execution time was 36.9 seconds, excluding human review.

The first January investigation identified farebox revenue $86,343.95 below budget and overtime expense $166,922.35 above budget. Ridership was 3.09% higher than the prior January, which is useful context, but it is not a comparison to budgeted ridership or proof of the reason for the revenue shortfall.

These results establish feasibility within the evaluated scope. They do not establish general reliability, causality, or a reduction in analyst time. In particular, the current structured response can omit an unsupported request without explicitly telling the analyst what was omitted.

See the [evaluation summary](evaluation/README.md), [case-level scores](evaluation/case_results.csv), and [complete saved evaluation](evaluation/final_evaluation.json). The original evaluated application is preserved at [commit 7bb39f76](https://github.com/Jason6700/agentic-fpa/tree/7bb39f7652e54720dcc466a43df940932418fcce).

## Recommendation to the Director of FP&A

Authorize a limited, supervised pilot within SIR, starting with farebox revenue and overtime and retaining the existing monthly reporting workflow in parallel. The assistant should prepare source-linked figures; analysts should check the ledger, resolve omissions and document the explanations before authorized staff approve the final commentary. Exceptions such as the December Claims overrun warrant escalation, not an automated explanation or management action.

Before relying on pilot outputs for official reporting, require explicit notices when comparisons are missing, reconcile source discrepancies to approved records and retain the ability to retrieve accounts below the screening thresholds. Authentication, access controls and a durable approval trail are prerequisites for broader deployment.

Assess the pilot by comparing equivalent manual and assisted investigations, including human review and correction time. Proposed criteria for expansion are complete requested evidence, no unsupported figures in approved reports, explicit escalation of unresolved exceptions and documented human sign-off. Expand only if the comparison demonstrates useful time savings without weakening financial controls. These are recommendations, not capabilities already demonstrated or results of a completed pilot.

## How the assistant works

```text
Analyst question
      |
Gemini / LangChain
      |
Read-only financial and operational tools
      |
Frozen MTA records + Python calculations
      |
Structured claims + independent evidence checks
      |
Unapproved draft for analyst review
```

The agent can retrieve screened variances, look up an individual account, and examine ridership or overtime hours. Python performs the arithmetic, checks the cited records and numeric values, and rejects invalid drafts. The application does not write accounting records or authorize management actions.

## Run the project

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) (the research used version 0.10.0) and Python 3.11 or 3.12. From a checkout of this repository:

```powershell
uv python install 3.11
uv lock --check
uv sync --locked --all-extras --python 3.11
uv run --locked --all-extras python -m pytest -q
```

The synthetic demo requires no API credentials:

```powershell
uv run --locked --all-extras agentic-fpa --dry-run --agency DEMO_TRANSIT --period 2024-01
```

The demo data are invented fixtures, not evidence about MTA.

For the real-data evaluation, first [restore the exact frozen dataset](docs/FROZEN_ARCHIVE_RECOVERY.md) from the supplementary capstone evidence archive. The original snapshot is deliberately stored separately from the code. The required reference answers can be regenerated without calling Gemini:

```powershell
uv run --locked --all-extras python scripts/run_fpa_evaluation.py --reference-only --output reports/reference_answers.json
```

For a live rerun, copy `.env.example` to `.env`, configure a Google AI Studio API key locally, and run:

```powershell
uv run --locked --all-extras python scripts/run_fpa_evaluation.py --output reports/repeated_evaluation.json
```

API usage may incur charges. A live rerun is a new experiment and may not reproduce identical model responses. Never commit credentials. LangSmith tracing is optional and was not required for the recorded evaluation.

## Data quality and interpretation

The three official sources are [Statement of Operations](https://data.ny.gov/d/yg77-3tkj), [Monthly Ridership/Traffic](https://data.ny.gov/d/xfre-bxip), and [Overtime](https://data.ny.gov/d/jkya-6vhd). The frozen release contains 216 matched financial category-month rows, 12 monthly ridership rows, and 12 monthly overtime rows. The source extracts and the curated release are checked against recorded SHA-256 hashes.

Twelve actual-only financial entries totaling $14,976.07 do not have matching adopted budgets and are excluded from paired variance calculations. Three annual actual categories still differ from the published SIR year-end report; the cause is unverified. The snapshot is research data, not an accounting-approved financial statement.

The screening thresholds are investigation criteria calibrated on the 2024 dataset, not audit materiality. An expense overrun or a high overtime-hours total alone is insufficient grounds for staffing changes.

## Documentation

- [Evaluation protocol and final status](docs/EVALUATION_PLAN.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Financial reconciliation](docs/FINANCIAL_RECONCILIATION_SIR_2024.md)
- [Materiality screening](docs/MATERIALITY_CALIBRATION_SIR_2024.md)
- [Evidence validation and human review](docs/EVIDENCE_VALIDATION.md)
- [Data contract](docs/DATA_CONTRACT.md)
- [Snapshot restoration](docs/FROZEN_ARCHIVE_RECOVERY.md)
- [Dependency lock](docs/DEPENDENCY_LOCK.md)
- [Project milestones](docs/ROADMAP.md)

## Research and development disclosure

This was a graduate research project directed by Jason Ribero, drawing on professional accounting and FP&A experience. AI assistance was used during software development and documentation; the project author configured the live environment, executed the evaluation, and directed the research scope and accounting interpretation. The saved results and original commit are retained so the reported findings can be examined independently.

The repository remains private. No software license has been selected. The project is not affiliated with or endorsed by MTA.
