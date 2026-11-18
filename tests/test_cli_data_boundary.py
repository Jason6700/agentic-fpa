"""CLI and model-factory gates: unverified CSV data cannot reach live Gemini.

No network or credentials are required. The allowed production-like branch is
exercised with a synthetic but independently pinned temporary frozen release;
this tests routing and trust controls, not real MTA model accuracy.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from agentic_fpa.agent import build_agent, run_investigation
from agentic_fpa.cli import main
from agentic_fpa.finance import FinanceStore
from agentic_fpa.materiality import MaterialityPolicy
from agentic_fpa.snapshot import (
    VerifiedReleaseProvenance, create_release, load_release,
    sha256_file,
)

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "data" / "demo"
SIR_POLICY = ROOT / "config" / "materiality" / "sir_2024_screening_v1.json"
HASH = "a" * 64


def invoke(monkeypatch, capsys, args):
    monkeypatch.setattr(sys, "argv", ["agentic-fpa", *args])
    main()
    return json.loads(capsys.readouterr().out)


def blocked(monkeypatch, capsys, args, expected):
    monkeypatch.setattr(sys, "argv", ["agentic-fpa", *args])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    assert expected in capsys.readouterr().err


@pytest.mark.parametrize("args", [
    [],
    ["--data-dir", str(DEMO), "--agency", "DEMO_TRANSIT"],
    ["--dev-unlocked-data", "--data-dir", str(DEMO), "--agency", "DEMO_TRANSIT"],
    ["--question", "Run a finance investigation"],
])
def test_live_cli_without_frozen_release_fails_before_model(monkeypatch, capsys, args):
    monkeypatch.setenv("GOOGLE_API_KEY", "dummy-key")
    blocked(monkeypatch, capsys, args, "Live agent execution requires --release")


def test_explicit_unlocked_data_requires_two_flags(monkeypatch, capsys):
    blocked(
        monkeypatch, capsys,
        ["--dry-run", "--data-dir", str(DEMO), "--agency", "DEMO_TRANSIT"],
        "--data-dir requires both --dry-run and --dev-unlocked-data",
    )
    blocked(
        monkeypatch, capsys,
        ["--dry-run", "--dev-unlocked-data", "--agency", "DEMO_TRANSIT"],
        "--dev-unlocked-data requires an explicit --data-dir",
    )


def test_deterministic_demo_mode_without_opt_in(monkeypatch, capsys):
    result = invoke(monkeypatch, capsys, [
        "--dry-run", "--agency", "DEMO_TRANSIT", "--period", "2024-01",
    ])
    assert result["data_identity"]["mode"] == "synthetic_demo_dry_run"
    assert result["data_identity"]["research_data_eligible"] is False
    assert result["data_identity"]["llm_execution_enabled"] is False
    assert result["material_variances"]["rows"]


def test_explicit_development_data_is_offline_only(monkeypatch, capsys):
    result = invoke(monkeypatch, capsys, [
        "--dry-run", "--dev-unlocked-data", "--data-dir", str(DEMO),
        "--agency", "DEMO_TRANSIT", "--period", "2024-01",
    ])
    assert result["data_identity"]["mode"] == "unlocked_development_dry_run"
    assert result["data_identity"]["research_data_eligible"] is False
    assert result["data_identity"]["llm_execution_enabled"] is False


def test_agent_factory_and_live_run_refuse_unverified_store_even_with_api_key(monkeypatch):
    store = FinanceStore.from_directory(DEMO)
    monkeypatch.setenv("GOOGLE_API_KEY", "fake-do-not-contact")
    with pytest.raises(RuntimeError, match="verified frozen release"):
        build_agent(store)
    with pytest.raises(RuntimeError, match="verified frozen release"):
        run_investigation(store, "Investigate", agency="DEMO_TRANSIT", period="2024-01")


def frozen_fixture(tmp_path):
    """A temporary, internally consistent frozen fixture with an external lock."""
    provenance = {
        "canonical_agency": "DEMO_TRANSIT",
        "year": 2024,
        "release_identity": {"data_fingerprint_sha256": HASH},
    }
    release = create_release(DEMO, tmp_path / "releases", "test-pinned-2024", provenance)
    policy_data = json.loads(SIR_POLICY.read_text(encoding="utf-8"))
    policy_data["policy_id"] = "test-pinned-2024-screening-v1"
    policy_data["agency"] = "DEMO_TRANSIT"
    policy_data["fiscal_year"] = 2024
    policy_data["source_content_sha256"] = HASH
    policy_path = tmp_path / "policy.json"
    policy_path.write_text(json.dumps(policy_data) + "\n", encoding="utf-8")
    lock_path = tmp_path / "trust-lock.json"
    lock_path.write_text(json.dumps({
        "schema_version": 1, "release_id": release.name,
        "manifest_sha256": sha256_file(release / "manifest.json"),
        "github_tag_object_sha": None,
        "source": "Independent test fixture lock held outside the release",
        "accounting_review_status": "pending",
    }) + "\n", encoding="utf-8")
    return release, lock_path, policy_path


def locked_args(release, lock, policy):
    return [
        "--release", str(release), "--release-lock", str(lock),
        "--materiality-policy", str(policy),
        "--agency", "DEMO_TRANSIT", "--period", "2024-01",
    ]


def test_verified_frozen_release_dry_run_and_provenance(monkeypatch, capsys, tmp_path):
    release, lock, policy = frozen_fixture(tmp_path)
    result = invoke(monkeypatch, capsys, ["--dry-run", *locked_args(release, lock, policy)])
    assert result["data_identity"]["mode"] == "locked_release"
    assert result["data_identity"]["research_data_eligible"] is True
    assert result["data_identity"]["trust_check"] == "external_manifest_sha256_pin_verified"
    assert result["data_identity"]["release_id"] == release.name
    stored = load_release(
        release, trusted_manifest_sha256=sha256_file(release / "manifest.json"),
        materiality_policy=MaterialityPolicy.from_file(policy),
    )
    assert isinstance(stored._verified_release_provenance, VerifiedReleaseProvenance)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    # The verified factory advances to the credential gate, rather than failing
    # on missing data provenance. No model connection is attempted.
    with pytest.raises(RuntimeError, match="GOOGLE_API_KEY"):
        build_agent(stored)


def test_verified_frozen_release_non_dry_routes_to_agent(monkeypatch, capsys, tmp_path):
    release, lock, policy = frozen_fixture(tmp_path)
    import agentic_fpa.agent as agent_module

    observed = {}

    def fake_live_agent(store, question, *, agency, period, data_identity):
        proof = getattr(store, "_verified_release_provenance", None)
        assert isinstance(proof, VerifiedReleaseProvenance)
        assert proof.release_id == release.name
        observed.update({"agency": agency, "period": period, "identity": data_identity})
        return json.dumps({"test_only": "verified_route", "unapproved": True})

    monkeypatch.setattr(agent_module, "run_investigation", fake_live_agent)
    result = invoke(monkeypatch, capsys, locked_args(release, lock, policy))
    assert result == {"test_only": "verified_route", "unapproved": True}
    assert observed["identity"]["research_data_eligible"] is True
    assert observed["agency"] == "DEMO_TRANSIT"


def test_release_with_dev_flag_or_missing_pins_is_rejected(monkeypatch, capsys, tmp_path):
    release, lock, policy = frozen_fixture(tmp_path)
    blocked(
        monkeypatch, capsys,
        ["--dry-run", "--dev-unlocked-data", *locked_args(release, lock, policy)],
        "cannot be combined with --release",
    )
    blocked(
        monkeypatch, capsys,
        ["--release", str(release), "--dry-run"],
        "--release requires --release-lock",
    )
    blocked(
        monkeypatch, capsys,
        ["--release", str(release), "--release-lock", str(lock), "--dry-run"],
        "--release requires a versioned --materiality-policy",
    )


def test_release_rejects_modified_manifest_or_wrong_policy(monkeypatch, capsys, tmp_path):
    release, lock, policy = frozen_fixture(tmp_path)
    policy_obj = json.loads(policy.read_text(encoding="utf-8"))
    policy_obj["source_content_sha256"] = "b" * 64
    policy.write_text(json.dumps(policy_obj), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["agentic-fpa", "--dry-run", *locked_args(release, lock, policy)])
    with pytest.raises(Exception, match="does not match frozen dataset content"):
        main()
    policy_obj["source_content_sha256"] = HASH
    policy.write_text(json.dumps(policy_obj), encoding="utf-8")
    with (release / "financial.csv").open("a", encoding="utf-8") as output:
        output.write("\n")
    with pytest.raises(Exception, match="hash mismatch"):
        main()
