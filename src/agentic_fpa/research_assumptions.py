"""Research-only acceptance of known MTA API vs published-report discrepancies.

An acceptance decision never rewrites the underlying source, budget, actual,
variance, or publication comparison. It permits reproducible evaluation using
verified API snapshots while disclosing that external differences are unresolved.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any, Mapping

from agentic_fpa.data import DataValidationError

DECISION = "accept_documented_external_actual_differences_for_research"
EXPLANATION = "possible_post_close_adjustments_or_reporting_vintage_unverified"


def _amount(text: Any) -> Decimal:
    try:
        num = Decimal(str(text))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise DataValidationError("Research decision has invalid difference amount") from exc
    if isinstance(text, bool) or not num.is_finite():
        raise DataValidationError("Research decision has nonfinite difference amount")
    return num


def apply_research_assumption(
    published_comparison: Mapping[str, Any],
    policy: Mapping[str, Any],
    *,
    release_id: str,
) -> dict[str, Any]:
    """Match a specific decision to ALL current exceptions, without rewriting facts.

    Any new or changed discrepancy is unaccepted and fails closed. The caller's
    published comparison stays exactly as measured and remains an exception.
    """
    if policy.get("schema_version") != 1 or policy.get("decision") != DECISION:
        raise DataValidationError("Unsupported research-assumption decision")
    if policy.get("release_id") != release_id:
        raise DataValidationError("Research assumption targets a different frozen release")
    if policy.get("assumed_explanation") != EXPLANATION:
        raise DataValidationError("Unsupported or missing research explanation")
    if policy.get("cause_verified") is not False:
        raise DataValidationError("Post-close cause must remain explicitly unverified")
    if policy.get("research_use_only") is not True:
        raise DataValidationError("Assumption cannot constitute an accounting approval")
    if not isinstance(policy.get("decision_date"), str) or not policy["decision_date"]:
        raise DataValidationError("Missing research decision date")
    rationale = policy.get("rationale")
    if not isinstance(rationale, str) or not rationale.strip():
        raise DataValidationError("Missing documented research rationale")

    scope = published_comparison.get("scope")
    if not isinstance(scope, Mapping):
        raise DataValidationError("Published comparison lacks scope")
    if policy.get("scope") != scope:
        raise DataValidationError("Research decision does not match published comparison scope")
    if policy.get("published_report_url") != published_comparison.get("published_report_url"):
        raise DataValidationError("Research decision targets a different published report")

    rows = published_comparison.get("rows")
    if not isinstance(rows, list):
        raise DataValidationError("Published comparison has no control rows")
    failures = {
        row["published_label"]: row for row in rows
        if row["status"] != "within_report_rounding"
    }
    if len(failures) != published_comparison.get("exception_controls"):
        raise DataValidationError("Published exception count is inconsistent")
    accepted = policy.get("accepted_actual_exceptions")
    if not isinstance(accepted, list) or not accepted:
        raise DataValidationError("No research exceptions explicitly accepted")

    names = [x.get("published_label") for x in accepted if isinstance(x, Mapping)]
    if len(names) != len(accepted) or len(names) != len(set(names)):
        raise DataValidationError("Malformed or duplicated accepted research exceptions")
    if set(names) != set(failures):
        raise DataValidationError("New, removed, or unaccepted published exceptions detected")

    audit = []
    for decision in accepted:
        name = decision["published_label"]
        measured = failures[name]
        if measured["actual"]["published_precision_match"] is not False:
            raise DataValidationError(f"Research exception is not an Actual-only mismatch: {name}")
        if measured["budget"]["published_precision_match"] is not True:
            raise DataValidationError(f"Cannot accept an unexpected Budget mismatch: {name}")
        if set(decision) != {"published_label", "actual_api_minus_published_usd"}:
            raise DataValidationError(f"Unexpected exception-acceptance fields for {name}")
        observed = _amount(measured["actual"]["api_minus_published_usd"])
        pinned = _amount(decision["actual_api_minus_published_usd"])
        if observed != pinned:
            raise DataValidationError(f"Published Actual difference changed for {name}")
        audit.append({
            "published_label": name,
            "actual_api_minus_published_usd": str(observed),
            "treatment": "accepted_unverified_source_vintage_limitation_for_research",
            "cause_verified": False,
        })
    return {
        "status": "accepted_documented_limitation_for_research_only",
        "release_id": release_id,
        "decision_date": policy["decision_date"],
        "assumed_explanation": EXPLANATION,
        "cause_verified": False,
        "research_evaluation_permitted": True,
        "formal_financial_statement_reconciliation": "not_achieved",
        "source_to_curated_reconciliation": "unchanged",
        "published_comparison": "unchanged_and_exceptions_retained",
        "accepted_exception_count": len(audit),
        "accepted_exceptions": audit,
        "rationale": rationale,
        "disclosure": (
            "API Actual values match their frozen source. Three differences from "
            "the separately published year-end Actual figures are accepted as a "
            "research limitation, potentially related to later close adjustments "
            "or data vintage; no post-close entries were obtained and the cause "
            "is not independently verified. Not an accounting reconciliation signoff."
        ),
    }
