"""Command-line entry point for deterministic checks and Gemini-driven investigations."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from agentic_fpa.finance import FinanceStore


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Agentic FP&A assistant")
    parser.add_argument(
        "--data-dir", type=Path, default=Path("data/demo"),
        help="Directory containing financial.csv, ridership.csv, overtime.csv"
    )
    parser.add_argument("--agency", default="DEMO_TRANSIT")
    parser.add_argument("--period", default="2024-01", help="YYYY-MM")
    parser.add_argument("--question", default="", help="Custom investigation question")
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Run deterministic tools only; no Gemini API key or network required"
    )
    args = parser.parse_args()
    store = FinanceStore.from_directory(args.data_dir)

    if args.dry_run:
        result = {
            "kind": "deterministic_demo_only_no_llm",
            "material_variances": store.material_variances(args.agency, args.period),
            "ridership": store.ridership_metrics(args.agency, args.period),
            "overtime_hours": store.overtime_metrics(args.agency, args.period),
        }
        print(json.dumps(result, indent=2))
        return

    from agentic_fpa.agent import run_investigation

    question = args.question or (
        f"Investigate material budget-to-actual variances for {args.agency} in "
        f"{args.period}. Use the financial and operational tools, cite source_ref "
        "for each material finding, distinguish facts from hypotheses, and write "
        "draft management commentary requiring human review."
    )
    print(run_investigation(store, question))


if __name__ == "__main__":
    main()
