# Data contract: curated inputs versus raw MTA data

All three required CSVs live in the directory selected with `--data-dir`. Columns are case-sensitive and should be normalized **before** loading.

## `financial.csv`

`period,agency,category,account_type,budget,actual,source_ref`

- `period`: calendar `YYYY-MM`.
- `agency`: canonical operating agency identifier.
- `category`: stable financial category name.
- `account_type`: exactly `revenue` or `expense` (case-insensitive).
- `budget` and `actual`: USD, signed decimal strings, same accounting basis and period. No commas or currency symbol.
- `source_ref`: row-level verifiable provenance (published dataset URL, identifier, downloaded snapshot version or document/row reference).
- Unique key: (`period`, `agency`, `category`).

## `ridership.csv`

`period,agency,budget_trips,actual_trips,source_ref`

Nonnegative trip counts, unique on (`period`, `agency`). **Do not invent budget trips** when MTA provides only actual trips: leave the dataset out for that agency/month or extend this contract explicitly to support a clearly labeled comparison basis. The current tool expects both.

## `overtime.csv`

`period,agency,scheduled_hours,unscheduled_hours,total_hours,source_ref`

Nonnegative hours; `scheduled_hours + unscheduled_hours == total_hours` is enforced. The `total_hours` column contains **hours**, never dollar amounts or financial variance values. Unique on (`period`, `agency`).

## MTA data engineering work still required

The actual sources identified by the research plan are:

1. MTA Statement of Operations (monthly accrual actual and budget amounts from 2019 onward).
2. MTA Monthly Ridership/Traffic (historical operating volume).
3. MTA Overtime (regular/scheduled/unscheduled labor activity). The MVP currently models only scheduled and unscheduled overtime, not regular hours.

The raw dataset exports are **not yet ingested**. They must be independently acquired and validated. An ingestion adapter should:

- Establish which MTA agency and period keys are truly comparable across each source.
- Determine whether amounts are monthly or year-to-date, whether budget figures are adopted or revised, and whether financial/operational bases are consistent.
- Confirm units, signs, category mappings, cutoffs and published revision dates.
- Exclude unsupported fields rather than supplying guessed data; retain provenance per transformed row.
- Generate a reconciliation report to the authoritative source before writing the three curated CSVs.
- Use an explicit mapping version and a pinned source snapshot for reproducibility.

**Do not pass synthetic `DEMO_TRANSIT` data off as observed MTA results.** This repository's `data/demo/` contents intentionally use `synthetic:` provenance identifiers.
