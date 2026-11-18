"""Deterministic, fail-closed validation of structured FP&A agent evidence.

No unbounded model-authored prose is published. The model proposes exact claims
that must (1) resolve to the currently loaded FinanceStore, (2) match the
authoritative Decimal/display metrics, and (3) have been observed in a tool
response *during this run*. The renderer owns the numeric commentary.

This validates explicit facts, not causal truth or free-text semantics.
"""

from __future__ import annotations

import hashlib
import json
import re
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping, Sequence

from agentic_fpa.data import DataValidationError
from agentic_fpa.finance import FinanceStore

SCHEMA_VERSION = 1
PROMPT_VERSION = "evidence-contract-v1"
CLAIM_FIELDS = frozenset({"kind", "source_ref", "category", "metric", "value", "unit"})
DRAFT_FIELDS = frozenset({
    "schema_version", "agency", "period", "claims", "investigations", "review_questions"
})
INVESTIGATION_FIELDS = frozenset({"code", "source_refs"})
METRIC_UNITS = {
    "financial": {
        "budget_usd": "USD",
        "actual_usd": "USD",
        "actual_minus_budget_usd": "USD",
        "variance_pct": "percent",
    },
    "ridership": {
        "comparison_trips": "trips",
        "actual_trips": "trips",
        "actual_minus_comparison_trips": "trips",
        "change_pct": "percent",
    },
    "overtime": {
        "scheduled_hours": "hours",
        "unscheduled_hours": "hours",
        "total_hours": "hours",
    },
}
INVESTIGATIONS = {
    "ridership_revenue_association",
    "overtime_expense_association",
}
QUESTIONS = {
    "inspect_transaction_detail": "Review underlying transaction detail for the financial variance.",
    "investigate_farebox_drivers": (
        "Investigate farebox receipts and ridership drivers without assuming causality."
    ),
    "investigate_overtime_mix": (
        "Investigate overtime rate, staffing mix, and hours before attributing expense changes."
    ),
}
_NUMERIC = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?\Z")


class EvidenceValidationError(DataValidationError):
    """Model output cannot be verified against tool-observed source evidence."""


def _fail(message: str) -> None:
    raise EvidenceValidationError(message)


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _money_value(value: Any, where: str) -> Decimal:
    # The LLM must transmit decimal strings, never binary floats or expressions.
    if not isinstance(value, str) or len(value) > 80 or not _NUMERIC.fullmatch(value):
        _fail(f"{where}: numeric claim must be a decimal string")
    try:
        amount = Decimal(value)
    except InvalidOperation:
        _fail(f"{where}: invalid decimal")
    if not amount.is_finite():
        _fail(f"{where}: nonfinite decimal")
    return amount


def _source_catalog(store: FinanceStore, agency: str, period: str) -> dict[str, dict[str, Any]]:
    catalog: dict[str, dict[str, Any]] = {}

    def add(kind: str, value: dict[str, Any], category: str | None) -> None:
        ref = value.get("source_ref")
        if not isinstance(ref, str) or not ref:
            _fail(f"{kind} source reference is absent")
        if ref in catalog:
            _fail(f"Ambiguous source reference: {ref}")
        if value.get("period") != period or value.get("agency") != agency:
            _fail(f"{kind} evidence scope disagrees with requested agency or period")
        catalog[ref] = {"kind": kind, "category": category, "data": value}

    for row in store.all_variances(agency, period):
        add("financial", row, row["category"])
    for kind, getter in (
        ("ridership", store.ridership_metrics),
        ("overtime", store.overtime_metrics),
    ):
        try:
            item = getter(agency, period)
        except DataValidationError:
            continue
        add(kind, item, None)
    return catalog


def observed_refs_from_messages(messages: Sequence[Any]) -> set[str]:
    """Read refs ONLY from authenticated ToolMessages, not AI-authored text."""
    observed: set[str] = set()

    def collect(node: Any) -> None:
        if isinstance(node, dict):
            ref = node.get("source_ref")
            if isinstance(ref, str) and ref:
                observed.add(ref)
            for value in node.values():
                collect(value)
        elif isinstance(node, list):
            for value in node:
                collect(value)

    for message in messages:
        if getattr(message, "type", None) != "tool":
            continue
        body = getattr(message, "content", None)
        if not isinstance(body, str):
            continue
        try:
            parsed = json.loads(body)
        except (json.JSONDecodeError, ValueError):
            continue
        # Tool errors do not constitute validated evidence.
        if isinstance(parsed, dict) and parsed.get("verified") is False:
            continue
        collect(parsed)
    return observed


def _unique_json_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    found: dict[str, Any] = {}
    for key, value in pairs:
        if key in found:
            raise ValueError("Duplicate model JSON key")
        found[key] = value
    return found


def _reject_nonfinite_constant(value: str) -> None:
    raise ValueError(f"Invalid nonfinite JSON constant: {value}")


def parse_final_json(content: Any) -> dict[str, Any]:
    """Strict JSON only. No prose, duplicate keys or model self-attestations."""
    if isinstance(content, list):
        if len(content) != 1 or not isinstance(content[0], dict):
            _fail("Final model output must be a single JSON text response")
        content = content[0].get("text")
    if not isinstance(content, str):
        _fail("Final model output is not a JSON string")
    try:
        parsed = json.loads(
            content, object_pairs_hook=_unique_json_fields,
            parse_constant=_reject_nonfinite_constant,
        )
    except (json.JSONDecodeError, ValueError):
        _fail("Final model output is not valid strict JSON")
    if not isinstance(parsed, dict):
        _fail("Final model output must be a JSON object")
    return parsed


def validate_draft(
    payload: Mapping[str, Any],
    store: FinanceStore,
    *,
    agency: str,
    period: str,
    observed_source_refs: set[str],
    data_identity: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Fail closed unless every declared factual assertion is tool-observed and correct."""
    if not isinstance(payload, dict) or set(payload) != DRAFT_FIELDS:
        _fail("Structured draft must use exactly the supported evidence contract")
    if type(payload["schema_version"]) is not int or payload["schema_version"] != SCHEMA_VERSION:
        _fail("Unsupported evidence schema version")
    if not agency or not period or payload["agency"] != agency or payload["period"] != period:
        _fail("Draft agency/period scope mismatch")
    if not isinstance(observed_source_refs, set):
        _fail("Missing authenticated tool evidence set")

    claims = payload["claims"]
    investigations = payload["investigations"]
    questions = payload["review_questions"]
    if not isinstance(claims, list) or not 1 <= len(claims) <= 50:
        _fail("Draft requires 1-50 supported numeric claims")
    if not isinstance(investigations, list) or len(investigations) > 20:
        _fail("Invalid investigation list")
    if not isinstance(questions, list) or len(questions) > len(QUESTIONS):
        _fail("Invalid review question list")

    catalog = _source_catalog(store, agency, period)
    validated: list[dict[str, Any]] = []
    used: set[tuple[str, str]] = set()
    refs_cited: set[str] = set()
    for index, claim in enumerate(claims):
        where = f"claim #{index + 1}"
        if not isinstance(claim, dict) or set(claim) != CLAIM_FIELDS:
            _fail(f"{where}: unsupported or missing claim fields")
        kind = claim["kind"]
        if not isinstance(kind, str) or kind not in METRIC_UNITS:
            _fail(f"{where}: unknown evidence kind")
        ref = claim["source_ref"]
        if not isinstance(ref, str) or ref not in catalog:
            _fail(f"{where}: invented or missing source_ref")
        if ref not in observed_source_refs:
            _fail(f"{where}: source_ref was not returned by an invoked tool")
        source = catalog[ref]
        if source["kind"] != kind or source["category"] != claim["category"]:
            _fail(f"{where}: source kind or category does not match cited record")
        metric = claim["metric"]
        if not isinstance(metric, str) or metric not in METRIC_UNITS[kind]:
            _fail(f"{where}: unsupported metric for {kind}")
        if claim["unit"] != METRIC_UNITS[kind][metric]:
            _fail(f"{where}: unit disagrees with authoritative metric")
        actual = source["data"].get(metric)
        if actual is None:
            _fail(f"{where}: metric is undefined for this record")
        observed = _money_value(claim["value"], where)
        authoritative = _money_value(actual, f"{where} authoritative")
        if observed != authoritative:
            _fail(f"{where}: numeric value disagrees with authoritative source")
        identity = (ref, metric)
        if identity in used:
            _fail(f"{where}: duplicate source metric assertion")
        used.add(identity)
        refs_cited.add(ref)
        validated.append({
            "kind": kind,
            "source_ref": ref,
            "category": source["category"],
            "metric": metric,
            "value": str(actual),
            "unit": METRIC_UNITS[kind][metric],
            "period": period,
            "agency": agency,
            "financial_class": source["data"].get("financial_class"),
            "favorable_status": source["data"].get("favorable_status"),
        })

    verified_investigations = []
    seen_links: set[tuple[str, tuple[str, ...]]] = set()
    for item in investigations:
        if not isinstance(item, dict) or set(item) != INVESTIGATION_FIELDS:
            _fail("Investigation must use a supported structured code and two refs")
        code = item["code"]
        refs = item["source_refs"]
        if not isinstance(code, str) or code not in INVESTIGATIONS or not isinstance(refs, list) or len(refs) != 2:
            _fail("Unsupported investigation code or source pair")
        if any(not isinstance(ref, str) or ref not in refs_cited for ref in refs):
            _fail("Investigation must cite two explicitly verified claims")
        if refs[0] == refs[1]:
            _fail("Investigation requires two independent sources")
        key = (code, tuple(refs))
        if key in seen_links:
            _fail("Duplicate investigation")
        seen_links.add(key)
        left, right = catalog[refs[0]], catalog[refs[1]]
        if left["kind"] != "financial":
            _fail("Investigation must cite a financial source first")
        if code == "ridership_revenue_association":
            if not left["data"]["account_type"] == "revenue" or right["kind"] != "ridership":
                _fail("Ridership investigation requires revenue and ridership evidence")
        elif code == "overtime_expense_association":
            if (
                left["data"]["account_type"] != "expense"
                or "overtime" not in (left["category"] or "").casefold()
                or right["kind"] != "overtime"
            ):
                _fail("Overtime investigation requires overtime-expense and hours evidence")
        verified_investigations.append({
            "code": code, "source_refs": list(refs),
            "interpretation": (
                "Potential association to investigate only; causality is not established."
            ),
        })

    if any(not isinstance(q, str) or q not in QUESTIONS for q in questions):
        _fail("Unsupported review question")
    if len(set(questions)) != len(questions):
        _fail("Duplicate review question")
    financial_claims = [
        c for c in validated if c["kind"] == "financial"
    ]
    if "inspect_transaction_detail" in questions and not financial_claims:
        _fail("Transaction detail question requires financial evidence")
    if "investigate_farebox_drivers" in questions and not any(
        c["kind"] == "financial" and "farebox" in (c["category"] or "").casefold()
        for c in validated
    ):
        _fail("Farebox question requires cited Farebox evidence")
    if "investigate_overtime_mix" in questions and not any(
        i["code"] == "overtime_expense_association" for i in verified_investigations
    ):
        _fail("Overtime question requires verified hours-expense investigation")

    numeric_lines = [
        (
            f"{c['category'] if c['category'] else c['kind']}: "
            f"{c['metric']} = {c['value']} {c['unit']}; "
            f"evidence {c['source_ref']}."
        )
        for c in validated
    ]
    investigation_lines = [
        (
            "Ridership and revenue should be investigated together; this evidence "
            "does not establish causation."
            if item["code"] == "ridership_revenue_association"
            else
            "Overtime hours and expense should be investigated together; hours "
            "do not establish payroll expense or causation."
        )
        for item in verified_investigations
    ]
    document = {
        "schema_version": SCHEMA_VERSION,
        "status": "awaiting_human_review",
        "approval_status": "unapproved_draft",
        "evidence_validation": "passed_structured_tool_observed_claims",
        "agency": agency,
        "period": period,
        "prompt_version": PROMPT_VERSION,
        "data_identity": dict(data_identity or {}),
        "claims": validated,
        "investigations": verified_investigations,
        "review_questions": [QUESTIONS[q] for q in questions],
        "management_commentary": {
            "observed_facts": numeric_lines,
            "hypotheses_to_investigate": investigation_lines,
            "evidence_gaps_and_review_questions": [QUESTIONS[q] for q in questions],
            "review_requirement": (
                "DRAFT ONLY. An authorized human must check contextual completeness, "
                "source vintage, causal interpretations and management relevance."
            ),
        },
        "limitations": [
            "Only enumerated structured numeric claims are machine-verified.",
            "No unstructured model-written factual prose is published.",
            "Quantitative correctness does not establish causal explanations.",
        ],
    }
    document["artifact_sha256"] = hashlib.sha256(
        _canonical_json(document).encode("utf-8")
    ).hexdigest()
    return document
