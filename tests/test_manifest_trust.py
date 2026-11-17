"""Manifest trust regression tests: tamper both data and self-reported hashes."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agentic_fpa.data import DataValidationError
from agentic_fpa.release_trust import read_trusted_release_lock
from agentic_fpa.snapshot import (
    create_release,
    load_release,
    sha256_file,
    verify_candidate_release,
    verify_release,
)

DEMO = Path(__file__).resolve().parents[1] / "data" / "demo"


def _candidate(tmp_path: Path) -> Path:
    return create_release(DEMO, tmp_path / "releases", "release-v1", {"test": True})


def _trusted_lock(tmp_path: Path, release: Path) -> Path:
    path = tmp_path / "trusted" / "release-v1.json"
    path.parent.mkdir()
    path.write_text(json.dumps({
        "schema_version": 1,
        "release_id": release.name,
        "manifest_sha256": sha256_file(release / "manifest.json"),
        "github_tag_object_sha": None,
        "source": "Test-controlled independent trust root",
        "accounting_review_status": "pending",
    }), encoding="utf-8")
    return path


def test_pinned_release_verifies_and_loads(tmp_path: Path):
    release = _candidate(tmp_path)
    trusted_file = _trusted_lock(tmp_path, release)
    pin = read_trusted_release_lock(trusted_file, release_directory=release)
    assert verify_release(release, trusted_manifest_sha256=pin.manifest_sha256)["release_id"] == release.name
    assert load_release(release, trusted_manifest_sha256=pin.manifest_sha256).financial


def test_rewriting_csv_and_manifest_cannot_bypass_external_pin(tmp_path: Path):
    release = _candidate(tmp_path)
    trusted_file = _trusted_lock(tmp_path, release)
    pin = read_trusted_release_lock(trusted_file, release_directory=release)

    # Adversary replaces a valid amount and updates every self-reported value.
    financial = release / "financial.csv"
    original = financial.read_text(encoding="utf-8")
    assert "9200000" in original
    financial.write_text(original.replace("9200000", "9999999"), encoding="utf-8")
    manifest_file = release / "manifest.json"
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    manifest["files"]["financial.csv"]["sha256"] = sha256_file(financial)
    manifest["files"]["financial.csv"]["bytes"] = financial.stat().st_size
    manifest_file.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    # Existing self-consistency checks alone can be fooled.
    assert verify_candidate_release(release)["release_id"] == release.name
    with pytest.raises(DataValidationError, match="Trusted manifest SHA-256 mismatch"):
        verify_release(release, trusted_manifest_sha256=pin.manifest_sha256)
    with pytest.raises(DataValidationError, match="Trusted manifest SHA-256 mismatch"):
        load_release(release, trusted_manifest_sha256=pin.manifest_sha256)


def test_no_unpinned_release_loads(tmp_path: Path):
    release = _candidate(tmp_path)
    with pytest.raises(TypeError, match="trusted_manifest_sha256"):
        load_release(release)
    with pytest.raises(DataValidationError, match="independent 64-character"):
        verify_release(release, trusted_manifest_sha256="")


def test_lock_must_be_external_and_match_identity(tmp_path: Path):
    release = _candidate(tmp_path)
    independent = _trusted_lock(tmp_path, release)
    assert read_trusted_release_lock(independent, release_directory=release).release_id == "release-v1"

    # A trust record shipped by the archive itself is not independent evidence.
    inside = release / "forged-trust.json"
    inside.write_bytes(independent.read_bytes())
    with pytest.raises(DataValidationError, match="outside the release"):
        read_trusted_release_lock(inside, release_directory=release)

    forged = json.loads(independent.read_text(encoding="utf-8"))
    forged["release_id"] = "wrong-v1"
    independent.write_text(json.dumps(forged), encoding="utf-8")
    with pytest.raises(DataValidationError, match="does not match"):
        read_trusted_release_lock(independent, release_directory=release)


def test_lock_rejects_missing_and_invalid_pin(tmp_path: Path):
    release = _candidate(tmp_path)
    lock_path = _trusted_lock(tmp_path, release)
    data = json.loads(lock_path.read_text(encoding="utf-8"))
    data["manifest_sha256"] = "00"
    lock_path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(DataValidationError, match="64 lowercase hex"):
        read_trusted_release_lock(lock_path, release_directory=release)
    lock_path.unlink()
    with pytest.raises(DataValidationError, match="missing"):
        read_trusted_release_lock(lock_path, release_directory=release)


def test_published_lock_pin_is_separate_from_data_archive():
    repo_root = Path(__file__).resolve().parents[1]
    lock_path = (
        repo_root / "locks" /
        "mta-sir-2024-candidate-g44139881966a1-h82da89c2a46b862c.json"
    )
    data = json.loads(lock_path.read_text(encoding="utf-8"))
    assert data["manifest_sha256"] == (
        "917e5993c3a7983e9af69aca6a34a473e697d5f453cfc07efd12155be164f932"
    )
    assert data["github_tag_object_sha"] == (
        "b085620c50eaab596d6af8ceb6eefafbc4caf01e"
    )
