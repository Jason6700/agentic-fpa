"""Reconcile Actual and Adopted Budget independently to frozen source records."""

import copy
import importlib.util
import json
from pathlib import Path

import pytest

from agentic_fpa.data import DataValidationError
from agentic_fpa.reconciliation import reconcile_financial


def _ingest_module():
    script = Path(__file__).resolve().parents[1] / "scripts" / "ingest_mta.py"
    spec = importlib.util.spec_from_file_location("test_mta_reconcile_source", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _source(
    general_ledger: str,
    scenario: str,
    amount: str,
    source_type: str = "Total Expenses Before Non-Cash Liability Adjs.",
    subtype: str = "Labor Expenses",
) -> dict:
    return {
        "month": "2024-01-01T00:00:00.000",
        "agency": "SIR",
        "fiscal_year": "2024",
        "financial_plan_year": "2024",
        "expense_type": "NREIMB",
        "scenario": scenario,
        "type": source_type,
        "subtype": subtype,
        "general_ledger": general_ledger,
        "amount": amount,
    }


def _fixture():
    source = [
        _source("Payroll", "Actual", "130"),
        _source("Payroll", "Adopted Budget", "100"),
        _source("Reimbursable Overhead", "Actual", "7"),
        _source(
            "Farebox Revenue", "Actual", "55",
            "Total Revenue", "",
        ),
        _source(
            "Farebox Revenue", "Adopted Budget", "80",
            "Total Revenue", "",
        ),
        _source(
            "Debt Service", "Actual", "30",
            "Debt Service Expenses", "Debt Service Expenses without Extraordinary Events",
        ),
        _source(
            "Debt Service", "Adopted Budget", "40",
            "Debt Service Expenses", "Debt Service Expenses without Extraordinary Events",
        ),
        _source("Depreciation", "Actual", "45", "Non-Cash Liabilities", ""),
        _source("Depreciation", "Adopted Budget", "50", "Non-Cash Liabilities", ""),
    ]
    curated, _ = _ingest_module().financial_transform(
        source, "SIR", 2024, 2024, "Adopted Budget", "NREIMB"
    )
    return source, curated


def _reconcile(source, curated):
    return reconcile_financial(
        source, curated, agency="SIR", fiscal_year=2024,
        financial_plan_year=2024, expense_type="NREIMB",
        budget_scenario="Adopted Budget",
    )


def test_actual_and_budget_differences_are_expected_not_reconciliation_failures():
    source, curated = _fixture()
    report = _reconcile(source, curated)
    assert report["status"] == "source_to_curated_pass_human_statement_tieout_pending"
    assert report["counts"]["paired_curated_categories"] == 3
    assert report["controls"]["actual_equals_budget_required"] is False
    groups = {
        item["financial_class"]: item
        for item in report["totals_by_period_and_financial_class"]
    }
    assert groups["operating_expense"]["source_actual_usd"] == "137"
    assert groups["operating_expense"]["source_budget_usd"] == "100"
    assert groups["operating_expense"]["paired_actual_usd"] == "130"
    assert groups["operating_expense"]["actual_only_usd"] == "7"
    assert groups["operating_expense"]["paired_actual_minus_budget_usd"] == "30"
    assert groups["operating_expense"]["actual_source_tie_out_difference_usd"] == "0"
    assert groups["operating_expense"]["budget_source_tie_out_difference_usd"] == "0"
    assert groups["operating_revenue"]["paired_actual_minus_budget_usd"] == "-25"
    assert groups["debt_service_expense"]["paired_actual_minus_budget_usd"] == "-10"


def test_unmatched_actual_does_not_get_budget_zero_filled():
    source, curated = _fixture()
    report = _reconcile(source, curated)
    missing = report["unmatched_scenario_lines"]
    assert len(missing) == 1
    assert missing[0]["status"] == "actual_only"
    assert missing[0]["actual_usd"] == "7"
    assert missing[0]["budget_usd"] is None
    assert missing[0]["actual_minus_budget_usd"] is None
    assert report["counts"]["source_rows_by_scenario"] == {
        "Actual": 5, "Adopted Budget": 4
    }


def test_debt_service_and_non_cash_items_are_separate():
    source, curated = _fixture()
    report = _reconcile(source, curated)
    excluded = report["excluded_source_totals"]
    assert {row["scenario"] for row in excluded} == {"Actual", "Adopted Budget"}
    assert {row["amount_usd"] for row in excluded} == {"45", "50"}
    assert report["counts"]["excluded_source_rows"] == 2
    classes = [r["financial_class"] for r in report["totals_by_period_and_financial_class"]]
    assert "debt_service_expense" in classes
    assert "operating_expense" in classes


@pytest.mark.parametrize("field,value,match", [
    ("actual", "9999", "Actual amount fails"),
    ("budget", "9999", "Budget amount fails"),
    ("source_ref", "fabricated", "Source reference fails"),
    ("account_type", "revenue", "Account type disagrees"),
])
def test_changed_curated_values_fail_closed(field, value, match):
    source, curated = _fixture()
    altered = copy.deepcopy(curated)
    altered[0][field] = value
    with pytest.raises(DataValidationError, match=match):
        _reconcile(source, altered)


def test_missing_paired_category_rejected():
    source, curated = _fixture()
    with pytest.raises(DataValidationError, match="Paired source category missing"):
        _reconcile(source, curated[:-1])


def test_curated_zero_for_absent_budget_rejected():
    source, curated = _fixture()
    forged = copy.deepcopy(curated)
    forged.append({
        "period": "2024-01",
        "agency": "SIR",
        "category": "expense | Labor Expenses | Reimbursable Overhead",
        "account_type": "expense",
        "actual": "7",
        "budget": "0",
        "source_ref": "fake",
    })
    with pytest.raises(DataValidationError, match="incorrectly fills missing scenario"):
        _reconcile(source, forged)


def test_published_zero_is_not_missing_scenario():
    source, curated = _fixture()
    zero_budget = _source("Payroll", "Adopted Budget", "0")
    source = [zero_budget if (
        row["general_ledger"] == "Payroll" and row["scenario"] == "Adopted Budget"
    ) else row for row in source]
    modified, _ = _ingest_module().financial_transform(
        source, "SIR", 2024, 2024, "Adopted Budget", "NREIMB"
    )
    assert _reconcile(source, modified)["counts"]["paired_curated_categories"] == 3


def test_unrecognized_new_source_type_is_not_silently_excluded():
    source, curated = _fixture()
    source.append(_source("New Unknown", "Actual", "100", "Unmapped Other Type", ""))
    with pytest.raises(DataValidationError, match="Unclassified financial source type"):
        _reconcile(source, curated)


def test_wrong_period_and_source_scope_cannot_be_merged():
    source, curated = _fixture()
    wrong = copy.deepcopy(source)
    wrong[0]["agency"] = "LIRR"
    with pytest.raises(DataValidationError, match="Unexpected source agency"):
        _reconcile(wrong, curated)


def test_source_ref_recomputed_from_original_rows():
    source, curated = _fixture()
    source[0]["amount"] = "131"
    with pytest.raises(DataValidationError, match="Actual amount fails"):
        _reconcile(source, curated)
