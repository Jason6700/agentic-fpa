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
