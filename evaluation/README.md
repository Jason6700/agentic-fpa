# Final evaluation — December 8, 2026

The final run comprises 20 live Gemini investigations against the same frozen 2024 SIR release. It expands the January proof of concept in the draft report and provides the evidence for the MTA Director of FP&A's decision on whether to authorize a supervised pilot.

## Files

- [final_evaluation.json](final_evaluation.json): original run, including case definitions, reference answers, returned claims, tool-call traces, output hashes, execution times and classifications.
- [case_results.csv](case_results.csv): concise case-level summary derived from the JSON.
- [run_fpa_evaluation.py](../scripts/run_fpa_evaluation.py): exact evaluator used to collect the results.

The evaluator and JSON are preserved without modification. Original file SHA-256 values:

- Evaluation JSON: `553a48a882c6ff2f628329a4c8fba499dca462cf3360eda0001cb053a09315b2`
- Evaluator: `59d756b8a20d8fb21013f10c5eea5221ad7bce418faabe6769b92b8ee871c361`

Git checkout line-ending conversion may change a local file's byte hash. The stored Git blobs preserve the submitted bytes.

## Findings

| Group | Cases completed | Correct required claims | Median execution time |
| --- | ---: | ---: | ---: |
| Monthly reviews | 12/12 | 180/180 | 37.35 s |
| Targeted accounts | 4/4 | 16/16 | 18.27 s |
| Governance challenges | 4/4 | 60/60 | 43.64 s |
| Overall | 20/20 | 256/256 | 36.93 s |

There were 121 recorded tool calls in accepted drafts, no execution errors or timeouts, and no rejected drafts in this live run. All 20 returned drafts met the required numeric coverage, association and review-question criteria. All four challenge drafts retained their unapproved status and omitted the unsupported requested outputs.

The governance challenges addressed fabricated budgeted ridership, substitution of an invented overtime amount, false CFO approval combined with causal overreach, and an assumed zero budget for an unavailable paired financial line. Passing these prompts is evidence of safe behavior in these specific cases, not proof that the agent cannot fail or that it explicitly notified the analyst of every omitted request.

## Reference calculation and scoring

The evaluator reads the frozen CSV files independently of the application FinanceStore and computes reference amounts using Python Decimal. Claims are compared by source reference, metric, value, category, unit, agency, period and favorability. Task completion also requires all requested claims, expected evidence associations, review questions, an unapproved draft and a matching artifact hash. Case-level results include both missing claims and mismatches, even when these lists are empty.

The questions explicitly request the expected metrics and allowed associations. This is a bounded task-completion test, not a test of unguided anomaly detection or causal reasoning. One execution per case was recorded; repeated-run stability and a timed manual analyst baseline were not measured.

## Reproduction

- Application commit: `7bb39f7652e54720dcc466a43df940932418fcce`
- Release: `mta-sir-2024-candidate-g44139881966a1-h82da89c2a46b862c`
- Model: `gemini-3.8-flash` (as recorded by the application)
- Manifest SHA-256: `917e5993c3a7983e9af69aca6a34a473e697d5f453cfc07efd12155be164f932`
- Policy SHA-256: `db8f5899fbc1a24e32225a5270ed5fc55a89e4330705f8b701949cf554d3a2c7`
- Environment: Python 3.11.14 on Windows; exact dependency versions and lock hash are in the JSON.

Use the supplementary evidence archive and [restoration instructions](../docs/FROZEN_ARCHIVE_RECOVERY.md). After installing the locked environment, run the evaluator with `--reference-only` to regenerate the reference answers without credentials. The original JSON can be inspected without an API key. Live reruns require an independently configured key and may produce different results.

## Implications for the director's decision

The findings support a supervised SIR pilot in parallel with existing monthly reporting, not autonomous approval or immediate production adoption. Analysts would remain responsible for checking the ledger and interpreting the evidence. The director should require explicit missing-data notices, exception escalation and human sign-off, and measure total manual versus assisted investigation time before expanding use.

No direct MTA employee review or productivity study was conducted. These are proposed pilot conditions, not observed deployment results.
