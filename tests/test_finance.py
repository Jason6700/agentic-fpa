"""Offline deterministic financial and operational correctness tests."""

from decimal import Decimal
from pathlib import Path

import pytest

from agentic_fpa.data import DataValidationError, FinancialRow, load_financial, load_overtime
from agentic_fpa.finance import FinanceStore

DATA = Path(__file__).resolve().parents[1] / "data" / "demo"


@pytest.fixture
def store() -> FinanceStore:
    return FinanceStore.from_directory(DATA)


def test_revenue_unfavorable_and_expense_unfavorable(store: FinanceStore) -> None:
    rows = {r["category"]: r for r in store.all_variances("DEMO_TRANSIT", "2024-01")}
    assert rows["Farebox revenue"]["actual_minus_budget_usd"] == "-800000.00"
    assert rows["Farebox revenue"]["variance_pct"] == "-8.00"
    assert rows["Farebox revenue"]["favorable_status"] == "unfavorable"
    assert rows["Overtime expense"]["actual_minus_budget_usd"] == "330000.00"
    assert rows["Overtime expense"]["favorable_status"] == "unfavorable"
    assert rows["Payroll expense"]["favorable_status"] == "favorable"


def test_materiality_requires_both_thresholds(store: FinanceStore) -> None:
    rows = store.material_variances("DEMO_TRANSIT", "2024-01")["rows"]
    assert {row["category"] for row in rows} == {"Farebox revenue", "Overtime expense"}


def test_zero_budget_percentage_and_sign() -> None:
    row = FinancialRow(
        "2024-01", "TEST", "New fee revenue", "revenue",
        Decimal("0"), Decimal("150000"), "test:zero"
    )
    store = FinanceStore((row,), (), ())
    result = store.all_variances("TEST", "2024-01")[0]
    assert result["variance_pct"] is None
    assert result["material"] is True
    assert result["favorable_status"] == "favorable"


def test_operational_data_is_not_dollar_expense(store: FinanceStore) -> None:
    overtime = store.overtime_metrics("DEMO_TRANSIT", "2024-01")
    assert overtime["total_hours"] == "910.00"
    assert "usd" not in " ".join(overtime.keys()).lower()
    assert "not payroll expense" in overtime["interpretation_limit"]
    ridership = store.ridership_metrics("DEMO_TRANSIT", "2024-01")
    assert ridership["variance_pct"] == "2.00"
    assert ridership["source_ref"].startswith("synthetic:")


def test_missing_scope_is_error(store: FinanceStore) -> None:
    with pytest.raises(DataValidationError, match="No financial lines"):
        store.material_variances("MISSING", "2024-01")


def test_duplicate_financial_line_rejected(tmp_path: Path) -> None:
    path = tmp_path / "financial.csv"
    header = "period,agency,category,account_type,budget,actual,source_ref\n"
    line = "2024-01,TEST,Revenue,revenue,100,200,source\n"
    path.write_text(header + line + line, encoding="utf-8")
    with pytest.raises(DataValidationError, match="Duplicate financial line"):
        load_financial(path)


def test_overtime_reconciliation_rejected(tmp_path: Path) -> None:
    path = tmp_path / "overtime.csv"
    path.write_text(
        "period,agency,scheduled_hours,unscheduled_hours,total_hours,source_ref\n"
        "2024-01,TEST,10,5,20,source\n",
        encoding="utf-8",
    )
    with pytest.raises(DataValidationError, match="do not reconcile"):
        load_overtime(path)


def test_invalid_period_rejected(tmp_path: Path) -> None:
    path = tmp_path / "financial.csv"
    path.write_text(
        "period,agency,category,account_type,budget,actual,source_ref\n"
        "2024-13,TEST,Revenue,revenue,100,200,source\n",
        encoding="utf-8",
    )
    with pytest.raises(DataValidationError, match="Invalid period"):
        load_financial(path)
