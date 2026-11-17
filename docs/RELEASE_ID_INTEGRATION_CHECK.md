# MTA release identity: live integration check

**Date:** November 17, 2026  
**Production code commit under test:** `12017ebbddf25715d80f72073ca07fe00e1e7f11`  
**Result:** **PASS** for distinct IDs on GitHub Actions retry and remote annotated-tag registration.

## Test setup

A temporary integration branch (`integration/release-id-20261117`) was used to start the existing live MTA acquisition and tag-registration steps through a branch-scoped push event. The production `main` workflow remained **manual-only**; afterward, the integration branch's workflow was restored to manual-only as well.

**GitHub Actions run:** https://github.com/Jason6700/agentic-fpa/actions/runs/44139881966

The initial job was rerun through GitHub's workflow-job rerun operation, resulting in **attempt 2 of the same run ID**.

## Observed results

| Property | Attempt 1 | Attempt 2 |
|---|---|---|
| Run ID | `44139881966` | `44139881966` |
| Run attempt | `1` | `2` |
| Status | Success | Success |
| Frozen financial lines | 216 | 216 |
| Ridership months | 12 | 12 |
| Overtime months | 12 | 12 |
| Data content SHA-256 | `82da89c2a46b862c1de2ff3e5b9262854a56f61de605aa82a03c5a88b24698d2` | `82da89c2a46b862c1de2ff3e5b9262854a56f61de605aa82a03c5a88b24698d2` |
| Manifest SHA-256 | `917e5993c3a7983e9af69aca6a34a473e697d5f453cfc07efd12155be164f932` | `9c96806d048de83591f01c7872a53e21d4c87638318b33a4b1debde3a72f90c3` |
| Artifact ID | `14354391426` | `14353084382` |

Issued release IDs:

- `mta-sir-2024-candidate-g44139881966a1-h82da89c2a46b862c`
- `mta-sir-2024-candidate-g44139881966a2-h82da89c2a46b862c`

Both archived candidates were validated by `verify_release`. The manifests differ because their generation metadata differs; their underlying **data content fingerprints are identical**.

## Remote Git tag verification

After both jobs completed, both tag references were independently retrieved from the GitHub Git API. Each is an **annotated tag** recording `manifest_sha256`, `data_fingerprint_sha256`, `github_run_id` and `github_run_attempt`.

- `mta-dataset/mta-sir-2024-candidate-g44139881966a1-h82da89c2a46b862c` — annotated tag object SHA `b085620c50eaab596d6af8ceb6eefafbc4caf01e`
- `mta-dataset/mta-sir-2024-candidate-g44139881966a2-h82da89c2a46b862c` — annotated tag object SHA `a82dca7a96718bacdc2b7b864246bba90c9134fd`

**Conclusion:** Even with the same workflow run ID and identical raw/curated data, the incremented attempt generates a distinct release ID. Both IDs were successfully reserved in the persistent repository tag namespace without overwriting each other. The code's offline regression tests separately cover changes in run IDs and dataset content.

## Scope and limits

- This tested the real MTA API ingestion, frozen candidate creation, manifest verification, artifact upload, and remote Git tag creation.
- The integration trigger was a **push confined to the temporary integration branch**, not a production manual-dispatch event; the executing acquisition and tag steps were the same.
- Tags are a **name registry**, not a data archive. Candidate archives uploaded by Actions have seven-day retention. The previous approved/preserved dataset archives remain separate.
- This does **not** test administrator deletion or forced modification of tags, human financial reconciliation, or integrity of the manifest independent of its trusted registry.
- The new candidate records remain **unapproved for accounting use**.
