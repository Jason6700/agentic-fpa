"""Collision-resistant release identities across ephemeral GitHub Actions runners.

A GitHub run ID is unique within its repository. The attempt number changes
when the workflow is re-run. Pairing both with a source/content fingerprint
makes every candidate distinguishable without consulting local disk state.

Manual/local invocations use a cryptographically random UUID-based token.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from typing import Any

RELEASE_PREFIX_RE = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*\Z")
RUN_TOKEN_RE = re.compile(r"(?:g[1-9][0-9]*a[1-9][0-9]*|u[0-9a-f]{24})\Z")
DIGEST_RE = re.compile(r"[0-9a-f]{64}\Z")
SOURCE_NAMES = frozenset({"financial", "ridership", "overtime"})


def validate_prefix(prefix: str) -> str:
    """A short human-readable label, not a reusable release ID."""
    if not RELEASE_PREFIX_RE.fullmatch(prefix) or len(prefix) > 36:
        raise ValueError("Release prefix must be lowercase kebab-case, max 36 characters")
    return prefix


def run_token(
    github_run_id: str | None = None,
    github_run_attempt: str | None = None,
    *,
    local_nonce: str | None = None,
) -> str:
    """Return a unique token for this run/attempt, failing on partial GH context."""
    run_id = github_run_id if github_run_id is not None else os.getenv("GITHUB_RUN_ID")
    attempt = (
        github_run_attempt
        if github_run_attempt is not None
        else os.getenv("GITHUB_RUN_ATTEMPT")
    )
    if run_id is None and attempt is None:
        nonce = local_nonce or uuid.uuid4().hex[:24]
        if not re.fullmatch(r"[0-9a-f]{24}", nonce):
            raise ValueError("Invalid local invocation nonce")
        return "u" + nonce
    if run_id is None or attempt is None:
        raise ValueError("Both GITHUB_RUN_ID and GITHUB_RUN_ATTEMPT are required")
    if not re.fullmatch(r"[1-9][0-9]*", str(run_id)):
        raise ValueError("Invalid GITHUB_RUN_ID")
    if not re.fullmatch(r"[1-9][0-9]*", str(attempt)):
        raise ValueError("Invalid GITHUB_RUN_ATTEMPT")
    return f"g{run_id}a{attempt}"


def content_fingerprint(
    source_hashes: dict[str, str],
    curated_hashes: dict[str, str],
    selection: dict[str, Any],
) -> str:
    """Fingerprint precisely which raw and curated bytes and rules were used."""
    for hashes in (source_hashes, curated_hashes):
        if set(hashes) != SOURCE_NAMES or any(
            not isinstance(v, str) or not DIGEST_RE.fullmatch(v) for v in hashes.values()
        ):
            raise ValueError("Exactly three 64-character SHA-256 file hashes are required")
    payload = {
        "schema_version": 1,
        "source_sha256": source_hashes,
        "curated_sha256": curated_hashes,
        "selection": selection,
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
        .encode("utf-8")
    ).hexdigest()


def unique_release_id(prefix: str, token: str, fingerprint: str) -> str:
    """Create a run-unique AND data-distinguishable release ID (<= 80 chars)."""
    validate_prefix(prefix)
    if not RUN_TOKEN_RE.fullmatch(token):
        raise ValueError("Invalid generation token")
    if not DIGEST_RE.fullmatch(fingerprint):
        raise ValueError("Content fingerprint must be 64 lowercase hex characters")
    release_id = f"{prefix}-{token}-h{fingerprint[:16]}"
    if len(release_id) > 80:
        raise ValueError("Release identity exceeds the 80-character manifest limit")
    return release_id
