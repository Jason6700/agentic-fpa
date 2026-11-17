# Architecture and trust boundaries

## Core implementation

1. **CSV ingestion / validation:** `data.py` reads the explicit schema, verifies mandatory fields, parses `Decimal` values, rejects duplicates and non-finite numbers, checks calendar periods, and reconciles overtime hour totals.
2. **Deterministic analytical engine:** `finance.py` computes actual-minus-budget amounts and favorable/unfavorable classifications. Expense variances invert the economic favorable sign; revenue variances preserve it. Every output carries the `source_ref` of its originating record.
3. **Controlled LangChain tools:** `tools.py` exposes read-only functions for available scope, material variances, financial detail, ridership and overtime.
4. **Gemini/LangChain orchestration:** `agent.py` builds a `create_agent` tool-calling loop with `ChatGoogleGenerativeAI(model="gemini-3.8-flash")`. No fixed tool-call sequence is hardcoded.
5. **Human-reviewed output:** system instructions demand source support, uncertainty, and a draft designation; a formal reviewer approval gate and persistent audit-trail UI remain future work.

## Financial definitions

- Signed variance = actual minus budget.
- For **revenue**, positive actual-minus-budget is favorable.
- For **expense**, negative actual-minus-budget is favorable.
- Percent variance = 100 × (actual − budget) / abs(budget); null when budget is zero.
- Initial configurable-by-constructor materiality rule: **absolute variance ≥ $100,000 AND absolute percent ≥ 5%**. Zero budget waives only the percentage requirement. These are demonstration thresholds, **not an MTA-approved policy**.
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
