"""Smoke-test real, fixed January 2024 SIR sample (subset, not the full release)."""

from decimal import Decimal
from pathlib import Path
import hashlib

from agentic_fpa.finance import FinanceStore
from agentic_fpa.data import load_overtime

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "samples" / "mta-sir-2024-01"
EXPECTED_SHA = {
    "financial.csv": "8a9246bb000a819d7dc71b88eb9635d708323d9938ca17622aade84a07ff013c",
    "ridership.csv": "b576609038c5bb023e3f6eb80a6d49f2dff88eb6128163c83442ca2d0f280722",
    "overtime.csv": "fa52e5c58eebec27520fc93843e4043c792eb4668ca0d73a1ae6c0ecd3bc7f45",
}


def test_sample_data_files_match_documented_source_hashes():
    for name, expected in EXPECTED_SHA.items():
        assert hashlib.sha256((SAMPLE / name).read_bytes()).hexdigest() == expected


def test_real_sample_favorable_logic_and_operational_distinction():
    store = FinanceStore.from_directory(SAMPLE)
    rows = store.all_variances("SIR", "2024-01")
    assert len(rows) == 5
    indexed = {row["category"].split(" | ")[-1]: row for row in rows}
    assert indexed["Farebox Revenue"]["favorable_status"] == "unfavorable"
    assert indexed["Overtime"]["favorable_status"] == "unfavorable"
    assert indexed["Payroll"]["favorable_status"] == "favorable"
    assert indexed["Overtime"]["actual_minus_budget_usd"] == "166922.35"
    assert indexed["Farebox Revenue"]["actual_minus_budget_usd"] == "-86343.95"
    ridership = store.ridership_metrics("SIR", "2024-01")
    assert ridership["comparison_basis"] == "prior_year_same_month"
    assert Decimal(ridership["actual_minus_comparison_trips"]) == Decimal("5689.00")
    overtime = store.overtime_metrics("SIR", "2024-01")
    assert Decimal(overtime["total_hours"]) == Decimal("10286.17")
    # The tool displays hours rounded to 2 decimals. Verify reconciliation
    # against the original Decimal values rather than independently rounded output.
    raw = load_overtime(SAMPLE / "overtime.csv")[0]
    assert raw.total_hours == raw.scheduled_hours + raw.unscheduled_hours
