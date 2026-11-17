"""Explicit acceptance of unverified source vintages is research-only and fail-closed."""

from __future__ import annotations

import copy
import json
from decimal import Decimal
from pathlib import Path

import pytest

from agentic_fpa.data import DataValidationError
from agentic_fpa.published_controls import compare_published_controls
from agentic_fpa.research_assumptions import apply_research_assumption

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "data" / "external_controls" / "sir_2024_post_close_research_assumption.json"
CONTROLS = ROOT / "data" / "external_controls" / "sir_2024_year_end_nonreimb.json"


def fixture_comparison():
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    reference = json.loads(CONTROLS.read_text(encoding="utf-8"))
    selected = {x["published_label"] for x in policy["accepted_actual_exceptions"]}
    reference["controls"] = [
        x for x in reference["controls"] if x["published_label"] in selected
    ]
    differences = {
        x["published_label"]: Decimal(x["actual_api_minus_published_usd"])
        for x in policy["accepted_actual_exceptions"]
    }
    records = []
    for item in reference["controls"]:
        for scenario, field in (
            ("Actual", "published_actual_millions"),
            ("Adopted Budget", "published_budget_millions"),
        ):
            amount = Decimal(item[field]) * 1_000_000
            if scenario == "Actual":
                amount += differences[item["published_label"]]
            records.append({
                "month": "2024-01-01T00:00:00.000",
                "agency": "SIR",
                "fiscal_year": "2024",
                "financial_plan_year": "2024",
                "expense_type": "NREIMB",
                "scenario": scenario,
                "type": item["source_type"],
                "subtype": item["source_subtype"],
                "general_ledger": item["source_general_ledger"],
                "amount": format(amount, "f"),
            })
    return policy, compare_published_controls(records, reference)


def test_exact_documented_exceptions_accepted_without_erasing_evidence():
    policy, comparison = fixture_comparison()
    assert comparison["exception_controls"] == 3
    original = copy.deepcopy(comparison)
    result = apply_research_assumption(
        comparison, policy, release_id=policy["release_id"]
    )
    assert result["status"] == "accepted_documented_limitation_for_research_only"
    assert result["research_evaluation_permitted"] is True
    assert result["formal_financial_statement_reconciliation"] == "not_achieved"
    assert result["accepted_exception_count"] == 3
    assert result["cause_verified"] is False
    assert comparison == original  # Actuals, Budget and exception status preserved.


def test_different_frozen_release_does_not_inherit_the_assumption():
    policy, comparison = fixture_comparison()
    with pytest.raises(DataValidationError, match="different frozen release"):
        apply_research_assumption(comparison, policy, release_id="another-release")


def test_unexpected_actual_difference_fails_closed():
    policy, comparison = fixture_comparison()
    comparison["rows"][0]["actual"]["api_minus_published_usd"] = "999999"
    with pytest.raises(DataValidationError, match="difference changed"):
        apply_research_assumption(comparison, policy, release_id=policy["release_id"])


def test_new_exception_requires_new_explicit_decision():
    policy, comparison = fixture_comparison()
    new = copy.deepcopy(comparison["rows"][0])
    new["published_label"] = "New unexpected mismatch"
    comparison["rows"].append(new)
    comparison["exception_controls"] += 1
    with pytest.raises(DataValidationError, match="New, removed, or unaccepted"):
        apply_research_assumption(comparison, policy, release_id=policy["release_id"])


def test_actual_exception_does_not_waive_budget_error():
    policy, comparison = fixture_comparison()
    comparison["rows"][0]["budget"]["published_precision_match"] = False
    with pytest.raises(DataValidationError, match="unexpected Budget mismatch"):
        apply_research_assumption(comparison, policy, release_id=policy["release_id"])


@pytest.mark.parametrize("change, error", [
    ({"cause_verified": True}, "explicitly unverified"),
    ({"research_use_only": False}, "accounting approval"),
    ({"decision": "approved_as_reconciled"}, "Unsupported research-assumption decision"),
    ({"assumed_explanation": "post_close_verified"}, "Unsupported or missing research explanation"),
])
def test_cannot_rename_assumption_into_verified_accounting_claim(change, error):
    policy, comparison = fixture_comparison()
    policy.update(change)
    with pytest.raises(DataValidationError, match=error):
        apply_research_assumption(comparison, policy, release_id=policy["release_id"])


def test_losing_one_exception_requires_reauthorization():
    policy, comparison = fixture_comparison()
    policy["accepted_actual_exceptions"].pop()
    with pytest.raises(DataValidationError, match="New, removed, or unaccepted"):
        apply_research_assumption(comparison, policy, release_id=policy["release_id"])
