"""Offline fixtures for the exact Socrata schema transforms."""

import importlib.util
from pathlib import Path

import pytest


def load_ingest():
    script = Path(__file__).resolve().parents[1] / "scripts" / "ingest_mta.py"
    spec = importlib.util.spec_from_file_location("ingest_mta", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_actual_and_adopted_budget_are_paired_without_zero_filling() -> None:
    module = load_ingest()
    base = {
        "month": "2024-01-01T00:00:00.000", "agency": "SIR",
        "fiscal_year": "2024", "financial_plan_year": "2024",
        "expense_type": "NREIMB", "type": "Expenses", "subtype": "Labor",
        "general_ledger": "Payroll",
    }
    rows = [
        {**base, "scenario": "Actual", "amount": "140"},
        {**base, "scenario": "Adopted Budget", "amount": "100"},
        {**base, "scenario": "July Plan", "amount": "130"},
        {**base, "general_ledger": "Other", "scenario": "Actual", "amount": "5"},
    ]
    output, audit = module.financial_transform(rows, "SIR", 2024, 2024, "Adopted Budget", "NREIMB")
    assert len(output) == 1
    assert output[0]["budget"] == "100"
    assert output[0]["actual"] == "140"
    assert output[0]["account_type"] == "expense"
    assert audit["unmatched_scenario_lines"][0]["missing_scenario"] == "Adopted Budget"
    assert audit["excluded_counts"]["other_scenario"] == 1


def test_ridership_uses_previous_year_not_budget() -> None:
    module = load_ingest()
    rows = [
        {"agency": "SIR", "month": "2023-01-01T00:00:00.000", "ridership": "120"},
        {"agency": "SIR", "month": "2024-01-01T00:00:00.000", "ridership": "150"},
    ]
    output, audit = module.ridership_transform(rows, "SIR", 2024)
    assert len(output) == 1
    assert output[0]["comparison_trips"] == "120"
    assert output[0]["actual_trips"] == "150"
    assert output[0]["comparison_basis"] == "prior_year_same_month"
    assert audit["paired_months"] == 1


def test_overtime_hours_reconcile_and_aggregate() -> None:
    module = load_ingest()
    rows = [
        {
            "agency": "SIR", "month": "2024-01-01T00:00:00.000",
            "scheduled_overtime": "20.5", "unscheduled_overtime": "10",
            "total_overtime": "30.5",
        },
        {
            "agency": "SIR", "month": "2024-01-01T00:00:00.000",
            "scheduled_overtime": "3", "unscheduled_overtime": "2",
            "total_overtime": "5",
        },
    ]
    output, audit = module.overtime_transform(rows, "SIR", 2024)
    assert len(output) == 1
    assert output[0]["total_hours"] == "35.5"
    assert audit["contributing_rows"] == 2
    rows[1]["total_overtime"] = "6"
    with pytest.raises(ValueError, match="Invalid overtime hours"):
        module.overtime_transform(rows, "SIR", 2024)
