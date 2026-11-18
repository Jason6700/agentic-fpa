"""CLI: explicit immutable releases for real data, synthetic mode only for demo."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from agentic_fpa.finance import FinanceStore
from agentic_fpa.materiality import MaterialityPolicy
from agentic_fpa.snapshot import sha256_file
from agentic_fpa.snapshot import load_release, verify_release
from agentic_fpa.release_trust import read_trusted_release_lock


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Agentic FP&A assistant")
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--release", type=Path,
        help="Explicit frozen MTA release directory; enforces manifest hashes"
    )
    source.add_argument(
        "--data-dir", type=Path, default=None,
        help="UNLOCKED CSV directory; requires --dry-run and --dev-unlocked-data"
    )
    parser.add_argument(
        "--release-lock", type=Path,
        help="Independently stored, reviewed trust pin JSON; REQUIRED with --release"
    )
    parser.add_argument(
        "--materiality-policy", type=Path,
        help="Explicit versioned FP&A screening policy, REQUIRED for frozen research releases"
    )
    parser.add_argument(
        "--dev-unlocked-data", action="store_true",
        help="Explicit opt-in for arbitrary CSV input; only valid with --data-dir --dry-run"
    )
    parser.add_argument("--agency", default="DEMO_TRANSIT")
    parser.add_argument("--period", default="2024-01", help="YYYY-MM")
    parser.add_argument("--question", default="", help="Custom investigation question")
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Run deterministic tools only; no API key or network"
    )
    args = parser.parse_args()

    # Reject unsafe execution paths BEFORE loading CSVs, checking credentials,
    # or constructing any LangChain/Gemini tools.
    if args.release is None and not args.dry_run:
        parser.error(
            "Live agent execution requires --release, --release-lock, "
            "and --materiality-policy; unlocked development data is offline-only"
        )
    if args.release is not None and args.dev_unlocked_data:
        parser.error("--dev-unlocked-data cannot be combined with --release")
    if args.data_dir is not None:
        if not args.dry_run or not args.dev_unlocked_data:
            parser.error("--data-dir requires both --dry-run and --dev-unlocked-data")
    elif args.dev_unlocked_data:
        parser.error("--dev-unlocked-data requires an explicit --data-dir")

    if args.release is not None:
        if args.release_lock is None:
            parser.error("--release requires --release-lock from trusted source-controlled history")
        if args.materiality_policy is None:
            parser.error("--release requires a versioned --materiality-policy")
        trusted = read_trusted_release_lock(
            args.release_lock, release_directory=args.release
        )
        manifest = verify_release(
            args.release, trusted_manifest_sha256=trusted.manifest_sha256
        )
        materiality = MaterialityPolicy.from_file(args.materiality_policy)
        materiality.validate_release(manifest)
        store = load_release(
            args.release,
            trusted_manifest_sha256=trusted.manifest_sha256,
            materiality_policy=materiality,
        )
        data_identity = {
            "materiality_policy_id": materiality.policy_id,
            "materiality_policy_sha256": sha256_file(args.materiality_policy),
            "trust_check": "external_manifest_sha256_pin_verified",
            "trusted_manifest_sha256": trusted.manifest_sha256,
            "mode": "locked_release",
            "research_data_eligible": True,
            "release_id": manifest["release_id"],
            "manifest_status": manifest["status"],
            "file_sha256": {k: v["sha256"] for k, v in manifest["files"].items()},
        }
    else:
        if args.release_lock is not None:
            parser.error("--release-lock requires --release")
        if args.materiality_policy is not None:
            parser.error("--materiality-policy requires --release")
        store = FinanceStore.from_directory(args.data_dir or Path("data/demo"))
        data_identity = {
            "mode": (
                "unlocked_development_dry_run" if args.data_dir is not None
                else "synthetic_demo_dry_run"
            ),
            "research_data_eligible": False,
            "llm_execution_enabled": False,
            "warning": (
                "DEVELOPMENT ONLY: unsigned/unlocked data is not eligible for "
                "research agent evaluation or MTA financial conclusions"
            ),
        }

    if args.dry_run:
        result = {
            "data_identity": data_identity,
            "material_variances": store.material_variances(args.agency, args.period),
            "ridership": store.ridership_metrics(args.agency, args.period),
            "overtime_hours": store.overtime_metrics(args.agency, args.period),
        }
        print(json.dumps(result, indent=2))
        return

    from agentic_fpa.agent import run_investigation

    question = args.question or (
        f"Investigate material budget-to-actual variances for {args.agency} "
        f"in {args.period}. Use analytical tools, cite source_ref, distinguish "
        "facts from hypotheses, and prepare draft management commentary for review."
    )
    from agentic_fpa.evidence import EvidenceValidationError
    try:
        verified_document = run_investigation(
            store, question, agency=args.agency, period=args.period,
            data_identity=data_identity,
        )
    except EvidenceValidationError as exc:
        print(json.dumps({
            "status": "blocked_evidence_validation",
            "approval_status": "unapproved_no_report",
            "reason": str(exc),
        }, indent=2))
        raise SystemExit(2) from None
    print(verified_document)


if __name__ == "__main__":
    main()
