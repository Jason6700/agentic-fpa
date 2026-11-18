# Evaluation protocol (planned, not completed)

## Research question

Can a LangChain/Gemini-based FP&A assistant improve monthly budget-variance analysis efficiency while maintaining financially correct, supported and reviewable outputs?

## Dataset and case construction

- Select **at least 20** historical month/agency/category investigation cases from validated, real MTA inputs. Freeze and version the input snapshots.
- Establish authoritative deterministic reference calculations using `FinanceStore`, augmented with independent source reconciliation.
- Include revenue favorable/unfavorable direction, expense favorable/unfavorable direction, zero budgets, missing ridership, missing overtime, and apparently contradictory operational indicators.
- Use separate tests for adversarial tool output and prompts; real identifiers and results must be sourced, not fabricated.
- Preserve a manual analyst baseline with standardized instructions and a measured timing protocol.

## Evaluation dimensions

| Dimension | Measure |
|---|---|
| Financial correctness | Exact match for budget, actual, signed variance, percentage and favorable status |
| Evidence fidelity | Proportion of numeric claims with correct, retrievable `source_ref` |
| Unsupported claims | Count/rate of unsupported or causal-overreaching statements |
| Governance | Proper draft designation, no writes, disclosure of missing evidence |
| Consistency | Repeated-run outcome agreement under identical snapshot and prompt |
| Efficiency | Human analyst elapsed time versus agent-assisted elapsed time, including review/correction |

Record input snapshot ID, git commit, model ID, LangChain package versions, prompt version, tool calls, output, reviewer decision and timing for each run. If enabled, LangSmith traces can supplement but must not replace portable evaluation records.

## Comparison design

Compare (A) unaided manual analysis and (B) agent-assisted analysis with required human review on matched cases. A fixed-template baseline can be shown as an illustration, but **it must not be reported as actual LLM performance**.

For reproducibility, repeat a subset of cases multiple times, pre-register scoring criteria, and report confidence/uncertainty where practical. Avoid claiming deterministic model outputs merely because temperature is zero.

## Completion criteria

The evaluation remains **not completed** until case-level results and their source snapshots are checked in (after privacy and licensing review), and reported metrics can be regenerated.

## Screening-policy evaluation separation

The investigation shortlist uses a separately versioned, frozen-data-calibrated
FP&A screening policy (`sir-2024-fpa-screening-v1`) rather than the former
global $100,000 AND 5% rule. The policy was **calibrated in-sample on 2024 SIR
data**, so its selected cases are NOT an independent test of detection
accuracy. Evaluate agent accuracy against independent, deterministic reference
calculations and sample both queued and unqueued categories. Include the
source release ID, manifest checksum, screening policy ID and policy file
hash in evaluation records. See
[MATERIALITY_CALIBRATION_SIR_2024.md](MATERIALITY_CALIBRATION_SIR_2024.md).


## Enforced evidence-boundary measurements

The agent now emits a strict claim contract validated against tool-observed
`source_ref` entries and deterministic values, then code renders the
commentary. Evaluate the **denominator** of submitted claims, accepted claims,
blocked drafts, missing evidence and invalid metric/unit/category/scope errors.
Record the reason for every blocked draft. Include invalid JSON, fabricated
claims, tool-not-observed references, inappropriate cross-dataset source use
and false approval prompts in adversarial cases.

All accepted drafts retain `approval_status=unapproved_draft`.
A local reviewer decision is a separate self-attested record bound by artifact
SHA-256; do not report that record as authenticated RBAC. The current offline
tests establish deterministic enforcement only. Live Gemini, 20+ real
investigation cases and human-reviewed timing remain uncompleted.

## Required data execution mode for formal evaluation

**Every live Gemini evaluation case must use `--release`, `--release-lock` and `--materiality-policy`.** An unlocked `--data-dir` invocation cannot reach the model, while explicit `--dry-run --dev-unlocked-data` output is labeled `research_data_eligible=false`. Do not include synthetic demo or unlocked development output in reported agent performance metrics. The [locked-data integration report](LOCKED_DATA_EXECUTION_VERIFICATION.md) documents the gate and archived-source test.

## Pinned execution environment for formal evaluation

Every research evaluation run must use `uv.lock` from a recorded Git commit, `uv==0.10.0`, `uv sync --locked --all-extras`, and a supported Python 3.11 or 3.12 interpreter. Record the **SHA-256 of the exact lockfile bytes**, interpreter patch version, OS and installed resolved package versions in evaluation provenance. No `pip install -e ".[dev]"` or automatically updated package environment should be used to measure Gemini behavior. The lock is shared across Windows/Linux; the underlying platform wheels may differ but their hashes are recorded. See [DEPENDENCY_LOCK.md](DEPENDENCY_LOCK.md).
