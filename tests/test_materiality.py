"""Versioned FP&A materiality selection with unrounded Decimal thresholds."""

import copy
import json
from decimal import Decimal
from pathlib import Path

import pytest

from agentic_fpa.data import DataValidationError, FinancialRow
from agentic_fpa.finance import FinanceStore
from agentic_fpa.materiality import (
    MaterialityPolicy, financial_class, screen_variance
)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "materiality" / "sir_2024_screening_v1.json"
SAMPLE = ROOT / "data" / "samples" / "mta-sir-2024-01"


@pytest.fixture
def policy():
    return MaterialityPolicy.from_file(CONFIG)


def _row(category, account_type, budget, actual):
    return FinancialRow(
        "2024-01", "SIR", category, account_type, Decimal(budget),
        Decimal(actual), "unit:source"
    )


def test_small_revenue_shortfall_no_longer_excluded(policy):
    store = FinanceStore.from_directory(SAMPLE, materiality_policy=policy)
    rows = {
        r["category"].split(" | ")[-1]: r
        for r in store.all_variances("SIR", "2024-01")
    }
    farebox = rows["Farebox Revenue"]
    assert farebox["budget_usd"] == "389934.48"
    assert farebox["actual_usd"] == "303590.53"
    assert farebox["actual_minus_budget_usd"] == "-86343.95"
    assert farebox["variance_pct"] == "-22.14"
    assert farebox["material"] is True
    assert "absolute_amount" in farebox["screening_triggers"]
    assert "relative_with_de_minimis_floor" in farebox["screening_triggers"]
    assert rows["Other Revenue"]["material"] is False
    selected = store.material_variances("SIR", "2024-01")
    assert selected["selected_for_investigation"] == 4
    assert selected["total_financial_lines"] == 5
    assert selected["screening_not_audit_materiality"] is True
    assert selected["policy"]["policy_id"] == "sir-2024-fpa-screening-v1"
    # Old $100k AND 5% rule ignored Farebox Revenue.
    demo_legacy = FinanceStore.from_directory(SAMPLE)
    farebox_old = next(x for x in demo_legacy.all_variances("SIR", "2024-01")
                       if x["category"].endswith("Farebox Revenue"))
    assert farebox_old["material"] is False


def test_relative_branch_has_de_minimis_floor(policy):
    small = _row("expense | Non-Labor Expenses | Fuel", "expense", "10000", "15000")
    selected, triggers, group = screen_variance(small, policy)
    assert group == "operating_expense"
    assert not selected and triggers == []
    large = _row("expense | Non-Labor Expenses | Claims", "expense", "200000", "260000")
    selected, triggers, _ = screen_variance(large, policy)
    assert selected
    assert triggers == ["relative_with_de_minimis_floor"]


def test_absolute_branch_does_not_require_percentage(policy):
    row = _row("expense | Labor Expenses | Payroll", "expense", "3000000", "3160000")
    selected, triggers, kind = screen_variance(row, policy)
    assert selected and kind == "operating_expense"
    assert triggers == ["absolute_amount"]


def test_debt_service_classified_separately_and_has_own_thresholds(policy):
    row = _row(
        "expense | Debt Service Expenses without Extraordinary Events | Debt Service",
        "expense", "1000000", "1100000"
    )
    assert financial_class(row) == "debt_service_expense"
    assert screen_variance(row, policy)[0] is False
    above = _row(row.category, "expense", "1000000", "1260000")
    selected, triggers, category = screen_variance(above, policy)
    assert selected and category == "debt_service_expense"
    assert triggers == ["absolute_amount", "relative_with_de_minimis_floor"]


def test_zero_budget_uses_explicit_amount_floor_not_fake_percentage(policy):
    low = _row("revenue | unclassified | New Service", "revenue", "0", "4999.99")
    high = _row(low.category, "revenue", "0", "5000")
    assert not screen_variance(low, policy)[0]
    assert screen_variance(high, policy)[1] == ["unbudgeted_activity"]
    store = FinanceStore((high,), (), (), materiality_policy=policy)
    item = store.all_variances("SIR", "2024-01")[0]
    assert item["variance_pct"] is None
    assert item["material"]
    assert "Percentage undefined" in item["note"]


def test_threshold_uses_unrounded_values(policy):
    row = _row("revenue | unclassified | Farebox Revenue", "revenue",
               "100000", "24999.99")
    assert screen_variance(row, policy)[0] is True  # Absolute 75000.01


def test_unchanged_actual_budget_and_favorability(policy):
    store = FinanceStore.from_directory(SAMPLE, materiality_policy=policy)
    item = next(x for x in store.all_variances("SIR", "2024-01")
                if x["category"].endswith("Overtime"))
    assert item["actual_minus_budget_usd"] == "166922.35"
    assert item["favorable_status"] == "unfavorable"


def test_policy_rejects_mismatched_release_or_agency(policy):
    manifest = {"provenance": {
        "canonical_agency": "SIR", "year": 2024,
        "release_identity": {"data_fingerprint_sha256": policy.source_content_sha256}
    }}
    policy.validate_release(manifest)
    changed = copy.deepcopy(manifest)
    changed["provenance"]["release_identity"]["data_fingerprint_sha256"] = "0" * 64
    with pytest.raises(DataValidationError, match="dataset content"):
        policy.validate_release(changed)
    changed = copy.deepcopy(manifest)
    changed["provenance"]["canonical_agency"] = "LIRR"
    with pytest.raises(DataValidationError, match="dataset agency"):
        policy.validate_release(changed)


def test_policy_rejects_bad_schema_floats_and_missing_class():
    document = json.loads(CONFIG.read_text(encoding="utf-8"))
    document["thresholds"]["operating_revenue"]["absolute_usd"] = 75000.0
    with pytest.raises(DataValidationError, match="decimal STRING"):
        MaterialityPolicy.from_document(document)
    document = json.loads(CONFIG.read_text(encoding="utf-8"))
    del document["thresholds"]["debt_service_expense"]
    with pytest.raises(DataValidationError, match="three financial class"):
        MaterialityPolicy.from_document(document)


def test_no_cross_agency_or_cross_period_silent_screening(policy):
    with pytest.raises(DataValidationError, match="out-of-scope"):
        screen_variance(FinancialRow(
            "2025-01", "SIR", "revenue | unclassified | Farebox Revenue",
            "revenue", Decimal("1000"), Decimal("5000"), "bad"
        ), policy)
    with pytest.raises(DataValidationError, match="out-of-scope"):
        FinanceStore((
            FinancialRow("2024-01", "LIRR", "r", "revenue",
                         Decimal("1"), Decimal("2"), "bad"),
        ), (), (), materiality_policy=policy)


def test_category_hierarchy_mismatch_rejected(policy):
    with pytest.raises(DataValidationError, match="Category prefix"):
        screen_variance(
            _row("expense | Labor Expenses | Payroll", "revenue", "100", "200"),
            policy,
        )
