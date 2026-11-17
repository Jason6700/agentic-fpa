"""Compare frozen MTA API Actual and Adopted Budget to a separate published report.

The published report and API may represent different data vintages. Differences
are exceptions to investigate, NOT grounds for zero-filling missing budgets.
The year-end PDF rounds to 0.001 million dollars; compare with that precision.
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Mapping, Sequence

from agentic_fpa.data import DataValidationError

THOUSANDTH_MILLION = Decimal("0.001")
MILLION = Decimal("1000000")


def _dec(value: Any, label: str) -> Decimal:
    if value is None or isinstance(value, bool):
        raise DataValidationError(f"Missing numeric {label}")
    try:
        n = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise DataValidationError(f"Invalid numeric {label}") from exc
    if not n.is_finite():
        raise DataValidationError(f"Nonfinite numeric {label}")
    return n


def compare_published_controls(
    raw_rows: Sequence[Mapping[str, Any]],
    control_document: Mapping[str, Any],
) -> dict[str, Any]:
    """Return exact exception schedule; never silently waive published differences."""
    scope = control_document.get("scope")
    lines = control_document.get("controls")
    if not isinstance(scope, dict) or not isinstance(lines, list) or not lines:
        raise DataValidationError("External published controls require scope and rows")
    year = int(scope["fiscal_year"])
    plan = int(scope["financial_plan_year"])
    agency = str(scope["agency"])
    expense_type = str(scope["expense_type"])
    budget_scenario = str(scope["budget_scenario"])
    if budget_scenario == "Actual":
        raise DataValidationError("Published budget cannot be the Actual scenario")
    if scope.get("units") != "millions_usd_3dp":
        raise DataValidationError("Published report units must be millions_usd_3dp")

    # Independent raw population: no reference to the curated CSV is required.
    source = defaultdict(lambda: Decimal(0))
    counts = defaultdict(int)
    for record in raw_rows:
        if str(record.get("agency")) != agency:
            raise DataValidationError("Unexpected source agency")
        month = str(record.get("month", ""))
        if len(month) < 10 or not month[:4].isdigit():
            raise DataValidationError("Malformed source month")
        if int(month[:4]) != year:
            continue
        if str(record.get("fiscal_year")) != str(year):
            continue
        if str(record.get("financial_plan_year")) != str(plan):
            continue
        if str(record.get("expense_type")) != expense_type:
            continue
        scenario = str(record.get("scenario"))
        if scenario not in {"Actual", budget_scenario}:
            continue
        key = (
            str(record.get("type") or ""),
            str(record.get("subtype") or ""),
            str(record.get("general_ledger") or ""),
            scenario,
        )
        source[key] += _dec(record.get("amount"), f"source amount {key}")
        counts[key] += 1

    results = []
    seen = set()
    for control in lines:
        keybase = (
            str(control["source_type"]),
            str(control.get("source_subtype") or ""),
            str(control["source_general_ledger"]),
        )
        if keybase in seen:
            raise DataValidationError(f"Duplicate external published control {keybase}")
        seen.add(keybase)
        comparisons = {}
        for scenario, field in (("Actual", "published_actual_millions"),
                                (budget_scenario, "published_budget_millions")):
            expected = _dec(control[field], f"published {scenario} for {keybase}")
            key = (*keybase, scenario)
            if counts[key] == 0:
                raise DataValidationError(f"No source row for published control {key}")
            actual_usd = source[key]
            source_millions_rounded = (actual_usd / MILLION).quantize(
                THOUSANDTH_MILLION, rounding=ROUND_HALF_UP
            )
            difference_usd = actual_usd - expected * MILLION
            comparison_pass = source_millions_rounded == expected
            comparisons[scenario] = {
                "published_millions_usd": format(expected, ".3f"),
                "api_amount_usd": format(actual_usd, "f"),
                "api_millions_rounded": format(source_millions_rounded, ".3f"),
                "api_minus_published_usd": format(difference_usd, "f"),
                "published_precision_match": comparison_pass,
                "source_rows": counts[key],
            }
        results.append({
            "published_label": control["published_label"],
            "source_type": keybase[0],
            "source_subtype": keybase[1],
            "source_general_ledger": keybase[2],
            "actual": comparisons["Actual"],
            "budget": comparisons[budget_scenario],
            "status": (
                "within_report_rounding"
                if all(x["published_precision_match"] for x in comparisons.values())
                else "source_vs_published_exception_requires_review"
            ),
        })

    failures = [r for r in results if r["status"] != "within_report_rounding"]
    return {
        "status": (
            "source_vs_published_exceptions_require_review"
            if failures else "source_vs_published_controls_match_report_precision"
        ),
        "scope": scope,
        "published_report_url": control_document["published_report_url"],
        "published_report_date": control_document.get("published_report_date"),
        "report_note": (
            "Comparison uses published 0.001 million-dollar precision. "
            "This checks Actual against published Actual and Budget against "
            "published Budget separately; it never expects them to equal."
        ),
        "matched_controls": len(results) - len(failures),
        "exception_controls": len(failures),
        "rows": results,
        "accounting_review_status": "pending",
    }
