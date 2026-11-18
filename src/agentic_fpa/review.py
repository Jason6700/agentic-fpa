"""Separate, explicit, locally attested human-review records for verified drafts.

The model cannot invoke this API through LangChain tools. A reviewer must
provide an explicit decision, identity and rationale outside the agent.
This is a local audit attestation, NOT authenticated RBAC or a secure approval
service. Neither evidence nor underlying source data is ever overwritten.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any, Mapping

from agentic_fpa.evidence import EvidenceValidationError

_ID = re.compile(r"[A-Za-z0-9_.@-]{2,100}\Z")


def review_decision(
    draft: Mapping[str, Any],
    *,
    reviewer_id: str,
    decision: str,
    rationale: str,
) -> dict[str, Any]:
    """Check signed-by-content draft identity and create an independent decision."""
    if not isinstance(draft, dict):
        raise EvidenceValidationError("Reviewer requires a structured validated draft")
    digest = draft.get("artifact_sha256")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise EvidenceValidationError("Missing validated artifact SHA-256")
    original = {key: value for key, value in draft.items() if key != "artifact_sha256"}
    canonical = json.dumps(
        original, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )
    expected = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    if digest != expected:
        raise EvidenceValidationError("Draft was changed after evidence validation")
    if (
        draft.get("schema_version") != 1
        or draft.get("status") != "awaiting_human_review"
        or draft.get("approval_status") != "unapproved_draft"
        or draft.get("evidence_validation") != "passed_structured_tool_observed_claims"
    ):
        raise EvidenceValidationError("Reviewer may decide only on an evidence-verified draft")
    if decision not in {"approve", "reject"}:
        raise EvidenceValidationError("Human review decision must be approve or reject")
    if not isinstance(reviewer_id, str) or not _ID.fullmatch(reviewer_id):
        raise EvidenceValidationError("Human reviewer ID must be explicit and valid")
    if not isinstance(rationale, str) or len(rationale.strip()) < 20:
        raise EvidenceValidationError("Human rationale must contain at least 20 characters")
    return {
        "schema_version": 1,
        "record_type": "local_human_review_attestation",
        "decision": decision,
        "decision_status": (
            "reviewer_approved_local_record" if decision == "approve"
            else "reviewer_rejected_local_record"
        ),
        "reviewer_id": reviewer_id,
        "rationale": rationale.strip(),
        "reviewed_at_utc": datetime.now(timezone.utc).isoformat(),
        "reviewed_artifact_sha256": digest,
        "agency": draft["agency"],
        "period": draft["period"],
        "record_scope": "separate_from_model_draft_and_frozen_source",
        "authorization_limit": (
            "Reviewer identity is self-attested by the operator. This is not "
            "authenticated RBAC, secure signoff or a production audit log."
        ),
    }
