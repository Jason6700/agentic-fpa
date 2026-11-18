#!/usr/bin/env python3
"""Reproduce FP&A screening calibration against a frozen, SHA-256-pinned release.

This does not update source records, the frozen release, or the policy. The
legacy AND rule is a comparison baseline, not the recommended evaluation rule.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from agentic_fpa.finance import FinanceStore
from agentic_fpa.materiality import MaterialityPolicy
from agentic_fpa.release_trust import read_trusted_release_lock
from agentic_fpa.snapshot import load_release, sha256_file, verify_release


def calibrate(
    directory: Path, lock: Path, policy_file: Path
) -> dict[str, Any]:
    pin = read_trusted_release_lock(lock, release_directory=directory)
    manifest = verify_release(directory, trusted_manifest_sha256=pin.manifest_sha256)
    policy = MaterialityPolicy.from_file(policy_file)
    policy.validate_release(manifest)
    selected_store = load_release(
        directory, trusted_manifest_sha256=pin.manifest_sha256,
        materiality_policy=policy,
    )
    legacy_store = FinanceStore.from_directory(directory)

    period_rows: dict[str, list[dict[str, Any]]] = {}
    legacy_flags: set[tuple[str, str]] = set()
    screening_flags: set[tuple[str, str]] = set()
    by_class = Counter()
    by_class_selected = Counter()
    by_month = []
    for period in sorted({r.period for r in selected_store.financial}):
        rows = selected_store.all_variances(policy.agency, period)
        previous = legacy_store.all_variances(policy.agency, period)
        period_rows[period] = rows
        previous_labels = {r["category"] for r in previous if r["material"]}
        new_labels = {r["category"] for r in rows if r["material"]}
        legacy_flags.update((period, name) for name in previous_labels)
        screening_flags.update((period, name) for name in new_labels)
        by_month.append({
            "period": period,
            "available_lines": len(rows),
            "legacy_selected": len(previous_labels),
            "calibrated_selected": len(new_labels),
        })
        for row in rows:
            by_class[row["financial_class"]] += 1
            if row["material"]:
                by_class_selected[row["financial_class"]] += 1
    added = sorted(screening_flags - legacy_flags)
    no_longer_selected = sorted(legacy_flags - screening_flags)
    all_rows = [row for rows in period_rows.values() for row in rows]
    added_details = [
        {
            "period": row["period"],
            "category": row["category"],
            "financial_class": row["financial_class"],
            "budget_usd": row["budget_usd"],
            "actual_usd": row["actual_usd"],
            "actual_minus_budget_usd": row["actual_minus_budget_usd"],
            "variance_pct": row["variance_pct"],
            "screening_triggers": row["screening_triggers"],
            "source_ref": row["source_ref"],
        }
        for row in all_rows
        if (row["period"], row["category"]) in set(added)
    ]
    return {
        "calibration_status": "in_sample_research_screening_not_audit_materiality",
        "frozen_release_id": manifest["release_id"],
        "frozen_manifest_sha256": pin.manifest_sha256,
        "policy_id": policy.policy_id,
        "policy_file_sha256": sha256_file(policy_file),
        "source_fingerprint_sha256": policy.source_content_sha256,
        "thresholds": policy.summary()["thresholds"],
        "financial_comparison_lines": len(all_rows),
        "months": len(period_rows),
        "legacy_selected": len(legacy_flags),
        "calibrated_selected": len(screening_flags),
        "newly_selected": len(added),
        "previously_selected_now_unselected": len(no_longer_selected),
        "available_by_class": dict(sorted(by_class.items())),
        "selected_by_class": dict(sorted(by_class_selected.items())),
        "monthly": by_month,
        "newly_selected_details": added_details,
        "no_longer_selected_details": [
            {"period": period, "category": category}
            for period, category in no_longer_selected
        ],
        "interpretation": (
            "These thresholds rank which already-verified budget-to-actual lines "
            "to investigate; they do not determine audit materiality or financial "
            "statement accuracy. This in-sample calibration is not agent evaluation."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, required=True)
    parser.add_argument("--release-lock", type=Path, required=True)
    parser.add_argument("--materiality-policy", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    report = calibrate(args.release, args.release_lock, args.materiality_policy)
    if args.output is not None:
        target = args.output.resolve()
        if target.is_relative_to(args.release.resolve()):
            parser.error("--output must not change the frozen release")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        key: report[key] for key in (
            "frozen_release_id", "policy_id", "financial_comparison_lines",
            "legacy_selected", "calibrated_selected", "newly_selected",
            "previously_selected_now_unselected", "selected_by_class",
        )
    }, indent=2))


if __name__ == "__main__":
    main()
