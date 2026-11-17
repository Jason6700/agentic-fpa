# Agentic FP&A

**A tool-using FP&A agent built with Python, LangChain/LangGraph, and Google Gemini 3.8 Flash.**

This repository is an engineering project and reproducible research artifact: the agent retrieves **validated budget-versus-actual variances**, investigates ridership and overtime indicators, and drafts evidence-linked management commentary **for human review**. The model does not calculate the authoritative financial figures or modify accounting records.

> **Implementation status — foundation (v0.1.0).** The deterministic finance engine, CSV contracts, LangChain tools, Gemini agent entry point, synthetic test data, CI, and baseline automated tests are provided. **Real MTA ingestion, a completed 20-case agent evaluation, live Gemini execution, and a production-ready UI are not yet demonstrated.** This is not the earlier template-based evaluation website.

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

Requirements: Python 3.11+ and a Google AI Studio API key **only for live agent runs**.

```powershell
git clone https://github.com/Jason6700/agentic-fpa.git
cd agentic-fpa
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

On macOS/Linux, activate with `source .venv/bin/activate`.

**Deterministic demo (does not call an LLM):**

```powershell
agentic-fpa --dry-run --data-dir data/demo --agency DEMO_TRANSIT --period 2024-01
```

**Actual LangChain/Gemini tool-using agent:**

1. Copy `.env.example` to `.env`.
2. Set `GOOGLE_API_KEY` to your own key from [Google AI Studio](https://aistudio.google.com/apikey). Never commit the key.
3. Execute:

```powershell
agentic-fpa --data-dir data/demo --agency DEMO_TRANSIT --period 2024-01
```

To use a custom question:

```powershell
agentic-fpa --agency DEMO_TRANSIT --period 2024-01 --question "Investigate revenue and overtime variances and identify evidence gaps."
```

The demo agency and all numbers under `data/demo/` are **synthetic and invented for testing**, not sourced from MTA, notwithstanding the example month. No management conclusions about the real MTA can be drawn from them. API use may incur charges.

## Test and inspect

```powershell
python -m pytest -q
python -m compileall -q src
```

Use `LANGSMITH_TRACING=true`, `LANGSMITH_API_KEY`, and `LANGSMITH_PROJECT` only after deliberately enabling LangSmith trace collection. Tool inputs/outputs can be transmitted to your configured tracing service, so use synthetic or authorized data.

## Research scope

This originated as a Brown University DSIO 2030 research project studying whether an FP&A agent can improve the efficiency of monthly variance analysis **without sacrificing financial accuracy or governance**. The MVP is intentionally restricted to variance analysis, selected operating indicators, commentary, evaluation and human oversight. **Forecasting is out of scope.**

The intended public MTA sources are Statement of Operations, Monthly Ridership/Traffic, and Overtime data. Their published formats require explicit mapping, aggregation, period alignment, source provenance and validation before the agent can use them. See [Data contract](docs/DATA_CONTRACT.md).

## Engineering documentation

- [Architecture and safety model](docs/ARCHITECTURE.md)
- [Data contracts and MTA ingestion plan](docs/DATA_CONTRACT.md)
- [Evaluation methodology](docs/EVALUATION_PLAN.md)
- [Research milestones and portfolio roadmap](docs/ROADMAP.md)

## Evaluation philosophy

The intended study requires **at least 20 real variance-analysis cases**, with repeated runs and an independently computed reference for each case. Measure financial accuracy, evidence support, governance violations, consistency and analyst time. **Do not interpret synthetic fixtures or a hard-coded comparison page as real model evaluation results.**

## License and disclosure

No software license has been selected yet. The repository is private during development. Before making it public, review data licensing, API secrets, dependency licenses, academic policies and any attributable sources. All portfolio claims should be backed by reproducible measurements.
