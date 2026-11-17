# Real MTA data: January 2024 SIR sample

These records were extracted **without synthetic replacement** from the frozen candidate `mta-sir-2024-candidate-v1` generated using NY State Socrata APIs on November 17, 2026. This directory is a **five-line financial sample**, not the full release. It can be loaded with `--data-dir` for local smoke tests, but must not be used as the full financial population or as a full-release verification benchmark.

- Financial: [Statement of Operations](https://data.ny.gov/resource/yg77-3tkj.json), `financial_plan_year=2024`, `fiscal_year=2024`, non-reimbursable accrual, `Actual` versus `Adopted Budget`, monthly budget/actual amounts. Sample includes five of 18 eligible January pairs.
- Ridership: [Monthly Ridership/Traffic](https://data.ny.gov/resource/xfre-bxip.json), prior-year same-month reference; **not a ridership budget**.
- Overtime: [MTA Overtime](https://data.ny.gov/resource/jkya-6vhd.json), scheduled+unscheduled **hours**, not overtime payroll dollars. Sparse source fields were normalized to zero and source floating-point reconciliation discrepancies below 0.000001 hours documented in the release audit.

## Provenance

Full release ID: `mta-sir-2024-candidate-v1`

Frozen **full-release** manifest SHA-256: `c281d7f6668c7a80a2828cd41d3b0fb47cefc71301d84a3846ace5fbcdf27034`

Subset file SHA-256:
- `financial.csv`: `8a9246bb000a819d7dc71b88eb9635d708323d9938ca17622aade84a07ff013c`
- `ridership.csv`: `b576609038c5bb023e3f6eb80a6d49f2dff88eb6128163c83442ca2d0f280722`
- `overtime.csv`: `fa52e5c58eebec27520fc93843e4043c792eb4668ca0d73a1ae6c0ecd3bc7f45`

The complete source+curated release ZIP (including all 216 financial lines, 12 ridership observations, 12 overtime observations, raw JSONL and audit) is archived privately in the project's Google Drive folder, not Git. Existing release files are not modified to incorporate later upstream updates.

**Accounting review status:** Automated schema, join, hour reconciliation and checksum checks passed; independent review of the MTA financial reporting basis, reconciliation to published agency reports and explicit signoff remain pending. Do not present these results as audited financial statements.
