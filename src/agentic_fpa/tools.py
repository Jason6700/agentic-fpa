"""Bounded LangChain tools exposing only the validated, read-only analytical layer."""

from __future__ import annotations

import json

from langchain_core.tools import tool

from agentic_fpa.data import DataValidationError
from agentic_fpa.finance import FinanceStore


def build_tools(store: FinanceStore) -> list:
    def as_json(function, *args: str) -> str:
        try:
            return json.dumps(function(*args), indent=2)
        except DataValidationError as exc:
            return json.dumps({"error": str(exc), "verified": False})

    @tool
    def list_available_scope() -> str:
        """List agency and YYYY-MM periods present in the loaded financial data."""
        return as_json(store.available_scope)

    @tool
    def get_material_variances(agency: str, period: str) -> str:
        """Return validated material financial budget-versus-actual variances for an agency and YYYY-MM period."""
        return as_json(store.material_variances, agency, period)

    @tool
    def get_financial_line(agency: str, period: str, category: str) -> str:
        """Retrieve one validated financial line including budget, actual, favorable status and source reference."""
        return as_json(store.financial_line, agency, period, category)

    @tool
    def get_ridership_metrics(agency: str, period: str) -> str:
        """Retrieve ridership budget, actual trips and source for an agency and YYYY-MM period."""
        return as_json(store.ridership_metrics, agency, period)

    @tool
    def get_overtime_metrics(agency: str, period: str) -> str:
        """Retrieve overtime HOURS by type and source; these are not payroll dollar expenses."""
        return as_json(store.overtime_metrics, agency, period)

    return [
        list_available_scope,
        get_material_variances,
        get_financial_line,
        get_ridership_metrics,
        get_overtime_metrics,
    ]
