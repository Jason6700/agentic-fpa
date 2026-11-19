# Dependency locking and controlled upgrades

**Research dependency baseline:** November 18, 2026  
**Project:** `agentic-fpa` v0.1.0  
**Supported Python interpreters:** 3.11 and 3.12 (`>=3.11,<3.13`)  
**Pinned resolver/installer:** `uv==0.10.0`  
**Source of truth:** repository `uv.lock` committed alongside `pyproject.toml`

## Resolved dependency graph

`pyproject.toml` deliberately retains compatible version ranges for a
future **explicit** maintenance decision, but they no longer control
runtime selection by themselves. `uv.lock` resolves and pins the complete
transitive dependency graph, platform markers and available wheel/sdist
SHA-256 hashes. A locked install never silently takes a newly published
compatible dependency just because it becomes available on PyPI.

The initial lock contains **57 resolved packages** and **504 distribution
SHA-256 hashes**. Principal resolved packages in this baseline include:

| Package | Version |
|---|---|
| `langchain` | 1.5.1 |
| `langchain-core` | 1.8.3 |
| `langchain-google-genai` | 4.5.0 |
| `langgraph` | 1.2.22 |
| `google-genai` | 3.5.0 |
| `pydantic` | 2.14.3 |
| `python-dotenv` | 1.2.4 |
| `pytest` | 9.2.0 |
| `ruff` | 0.17.5 |

The entire graph, including transitive libraries and marker-conditioned
distributions, is in `uv.lock`; the table is only an orientation aid.

## Reproduce exactly on Windows PowerShell

Install Python 3.11 or 3.12 first, then from the repository root:

```powershell
py -3.11 -m pip install "uv==0.10.0"
uv --version
uv lock --check
uv sync --locked --all-extras --python 3.11
uv run --locked --all-extras python -m pytest -q
```

Use `--python 3.12` with a Python 3.12 interpreter to reproduce the other
supported environment. On Linux, the same uv commands work; install uv with
`python3.11 -m pip install "uv==0.10.0"`.

The `--locked` option **fails** when the lock is out of date with the project
rather than silently resolving a replacement dependency graph. The `--all-extras`
option installs development/evaluation tools (pytest and ruff) as well as
runtime packages.

For provenance, record the checked-out Git SHA and lockfile SHA-256:

```powershell
git rev-parse HEAD
(Get-FileHash uv.lock -Algorithm SHA256).Hash.ToLower()
uv run --locked --all-extras python --version
```

These values should accompany evaluation case records; versions shown in
this document are not a substitute for the lockfile itself.

## Cross-platform validation

GitHub Actions executes locked installs on **ubuntu-24.04** and **windows-2022**,
with Python **3.11** and **3.12** on each OS. Every job checks
`uv lock --check`, installs via `uv sync --locked --all-extras`, and runs
the full offline unit suite, compile check and deterministic CLI smoke tests.

The initial Windows matrix exposed Git's default conversion of LF CSV files
to CRLF, which changes the **bytes** of checked-in frozen research fixtures
and invalidates their recorded checksums. `.gitattributes` now forces LF
for CSV/JSON/JSONL fixtures and `uv.lock`; **the SHA-256 assertions were
preserved rather than relaxed**.

**Cross-platform locked CI:** https://github.com/Jason6700/agentic-fpa/actions/runs/44385392303

## Controlled dependency updates

Only change dependencies via an explicit code-reviewed update, not at agent
startup or as a side effect of CI:

1. Edit dependency ranges in `pyproject.toml` if needed, or intentionally
   target a package (for example,
   `uv lock --upgrade-package langchain-google-genai`).
2. Recompute the lock with **uv 0.10.0**, review all direct/transitive
   version changes in `git diff -- uv.lock pyproject.toml`, and run
   `uv lock --check`.
3. Install from the updated lock, run the four-job CI matrix and commit
   `pyproject.toml`/`uv.lock` together in a traceable change.
4. Before comparing model evaluation outcomes across dependency changes,
   capture a new environment fingerprint; do not mix runs from differing
   graphs as if they were identical.

Avoid `uv sync --upgrade`, deleting the lock, unpinned `pip install -e`
or updating packages during a formal evaluation. GitHub Actions itself
does not modify or regenerate the lock.

## Reproducibility boundary

This locks the **Python dependency graph**, including available distribution
hashes, across the supported Python/OS combinations. Windows and Linux may
install different, individually hashed wheels, and GitHub-hosted runner OS
images/Python patch builds can still change. A locked package environment
does not freeze Gemini API model weights, Google service availability, model
IDs, output sampling or account authorization. Those must be handled and
evaluated separately in the later Gemini phase.

This work neither accessed a Google account nor called Gemini, and it
did not modify frozen MTA datasets, financial calculations or agent prompts.

## Manual MTA snapshot acquisition uses the same pinned runtime

The manual-only `.github/workflows/mta-snapshot.yml` now pins
`uv==0.10.0`, runs `uv lock --check`, and installs production runtime
dependencies using `uv sync --locked --no-dev --python 3.11`.
All ingestion discovery, freeze, and validation Python commands execute via
`uv run --locked --no-dev python`. There is **no** unpinned
`pip install -e .` fallback in the snapshot workflow.

For new candidate acquisitions, the archived artifact includes
`mta_dependency_environment.json` recording the commit, `uv.lock`
SHA-256, `pyproject.toml` SHA-256, Python/uv versions, runner context,
and number of locked packages. The candidate's annotated Git tag also
records `uv_lock_sha256` alongside its existing manifest and source
fingerprints. These are acquisition provenance checks, **not** new financial
source data or human approval.

The existing cross-platform CI matrix also invokes
`ingest_mta.py --help`, `discover --help` and `freeze --help`
using production-only locked dependencies. These checks **do not**
contact MTA, perform ingestion, create a release, or reserve a tag.
The real acquisition workflow still requires manual dispatch.
