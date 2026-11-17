"""Independent source-to-curated financial reconciliation for MTA accrual data.

Actual and Adopted Budget are independent scenarios. Their difference is a
variance, NOT a reconciliation failure. Each scenario is tied separately to
the original source records; unmatched lines are explicit, never zero-filled.

No claims about external MTA published report tie-outs or accounting approval.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping, Sequence

from agentic_fpa.data import DataValidationError

SCENARIO_ACTUAL = "Actual"
# Keep debt service apart from operating expense; excluded noncash data still
# receives an explicit exception and total in the reconciliation.
_SOURCE_TYPES = {
    "total revenue": ("revenue", "operating_revenue"),
    "revenue": ("revenue", "operating_revenue"),
    "revenues": ("revenue", "operating_revenue"),
    "operating revenue": ("revenue", "operating_revenue"),
    "operating revenues": ("revenue", "operating_revenue"),
    "total expenses before non-cash liability adjs.": ("expense", "operating_expense"),
    "expense": ("expense", "operating_expense"),
    "expenses": ("expense", "operating_expense"),
    "operating expense": ("expense", "operating_expense"),
    "operating expenses": ("expense", "operating_expense"),
    "debt service expenses": ("expense", "debt_service_expense"),
}
_EXCLUDED_TYPES = {"non-cash liabilities": "excluded_non_cash_liability"}


def _money(raw: Any, description: str) -> Decimal:
    if raw is None or isinstance(raw, bool):
        raise DataValidationError(f"Missing or invalid amount: {description}")
    try:
        amount = Decimal(str(raw))
    except (InvalidOperation, ValueError) as exc:
        raise DataValidationError(f"Non-decimal amount: {description}") from exc
    if not amount.is_finite():
        raise DataValidationError(f"Non-finite amount: {description}")
    return amount


def _text(value: Any) -> str:
    return str(value or "").strip()


def _period(raw: Any) -> str:
    value = _text(raw)
    try:
        if len(value) < 10:
            raise ValueError("not a source date")
        parsed = date.fromisoformat(value[:10])
    except ValueError as exc:
        raise DataValidationError(f"Invalid MTA source period {raw!r}") from exc
    return parsed.strftime("%Y-%m")


def _canonical_ref(period: str, records: list[Mapping[str, Any]]) -> str:
    ordered = sorted(
        records, key=lambda record: json.dumps(record, sort_keys=True)
    )
    encoded = "\n".join(
        json.dumps(record, sort_keys=True, separators=(",", ":")) for record in ordered
    ).encode("utf-8")
    return f"socrata:yg77-3tkj:{period}:{hashlib.sha256(encoded).hexdigest()[:24]}"


def _amount_text(value: Decimal) -> str:
    return format(value, "f")


def reconcile_financial(
    raw_rows: Sequence[Mapping[str, Any]],
    curated_rows: Sequence[Mapping[str, Any]],
    *,
    agency: str,
    fiscal_year: int,
    financial_plan_year: int,
    expense_type: str = "NREIMB",
    budget_scenario: str = "Adopted Budget",
) -> dict[str, Any]:
    """Recalculate each source Actual/Budget independently and compare to CSV.

    Raises DataValidationError for corrupted or omitted paired source records,
    changed numeric amounts, wrong scenario, or incorrect evidence references.
    Missing scenario counterparts are reported as exceptions and remain absent
    from curated data. A nonzero Actual-Budget variance never fails this check.
    """
    if budget_scenario in ("", SCENARIO_ACTUAL):
        raise DataValidationError("Budget scenario must differ from Actual")
    if not agency or fiscal_year < 2019 or financial_plan_year < 2019:
        raise DataValidationError("Invalid agency or financial reporting year")

    # Key is (period, account classification, category). Each scenario
    # independently contributes one or more raw records to a category.
    raw_groups: dict[tuple[str, str, str], dict[str, list[Mapping[str, Any]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    excluded: dict[tuple[str, str, str], dict[str, Any]] = defaultdict(
        lambda: {"source_rows": 0, "amount": Decimal(0)}
    )
    source_row_counts = {SCENARIO_ACTUAL: 0, budget_scenario: 0}
    supported_counts = {SCENARIO_ACTUAL: 0, budget_scenario: 0}
    for row in raw_rows:
        period = _period(row.get("month"))
        if not period.startswith(f"{fiscal_year}-"):
            continue
        if _text(row.get("agency")) != agency:
            raise DataValidationError("Unexpected source agency in financial snapshot")
        if _text(row.get("fiscal_year")) != str(fiscal_year):
            continue
        if _text(row.get("financial_plan_year")) != str(financial_plan_year):
            continue
        if _text(row.get("expense_type")) != expense_type:
            continue
        scenario = _text(row.get("scenario"))
        if scenario not in {SCENARIO_ACTUAL, budget_scenario}:
            continue
        source_row_counts[scenario] += 1
        source_type = _text(row.get("type"))
        normalized = source_type.casefold()
        value = _money(row.get("amount"), f"{period} / {source_type} / {scenario}")
        if normalized in _EXCLUDED_TYPES:
            key = (period, source_type, scenario)
            excluded[key]["source_rows"] += 1
            excluded[key]["amount"] += value
            continue
        if normalized not in _SOURCE_TYPES:
            raise DataValidationError(f"Unclassified financial source type: {source_type!r}")
        account_type, financial_class = _SOURCE_TYPES[normalized]
        gl = _text(row.get("general_ledger"))
        if not gl:
            raise DataValidationError(f"Missing general_ledger for {period} / {scenario}")
        subtype = _text(row.get("subtype")) or "unclassified"
        category = f"{account_type} | {subtype} | {gl}"
        key = (period, financial_class, category)
        raw_groups[key][scenario].append(row)
        supported_counts[scenario] += 1

    if not raw_groups:
        raise DataValidationError("No eligible Actual/Adopted Budget source lines")

    lookup: dict[tuple[str, str], Mapping[str, Any]] = {}
    for row in curated_rows:
        period = _text(row.get("period"))
        category = _text(row.get("category"))
        key = (period, category)
        if key in lookup:
            raise DataValidationError(f"Duplicate curated financial category: {key}")
        if _text(row.get("agency")) != agency:
            raise DataValidationError(f"Wrong agency on curated row {key}")
        lookup[key] = row

    paired_keys: set[tuple[str, str]] = set()
    totals: dict[tuple[str, str], dict[str, Any]] = defaultdict(
        lambda: {
            "raw_actual": Decimal(0),
            "raw_budget": Decimal(0),
            "paired_actual": Decimal(0),
            "paired_budget": Decimal(0),
            "unpaired_actual": Decimal(0),
            "unpaired_budget": Decimal(0),
            "paired_count": 0,
            "actual_only_count": 0,
            "budget_only_count": 0,
        }
    )
    exceptions: list[dict[str, Any]] = []
    for (period, financial_class, category), scenarios in sorted(raw_groups.items()):
        actual_records = scenarios.get(SCENARIO_ACTUAL, [])
        budget_records = scenarios.get(budget_scenario, [])
        actual = sum((_money(r["amount"], category) for r in actual_records), Decimal(0))
        budget = sum((_money(r["amount"], category) for r in budget_records), Decimal(0))
        subtotal = totals[(period, financial_class)]
        subtotal["raw_actual"] += actual
        subtotal["raw_budget"] += budget
        key = (period, category)

        if not actual_records or not budget_records:
            # A counterpart that is absent is NOT equivalent to a zero amount.
            if key in lookup:
                raise DataValidationError(
                    f"Curated data incorrectly fills missing scenario for {key}"
                )
            if actual_records:
                subtotal["unpaired_actual"] += actual
                subtotal["actual_only_count"] += 1
            else:
                subtotal["unpaired_budget"] += budget
                subtotal["budget_only_count"] += 1
            exceptions.append({
                "period": period,
                "financial_class": financial_class,
                "category": category,
                "status": "actual_only" if actual_records else "budget_only",
                "actual_usd": _amount_text(actual) if actual_records else None,
                "budget_usd": _amount_text(budget) if budget_records else None,
                "actual_minus_budget_usd": None,
                "reason": "No scenario counterpart in selected published source",
            })
            continue

        curated = lookup.get(key)
        if curated is None:
            raise DataValidationError(f"Paired source category missing from CSV: {key}")
        expected_type = "revenue" if financial_class == "operating_revenue" else "expense"
        if _text(curated.get("account_type")).casefold() != expected_type:
            raise DataValidationError(f"Account type disagrees with source for {key}")
        if _money(curated.get("actual"), f"{key} actual") != actual:
            raise DataValidationError(f"Actual amount fails source reconciliation: {key}")
        if _money(curated.get("budget"), f"{key} budget") != budget:
            raise DataValidationError(f"Budget amount fails source reconciliation: {key}")
        expected_ref = _canonical_ref(period, actual_records + budget_records)
        if curated.get("source_ref") != expected_ref:
            raise DataValidationError(f"Source reference fails reconciliation: {key}")
        paired_keys.add(key)
        subtotal["paired_actual"] += actual
        subtotal["paired_budget"] += budget
        subtotal["paired_count"] += 1

    unexpected = set(lookup) - paired_keys
    if unexpected:
        raise DataValidationError(
            f"Curated categories without paired source records: {sorted(unexpected)[:5]}"
        )
    if not paired_keys:
        raise DataValidationError("No paired financial records to reconcile")

    by_period_class = []
    for (period, financial_class), values in sorted(totals.items()):
        # Separate actual and budget source tie-outs. Variance is intentionally
        # not compared to zero: it is an analytically meaningful difference.
        actual_difference = values["raw_actual"] - (
            values["paired_actual"] + values["unpaired_actual"]
        )
        budget_difference = values["raw_budget"] - (
            values["paired_budget"] + values["unpaired_budget"]
        )
        if actual_difference or budget_difference:
            raise DataValidationError(
                f"Financial source tie-out failed for {period} / {financial_class}"
            )
        by_period_class.append({
            "period": period,
            "financial_class": financial_class,
            "source_actual_usd": _amount_text(values["raw_actual"]),
            "source_budget_usd": _amount_text(values["raw_budget"]),
            "paired_actual_usd": _amount_text(values["paired_actual"]),
            "paired_budget_usd": _amount_text(values["paired_budget"]),
            "actual_only_usd": _amount_text(values["unpaired_actual"]),
            "budget_only_usd": _amount_text(values["unpaired_budget"]),
            "actual_source_tie_out_difference_usd": _amount_text(actual_difference),
            "budget_source_tie_out_difference_usd": _amount_text(budget_difference),
            "paired_actual_minus_budget_usd": _amount_text(
                values["paired_actual"] - values["paired_budget"]
            ),
            "paired_category_count": values["paired_count"],
            "actual_only_category_count": values["actual_only_count"],
            "budget_only_category_count": values["budget_only_count"],
        })

    excluded_entries = [
        {
            "period": period,
            "source_type": source_type,
            "scenario": scenario,
            "source_rows": vals["source_rows"],
            "amount_usd": _amount_text(vals["amount"]),
            "reason": "Explicitly excluded non-cash liabilities; not part of operating variance",
        }
        for (period, source_type, scenario), vals in sorted(excluded.items())
    ]
    periods = sorted({period for period, _, _ in raw_groups})
    return {
        "reconciliation_version": 1,
        "status": "source_to_curated_pass_human_statement_tieout_pending",
        "scope": {
            "agency": agency,
            "fiscal_year": fiscal_year,
            "financial_plan_year": financial_plan_year,
            "expense_type": expense_type,
            "actual_scenario": SCENARIO_ACTUAL,
            "budget_scenario": budget_scenario,
            "periods": periods,
        },
        "controls": {
            "independent_actual_source_tieout": "passed",
            "independent_budget_source_tieout": "passed",
            "paired_source_ref_verification": "passed",
            "actual_equals_budget_required": False,
            "published_financial_report_tieout": "not_performed",
            "amounts_in_usd": True,
            "non_cash_liabilities_excluded_and_disclosed": True,
            "debt_service_reported_separately": True,
        },
        "counts": {
            "selected_source_rows": sum(source_row_counts.values()),
            "source_rows_by_scenario": source_row_counts,
            "included_source_rows_by_scenario": supported_counts,
            "paired_curated_categories": len(paired_keys),
            "unmatched_actual_only_categories": sum(
                x["status"] == "actual_only" for x in exceptions
            ),
            "unmatched_budget_only_categories": sum(
                x["status"] == "budget_only" for x in exceptions
            ),
            "excluded_source_rows": sum(x["source_rows"] for x in excluded_entries),
        },
        "totals_by_period_and_financial_class": by_period_class,
        "unmatched_scenario_lines": exceptions,
        "excluded_source_totals": excluded_entries,
        "limitations": (
            "Internal exact-dollar source-to-curated tie-out only. It does not "
            "establish agreement to independently published MTA financial statements "
            "or approval of source sign/account classifications."
        ),
    }
