"""Versioned, data-calibrated FP&A investigation screening.

This is NOT financial statement audit materiality. It ranks budget-to-actual
differences for analyst investigation, using absolute and relative thresholds
calibrated to a pinned source snapshot. Original financial amounts are unchanged.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Mapping

from agentic_fpa.data import DataValidationError, FinancialRow

_CLASSES = ("operating_revenue", "operating_expense", "debt_service_expense")
_SHA256_RE = re.compile(r"[0-9a-f]{64}\Z")
_RULE_FIELDS = frozenset({
    "absolute_usd", "relative_pct", "relative_floor_usd", "zero_budget_floor_usd",
})
_POLICY_FIELDS = frozenset({
    "schema_version", "policy_id", "purpose", "agency", "fiscal_year",
    "source_content_sha256", "calibration_note", "thresholds",
})
PURPOSE = "fpna_investigation_screening_not_audit_materiality"


def _as_decimal(raw: Any, field: str, *, strictly_positive: bool = True) -> Decimal:
    # Reject floats so policy thresholds cannot silently depend on binary rounding.
    if not isinstance(raw, str) or not raw.strip():
        raise DataValidationError(f"{field} must be a decimal STRING")
    try:
        value = Decimal(raw)
    except InvalidOperation as exc:
        raise DataValidationError(f"Invalid decimal in {field}") from exc
    if not value.is_finite() or (value <= 0 if strictly_positive else value < 0):
        raise DataValidationError(f"{field} must be finite and nonnegative/positive")
    return value


@dataclass(frozen=True)
class ScreeningRule:
    absolute_usd: Decimal
    relative_pct: Decimal
    relative_floor_usd: Decimal
    zero_budget_floor_usd: Decimal

    @classmethod
    def from_document(cls, document: Mapping[str, Any], label: str) -> "ScreeningRule":
        if not isinstance(document, dict) or set(document) != _RULE_FIELDS:
            raise DataValidationError(f"Invalid screening thresholds for {label}")
        return cls(**{
            field: _as_decimal(document[field], f"{label}.{field}")
            for field in _RULE_FIELDS
        })

    def to_dict(self) -> dict[str, str]:
        return {field: format(getattr(self, field), "f") for field in sorted(_RULE_FIELDS)}


@dataclass(frozen=True)
class MaterialityPolicy:
    policy_id: str
    agency: str
    fiscal_year: int
    source_content_sha256: str
    calibration_note: str
    thresholds: Mapping[str, ScreeningRule]

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> "MaterialityPolicy":
        if not isinstance(document, dict) or set(document) != _POLICY_FIELDS:
            raise DataValidationError("Unsupported materiality policy format")
        if type(document["schema_version"]) is not int or document["schema_version"] != 1:
            raise DataValidationError("Unsupported materiality policy schema")
        if document["purpose"] != PURPOSE:
            raise DataValidationError("Policy must be FP&A screening, not audit materiality")
        policy_id = document["policy_id"]
        if not isinstance(policy_id, str) or not re.fullmatch(
            r"[a-z][a-z0-9-]{2,79}", policy_id
        ):
            raise DataValidationError("Invalid materiality policy identifier")
        agency = document["agency"]
        fiscal_year = document["fiscal_year"]
        fingerprint = document["source_content_sha256"]
        if not isinstance(agency, str) or not agency.strip():
            raise DataValidationError("Materiality policy requires agency")
        if type(fiscal_year) is not int or not 2019 <= fiscal_year <= 2100:
            raise DataValidationError("Invalid materiality policy fiscal year")
        if not isinstance(fingerprint, str) or not _SHA256_RE.fullmatch(fingerprint):
            raise DataValidationError("Policy requires a pinned source-content SHA-256")
        note = document["calibration_note"]
        if not isinstance(note, str) or not note.strip():
            raise DataValidationError("Materiality policy requires a calibration note")
        source_rules = document["thresholds"]
        if not isinstance(source_rules, dict) or set(source_rules) != set(_CLASSES):
            raise DataValidationError("All three financial class rules are required")
        return cls(
            policy_id=policy_id,
            agency=agency,
            fiscal_year=fiscal_year,
            source_content_sha256=fingerprint,
            calibration_note=note,
            thresholds={
                financial_class: ScreeningRule.from_document(
                    source_rules[financial_class], financial_class
                )
                for financial_class in _CLASSES
            },
        )

    @classmethod
    def from_file(cls, path: str | Path) -> "MaterialityPolicy":
        file = Path(path)
        if file.is_symlink() or not file.is_file():
            raise DataValidationError("Materiality policy file missing or unsafe")
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise DataValidationError("Invalid materiality policy JSON") from exc
        return cls.from_document(data)

    def validate_release(self, manifest: Mapping[str, Any]) -> None:
        """Fail closed when policy is accidentally paired with different MTA data."""
        provenance = manifest.get("provenance")
        if not isinstance(provenance, Mapping):
            raise DataValidationError("Release has no provenance for policy matching")
        identity = provenance.get("release_identity")
        if not isinstance(identity, Mapping):
            raise DataValidationError("Release has no source fingerprint for policy matching")
        if identity.get("data_fingerprint_sha256") != self.source_content_sha256:
            raise DataValidationError("Materiality policy does not match frozen dataset content")
        if provenance.get("canonical_agency") != self.agency:
            raise DataValidationError("Materiality policy does not match dataset agency")
        if type(provenance.get("year")) is not int or provenance["year"] != self.fiscal_year:
            raise DataValidationError("Materiality policy does not match dataset fiscal year")

    def validate_row(self, row: FinancialRow) -> None:
        if row.agency != self.agency or not row.period.startswith(f"{self.fiscal_year}-"):
            raise DataValidationError(
                "Materiality policy cannot screen out-of-scope agency or fiscal period"
            )

    def summary(self) -> dict[str, Any]:
        return {
            "policy_id": self.policy_id,
            "purpose": PURPOSE,
            "agency": self.agency,
            "fiscal_year": self.fiscal_year,
            "calibrated_source_sha256": self.source_content_sha256,
            "calibration_note": self.calibration_note,
            "operator": (
                "absolute OR (percentage AND relative floor), with separate "
                "zero-budget nonzero-actual floor"
            ),
            "thresholds": {
                name: self.thresholds[name].to_dict() for name in _CLASSES
            },
        }


def financial_class(row: FinancialRow) -> str:
    """Strictly classify the actual MTA category hierarchy; support demo labels."""
    if row.account_type not in ("revenue", "expense"):
        raise DataValidationError("Unknown account_type in financial materiality")
    parts = [item.strip() for item in row.category.split(" | ")]
    if len(parts) == 3:
        if parts[0] != row.account_type:
            raise DataValidationError("Category prefix disagrees with financial account_type")
        if row.account_type == "revenue":
            return "operating_revenue"
        return (
            "debt_service_expense"
            if parts[1].casefold().startswith("debt service")
            else "operating_expense"
        )
    # Legacy demo lines do not carry MTA hierarchical tags.
    return "operating_revenue" if row.account_type == "revenue" else "operating_expense"


def screen_variance(
    row: FinancialRow,
    policy: MaterialityPolicy,
) -> tuple[bool, list[str], str]:
    """Evaluate unrounded Decimal amounts; evidence of selection is explicit."""
    policy.validate_row(row)
    group = financial_class(row)
    rule = policy.thresholds[group]
    amount = abs(row.actual - row.budget)
    if amount == 0:
        return False, [], group
    if row.budget == 0:
        # Do not treat a zero budget as 100% or divide by zero.
        selected = amount >= rule.zero_budget_floor_usd
        return selected, ["unbudgeted_activity"] if selected else [], group
    percentage = (amount / abs(row.budget)) * Decimal("100")
    triggers: list[str] = []
    if amount >= rule.absolute_usd:
        triggers.append("absolute_amount")
    if amount >= rule.relative_floor_usd and percentage >= rule.relative_pct:
        triggers.append("relative_with_de_minimis_floor")
    return bool(triggers), triggers, group
