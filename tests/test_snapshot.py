"""Frozen releases reject mutation and refuse to overwrite versioned data."""

import json
from pathlib import Path
import shutil

import pytest

from agentic_fpa.data import DataValidationError
from agentic_fpa.snapshot import create_release, load_release, verify_candidate_release, verify_release, sha256_file

DATA = Path(__file__).resolve().parents[1] / "data" / "demo"


def test_release_hash_lock_and_no_overwrite(tmp_path: Path) -> None:
    release = create_release(DATA, tmp_path / "releases", "mta-test-v1", {"test": True})
    manifest = verify_candidate_release(release)
    assert manifest["release_id"] == "mta-test-v1"
    assert manifest["files"]["financial.csv"]["rows"] == 6
    pin = sha256_file(release / "manifest.json")
    assert load_release(
        release, trusted_manifest_sha256=pin
    ).material_variances("DEMO_TRANSIT", "2024-01")["rows"]
    with pytest.raises(FileExistsError, match="already exists"):
        create_release(DATA, tmp_path / "releases", "mta-test-v1", {"test": True})
    with (release / "financial.csv").open("a") as out:
        out.write("\n")
    with pytest.raises(DataValidationError, match="hash mismatch"):
        load_release(release, trusted_manifest_sha256=pin)


def test_manifest_change_to_id_rejected(tmp_path: Path) -> None:
    release = create_release(DATA, tmp_path / "releases", "v1", {"test": True})
    path = release / "manifest.json"
    manifest = json.loads(path.read_text())
    manifest["release_id"] = "v2"
    path.write_text(json.dumps(manifest))
    with pytest.raises(DataValidationError, match="does not match"):
        verify_candidate_release(release)


def test_release_requires_valid_files(tmp_path: Path) -> None:
    stage = tmp_path / "stage"
    shutil.copytree(DATA, stage)
    (stage / "overtime.csv").unlink()
    with pytest.raises(DataValidationError, match="Required input file"):
        create_release(stage, tmp_path / "releases", "v1", {})
