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
