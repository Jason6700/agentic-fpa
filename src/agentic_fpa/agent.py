"""Evidence-constrained LangChain/Gemini orchestration for FP&A drafts.

The model is a selector of claims/hypotheses. It is NOT the authoritative
source of numeric values or of publishable management commentary. The final
output is accepted only after independent tool-observed evidence validation.
"""

from __future__ import annotations

import json
import os
from typing import Any, Mapping

from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI

from agentic_fpa.evidence import (
    PROMPT_VERSION,
    EvidenceValidationError,
    observed_refs_from_messages,
    parse_final_json,
    validate_draft,
)
from agentic_fpa.finance import FinanceStore
from agentic_fpa.snapshot import VerifiedReleaseProvenance
from agentic_fpa.tools import build_tools

SYSTEM_PROMPT = """
You are an FP&A assistant preparing strictly STRUCTURED EVIDENCE suggestions.
You cannot approve financial decisions, create evidence IDs, change source data,
or provide raw prose for publication. You must invoke relevant read-only tools
before citing facts. Copy source_ref, exact metric field, string value, and unit
from actual tool responses. Never guess or calculate authoritative figures.
Stay within the user's specified agency and period.

Return ONLY one JSON object, with EXACTLY these fields and no Markdown:
{
  "schema_version": 1,
  "agency": "<user-specified agency>",
  "period": "<user-specified YYYY-MM>",
  "claims": [
    {
      "kind": "financial",
      "source_ref": "<source_ref copied from a tool result>",
      "category": "<exact category copied from same record>",
      "metric": "actual_minus_budget_usd",
      "value": "<exact decimal string from tool result>",
      "unit": "USD"
    }
  ],
  "investigations": [],
  "review_questions": []
}

Allowed claim kinds/fields/units:
financial: budget_usd, actual_usd, actual_minus_budget_usd (USD);
           variance_pct (percent, only when defined).
ridership: comparison_trips, actual_trips, actual_minus_comparison_trips
           (trips); change_pct (percent, only when defined).
overtime: scheduled_hours, unscheduled_hours, total_hours (hours).
For ridership/overtime set "category": null. Use the source_ref from that
specific operational dataset, not a financial source_ref.
The values must be decimal STRINGS exactly copied from tools. Do not add
unrecognized fields, a prose commentary, a self-approval, or numeric claims
in explanations. Use 1-50 claims. Missing data must not be fabricated.

Optional investigations list items:
{"code":"ridership_revenue_association","source_refs":[
  "<verified revenue source_ref>","<verified ridership source_ref>"]}
{"code":"overtime_expense_association","source_refs":[
  "<verified overtime-expense source_ref>","<verified overtime-hours source_ref>"]}
Both cited sources must have at least one numeric claim in "claims".
These are possible associations to investigate, NEVER proof of causality.

Allowed review_questions codes:
"inspect_transaction_detail", "investigate_farebox_drivers",
"investigate_overtime_mix".
All model output is an UNAPPROVED draft. A separate deterministic validator
will reject invented refs, mismatched values, invalid scope, unsupported units,
unobserved tool evidence, and unbounded prose.
""".strip()


def require_verified_agent_store(store: FinanceStore) -> VerifiedReleaseProvenance:
    """Block live model construction from unlocked or uncalibrated inputs."""
    proof = getattr(store, "_verified_release_provenance", None)
    if (
        not isinstance(proof, VerifiedReleaseProvenance)
        or store.materiality_policy is None
        or proof.materiality_policy_id != store.materiality_policy.policy_id
    ):
        raise RuntimeError(
            "Live Gemini agent requires a verified frozen release and "
            "versioned materiality policy; development CSVs are offline-only"
        )
    return proof


def build_agent(store: FinanceStore):
    require_verified_agent_store(store)
    if not os.getenv("GOOGLE_API_KEY"):
        raise RuntimeError("Set GOOGLE_API_KEY in .env or the environment")
    model = ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
        temperature=0,
    )
    return create_agent(model=model, tools=build_tools(store), system_prompt=SYSTEM_PROMPT)


def run_investigation(
    store: FinanceStore,
    question: str,
    *,
    agency: str,
    period: str,
    data_identity: Mapping[str, Any] | None = None,
    agent_executor: Any = None,
) -> str:
    """Return ONLY machine-validated, unapproved commentary JSON.

    A mocked executor can exercise the complete validation boundary offline.
    For a real executor, the model must first invoke read-only tools that
    actually returned every cited source_ref.
    """
    executor = agent_executor if agent_executor is not None else build_agent(store)
    scoped_question = (
        f"Agency: {agency}; period: {period}. "
        f"Use tools to investigate: {question}. "
        "Return structured evidence JSON only."
    )
    result = executor.invoke(
        {"messages": [{"role": "user", "content": scoped_question}]},
        config={"recursion_limit": 20},
    )
    messages = result.get("messages") if isinstance(result, dict) else None
    if not isinstance(messages, list) or not messages:
        raise EvidenceValidationError("Agent did not return an auditable message sequence")
    structured = parse_final_json(messages[-1].content)
    observed = observed_refs_from_messages(messages)
    trusted_identity = dict(data_identity or {})
    trusted_identity["model_id"] = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
    document = validate_draft(
        structured,
        store,
        agency=agency,
        period=period,
        observed_source_refs=observed,
        data_identity=trusted_identity,
    )
    # Preserve tool name/ID metadata for future evaluation without storing
    # untrusted model prose or relying on the model to self-report tools.
    document["tool_trace"] = [
        {"name": str(getattr(msg, "name", "") or ""), "id": str(getattr(msg, "tool_call_id", "") or "")}
        for msg in messages if getattr(msg, "type", None) == "tool"
    ]
    # Tool trace is part of the verified output identity: regenerate digest.
    from hashlib import sha256
    identity_document = {k: v for k, v in document.items() if k != "artifact_sha256"}
    document["artifact_sha256"] = sha256(
        json.dumps(
            identity_document, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
    ).hexdigest()
    return json.dumps(document, indent=2, ensure_ascii=False)
