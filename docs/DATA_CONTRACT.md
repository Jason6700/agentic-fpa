# Versioned curated CSV contract

Source: official NY State Socrata MTA endpoints. A **frozen release** is a directory with exactly three curated CSVs plus a hash manifest.

## Financial: financial.csv

Columns:
`period,agency,category,account_type,budget,actual,source_ref`

- Monthly period (YYYY-MM); agency is the canonical selected agency; category distinguishes expense and revenue general ledger lines; amounts in USD.
- `budget` must derive from the explicitly pinned scenario (**Adopted Budget**) and pinned `financial_plan_year`; actuals from the **Actual** scenario.
- Only mutually reconciled, eligible scenario/category lines may enter this file. Unmatched categories must be reported as exceptions, not silently treated as zero.
- Account type must distinguish revenues from expenses. The MTA's `type` classifications require explicit mapping and confirmation before a candidate release is accepted.
- The initial source pipeline targets NREIMB (non-reimbursable) accrual financials, not a blended mix of NREIMB + REIMB.

## Ridership: ridership.csv

Columns:
`period,agency,comparison_trips,actual_trips,comparison_basis,source_ref`

- `comparison_basis` is **prior_year_same_month** (and nothing else), using actual recorded trips from the same MTA mode/agency 12 months before.
- The official source has only month, agency, ridership. **It does not have budgeted ridership.** This is a growth comparison, not a budget variance.

## Overtime: overtime.csv

Columns:
`period,agency,scheduled_hours,unscheduled_hours,total_hours,source_ref`

- Source fields are scheduled_overtime, unscheduled_overtime, total_overtime, aggregated by matching agency and period.
- Each raw row and each monthly total must reconcile scheduled + unscheduled = total.
- These are **hours**, never payroll dollars.

## Raw API sources

- Statement: https://data.ny.gov/resource/yg77-3tkj.json
- Ridership: https://data.ny.gov/resource/xfre-bxip.json
- Overtime: https://data.ny.gov/resource/jkya-6vhd.json

An ingestion command saves JSONL source rows under an ignored directory and a metadata/row-count audit report. Raw data is not committed to Git. Agency mappings must be verified against source strings; they must **never** assume LIRR is present in the overtime source.

## Locked releases

Use `python scripts/ingest_mta.py ...` to build a candidate release with source-provenance metadata. The release directory includes `manifest.json` with checksums and counts.

`agentic-fpa --release data/releases/<id> --agency <agency> --period YYYY-MM --dry-run`

The agent verifies the release manifest **before each invocation** and will not retrieve any live API records at runtime. To adopt updated data, create a new ID, compare results, reconcile to the MTA's official reports, and explicitly switch to the new release. A release directory is immutable by policy and protected by hashes; for durable preservation, archive its complete bytes in private versioned object storage or as an encrypted archival bundle, not only an expiring CI artifact.

A passing automated hash/shape check is **not** formal accounting reconciliation or human approval. Snapshot manifests are marked `automated_checks_passed_human_reconciliation_pending` until independent financial review.

## Actual/Budget source reconciliation (separate from variance analysis)

Actual is the reported financial outcome; Adopted Budget is the projection for
the same reporting period. **They are not expected to equal each other.**
`variance_usd = actual_usd - budget_usd` quantifies the difference, rather
than detecting a failed reconciliation. Neither scenario is a balancing
counterpart for the other.

For every month and financial class, the reconciliation must prove **two
independent equalities** from the frozen raw source data:

- Source Actual = paired Actual + Actual-only exception amounts.
- Source Adopted Budget = paired Adopted Budget + Budget-only exception amounts.

Both sums use exact Decimal values; an omitted scenario is represented as
**missing**, never a numeric zero. A published zero amount is a valid present
scenario and is not considered missing.

The reconciliation report keeps the source's financial classifications distinct:
`operating_revenue`, `operating_expense`, `debt_service_expense` and
`excluded_non_cash_liability`. Debt service is **not** merged into operating
expense totals; non-cash liabilities are separately enumerated as excluded
source records. Unexpected source types fail validation.

Each paired curated row is independently checked for its fiscal month, agency,
account type, actual, budget and cryptographic `source_ref` fingerprint. The
raw-vs-curated report is `financial_reconciliation.json`, stored with the raw
snapshot, not embedded in the immutable CSV release. Its SHA-256 is recorded in
the release manifest provenance. Changing reconciliation code does not silently
modify an existing frozen release.

The results are **source-to-curated verification only**, not evidence of
agreement to separately published MTA financial statements. Published-statement
tie-out and human review remain distinct requirements.

## Independently published year-end comparison

Use `scripts/reconcile_frozen_mta.py --published-controls
data/external_controls/sir_2024_year_end_nonreimb.json` to compare matching
year-end report financial categories with the original frozen API records.
The MTA annual published report uses millions USD to three decimals. Compare
each scenario to the **same** published scenario after rounding to this scale.

This is a separate audit layer. A mismatch indicates a difference between
published data sources or vintages, **not** an expectation that Actual equals
Budget. The 2024 SIR year-end comparison identifies three API Actual
differences (Farebox Revenue, Claims, Other Business Expenses) requiring
review. See [year-end reconciliation findings](FINANCIAL_RECONCILIATION_SIR_2024.md).

## Research-only acceptance of irreconcilable published Actual differences

For the existing 2024 SIR frozen release, the owner explicitly accepts
three documented API Actual versus preliminary year-end published Actual
differences as a research limitation, with the **unverified** working
explanation of post-close adjustments or dataset-vintage changes. This
does not waive independent reconciliation of the API Actual and Budget to
their archived source. The accepted differences, scope, frozen release ID,
date and qualification are in
`data/external_controls/sir_2024_post_close_research_assumption.json`.

Reconciliation outputs continue to display all source-vs-published mismatches.
The optional `--research-assumptions` flag marks the **exact** documented
differences as accepted **for research only**, rejects unexpected changes,
and does not mark financial-statement reconciliation as complete.

## Versioned FP&A investigation selection policy

Real frozen-release agent runs must supply
`--materiality-policy config/materiality/sir_2024_screening_v1.json` in
addition to the separately trusted manifest lock. The policy includes
per-class absolute cutoffs, relative percentage cutoffs with dollar floors,
and a separate threshold for nonzero Actual against zero Budget.

**This is not audit materiality.** Screen selection does not alter the
curated `financial.csv`, amounts, variances, or `source_ref`; a line
excluded from the investigation shortlist remains available through
unrestricted financial-line retrieval. The policy is pinned to the frozen
source content hash, agency and year and is NOT silently recalibrated.
See [SIR calibration](MATERIALITY_CALIBRATION_SIR_2024.md).
