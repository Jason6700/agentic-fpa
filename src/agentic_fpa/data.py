"""Validated CSV contracts for immutable monthly financial and operational inputs."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path


class DataValidationError(ValueError):
    """An input dataset violates its documented contract."""


@dataclass(frozen=True)
class FinancialRow:
    period: str
    agency: str
    category: str
    account_type: str
    budget: Decimal
    actual: Decimal
    source_ref: str


@dataclass(frozen=True)
class RidershipRow:
    period: str
    agency: str
    comparison_trips: Decimal
    actual_trips: Decimal
    comparison_basis: str
    source_ref: str


@dataclass(frozen=True)
class OvertimeRow:
    period: str
    agency: str
    scheduled_hours: Decimal
    unscheduled_hours: Decimal
    total_hours: Decimal
    source_ref: str


def _period(value: str) -> str:
    text = value.strip()
    if not re.fullmatch(r"\d{4}-\d{2}", text):
        raise DataValidationError(f"Period must be YYYY-MM, got {value!r}")
    try:
        date.fromisoformat(text + "-01")
    except ValueError as exc:
        raise DataValidationError(f"Invalid period: {value!r}") from exc
    return text


def _required(row: dict[str, str], field: str) -> str:
    value = row.get(field)
    if value is None or not value.strip():
        raise DataValidationError(f"Missing or empty field {field!r}")
    return value.strip()


def _number(row: dict[str, str], field: str) -> Decimal:
    raw = _required(row, field)
    try:
        value = Decimal(raw)
    except InvalidOperation as exc:
        raise DataValidationError(f"Invalid decimal {field}: {raw!r}") from exc
    if not value.is_finite():
        raise DataValidationError(f"Nonfinite decimal {field}: {raw!r}")
    return value


def _csv(path: Path, columns: set[str]) -> list[dict[str, str]]:
    if not path.is_file():
        raise DataValidationError(f"Required input file not found: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        missing = columns - set(reader.fieldnames or [])
        if missing:
            raise DataValidationError(f"{path.name}: missing columns {sorted(missing)}")
        rows = []
        for index, row in enumerate(reader, start=2):
            if None in row:
                raise DataValidationError(f"{path.name}:{index}: Extra CSV fields")
            rows.append({key: value or "" for key, value in row.items()})
    return rows


def load_financial(path: Path) -> tuple[FinancialRow, ...]:
    columns = {"period", "agency", "category", "account_type", "budget", "actual", "source_ref"}
    result: list[FinancialRow] = []
    seen: set[tuple[str, str, str]] = set()
    for row in _csv(path, columns):
        period = _period(_required(row, "period"))
        agency = _required(row, "agency")
        category = _required(row, "category")
        account_type = _required(row, "account_type").lower()
        if account_type not in {"revenue", "expense"}:
            raise DataValidationError("account_type must be 'revenue' or 'expense'")
        key = (period, agency, category)
        if key in seen:
            raise DataValidationError(f"Duplicate financial line: {key}")
        seen.add(key)
        result.append(
            FinancialRow(period, agency, category, account_type,
                         _number(row, "budget"), _number(row, "actual"),
                         _required(row, "source_ref"))
        )
    return tuple(result)


def load_ridership(path: Path) -> tuple[RidershipRow, ...]:
    columns = {
        "period", "agency", "comparison_trips", "actual_trips",
        "comparison_basis", "source_ref"
    }
    result = []
    seen = set()
    for row in _csv(path, columns):
        period = _period(_required(row, "period"))
        agency = _required(row, "agency")
        key = (period, agency)
        if key in seen:
            raise DataValidationError(f"Duplicate ridership month: {key}")
        seen.add(key)
        comparison = _number(row, "comparison_trips")
        actual = _number(row, "actual_trips")
        basis = _required(row, "comparison_basis")
        if basis != "prior_year_same_month":
            raise DataValidationError("Only prior_year_same_month comparisons are supported")
        if comparison < 0 or actual < 0:
            raise DataValidationError("Trip counts must be nonnegative")
        result.append(
            RidershipRow(period, agency, comparison, actual, basis,
                         _required(row, "source_ref"))
        )
    return tuple(result)


def load_overtime(path: Path) -> tuple[OvertimeRow, ...]:
    columns = {"period", "agency", "scheduled_hours", "unscheduled_hours",
               "total_hours", "source_ref"}
    result = []
    seen = set()
    for row in _csv(path, columns):
        period = _period(_required(row, "period"))
        agency = _required(row, "agency")
        key = (period, agency)
        if key in seen:
            raise DataValidationError(f"Duplicate overtime month: {key}")
        seen.add(key)
        scheduled = _number(row, "scheduled_hours")
        unscheduled = _number(row, "unscheduled_hours")
        total = _number(row, "total_hours")
        if min(scheduled, unscheduled, total) < 0:
            raise DataValidationError("Overtime hours must be nonnegative")
        if scheduled + unscheduled != total:
            raise DataValidationError(f"Overtime hours do not reconcile: {key}")
        result.append(
            OvertimeRow(period, agency, scheduled, unscheduled, total,
                        _required(row, "source_ref"))
        )
    return tuple(result)
