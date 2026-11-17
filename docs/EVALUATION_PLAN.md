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
