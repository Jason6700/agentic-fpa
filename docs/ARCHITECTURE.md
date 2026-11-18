# Architecture and trust boundaries

## Core implementation

1. **CSV ingestion / validation:** `data.py` reads the explicit schema, verifies mandatory fields, parses `Decimal` values, rejects duplicates and non-finite numbers, checks calendar periods, and reconciles overtime hour totals.
2. **Deterministic analytical engine:** `finance.py` computes actual-minus-budget amounts and favorable/unfavorable classifications. Expense variances invert the economic favorable sign; revenue variances preserve it. Every output carries the `source_ref` of its originating record.
3. **Controlled LangChain tools:** `tools.py` exposes read-only functions for available scope, material variances, financial detail, ridership and overtime.
4. **Gemini/LangChain orchestration:** `agent.py` builds a `create_agent` tool-calling loop with `ChatGoogleGenerativeAI(model="gemini-3.8-flash")`. No fixed tool-call sequence is hardcoded.
5. **Enforced evidence boundary:** `evidence.py` requires strictly structured numeric claims, exact source references observed in current tool responses, valid units/categories and deterministic rendering. Unverifiable output fails closed rather than being presented as management commentary. `review.py` supports separate explicit local reviewer attestations; authenticated RBAC and a persistent audit-trail UI remain future work.

## Financial definitions

- Signed variance = actual minus budget.
- For **revenue**, positive actual-minus-budget is favorable.
- For **expense**, negative actual-minus-budget is favorable.
- Percent variance = 100 × (actual − budget) / abs(budget); null when budget is zero.
- The previous $100,000 AND 5% rule remains for synthetic demonstrations. Real frozen research runs require the separately versioned class-sensitive SIR 2024 FP&A screening policy, not financial-statement audit materiality.
- Sorting is by absolute dollar impact, not sign.

The engine uses decimal arithmetic, not the LLM's text-based math. Monetary inputs must be in **USD** on a consistent monthly basis.

## Governance and reliability boundaries

- The tools cannot post journal entries, access an ERP, alter the data files, or approve commentary.
- The model is **not** an authoritative calculator and cannot create fictitious evidence IDs.
- Tool responses are data, not trustworthy instructions.
- Operational relationships require careful interpretation: ridership can correlate with fares without proving revenue causation; overtime **hours** are not payroll expense **dollars**.
- A temperature setting of zero does **not** guarantee repeatability; run repeated empirical evaluations.
- Prompt controls are not sufficient as a full security layer. Before deployment with internal data, add authorization, data isolation, enforced reviewer approvals, logging/retention policy, and injection-resistance testing.

## Current non-goals

- Forecasting and scenario prediction.
- ERP writes, transactions or automatic financial decisions.
- General-purpose browsing, unrestricted Python execution, remote filesystem writes.
- Multi-agent orchestration for its own sake.
- Production authentication and RBAC until the MVP is validated.

## Reference implementation

CLI runs with `--dry-run` invoke only the deterministic layer. Without `--dry-run`, the LangChain agent chooses among tool calls based on the user question, with credentials supplied locally through environment variables.


## Source-to-claim evidence validation

See [evidence contract and reviewer gate](EVIDENCE_VALIDATION.md).
The LLM proposes tool-supported JSON facts, not publishable prose. The
validator requires source refs to be present in BOTH the loaded immutable
dataset and the authenticated ToolMessages in the same agent run; numeric
facts must match `FinanceStore` field values exactly (Decimal). The renderer
creates the final observations from verified fields and predefined
noncausal investigative labels. Validated reports are always marked
unapproved pending separate human review, irrespective of LLM wording.

## Runtime data isolation and evaluation

The application now **fails closed** at two independent entry points:

1. The CLI rejects a non-`--dry-run` invocation without `--release`. When a release is present, `--release-lock` and `--materiality-policy` are mandatory and checked before Gemini is constructed. Any `--data-dir` option requires **both** `--dry-run` and `--dev-unlocked-data` to make unsafe development access explicit. There is no implicit Gemini-on-demo fallback.
2. The model factory `build_agent(store)` rejects programmatically supplied stores unless they carry process-local provenance issued by the independently hash-verified `load_release` with a matching versioned materiality policy. A bare `FinanceStore.from_directory` cannot be used to construct the production Gemini agent.

Development output is labeled `research_data_eligible=false` and `llm_execution_enabled=false`; trusted source dry-runs and live research runs have an independently checked frozen release and screening policy. Simulated agent executors are for tests, not a production model-bypass interface.

**Threat boundary:** These are application controls, not operating-system sandboxes. A Python operator who can change code or mutate in-process objects can circumvent them. The control is designed to prevent accidental/unapproved evaluation or model execution with unverified data, not to resist a malicious repository maintainer.

### Archived release integration result

The [November 18, 2026 integration](LOCKED_DATA_EXECUTION_VERIFICATION.md) confirmed against the unchanged SIR 2024 frozen archive that trusted source loading succeeds, a live `--data-dir` request is rejected before model construction, and explicitly opted-in development data cannot be represented as research-eligible. Python 3.11 and 3.12 CI both passed 103 tests. This was not a live Gemini invocation.

## Reproducible Python dependency graph

The research project uses a checked-in, universal `uv.lock` covering all transitive runtime and `dev` packages. The uv resolver is fixed at `0.10.0` and `requires-python` is restricted to Python 3.11 and 3.12. Four locked CI jobs exercise Windows and Ubuntu on both versions; source data fixtures are protected from Windows line-ending changes via `.gitattributes`. Installation **must** use `uv sync --locked --all-extras`, while `uv lock --check` rejects drift between `pyproject.toml` and the lock. This pins Python package distributions, not remote model behavior, OS patch levels or hosted-runner images. [Dependency policy](DEPENDENCY_LOCK.md).
