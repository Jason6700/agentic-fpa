# Unlocked development input gate — implementation and integration verification

**Verification date:** November 18, 2026  
**Change under test:** commit `d51e3a9921b12123553a8e0f1e08538575293e66`  
**Full automated CI:** https://github.com/Jason6700/agentic-fpa/actions/runs/44382424138  
**Archived-source integration:** https://github.com/Jason6700/agentic-fpa/actions/runs/44382693244

## Previous problem

The CLI previously accepted `--data-dir` without `--dry-run`, and the
default demo folder could be used for a live Gemini investigation. That meant
model outputs from unverified, mutable CSV files could be confused with results
from an independently pinned MTA source snapshot. Programmatic callers could
also construct the production agent from an ordinary FinanceStore.

## Implemented gates

1. Any non-dry-run CLI invocation without `--release` is rejected immediately.
2. Frozen release paths require both the independently stored `--release-lock`
   and separately versioned `--materiality-policy`, and both are verified
   against the release before the model can be constructed.
3. `--data-dir` is accepted **only** with **both** `--dry-run` and
   `--dev-unlocked-data`. No implicit development-to-Gemini path exists.
4. Default `--dry-run` still allows deterministic synthetic demos without an
   external source. Unlocked development outputs carry
   `research_data_eligible=false` and `llm_execution_enabled=false`.
5. `build_agent` independently requires process-local
   `VerifiedReleaseProvenance` produced by the verified `load_release`
   with a versioned materiality policy. Direct
   `FinanceStore.from_directory` cannot construct the live agent.
6. Simulated executors remain supported by explicit test injection in the
   agent function. This is for offline validation, not a Gemini execution mode.

## Verified behavior

CI passed **103 tests on Python 3.11 and 3.12**, including regression checks
for missing releases, unlocked model calls, omitted trust pins, absent
development opt-in, synthetic-only dry runs, policy mismatch and tampered
curated files.

The archived-source integration retrieved the **existing** SIR 2024 candidate
from GitHub Actions artifact storage. It did not re-fetch or alter MTA data.

| Integration scenario | Verified result |
|---|---|
| Frozen release + independent lock + calibrated policy + dry-run | PASS; 9 January investigations |
| Live mode with `--data-dir` set to the actual frozen directory | REJECTED before Gemini |
| Unlocked CSV path with dry-run but no development opt-in | REJECTED |
| Explicit dry-run development mode | ALLOWED, `research_data_eligible=false` |
| Direct Gemini factory with a CSV-loaded FinanceStore | REJECTED without API call |

The integration workflow's temporary branch-scoped push trigger was restored
to manual-only after passing. The production snapshot acquisition workflow on
`main` remains manual-only.

## What this does NOT establish

No Gemini API call occurred in this integration check. Live model efficacy
and the 20-case evaluation remain to be tested. Process-local provenance is
an application guard, not an OS sandbox or a cryptographic defense against
an operator who can intentionally modify Python code or in-memory objects.
The research-only acceptance of known MTA source-vintage differences remains
unchanged. No accounting adjustments, source files, thresholds or frozen
release IDs were modified.
