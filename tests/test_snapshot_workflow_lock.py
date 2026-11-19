"""Enforce pinned dependencies for new MTA snapshot acquisitions.

The test inspects GitHub Actions source directly to prevent the deployment
workflow from reverting to unconstrained package installation. Separate
unit tests exercise the actual release and ingestion semantics.
"""

from pathlib import Path

WORKFLOW = (
    Path(__file__).resolve().parents[1] / ".github" / "workflows" / "mta-snapshot.yml"
)


def test_acquisition_workflow_stays_manual_and_uses_exact_uv_lock():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "  workflow_dispatch:" in text
    assert "\n  push:" not in text
    assert 'run: python -m pip install "uv==0.10.0"' in text
    assert "run: uv lock --check" in text
    assert "run: uv sync --locked --no-dev --python 3.11" in text
    assert "pip install -e ." not in text
    assert "runs-on: ubuntu-24.04" in text


def test_all_discovery_freeze_and_verification_run_with_locked_python():
    text = WORKFLOW.read_text(encoding="utf-8")
    command = "uv run --locked --no-dev python"
    assert text.count(f"{command} scripts/ingest_mta.py") == 2
    assert f"{command} scripts/ingest_mta.py discover --year 2024" in text
    assert f"{command} scripts/ingest_mta.py freeze" in text
    assert text.count(f"{command} - <<'PY'") == 3
    assert "\n          python scripts/ingest_mta.py" not in text
    assert "\n          python - <<'PY'" not in text


def test_candidate_artifacts_include_dependency_hash_provenance():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert 'digest("uv.lock")' in text
    assert 'digest("pyproject.toml")' in text
    assert "LOCKED_INGESTION_ENVIRONMENT" in text
    assert text.count("/tmp/mta_dependency_environment.json") >= 2
    assert 'uv_lock_sha="$(sha256sum uv.lock' in text
    assert '-m "uv_lock_sha256=$uv_lock_sha"' in text
