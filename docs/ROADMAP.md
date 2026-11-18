# Brown research and portfolio roadmap

Original timeline: October 3 – December 8, 2026. Dec 8 is the course submission deadline. The following reflects **repository implementation**, not completion of the academic assessment.

- [x] Python project, LangChain tool orchestration scaffold, Gemini configuration
- [x] Validated financial engine and synthetic unit fixtures
- [x] Three official MTA API source definitions and paginated retrieval code
- [x] Source-aware financial/adopted-budget transformations with exceptions report
- [x] Corrected ridership prior-year comparison contract
- [x] Overtime hour reconciliation and agency mapping validation
- [x] Release hash manifests and immutable release selection
- [x] Source discovery and candidate ingestion GitHub Actions workflow
- [ ] Inspect the actual API download and confirm agency / financial scenario mappings
- [ ] Obtain and archive the first verified real MTA release with raw records
- [x] Reconcile selected agency Actual and Adopted Budget independently to frozen official MTA API records
- [x] Compare with 2024 SIR preliminary year-end published report and document 3 open differences
- [x] Record explicit research-only acceptance of unverified post-close/reporting-vintage differences
- [ ] Independent final financial-statement reconciliation (not possible with currently available post-close records; disclosed limitation)
- [ ] Commit a small, attributable, fixed REAL MTA sample after verifying it
- [x] Calibrate versioned class-specific FP&A investigation screening to frozen 2024 SIR data
- [ ] Run Gemini with real locked data and document tool traces
- [ ] Evaluate 20+ independently validated cases, including repeated runs
- [x] Deterministic tool-observed claim validation, structured evidence drafts and local self-attested human review decision record
- [ ] Authenticated reviewer approval workflow, durable persistent audit trail and UI (not yet implemented)
- [ ] Final project documentation and portfolio-ready demonstration

The initially implemented automation **never refreshes a live agent**. It only runs a separate acquisition/diagnostic job when intentionally dispatched or when ingestion code changes are pushed. The frozen release is read from its explicit version path.
