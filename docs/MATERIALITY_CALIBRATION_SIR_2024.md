# FP&A materiality screening calibration — 2024 Staten Island Railway

**Status:** Version 1 proposed and calibrated for reproducible agent investigation.
**Scope:** 2024 SIR (`NREIMB`), 216 matched monthly Actual/Adopted Budget
comparison lines, 12 months, official **frozen** NY Open Data release.
**Policy:** [sir_2024_screening_v1.json](../config/materiality/sir_2024_screening_v1.json)
**Frozen source fingerprint:** `82da89c2a46b862c1de2ff3e5b9262854a56f61de605aa82a03c5a88b24698d2`
**Calibration source:** `mta-sir-2024-candidate-g44139881966a1-h82da89c2a46b862c`.

## Meaning and scope

**FP&A investigation screening is NOT audit materiality.** This policy
selects potentially consequential monthly budget-to-actual variances for
management investigation. It neither claims the differences are misstatements
nor establishes a materiality threshold under auditing standards.

The user-approved financial data basis remains unchanged: the adopted budget
is the planning benchmark; the Actual is the observed financial result; and
`Actual - Budget` is the variance. Favorable status continues to use the
existing revenue/expense sign convention. No forecasting is added.

This is an **in-sample research calibration**, performed on 2024 SIR data
to obtain a manageable review queue while recovering important category-relative
variances missed by the former global threshold. It is not an independently
validated optimum, and case selection must not be mistaken for independent
evaluation of agent accuracy.

## Recommended versioned class rules

For each nonzero budget line:

`selected = |Actual - Budget| >= absolute_cutoff OR
(|Actual - Budget| >= relative_floor AND |Actual - Budget| / |Budget| >= percent_cutoff)`

| Financial class | Absolute cutoff | Relative cutoff | Relative dollar floor | Zero-budget activity floor |
|---|---:|---:|---:|---:|
| Operating revenue | $75,000 | 15% | $25,000 | $5,000 |
| Operating expense | $150,000 | 25% | $50,000 | $10,000 |
| Debt service expense | $250,000 | 25% | $75,000 | $25,000 |

A zero budget uses an **explicit amount trigger**, not a fabricated percentage.
Zero-budget activity below its class floor remains visible in `all_variances`
and `get_financial_line`, but is not automatically queued. Source absence of a
budget counterpart is **not** zero budget; such lines remain outside the
paired dataset and in the separate reconciliation exception schedule.

Class assignment uses the MTA curated category hierarchy. Debt service is
**not** bundled with operating expense screening. All comparisons use
unrounded Python `Decimal` values; two-place display rounding is applied
only after selection.

## Historical sensitivity / review volume

Baseline previous rule: **$100,000 AND 5%** for all financial classes.

| 2024 monthly observations | Old rule | Calibrated v1 |
|---|---:|---:|
| Operating revenue (24 observations) | 5 | 19 |
| Operating expense (168 observations) | 75 | 96 |
| Debt service (24 observations) | 19 | 16 |
| **Total selected (216)** | **99** | **131** |
| Average investigations / month (12 months) | 8.25 | 10.92 |

- **37 newly selected** relative to the old rule.
- **5 previously selected** are no longer automatically selected under the
  class-sensitive thresholds. They are **not deleted or hidden**: the
  unrestricted financial-line tool can still retrieve them.
- January 2024 selection increases from 7 of 18 lines to 9 of 18.
- Specifically, January SIR **Farebox Revenue** shortfall **$86,343.95**
  (22.14%) is now selected for investigation; previously it was omitted.
- Monthly v1 screening load ranged from 7 to 16 of 18 lines. This is a
  workable initial queue but should be reconsidered for another agency or year.

The thresholds were chosen using actual observed 2024 SIR category scales and
an explicit investigation-volume comparison, **not** an assertion that these
are generally accepted audit or accounting materiality cutoffs. Revenue receives
a lower dollar floor because its monthly budget base is smaller and its
operating indicators are central to the agent's research questions. Debt
service receives a separate higher absolute threshold to avoid equating
financing costs with routine operating expense drivers.

## Release binding and reproducibility

- The policy is versioned separately from the immutable MTA dataset.
- It pins the **full source content SHA-256** and requires matching agency
  `SIR` and fiscal year `2024` before the frozen agent will run.
- The CLI requires both the independently trusted `--release-lock` and
  `--materiality-policy` for a real frozen release.
- Every selected row reports its class and the deterministic trigger(s)
  (`absolute_amount`, `relative_with_de_minimis_floor`, or
  `unbudgeted_activity`), as well as the policy ID and existing source ref.
- The policy file checksum, dataset manifest checksum, code commit and
  Gemini model version should be recorded with every evaluation result.
- Legacy $100k AND 5% logic is retained only for synthetic/demo backward
  compatibility; the research CLI cannot silently fall back to it.

To reproduce the comparison after restoring the archived dataset:

```powershell
python scripts/calibrate_materiality.py --release data/releases/mta-sir-2024-candidate-g44139881966a1-h82da89c2a46b862c --release-lock locks/mta-sir-2024-candidate-g44139881966a1-h82da89c2a46b862c.json --materiality-policy config/materiality/sir_2024_screening_v1.json --output reports/sir-2024-materiality-calibration.json
```

The script is read-only with respect to `data/releases`, and tests are
separate from the frozen input. This is a fixed initial policy for the
research exercise, **not dynamically computed** when the agent runs.

**Evaluation caveat:** Because the policy was tuned on the same 2024 data,
agent evaluation must use independently verified factual answers and include
both selected and unselected examples. Do not present the 131-case screen as
an independent proof of optimal detection performance.

## Verified integration results — November 18, 2026

The calibrated selection code and its frozen-release CLI were exercised against
the **original archived 2024 SIR dataset**, not a live API refresh:

- [Integration run](https://github.com/Jason6700/agentic-fpa/actions/runs/44376169562)
  **passed** with the independently pinned dataset and this versioned policy.
  Confirmed 216 rows, 99 legacy selections, 131 calibrated selections,
  37 newly selected lines, five previously selected lines removed from the
  automatic shortlist, and 12 monthly periods.
- The deterministic agent CLI loaded the locked archive with
  `--materiality-policy`, verified the source fingerprint, and selected
  **9 January** investigation lines including Farebox Revenue.
- [Full Python CI](https://github.com/Jason6700/agentic-fpa/actions/runs/44375899721)
  passed **70 tests on Python 3.11 and Python 3.12**.
- The full calibration report was preserved as an Actions artifact named
  `sir-2024-materiality-calibration-verification` (short-lived, retention
  seven days). The source, manifest, and locked files were not modified.
- The temporary integration branch workflow was restored to **manual-only**.
  The production MTA ingestion workflow on `main` remains manual-only.

**Disposition:** Version 1 is suitable as the fixed FP&A investigation
screening policy for the existing 2024 SIR research snapshot. It is **not**
an audit-materiality standard and is not evidence of independent agent
evaluation performance.
