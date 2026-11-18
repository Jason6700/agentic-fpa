# Enforced evidence validation and human review — v1

## Research problem addressed

Previously, the LangChain/Gemini model could output arbitrary management
commentary and the instruction to cite sources was only a prompt request.
There was no independent mechanism preventing a fabricated dollar amount,
wrong category, invented source reference, wrong metric unit, unsupported
causal conclusion, or an LLM-generated "approved" designation.

The new agent's output is **a machine-checked, unapproved evidence draft**.
This does not require the model to perform or validate financial mathematics.
It may choose investigative observations; deterministic Python owns source
resolution, numerical validation, rendering and the review state.

## Exact trust boundary

1. A frozen MTA release is independently authenticated by its manifest lock.
   The separately versioned FP&A materiality policy is checked against that
   exact release fingerprint. Neither the agent nor this module changes data.
2. The LangChain model calls read-only finance, ridership or overtime tools.
3. The model's **only allowed final output** is a strict JSON object using
   the schema in `src/agentic_fpa/evidence.py`. No arbitrary commentary fields
   or natural-language numeric claims are accepted.
4. The validator resolves every cited source reference to the currently
   loaded agency-period data AND requires that reference to have actually
   appeared in an authenticated `ToolMessage` during the current investigation.
5. It independently checks claim kind, category, permitted metric, unit,
   defined/null status and exact Decimal value against `FinanceStore`.
   This includes Actual-minus-Budget, operational hours, trip counts,
   percentage variance and the zero-budget exception.
6. Investigative relationships are constrained to two specifically allowed
   **noncausal** associations with verified paired source references:
   farebox/revenue versus ridership; overtime expense versus overtime hours.
   A source reference cannot be reused as evidence for a different category.
7. Only code-generated numeric commentary and fixed investigative wording
   enter the output. Unsupported JSON, fabricated data, or additional
   approval/status/prose fields fail closed; the CLI exits with status 2 and
   a `blocked_evidence_validation` diagnostic.
8. Every successful document has `status=awaiting_human_review` and
   `approval_status=unapproved_draft`, plus an artifact SHA-256, trusted
   source identity, policy ID and observable tool-call metadata.

## Model evidence contract

Top-level keys must be exactly:

`schema_version, agency, period, claims, investigations, review_questions`

Every claim must have exactly:

`kind, source_ref, category, metric, value, unit`

- Financial numeric fields: `budget_usd`, `actual_usd`,
  `actual_minus_budget_usd` (USD), `variance_pct` (percent only
  if defined). `category` must be the exact cited financial category.
- Ridership: `comparison_trips`, `actual_trips`,
  `actual_minus_comparison_trips` (trips), and `change_pct`
  (percent only if defined). `category` must be null.
- Overtime: `scheduled_hours`, `unscheduled_hours`,
  `total_hours` (hours). `category` must be null.
- `value` must be an exact numeric decimal string and must agree with
  the validated tool result. No binary floats, free-form math or fabricated
  values are permitted.
- `investigations` accepts only `ridership_revenue_association` and
  `overtime_expense_association`, each citing **two** exact verified
  claims; it never establishes causality.
- `review_questions` contains only enumerated decision codes that code
  renders as predefined, non-quantitative review questions.

All source figures remain available through the original read-only tools.
A screened-out line can still be retrieved by `get_financial_line`. The
selection policy does not create an assertion of financial audit materiality.

## Human review gate

Successful model output is **not approved**, even when every structured
numeric assertion is correct. A separate local reviewer may explicitly
record a decision:

```powershell
python scripts/review_evidence.py --draft reports/draft.json --decision approve --reviewer analyst-id --rationale "I independently checked the metrics and reviewed the interpretations." --output reports/review-decision-001.json
```

The decision must have an explicit reviewer ID, explicit approve/reject choice
and rationale. It is stored separately and references the SHA-256 of the
exact evidence draft. Changing the draft after validation invalidates that
review. The tool refuses overwriting an existing review decision file.

**Security limitation:** This is a **local self-attestation**, not authenticated
role-based approval, nonrepudiation, or an append-only regulated audit log.
Any operator with local write access may claim an identity. An authenticated
user system and durable tamper-resistant review log remain future work.

## Reproducible agent invocation

Restore the original archived SIR 2024 frozen dataset. Then run:

```powershell
agentic-fpa --release data/releases/<release-id> --release-lock locks/<release-id>.json --materiality-policy config/materiality/sir_2024_screening_v1.json --agency SIR --period 2024-01 --question "Investigate farebox revenue and overtime changes" > reports/draft.json
```

This live command needs `GOOGLE_API_KEY`. A blocked output has an
error status and nonzero exit code; **do not** treat a file containing that
response as a validated draft.

Offline tests inject synthetic model messages into the full agent validation
boundary and use fixed **real MTA sample records** to detect invented values,
wrong source IDs, category errors, unit confusion, unsupported relationships,
wrong periods, omitted tool evidence, prose injection, self-approval and
post-validation tampering. These tests **do not constitute a live Gemini
integration run or completed 20-case research evaluation**.

## What is intentionally not claimed

The validator does not verify causal relationships, contextual completeness,
source financial reporting vintage, LLM reasoning quality or the relevance of
every possible investigative question. It strictly prevents unsupported
structured numeric claims from being published as validated evidence, and
keeps human interpretation/review necessary.


## Verified archived-data integration — November 18, 2026

The [frozen MTA evidence integration run](https://github.com/Jason6700/agentic-fpa/actions/runs/44380474325)
passed against the **unchanged, manifest-pinned SIR 2024 dataset**, with
the versioned FP&A screening policy:

- 216 original paired financial lines verified from the frozen archive.
- Four explicit financial, ridership and overtime claims from January 2024
  passed source-reference, metric, unit, exact-value and tool-observation checks.
- A deliberately falsified dollar amount was **blocked** despite citing a
  valid source_ref, and the original validated output remained
  `approval_status=unapproved_draft`.
- A separately created local reviewer decision was bound to the exact draft
  checksum, without modifying the draft.
- The test uses **mocked model execution with real MTA data and actual
  LangChain ToolMessages**. It does NOT call Gemini or establish live
  model-format adherence or an agent evaluation accuracy score.

The temporary branch's push trigger was disabled after verification. GitHub
Actions retains the structured integration report as a short-lived artifact
named `sir-2024-source-bound-evidence-validation`.

## Model input eligibility

Live Gemini invocation through the CLI requires a pinned `--release`, separately stored `--release-lock` and dataset-specific `--materiality-policy`. The `build_agent` factory independently refuses a FinanceStore with no verified release provenance. Unlocked `--data-dir` is limited to `--dry-run --dev-unlocked-data` and is never an acceptable source for real-data agent evaluation. Offline mocked executors remain available exclusively as simulated regression tests; they are not live-model validation.
