"""No live model calls: verify agent tools expose deterministic data and errors."""

import json
from pathlib import Path

from agentic_fpa.finance import FinanceStore
from agentic_fpa.tools import build_tools

DATA = Path(__file__).resolve().parents[1] / "data" / "demo"


def test_tool_calls_return_citable_results() -> None:
    tools = {item.name: item for item in build_tools(FinanceStore.from_directory(DATA))}
    result = json.loads(
        tools["get_material_variances"].invoke(
            {"agency": "DEMO_TRANSIT", "period": "2024-01"}
        )
    )
    assert len(result["rows"]) == 2
    assert all(row["source_ref"].startswith("synthetic:") for row in result["rows"])


def test_missing_scope_returns_error_not_fabricated_data() -> None:
    tools = {item.name: item for item in build_tools(FinanceStore.from_directory(DATA))}
    result = json.loads(
        tools["get_ridership_metrics"].invoke({"agency": "UNKNOWN", "period": "2024-01"})
    )
    assert result["verified"] is False
    assert "error" in result
