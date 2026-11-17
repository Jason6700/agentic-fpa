"""Regression tests: no reused snapshot identity across GitHub Actions runs."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

from agentic_fpa.release_identity import (
    content_fingerprint,
    run_token,
    unique_release_id,
    validate_prefix,
)
from agentic_fpa.snapshot import verify_candidate_release


def _hashes(suffix: str) -> dict[str, str]:
    return {
        name: hashlib.sha256(f"{name}-{suffix}".encode()).hexdigest()
        for name in ("financial", "ridership", "overtime")
    }


def _fp(suffix: str = "original") -> str:
    return content_fingerprint(_hashes(suffix), _hashes(suffix), {"year": 2024})


def test_distinct_runs_can_never_reuse_an_id():
    first = unique_release_id("mta-sir-2024", run_token("44132314907", "1"), _fp())
    second = unique_release_id("mta-sir-2024", run_token("44132314908", "1"), _fp())
    assert first != second
    assert first.endswith("-h" + _fp()[:16])
    assert "-g44132314907a1-" in first


def test_reruns_are_unique_even_with_identical_data():
    first = unique_release_id("mta-sir-2024", run_token("44132314907", "1"), _fp())
    rerun = unique_release_id("mta-sir-2024", run_token("44132314907", "2"), _fp())
    assert first != rerun


def test_data_change_changes_fingerprint():
    first = unique_release_id("mta-sir-2024", run_token("123", "1"), _fp())
    changed = unique_release_id("mta-sir-2024", run_token("123", "1"), _fp("changed"))
    assert first != changed


def test_local_invocations_use_unique_uuid_nonces(monkeypatch):
    monkeypatch.delenv("GITHUB_RUN_ID", raising=False)
    monkeypatch.delenv("GITHUB_RUN_ATTEMPT", raising=False)
    a = run_token()
    b = run_token()
    assert a != b
    assert a.startswith("u")


def test_partial_or_malformed_github_environment_fails_closed(monkeypatch):
    monkeypatch.setenv("GITHUB_RUN_ID", "456")
    monkeypatch.delenv("GITHUB_RUN_ATTEMPT", raising=False)
    with pytest.raises(ValueError, match="Both GITHUB_RUN_ID"):
        run_token()
    with pytest.raises(ValueError, match="Invalid GITHUB_RUN_ID"):
        run_token("not-an-id", "1")
    with pytest.raises(ValueError, match="Invalid GITHUB_RUN_ATTEMPT"):
        run_token("123", "0")


def test_invalid_manual_label_and_hashes_are_rejected():
    with pytest.raises(ValueError, match="lowercase kebab-case"):
        validate_prefix("../release")
    with pytest.raises(ValueError, match="64-character"):
        content_fingerprint({"financial": "bad"}, _hashes("x"), {"year": 2024})
    with pytest.raises(ValueError, match="80-character"):
        unique_release_id("a-" + "b" * 34, "g" + "9" * 36 + "a1", _fp())


def _ingest_module():
    script = Path(__file__).resolve().parents[1] / "scripts" / "ingest_mta.py"
    spec = importlib.util.spec_from_file_location("ingest_mta_release_identity", script)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def test_two_ephemeral_workflow_runs_produce_separate_frozen_releases(tmp_path, monkeypatch):
    """End-to-end mocked acquisition: same source records, two runner identities."""
    module = _ingest_module()

    financial = [
        {
            "month": "2024-01-01T00:00:00.000", "agency": "SIR",
            "fiscal_year": "2024", "financial_plan_year": "2024",
            "expense_type": "NREIMB", "type": "Total Revenue",
            "subtype": "", "general_ledger": "Farebox Revenue",
            "scenario": scenario, "amount": amount,
        }
        for scenario, amount in (("Actual", "95"), ("Adopted Budget", "100"))
    ]
    ridership = [
        {"agency": "SIR", "month": f"{year}-01-01T00:00:00.000", "ridership": trips}
        for year, trips in ((2023, "80"), (2024, "90"))
    ]
    overtime = [
        {
            "agency": "SIR", "month": "2024-01-01T00:00:00.000",
            "scheduled_overtime": "5", "unscheduled_overtime": "3",
            "total_overtime": "8",
        }
    ]
    payloads = {"financial": financial, "ridership": ridership, "overtime": overtime}

    def fake_fetch_source(name, agency, year, raw_path, include_previous_year=False):
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        with raw_path.open("x", encoding="utf-8") as output:
            for row in payloads[name]:
                output.write(json.dumps(row, sort_keys=True) + "\n")
        return {
            "source": {"dataset_id": name},
            "agency_filter": agency,
            "count": len(payloads[name]),
            "sha256": module.sha256_file(raw_path),
            "raw_file": raw_path.name,
        }

    monkeypatch.setattr(module, "fetch_source", fake_fetch_source)
    args = argparse.Namespace(
        release_prefix="mta-sir-2024", data_root=str(tmp_path),
        financial_agency="SIR", ridership_agency="SIR", overtime_agency="SIR",
        year=2024, plan_year=2024, scenario="Adopted Budget", expense_type="NREIMB",
    )

    monkeypatch.setenv("GITHUB_RUN_ID", "100")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "1")
    first = module.ingest(args)

    monkeypatch.setenv("GITHUB_RUN_ID", "101")
    second = module.ingest(args)
    assert first["release_id"] != second["release_id"]
    assert first["data_fingerprint_sha256"] == second["data_fingerprint_sha256"]
    assert verify_candidate_release(Path(first["release_directory"]))["release_id"] == first["release_id"]
    assert verify_candidate_release(Path(second["release_directory"]))["release_id"] == second["release_id"]
    assert (tmp_path / "raw" / first["release_id"] / "financial.jsonl").is_file()
    assert (tmp_path / "raw" / second["release_id"] / "financial.jsonl").is_file()

    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    retry = module.ingest(args)
    assert retry["release_id"] not in {first["release_id"], second["release_id"]}
