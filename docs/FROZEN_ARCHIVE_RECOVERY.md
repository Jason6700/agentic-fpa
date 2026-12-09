# Frozen SIR 2024 raw and curated archive preservation

> **Final submission — December 8, 2026:** The original attempt 1 archive is included as `SIR_2024_frozen_source.zip` inside the separate `Agentic_FPA_Final_Evaluation_Evidence.zip` supplied with the capstone. Reviewers do not need access to the author's ChatGPT Library. Extract that inner ZIP into the repository root, either rename it to `SIR_2024_original_run_44139881966_attempt_1.zip` or change the `$zip` variable in the restoration commands below. Verify the original ZIP checksum before extraction. The archival history below is retained for provenance, not as a requirement for reviewers. The application can be inspected and its saved evaluation read without a Gemini API key.


**Completed:** November 19, 2026  
**GitHub Actions origin:** run [44139881966](https://github.com/Jason6700/agentic-fpa/actions/runs/44139881966), attempts 1 and 2.  
**Archive registry:** [Machine-readable checksum register](../data/archive_registry/sir_2024_archives.json)

## Why preservation was necessary

GitHub Actions stores the original acquisition ZIPs for seven days, scheduled
to expire on **November 24, 2026**. Git tags, Git commits and the repository's
`locks/*.json` independently identify/hash a release, **but do not store raw
CSV or JSONL source bytes**. A refreshed download from MTA later would not
reproduce the same immutable research input.

## Preservation accomplished

The two **original, unchanged** ZIP artifacts were downloaded, inspected
and saved to persistent **ChatGPT Library**:

`/Agentic FP&A/Frozen MTA Archives/`

| Original attempt | Stored filename | ZIP SHA-256 |
|---|---|---|
| 1 (canonical research release) | `SIR_2024_original_run_44139881966_attempt_1.zip` | `783729468c2c34223881e0d28d56fc4d0611d45bc3c975e7b08dc78753166ec3` |
| 2 (independently identified retry) | `SIR_2024_original_run_44139881966_attempt_2.zip` | `b5cf414b47a4f2ba0eb5381c27ea81f6ecc0aeb7bc42e9c227511dabf2a2ca97` |

These files were **read back from Library**, and their SHA-256 ZIP hashes
matched the downloaded originals exactly. Their **six data files are
byte-identical across the two attempts**, while the run-specific release
IDs, manifest bytes and ZIP hashes are distinct.

The ZIPs each contain unmodified:
- `agentic-fpa-source/raw/<release_id>/financial.jsonl` — 4,752 source records
- `agentic-fpa-source/raw/<release_id>/overtime.jsonl` — 659 records
- `agentic-fpa-source/raw/<release_id>/ridership.jsonl` — 24 records
- `agentic-fpa-source/releases/<release_id>/financial.csv` — 216 paired lines
- `agentic-fpa-source/releases/<release_id>/overtime.csv` — 12 monthly rows
- `agentic-fpa-source/releases/<release_id>/ridership.csv` — 12 monthly rows
- Manifest, audit log, source discovery and freeze metadata

For each release, the actual `manifest.json` SHA-256 matched its **independent
Git trust lock**, and all three curated CSVs matched the per-file hashes, byte
sizes and record counts recorded inside that manifest. All three raw JSONL
files independently matched the acquisition audit's source SHA-256 and row
counts. File SHA-256 values are recorded in the machine-readable registry;
none were inferred from a new API download.

## How to restore attempt 1 on Windows

Use the original attempt 1 archive supplied with the capstone evidence bundle (or the historical archival copy described above). Place it in the local repository root. From a PowerShell terminal in the repository:

```powershell
$zip = ".\SIR_2024_original_run_44139881966_attempt_1.zip"
$expectedZip = "783729468c2c34223881e0d28d56fc4d0611d45bc3c975e7b08dc78753166ec3"
$actualZip = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actualZip -ne $expectedZip) { throw "Frozen source ZIP hash mismatch" }

$releaseId = "mta-sir-2024-candidate-g44139881966a1-h82da89c2a46b862c"
Expand-Archive -LiteralPath $zip -DestinationPath ".\recovery-original" -Force
$root = ".\recovery-original\agentic-fpa-source"
New-Item -ItemType Directory -Force ".\data\raw", ".\data\releases" | Out-Null
if (Test-Path ".\data\raw\$releaseId") { throw "Raw release already exists; do not overwrite" }
if (Test-Path ".\data\releases\$releaseId") { throw "Curated release already exists; do not overwrite" }
Copy-Item -LiteralPath "$root\raw\$releaseId" -Destination ".\data\raw\$releaseId" -Recurse
Copy-Item -LiteralPath "$root\releases\$releaseId" -Destination ".\data\releases\$releaseId" -Recurse

$expectedManifest = "917e5993c3a7983e9af69aca6a34a473e697d5f453cfc07efd12155be164f932"
$actualManifest = (Get-FileHash -LiteralPath ".\data\releases\$releaseId\manifest.json" -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actualManifest -ne $expectedManifest) { throw "Independently trusted manifest SHA mismatch" }

uv run --locked --all-extras agentic-fpa --release "data/releases/$releaseId" --release-lock "locks/$releaseId.json" --materiality-policy config/materiality/sir_2024_screening_v1.json --agency SIR --period 2024-01 --dry-run
```

The complete ZIP SHA-256 check above authenticates the **exact preserved
archive** against the separately recorded registry entry, including raw
source files; the separately pinned manifest authenticates the curated
release. Do **not** generate new or updated source files during restoration.
Use attempt 2 only with the corresponding attempt 2 release ID and Git lock.

## Durability caveat and recommended backup

This immediately eliminates the dependency on the **expiring GitHub Actions
artifact** because the original bytes have been copied to a separate
persistent Library. However, this Library is **not independently controlled,
version-locked/WORM storage**, and the two identical underlying datasets in
that same Library are **not two independent backup providers**.

For high-confidence long-term reproducibility, download **at least attempt 1**
to an independent location under the project's control (e.g. a local
versioned research-data folder plus an independent cloud/backup provider).
Preserve the ZIP unchanged and retain the checksum registry in Git. Optionally
configure immutable object storage or retention policies if available.
The code repository continues to contain **only the reference hashes and
restoration procedure**, not the full raw datasets.
