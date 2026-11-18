#!/usr/bin/env python3
"""Record explicit local human approval/rejection of a validated FP&A draft.

This is a self-attested local record, not authenticated RBAC or a production
approval service. The original unapproved draft remains unchanged.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from agentic_fpa.review import review_decision


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", type=Path, required=True)
    parser.add_argument("--decision", choices=("approve", "reject"), required=True)
    parser.add_argument("--reviewer", required=True)
    parser.add_argument("--rationale", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    if args.draft.resolve() == args.output.resolve():
        parser.error("Decision file must be separate from immutable reviewed draft")
    draft = json.loads(args.draft.read_text(encoding="utf-8"))
    record = review_decision(
        draft,
        decision=args.decision,
        reviewer_id=args.reviewer,
        rationale=args.rationale,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # Never replace an existing decision. New review = new output file.
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(record, output, indent=2, ensure_ascii=False)
        output.write("\n")
    print(json.dumps({
        "record_type": record["record_type"],
        "decision_status": record["decision_status"],
        "reviewed_artifact_sha256": record["reviewed_artifact_sha256"],
        "output": str(args.output),
        "authorization_limit": record["authorization_limit"],
    }, indent=2))


if __name__ == "__main__":
    main()
