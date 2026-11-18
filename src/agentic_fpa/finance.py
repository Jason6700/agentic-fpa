"""Deterministic FP&A calculations; the LLM cannot perform authoritative financial math."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from agentic_fpa.materiality import MaterialityPolicy, financial_class, screen_variance

from agentic_fpa.data import (
    DataValidationError,
    FinancialRow,
    OvertimeRow,
    RidershipRow,
    _period,
    load_financial,
    load_overtime,
    load_ridership,
)

TWO_DP = Decimal("0.01")


def _format_decimal(value: Decimal) -> str:
    return str(value.quantize(TWO_DP, rounding=ROUND_HALF_UP))


def _percent(numerator: Decimal, denominator: Decimal) -> str | None:
    if denominator == 0:
        return None
    return _format_decimal(100 * numerator / abs(denominator))


class FinanceStore:
    """Read-only, agency-period-scoped deterministic finance data."""

    def __init__(
        self,
        financial: tuple[FinancialRow, ...],
        ridership: tuple[RidershipRow, ...],
        overtime: tuple[OvertimeRow, ...],
        min_abs_variance: Decimal = Decimal("100000"),
        min_pct_variance: Decimal = Decimal("5"),
        *,
        materiality_policy: MaterialityPolicy | None = None,
    ) -> None:
        if min_abs_variance < 0 or min_pct_variance < 0:
            raise ValueError("Materiality thresholds must be nonnegative")
        self.financial = financial
        self.ridership = ridership
        self.overtime = overtime
        self.min_abs_variance = min_abs_variance
        self.min_pct_variance = min_pct_variance
        self.materiality_policy = materiality_policy
        if materiality_policy is not None:
            if min_abs_variance != Decimal("100000") or min_pct_variance != Decimal("5"):
                raise ValueError("Legacy demo cutoffs cannot override a versioned screening policy")
            for row in financial:
                materiality_policy.validate_row(row)

    @classmethod
    def from_directory(
        cls,
        directory: str | Path,
        *,
        materiality_policy: MaterialityPolicy | None = None,
    ) -> "FinanceStore":
        root = Path(directory)
        return cls(
            financial=load_financial(root / "financial.csv"),
            ridership=load_ridership(root / "ridership.csv"),
            overtime=load_overtime(root / "overtime.csv"),
            materiality_policy=materiality_policy,
        )

    def available_scope(self) -> dict[str, Any]:
        pairs = sorted({(row.agency, row.period) for row in self.financial})
        return {
            "agency_periods": [{"agency": agency, "period": period} for agency, period in pairs],
            "data_basis": "CSV files; see each source_ref",
        }

    def _financial_rows(self, agency: str, period: str) -> list[FinancialRow]:
        valid_period = _period(period)
        matches = [
            row for row in self.financial if row.agency == agency and row.period == valid_period
        ]
        if not matches:
            raise DataValidationError(
                f"No financial lines for agency={agency!r}, period={period!r}"
            )
        return matches

    def all_variances(self, agency: str, period: str) -> list[dict[str, Any]]:
        output = []
        for row in self._financial_rows(agency, period):
            signed_variance = row.actual - row.budget
            favorable_delta = (
                signed_variance if row.account_type == "revenue" else -signed_variance
            )
            status = (
                "favorable" if favorable_delta > 0
                else "unfavorable" if favorable_delta < 0
                else "on_budget"
            )
            pct = (
                abs(signed_variance) / abs(row.budget) * 100 if row.budget != 0 else None
            )
            if self.materiality_policy is not None:
                material, screening_triggers, group = screen_variance(
                    row, self.materiality_policy
                )
                selection_policy = self.materiality_policy.policy_id
            else:
                # Backward-compatible synthetic demo mode only. Real frozen
                # releases require a separately versioned screening policy.
                material = abs(signed_variance) >= self.min_abs_variance and (
                    pct is None or pct >= self.min_pct_variance
                )
                screening_triggers = ["legacy_absolute_and_relative"] if material else []
                group = financial_class(row)
                selection_policy = "legacy-demo-only-100000-and-5pct"
            output.append({
                "period": row.period,
                "agency": row.agency,
                "category": row.category,
                "account_type": row.account_type,
                "budget_usd": _format_decimal(row.budget),
                "actual_usd": _format_decimal(row.actual),
                "actual_minus_budget_usd": _format_decimal(signed_variance),
                "variance_pct": _percent(signed_variance, row.budget),
                "favorable_status": status,
                "material": material,
                "screening_policy_id": selection_policy,
                "financial_class": group,
                "screening_triggers": screening_triggers,
                "source_ref": row.source_ref,
                "note": "Percentage undefined when budget is zero" if row.budget == 0 else "",
            })
        return sorted(
            output,
            key=lambda item: abs(Decimal(item["actual_minus_budget_usd"])),
            reverse=True,
        )

    def material_variances(self, agency: str, period: str) -> dict[str, Any]:
        all_rows = self.all_variances(agency, period)
        rows = [row for row in all_rows if row["material"]]
        policy = (
            self.materiality_policy.summary()
            if self.materiality_policy is not None
            else {
                "policy_id": "legacy-demo-only-100000-and-5pct",
                "purpose": "synthetic_testing_only_not_calibrated",
                "min_absolute_usd": _format_decimal(self.min_abs_variance),
                "min_absolute_pct": _format_decimal(self.min_pct_variance),
                "operator": "AND, except percentage waived for zero budget",
            }
        )
        return {
            "agency": agency,
            "period": period,
            "screening_not_audit_materiality": True,
            "total_financial_lines": len(all_rows),
            "selected_for_investigation": len(rows),
            "not_selected_but_retrievable": len(all_rows) - len(rows),
            "policy": policy,
            "rows": rows,
        }

    def financial_line(self, agency: str, period: str, category: str) -> dict[str, Any]:
        for row in self.all_variances(agency, period):
            if row["category"] == category:
                return row
        raise DataValidationError(f"Financial category {category!r} not found for scope")

    def ridership_metrics(self, agency: str, period: str) -> dict[str, Any]:
        valid_period = _period(period)
        match = next(
            (r for r in self.ridership if r.agency == agency and r.period == valid_period),
            None,
        )
        if match is None:
            raise DataValidationError(f"No ridership data for {agency!r} / {valid_period}")
        delta = match.actual_trips - match.comparison_trips
        return {
            "period": valid_period,
            "agency": agency,
            "comparison_basis": match.comparison_basis,
            "comparison_trips": _format_decimal(match.comparison_trips),
            "actual_trips": _format_decimal(match.actual_trips),
            "actual_minus_comparison_trips": _format_decimal(delta),
            "change_pct": _percent(delta, match.comparison_trips),
            "source_ref": match.source_ref,
            "interpretation_limit": (
                "This is a prior-year same-month comparison, NOT a budget variance. "
                "Ridership association does not establish revenue causation."
            ),
        }

    def overtime_metrics(self, agency: str, period: str) -> dict[str, Any]:
        valid_period = _period(period)
        match = next(
            (r for r in self.overtime if r.agency == agency and r.period == valid_period),
            None,
        )
        if match is None:
            raise DataValidationError(f"No overtime data for {agency!r} / {valid_period}")
        return {
            "period": valid_period,
            "agency": agency,
            "scheduled_hours": _format_decimal(match.scheduled_hours),
            "unscheduled_hours": _format_decimal(match.unscheduled_hours),
            "total_hours": _format_decimal(match.total_hours),
            "source_ref": match.source_ref,
            "interpretation_limit": (
                "Overtime hours are not payroll expense and do not establish the cause "
                "of an expense variance."
            ),
        }
