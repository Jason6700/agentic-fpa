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
from agentic_fpa.release_trust import read_trusted_release_lock
from agentic_fpa.snapshot import sha256_file, verify_release


def run(raw_dir: Path, release: Path, lock_file: Path) -> dict:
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
        "--output", type=Path,
        help="Optional JSON audit report path outside the release and raw directories"
    )
    args = parser.parse_args()
    report = run(args.raw_dir, args.release, args.release_lock)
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
        "published_statement_tieout": "not_performed",
    }, indent=2))


if __name__ == "__main__":
    main()
