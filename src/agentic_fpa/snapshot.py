"""Immutable (hash-enforced) curated dataset releases.

A release never fetches upstream data during agent execution. All reference data
is addressed by an explicit release ID and authenticated against a manifest.
"""

from __future__ import annotations

import csv
import hashlib
import hmac
import json
import re
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agentic_fpa.data import DataValidationError
from agentic_fpa.finance import FinanceStore
from agentic_fpa.materiality import MaterialityPolicy

CURATED_FILES = ("financial.csv", "ridership.csv", "overtime.csv")
RELEASE_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}$")
MANIFEST_SCHEMA_VERSION = 1


@dataclass(frozen=True)
class VerifiedReleaseProvenance:
    """Proof that this FinanceStore was loaded by the pinned-release code path.

    This is a process-local application control, not a cryptographic signature
    against a Python caller deliberately modifying the running process.
    """
    release_id: str
    trusted_manifest_sha256: str
    materiality_policy_id: str



def sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _rows(path: Path) -> int:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return sum(1 for _ in csv.DictReader(stream))


def _validate_release_id(release_id: str) -> None:
    if not RELEASE_RE.fullmatch(release_id) or release_id in {".", ".."}:
        raise DataValidationError("Invalid release ID: use 1-80 letters/numbers/._-")


def create_release(
    staged_data: str | Path,
    releases_root: str | Path,
    release_id: str,
    provenance: dict[str, Any],
) -> Path:
    """Copy validated CSVs into a new release, refusing to overwrite any prior version."""
    _validate_release_id(release_id)
    source = Path(staged_data)
    root = Path(releases_root)
    target = root / release_id
    if target.exists():
        raise FileExistsError(f"Release already exists and cannot be replaced: {target}")

    # Schema and per-field validation happens before any files are published.
    store = FinanceStore.from_directory(source)
    if not store.financial or not store.ridership or not store.overtime:
        raise DataValidationError("All three curated inputs must contain rows")

    root.mkdir(parents=True, exist_ok=True)
    # A temporary directory is local only; the final directory appears on success.
    temporary = root / f".{release_id}.building"
    if temporary.exists():
        raise FileExistsError(f"Stale staging path; inspect manually: {temporary}")
    try:
        temporary.mkdir()
        for name in CURATED_FILES:
            shutil.copyfile(source / name, temporary / name)
        manifest = {
            "schema_version": MANIFEST_SCHEMA_VERSION,
            "release_id": release_id,
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "status": "automated_checks_passed_human_reconciliation_pending",
            "data_basis": "curated_mta_public_api",
            "provenance": provenance,
            "files": {
                name: {
                    "sha256": sha256_file(temporary / name),
                    "bytes": (temporary / name).stat().st_size,
                    "rows": _rows(temporary / name),
                }
                for name in CURATED_FILES
            },
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        # No overwrite; a previously released directory is never reused.
        if target.exists():
            raise FileExistsError(f"Release already exists: {target}")
        temporary.rename(target)
        verify_candidate_release(target)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
    return target


def verify_candidate_release(directory: str | Path) -> dict[str, Any]:
    """Validate internal consistency only; NOT independent archive authentication."""
    release = Path(directory)
    _validate_release_id(release.name)
    manifest_path = release / "manifest.json"
    if not manifest_path.is_file():
        raise DataValidationError(f"Missing release manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != MANIFEST_SCHEMA_VERSION:
        raise DataValidationError("Unsupported manifest schema")
    if manifest.get("release_id") != release.name:
        raise DataValidationError("Manifest release ID does not match directory")
    if manifest.get("data_basis") != "curated_mta_public_api":
        raise DataValidationError("Unsupported release data basis")
    if set(manifest.get("files", {})) != set(CURATED_FILES):
        raise DataValidationError("Manifest must enumerate exactly three curated files")
    for name in CURATED_FILES:
        path = release / name
        if path.is_symlink() or not path.is_file():
            raise DataValidationError(f"Missing or unsafe release file: {name}")
        expected = manifest["files"][name]
        if sha256_file(path) != expected["sha256"]:
            raise DataValidationError(f"Release file hash mismatch: {name}")
        if path.stat().st_size != expected["bytes"] or _rows(path) != expected["rows"]:
            raise DataValidationError(f"Release file metrics mismatch: {name}")

    # Hash checks are not a substitute for validating schema and values.
    store = FinanceStore.from_directory(release)
    if not store.financial or not store.ridership or not store.overtime:
        raise DataValidationError("Release files must all contain valid data")
    return manifest


def verify_release(
    directory: str | Path, *, trusted_manifest_sha256: str
) -> dict[str, Any]:
    """Authenticate a frozen release using a separately controlled SHA-256 pin.

    The expected digest MUST originate outside the release directory, such as
    an independently versioned trusted lock committed to reviewed Git history.
    The contents of manifest.json must never supply their own trust anchor.
    """
    if not isinstance(trusted_manifest_sha256, str) or not re.fullmatch(
        r"[0-9a-f]{64}", trusted_manifest_sha256
    ):
        raise DataValidationError("An independent 64-character SHA-256 manifest pin is required")
    manifest_path = Path(directory) / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise DataValidationError("Missing or unsafe manifest.json")
    digest = sha256_file(manifest_path)
    if not hmac.compare_digest(digest, trusted_manifest_sha256):
        raise DataValidationError(
            "Trusted manifest SHA-256 mismatch: release manifest differs from the "
            "independently pinned, reviewed version"
        )
    return verify_candidate_release(directory)


def load_release(
    directory: str | Path,
    *,
    trusted_manifest_sha256: str,
    materiality_policy: MaterialityPolicy | None = None,
) -> FinanceStore:
    """Require a trusted manifest, and optionally verify an explicit screening policy.

    The snapshot creation path does not apply materiality screening. Research
    agent CLI usage requires an explicit calibrated policy (enforced by CLI).
    """
    manifest = verify_release(directory, trusted_manifest_sha256=trusted_manifest_sha256)
    if materiality_policy is not None:
        materiality_policy.validate_release(manifest)
    store = FinanceStore.from_directory(
        directory, materiality_policy=materiality_policy
    )
    if materiality_policy is not None:
        # Only the independent-hash-verified loader grants provenance needed
        # by the live agent path. Plain from_directory() is always unlocked.
        store._verified_release_provenance = VerifiedReleaseProvenance(
            release_id=manifest["release_id"],
            trusted_manifest_sha256=trusted_manifest_sha256,
            materiality_policy_id=materiality_policy.policy_id,
        )
    return store
