# 2024 SIR financial reconciliation: frozen candidate audit

**Scope:** Staten Island Railway (SIR), FY 2024, financial plan year 2024, `NREIMB`, `Actual` versus `Adopted Budget`.

**Frozen candidate:** `mta-sir-2024-candidate-g44139881966a1-h82da89c2a46b862c`  
**Trusted manifest lock:** `locks/mta-sir-2024-candidate-g44139881966a1-h82da89c2a46b862c.json`  
**Source-to-curated integration run:** https://github.com/Jason6700/agentic-fpa/actions/runs/44154623077  
**Published-control comparison run:** https://github.com/Jason6700/agentic-fpa/actions/runs/44155590248  
**Published reference:** [MTA 2024 SIR Year-End Report, Non-Reimbursable Accrual Statement of Operations by Category](https://www.mta.info/document/173941), report dated April 15, 2025.

## Financial meaning

The Adopted Budget is an adopted projection and **is not expected to equal Actual**.
The agent calculates actual-minus-budget variance only for financial categories
present in **both** scenarios. The reconciliation below **independently**
tests each scenario against the original archived NY Open Data source.

## Source-to-curated result — PASS

- 492 in-scope source records: 252 Actual and 240 Adopted Budget.
- 48 non-cash-liability source records separately disclosed and excluded from
  the operating FP&A variance subset.
- 216 matched Actual/Budget financial categories in curated CSV, comprising
  12 months of operating expenses, revenues and separately labeled debt service.
- 12 monthly Actual-only **Reimbursable Overhead** entries have no corresponding
  Adopted Budget record in the selected source. Combined Actual **$14,976.07**.
  They are listed as missing-counterpart exceptions; their budget is **null**,
  not $0, and no variance is invented.
- Every paired record's Actual, Budget and `source_ref` agreed with archived
  original records. All **monthly, scenario-specific source-to-curated
  reconciliation differences equal $0.00**.

### Annual source summary (USD)

| Financial class | Source Actual | Source Adopted Budget | Matched Actual | Matched Budget | Paired Actual minus Budget |
|---|---:|---:|---:|---:|---:|
| Operating revenue | $6,054,068.64 | $6,447,340.00 | $6,054,068.64 | $6,447,340.00 | -$393,271.36 |
| Operating expense | $78,233,721.85 | $76,934,966.24 | $78,218,745.78 | $76,934,966.24 | +$1,283,779.54 |
| Debt service expense (separate) | $8,705,187.80 | $13,625,886.78 | $8,705,187.80 | $13,625,886.78 | -$4,920,698.98 |

Excluded **non-cash liabilities**, tracked separately: Actual $27,876,723.25;
Adopted Budget $28,673,451.72. Do not merge into operating expenses.

These are **source snapshot amounts**, not approved financial-statement totals.

## Independent year-end report — 3 open Actual differences

The MTA-published year-end report shows dollars in **millions to three decimals**.
We transcribed 16 line-level Actual and Adopted Budget controls into
`data/external_controls/sir_2024_year_end_nonreimb.json`.
Comparison rounds API dollar amounts to the same published precision, comparing
Actual to published Actual and Budget to published Budget **separately**.

13 controls pass both comparisons. Three published **Actual** controls differ
beyond rounding:

| Ledger category | Published Actual ($M) | API Actual minus published Actual (USD) | Published Budget check |
|---|---:|---:|---|
| Farebox Revenue | $3.439M | +$426,605.14 | Within published rounding |
| Claims | $2.731M | +$4,499,978.00 | Within published rounding |
| Other Business Expenses | $0.497M | +$426,403.55 | Within published rounding |

This is **not** a failure because Actual differs from Budget. Instead, the
archived API Actual values differ from the published **year-end Actual** values
for these lines, despite matching the API snapshot exactly.

The published MTA report states its Actuals are from a preliminary close and
do not include post-close adjustments. **We have not verified the cause** of
these three differences; possible data vintage or post-close changes must
not be presented as an established explanation.

**Status:** Source-to-curated reconciled. The three published year-end
Actual differences remain **unexplained**, but have been **explicitly accepted
for research use with disclosure** (see research assumption disposition below).
Do not certify the dataset as fully financial-statement reconciled or rewrite
immutable historical records.

## Research assumption and disposition — accepted limitation (November 17, 2026)

The project owner has decided to proceed because the final post-close
adjustments are unavailable for independent verification. For purposes of
this Brown research project, the three discrepancies are **accepted as a
documented data-vintage/post-close limitation**, not cleared as matching
published financial statement totals.

- **Working explanation (unverified):** Subsequent post-close adjustments
  and/or different reporting vintages may account for the differences between
  the frozen Open Data snapshot and the previously published preliminary
  year-end report. The exact cause has not been established.
- **Authoritative research input:** The existing 2024 SIR frozen MTA API
  release and its separately pinned SHA-256 manifest remain unchanged. Do
  not blend alternative Actual values from the year-end PDF into the dataset.
- **Preserved exceptions:** Farebox Revenue +$426,605.14; Claims
  +$4,499,978.00; Other Business Expenses +$426,403.55 (API Actual minus
  preliminary published Actual). These are not balanced or written off.
- **Use authorized:** Reproducible FP&A variance analysis, agent testing,
  research comparisons, and the capstone demonstration, subject to clear
  dataset-provenance and limitation disclosure.
- **Not authorized:** Claiming the three differences have been definitively
  explained, that the final post-close entries are known, or that the frozen
  API figures have been audited/reconciled to final published financial
  statements.

The machine-readable decision is at
`data/external_controls/sir_2024_post_close_research_assumption.json`.
When provided to the reconciliation script, the policy must match this
**exact release ID** and the precise three observed Actual differences.
New differences, changed dollar amounts, or unexpected Budget mismatches
invalidate the decision and must not be silently waived.

This disposition is a documented **research limitation acceptance**, not a
retrospective accounting adjustment or audited financial-statement signoff.

**Verification of decision against archived records:** The
[historical integration run](https://github.com/Jason6700/agentic-fpa/actions/runs/44161423608)
passed using the unchanged, independently pinned frozen 2024 SIR release.
It verified exactly three explicitly authorized exceptions, reported
`research_evaluation_permitted=true`, `cause_verified=false`, and
`formal_financial_statement_reconciliation=not_achieved`. The original
`source_vs_published_exceptions_require_review` comparison remains intact.
The [Python CI run](https://github.com/Jason6700/agentic-fpa/actions/runs/44161215274)
passed all **59** tests on Python 3.11 and 3.12. No post-close entries
were reconstructed or added to the frozen files.

## Reproduction

Retrieve the exact archived source+curated bundle and keep it outside Git.
From a checkout of the pinned source code version:

```powershell
python scripts/reconcile_frozen_mta.py --raw-dir data/raw/<release-id> --release data/releases/<release-id> --release-lock locks/<release-id>.json --published-controls data/external_controls/sir_2024_year_end_nonreimb.json --research-assumptions data/external_controls/sir_2024_post_close_research_assumption.json --output reports/sir-2024-financial-review.json
```

The command checks the trusted manifest and raw source SHA-256 before doing
either reconciliation. No refreshed MTA records are downloaded.

The test harness verifies financial categories, mismatched/missing scenarios,
zero-valued budget entries, numeric integrity, and evidence fingerprints.
The published-control comparison explicitly reports discrepancies rather than
modifying source amounts.
