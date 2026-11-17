# Frozen dataset policy

The normal analysis path is offline and read-only. An analyst explicitly selects a previously generated release via --release; there is no updater or scheduled refresh in the agent process.

## Release creation

1. Choose a **fixed time interval**, explicit agency mappings, fiscal/financial-plan-year and budget scenario. Download from the three official NY Open Data Socrata APIs only when deliberately running ingestion.
2. Save full raw API records, request parameters, dataset metadata and source counts outside Git, preserving provider names. Validate source metadata did not change during paginated retrieval.
3. Normalize fields into three curated CSVs, reconcile balances, document missing category pairs and missing operational joins, and produce quality-control outputs.
4. Freeze a new **unique release ID** with SHA-256 file hashes, source metadata, row counts, and the transformation settings. Refuse to overwrite existing version IDs.
5. Obtain a human review of finance scenario classification, sign conventions, aggregation and comparison to MTA published primary reports. Record signoff separately.
6. Archive the **complete raw+curated package** in a private durable versioned store, retaining its manifest and source records. Git records code and optionally small attributed sample exports; GitHub Actions artifacts expire and are not suitable as the sole archival location.

## Model evaluation

Every evaluation record should include release ID, the three source hashes, prompt version, model identifier, code commit and an independent reference answer. Running the agent again with the same release cannot silently consume updated MTA records.

## Revisions

Do not edit or replace an existing release. Create a new release ID, run reconciliation and regression tests, then switch the CLI's --release argument only with explicit user intent. A new MTA source update never changes the selected release automatically.
