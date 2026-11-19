# Frozen dataset policy

The normal analysis path is offline and read-only. An analyst explicitly selects a previously generated release via --release; there is no updater or scheduled refresh in the agent process.

## Release creation

1. Choose a **fixed time interval**, explicit agency mappings, fiscal/financial-plan-year and budget scenario. Download from the three official NY Open Data Socrata APIs only when deliberately running ingestion.
2. Save full raw API records, request parameters, dataset metadata and source counts outside Git, preserving provider names. Validate source metadata did not change during paginated retrieval.
3. Normalize fields into three curated CSVs, reconcile balances, document missing category pairs and missing operational joins, and produce quality-control outputs.
4. Freeze a new **automatically generated, run-unique release ID** derived from a human-readable prefix, GitHub Actions run ID, run attempt, and a SHA-256 fingerprint of raw/curated files plus transformation settings. On local runs, use a random UUID-based invocation token. A user-supplied static `--release-id` is no longer accepted: use `--release-prefix`.
5. **Reserve the issued ID in the repository's Git tag registry** under `mta-dataset/<release_id>`. The annotated tag records the manifest SHA-256, data fingerprint, GitHub run ID and attempt; pushing an already-reserved tag must fail. The registry persists after a runner is destroyed or an Actions artifact expires.
6. Obtain a human review of finance scenario classification, sign conventions, aggregation and comparison to MTA published primary reports. Record signoff separately.
7. Archive the **complete raw+curated package** in a private durable versioned store, retaining its manifest and source records. Git records code and optionally small attributed sample exports; GitHub Actions artifacts expire and are not suitable as the sole archival location.

## Model evaluation

Every evaluation record should include release ID, the three source hashes, prompt version, model identifier, code commit and an independent reference answer. Running the agent again with the same release cannot silently consume updated MTA records.

## Revisions

Do not edit or replace an existing release. Create a new release ID, run reconciliation and regression tests, then switch the CLI's --release argument only with explicit user intent. A new MTA source update never changes the selected release automatically.

## Generating a candidate release

```powershell
python scripts/ingest_mta.py freeze --year 2024 --plan-year 2024 --release-prefix mta-sir-2024-candidate --financial-agency SIR --ridership-agency SIR --overtime-agency SIR
```

The script prints the full `release_id`. In GitHub Actions it has the form `mta-sir-2024-candidate-g<RUN_ID>a<ATTEMPT>-h<DATA_HASH_PREFIX>`. A rerun increments `ATTEMPT`, so even unchanged source bytes cannot reuse the identifier. Local execution uses a UUID-based token instead of the GitHub run ID.

Existing historical release `mta-sir-2024-candidate-v1` is preserved and remains readable, but future automated releases use generated IDs. The Git tag is a **name reservation/record**; it does not archive data bytes or provide independent manifest integrity guarantees. Private source and curated archives must still be preserved separately.

## Independent manifest authentication (trusted release locks)

A CSV file and `manifest.json` can be altered together while still passing
**internal** checksum checks. To prevent the agent from trusting those
self-reported hashes, normal frozen-release loading now requires a
**separately versioned SHA-256 pin**:

- `verify_candidate_release(path)` checks internal shape, counts, and CSV hashes
  for ingestion candidates. Its result is NOT proof against tampering with
  both manifest and CSVs.
- `verify_release(path, trusted_manifest_sha256=...)` compares the actual
  manifest bytes to a 64-character SHA-256 value obtained from independently
  trusted, reviewed source history. It rejects a changed manifest **before**
  accepting the CSV hashes inside it.
- `load_release` requires the same independent pin; missing pins are rejected.
- The `agentic-fpa --release` CLI requires `--release-lock`. This lock must
  be a separate file outside the release directory. Its release ID must match
  the requested directory, and its manifest SHA-256 must match exactly.
- The initial independently recorded hashes reside in `locks/*.json` in
  **Git**, separate from the dataset archive. The two integration-run pins
  were cross-checked against their annotated Git tag objects, and the
  legacy version is pinned from the preserved source documentation.

Example:

```powershell
agentic-fpa --release data/releases/mta-sir-2024-candidate-v1 --release-lock locks/mta-sir-2024-candidate-v1.json --agency SIR --period 2024-01 --dry-run
```

For **new** candidate releases, check `manifest_sha256` in the independently
retrieved annotated Git tag and review the frozen candidate; then commit a
new lock to a trusted Git commit. Never auto-load a pin from the downloaded
dataset's own `manifest.json`, and never generate and accept an automatic
lock in the same untrusted code path. Record the SHA of the reviewed Git
commit in the research evidence ledger.

**Threat boundary and limitation:** This prevents tampering confined to the
dataset archive, even if the attacker rewrites the manifest and all its
self-reported hashes. It does **not** prevent an attacker with permission to
rewrite the trusted Git registry, nor does it prove the original publisher
was uncompromised. The private repository's GitHub ruleset API currently
reports that rulesets require a plan upgrade or public visibility, so protected
branch/tag controls could not be enabled through this connection.
For protection against a compromised Git registry, use independently
controlled cryptographic signing keys or separately immutable trust storage.
The locks are **candidate data integrity pins**, not accounting approvals.

## Financial source reconciliation

The `freeze` operation now produces `raw/<release-id>/financial_reconciliation.json`
and refuses to publish a candidate if a paired amount, source reference or
scenario population fails to tie to the original source rows. Source Actual and
Adopted Budget are independently reconciled. Their actual-minus-budget
**variance does not need to equal zero**.

To audit a previously frozen release without changing its bytes:

```powershell
python scripts/reconcile_frozen_mta.py --release data/releases/<release-id> --release-lock locks/<release-id>.json --raw-dir data/raw/<release-id> --output reports/<release-id>-financial-reconciliation.json
```

This verifies the independent release lock and original raw-source SHA-256
before calculating the report. An archived source may legitimately contain
Actual-only or Budget-only categories, listed explicitly as exceptions.
`source_to_curated_pass_human_statement_tieout_pending` does **not** certify
agreement to independently published MTA financial statements or establish
accounting signoff. Existing releases are never modified by this process.

## Verified November 2026 SIR 2024 original archive retention

The two original source/curated releases from GitHub Actions run `44139881966` (attempts 1 and 2) were downloaded **before November 24, 2026 artifact expiry** and saved to persistent ChatGPT Library, `/Agentic FP&A/Frozen MTA Archives/`. A byte-for-byte readback verified the original ZIP SHA-256, and every CSV/JSONL hash and count was checked against manifest and source audit. The separate Git trust pins matched both original manifest hashes. Exact recovery commands, archive hashes, library filenames and caveats appear in [FROZEN_ARCHIVE_RECOVERY.md](FROZEN_ARCHIVE_RECOVERY.md), with machine-readable source file hashes at [sir_2024_archives.json](../data/archive_registry/sir_2024_archives.json).

**An additional independently controlled backup remains recommended.** The Library copy resolves the impending Actions artifact expiration as the only-copy risk, but Library storage alone is not WORM/immutable and is not a substitute for a separate offline or cloud backup under the project owner's account. Do not modify original releases to incorporate later close adjustments.

## Pinned ingestion environment for future candidates

The manual MTA acquisition workflow uses the checked-in `uv.lock`, refuses
stale resolution via `uv lock --check`, installs with
`uv sync --locked --no-dev --python 3.11`, and invokes every Python
discovery/freeze/verification command inside that environment. A separate
`mta_dependency_environment.json` file is included in each **new**
candidate artifact, with the exact `uv.lock`/project file hashes and
execution context. The corresponding **new** annotated Git tag also contains
`uv_lock_sha256`.

This control applies to future intentionally dispatched candidate runs;
it **does not** re-download, modify or re-freeze the already-preserved
2024 SIR research data. CI smoke-tests CLI command parsing offline.
