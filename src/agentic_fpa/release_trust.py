"""Validate a release trust lock stored outside the mutable dataset archive.

The lock binds an exact release ID to the SHA-256 of the manifest bytes. Store
locks in separately reviewed Git history or other trusted storage, and keep
the trusted commit SHA / approval record as the study's provenance anchor.

A lock is tamper-EVIDENT relative to the dataset archive. It is not a digital
signature and does not defend against compromise of the lock's trusted store.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from agentic_fpa.data import DataValidationError
from agentic_fpa.snapshot import _validate_release_id

_DIGEST = re.compile(r"[0-9a-f]{64}\Z")
_ALLOWED_FIELDS = frozenset({
    "schema_version",
    "release_id",
    "manifest_sha256",
    "github_tag_object_sha",
    "source",
    "accounting_review_status",
})


@dataclass(frozen=True)
class TrustedReleaseLock:
    release_id: str
    manifest_sha256: str
    github_tag_object_sha: str | None


def read_trusted_release_lock(
    path: str | Path, *, release_directory: str | Path
) -> TrustedReleaseLock:
    """Read a pin only from a separate, explicit trust file outside the release."""
    lock_path = Path(path)
    root = Path(release_directory)
    if lock_path.is_symlink() or not lock_path.is_file():
        raise DataValidationError("Trusted release lock is missing or is a symlink")
    # Avoid trusting a self-referential lock shipped in the compromised archive.
    if lock_path.resolve().is_relative_to(root.resolve()):
        raise DataValidationError("Trusted release lock must be outside the release directory")
    try:
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise DataValidationError("Invalid trusted release lock JSON") from exc
    if not isinstance(lock, dict) or set(lock) != _ALLOWED_FIELDS:
        raise DataValidationError("Trusted release lock does not match schema v1")
    if type(lock["schema_version"]) is not int or lock["schema_version"] != 1:
        raise DataValidationError("Unsupported trusted release lock schema")
    release_id = lock["release_id"]
    if not isinstance(release_id, str):
        raise DataValidationError("Invalid locked release ID")
    _validate_release_id(release_id)
    if release_id != root.name:
        raise DataValidationError(
            "Trusted release lock ID does not match requested release directory"
        )
    digest = lock["manifest_sha256"]
    if not isinstance(digest, str) or not _DIGEST.fullmatch(digest):
        raise DataValidationError("Trusted manifest SHA-256 must be 64 lowercase hex characters")
    tag_sha = lock["github_tag_object_sha"]
    if tag_sha is not None and (not isinstance(tag_sha, str) or
                                not re.fullmatch(r"[0-9a-f]{40}", tag_sha)):
        raise DataValidationError("Invalid annotated tag object SHA")
    if not isinstance(lock["source"], str) or not lock["source"]:
        raise DataValidationError("Missing independent pin provenance")
    if lock["accounting_review_status"] != "pending":
        raise DataValidationError("Unrecognized accounting review state")
    return TrustedReleaseLock(release_id, digest, tag_sha)
