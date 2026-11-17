#!/usr/bin/env python3
"""Reconcile an existing independently pinned frozen release to its raw MTA records.

This command never modifies an existing release, raw JSONL, or trust lock.
It checks the frozen manifest pin AND raw source hash before recalculating.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from agentic_fpa.data import DataValidationError
from agentic_fpa.reconciliation import reconcile_financial
from agentic_fpa.published_controls import compare_published_controls
from agentic_fpa.research_assumptions import apply_research_assumption
from agentic_fpa.release_trust import read_trusted_release_lock
from agentic_fpa.snapshot import sha256_file, verify_release


def run(
    raw_dir: Path,
    release: Path,
    lock_file: Path,
    published_controls: Path | None = None,
    research_assumptions: Path | None = None,
) -> dict:
    if research_assumptions is not None and published_controls is None:
        raise DataValidationError(
            "Research assumptions require independent published financial controls"
        )
    trusted = read_trusted_release_lock(lock_file, release_directory=release)
    manifest = verify_release(release, trusted_manifest_sha256=trusted.manifest_sha256)
    provenance = manifest["provenance"]
    source_details = provenance["source_details"]["financial"]
    raw_path = raw_dir / "financial.jsonl"
    if raw_path.is_symlink() or not raw_path.is_file():
        raise DataValidationError("Raw financial source file missing or unsafe")
    if sha256_file(raw_path) != source_details["sha256"]:
        raise DataValidationError("Raw MTA financial source SHA-256 disagrees with frozen manifest")
    if raw_dir.name != manifest["release_id"]:
        raise DataValidationError("Raw and curated release identity disagree")

    with raw_path.open(encoding="utf-8") as stream:
        source_rows = [json.loads(line) for line in stream if line.strip()]
    with (release / "financial.csv").open(encoding="utf-8", newline="") as stream:
        curated = list(csv.DictReader(stream))
    finance_scope = provenance["financial"]
    report = reconcile_financial(
        source_rows, curated,
        agency=provenance["source_agency_mapping"]["financial"],
        fiscal_year=int(provenance["year"]),
        financial_plan_year=int(finance_scope["financial_plan_year"]),
        expense_type=finance_scope["expense_type"],
        budget_scenario=finance_scope["scenario"],
    )
    if published_controls is not None:
        controls_path = published_controls.resolve()
        if controls_path.is_relative_to(release.resolve()) or controls_path.is_relative_to(
            raw_dir.resolve()
        ):
            raise DataValidationError("Published controls must be external to raw/release archive")
        controls = json.loads(controls_path.read_text(encoding="utf-8"))
        published = compare_published_controls(source_rows, controls)
        report["published_control_comparison"] = published
        report["controls"]["published_financial_report_tieout"] = published["status"]
        if research_assumptions is not None:
            policy_path = research_assumptions.resolve()
            if policy_path.is_relative_to(release.resolve()) or policy_path.is_relative_to(
                raw_dir.resolve()
            ):
                raise DataValidationError(
                    "Research assumption policy must be outside the raw/release archive"
                )
            policy = json.loads(policy_path.read_text(encoding="utf-8"))
            report["research_assumption_resolution"] = apply_research_assumption(
                published, policy, release_id=manifest["release_id"]
            )
            report["overall_status"] = (
                "source_reconciled_external_differences_accepted_for_research_only"
            )
        else:
            report["overall_status"] = (
            "source_reconciled_published_exceptions_pending_review"
            if published["exception_controls"] else
            "source_and_selected_published_controls_match_pending_approval"
        )
    report["verified_release_id"] = manifest["release_id"]
    report["verified_manifest_sha256"] = trusted.manifest_sha256
    report["verified_raw_financial_sha256"] = source_details["sha256"]
    return report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Independently reconcile a frozen MTA dataset to its original source"
    )
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--release", type=Path, required=True)
    parser.add_argument("--release-lock", type=Path, required=True)
    parser.add_argument(
        "--published-controls", type=Path,
        help="External independently transcribed published-report control values (optional)"
    )
    parser.add_argument(
        "--research-assumptions", type=Path,
        help="Explicit versioned research-only acceptance of exactly enumerated exceptions"
    )
    parser.add_argument(
        "--output", type=Path,
        help="Optional JSON audit report path outside the release and raw directories"
    )
    args = parser.parse_args()
    report = run(
        args.raw_dir, args.release, args.release_lock, args.published_controls,
        args.research_assumptions,
    )
    if args.output:
        target = args.output.resolve()
        if target.is_relative_to(args.release.resolve()) or target.is_relative_to(
            args.raw_dir.resolve()
        ):
            parser.error("--output must be outside the frozen raw/release directories")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": report["status"],
        "release_id": report["verified_release_id"],
        "counts": report["counts"],
        "financial_reporting_periods": report["scope"]["periods"],
        "report_output": str(args.output) if args.output else None,
        "published_statement_tieout": report["controls"]["published_financial_report_tieout"],
        "published_exception_controls": report.get(
            "published_control_comparison", {}
        ).get("exception_controls"),
        "research_resolution": report.get("research_assumption_resolution", {}).get("status"),
        "research_evaluation_permitted": report.get(
            "research_assumption_resolution", {}
        ).get("research_evaluation_permitted", False),
        "formal_financial_statement_reconciliation": (
            "not_achieved" if report.get("research_assumption_resolution")
            else "not_certified"
        ),
    }, indent=2))


if __name__ == "__main__":
    main()
