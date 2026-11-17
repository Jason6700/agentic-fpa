#!/usr/bin/env python3
"""Pin NY Open Data MTA API records into immutable, provenance-rich monthly releases.

Requires Python 3.11+. Stdlib only (besides installed agentic_fpa package).
Raw API records and generated releases are stored under an ignored data directory.
No code in the agent execution path calls this downloader.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from agentic_fpa.snapshot import create_release, sha256_file
from agentic_fpa.reconciliation import reconcile_financial
from agentic_fpa.release_identity import (
    content_fingerprint, run_token, unique_release_id, validate_prefix
)

BASE = "https://data.ny.gov"
SOURCES = {
    "financial": ("yg77-3tkj", {
        "fiscal_year", "month", "scenario", "financial_plan_year", "expense_type",
        "agency", "type", "subtype", "general_ledger", "amount",
    }),
    "ridership": ("xfre-bxip", {"month", "agency", "ridership"}),
    "overtime": ("jkya-6vhd", {
        "month", "agency", "department", "rc", "rc_name", "job_group_description",
        "scheduled_overtime", "unscheduled_overtime", "total_overtime", "regular_time",
    }),
}
RAW_ORDER = "month, :id"  # Use the stable Socrata system row ID as tie-breaker.
PAGE_SIZE = 2000


def _request(url: str, params: dict[str, Any] | None = None) -> Any:
    suffix = ("?" + urllib.parse.urlencode(params)) if params else ""
    headers = {"User-Agent": "agentic-fpa-research/0.2 (+public-socrata-api)"}
    if os.getenv("SOCRATA_APP_TOKEN"):
        headers["X-App-Token"] = os.environ["SOCRATA_APP_TOKEN"]
    request = urllib.request.Request(url + suffix, headers=headers)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=50) as response:
                return json.load(response)
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
            code = getattr(exc, "code", None)
            if code is not None and code not in (429, 500, 502, 503, 504):
                raise RuntimeError(f"Socrata API failure {code} at {url}: {exc}") from exc
            if attempt == 3:
                raise
            time.sleep(1.5 * (2**attempt))
    raise RuntimeError("Retry exhausted")


def metadata(source: str) -> dict[str, Any]:
    dataset_id, expected_columns = SOURCES[source]
    doc = _request(f"{BASE}/api/views/{dataset_id}.json")
    cols = {entry.get("fieldName") for entry in doc.get("columns", [])}
    missing = expected_columns - cols
    if missing:
        raise ValueError(f"{source}: provider schema changed; missing: {sorted(missing)}")
    return {
        "dataset_id": dataset_id,
        "name": doc.get("name"),
        "rowsUpdatedAt": doc.get("rowsUpdatedAt"),
        "viewLastModified": doc.get("viewLastModified"),
        "field_names": sorted(cols),
        "endpoint": f"{BASE}/resource/{dataset_id}.json",
    }


def _safe_agency(value: str) -> str:
    if not value or not re.fullmatch(r"[A-Za-z0-9 _&()./+-]{1,100}", value):
        raise ValueError("Invalid agency label")
    return value.replace("'", "''")


def _month(value: str) -> str:
    if not re.match(r"^\d{4}-\d{2}-\d{2}", value):
        raise ValueError(f"Invalid source month: {value!r}")
    date.fromisoformat(value[:10])
    return value[:7]


def _decimal(raw: Any) -> Decimal:
    try:
        value = Decimal(str(raw))
    except (InvalidOperation, TypeError) as exc:
        raise ValueError(f"Invalid numeric source value: {raw!r}") from exc
    if not value.is_finite():
        raise ValueError(f"Nonfinite numeric source value: {raw!r}")
    return value


def _fingerprint(rows: list[dict[str, Any]]) -> str:
    encoded = "\n".join(json.dumps(row, sort_keys=True, separators=(",", ":"))
                        for row in rows).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def fetch_source(
    name: str, agency: str, year: int, raw_path: Path,
    include_previous_year: bool = False,
) -> dict[str, Any]:
    dataset_id, _ = SOURCES[name]
    before = metadata(name)
    start = year - (1 if include_previous_year else 0)
    # Scope by month and agency in the provider query, not locally post-download.
    where = (
        f"agency = '{_safe_agency(agency)}' AND "
        f"month >= '{start}-01-01T00:00:00' AND "
        f"month < '{year + 1}-01-01T00:00:00'"
    )
    url = f"{BASE}/resource/{dataset_id}.json"
    response = _request(url, {"$select": "count(*) as n", "$where": where})
    expected_count = int(response[0]["n"])
    result: list[dict[str, Any]] = []
    for offset in range(0, expected_count, PAGE_SIZE):
        rows = _request(url, {
            "$where": where, "$order": RAW_ORDER,
            "$limit": PAGE_SIZE, "$offset": offset
        })
        if not isinstance(rows, list) or not rows:
            raise ValueError(f"{name}: empty or malformed response at offset {offset}")
        result.extend(rows)
    recount = _request(url, {"$select": "count(*) as n", "$where": where})
    after = metadata(name)
    if int(recount[0]["n"]) != expected_count or len(result) != expected_count:
        raise ValueError(f"{name}: source row count changed during fetch")
    if before["rowsUpdatedAt"] != after["rowsUpdatedAt"]:
        raise ValueError(f"{name}: source rows changed during paginated fetch")
    if before["field_names"] != after["field_names"]:
        raise ValueError(f"{name}: source fields changed during paginated fetch")

    raw_path.parent.mkdir(parents=True, exist_ok=True)
    with raw_path.open("x", encoding="utf-8") as out:
        for record in result:
            out.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
    return {
        "source": before,
        "agency_filter": agency,
        "where": where,
        "order": RAW_ORDER,
        "count": len(result),
        "sha256": sha256_file(raw_path),
        "raw_file": raw_path.name,
    }


def _read_raw(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def _type_label(label: str) -> str | None:
    normalized = label.strip().casefold()
    if normalized in {
        "revenue", "revenues", "operating revenue", "operating revenues",
        "total revenue",
    }:
        return "revenue"
    if normalized in {
        "expense", "expenses", "operating expense", "operating expenses",
        "total expenses before non-cash liability adjs.",
        "debt service expenses",
    }:
        return "expense"
    # Non-Cash Liabilities is not treated as ordinary operating expense.
    return None  # Explicitly report unrecognized types in the audit.


def _source_ref(dataset_id: str, period: str, rows: list[dict[str, Any]]) -> str:
    # A stable fingerprint of precisely the raw contributing records.
    return f"socrata:{dataset_id}:{period}:{_fingerprint(rows)[:24]}"


def financial_transform(
    rows: list[dict[str, Any]], agency: str, year: int,
    plan_year: int, scenario: str, expense_type: str,
) -> tuple[list[dict[str, str]], dict[str, Any]]:
    grouped: dict[tuple[str, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    type_counts: Counter[str] = Counter()
    scenarios: Counter[str] = Counter()
    excluded: Counter[str] = Counter()
    for row in rows:
        period = _month(row["month"])
        type_counts[str(row.get("type", ""))] += 1
        scenarios[str(row.get("scenario", ""))] += 1
        if not period.startswith(f"{year}-"):
            continue
        if row.get("agency") != agency:
            raise ValueError("Unexpected agency returned by source query")
        if str(row.get("fiscal_year")) != str(year):
            excluded["fiscal_year_mismatch"] += 1
            continue
        if str(row.get("financial_plan_year")) != str(plan_year):
            excluded["plan_year_mismatch"] += 1
            continue
        if row.get("expense_type") != expense_type:
            excluded["expense_type_mismatch"] += 1
            continue
        label = _type_label(str(row.get("type", "")))
        if label is None:
            excluded["unrecognized_type"] += 1
            continue
        this_scenario = str(row.get("scenario", ""))
        if this_scenario not in {"Actual", scenario}:
            excluded["other_scenario"] += 1
            continue
        gl = str(row.get("general_ledger") or "").strip()
        if not gl:
            excluded["blank_gl"] += 1
            continue
        subtype = str(row.get("subtype") or "").strip()
        category = f"{label} | {subtype or 'unclassified'} | {gl}"
        grouped[(period, category, label, this_scenario)].append(row)

    by_line: dict[tuple[str, str, str], dict[str, list[dict[str, Any]]]] = defaultdict(dict)
    for (period, category, label, scen), entries in grouped.items():
        by_line[(period, category, label)][scen] = entries
    transformed: list[dict[str, str]] = []
    unmatched: list[dict[str, str]] = []
    for (period, category, label), row_group in sorted(by_line.items()):
        actual_rows = row_group.get("Actual")
        budget_rows = row_group.get(scenario)
        if not actual_rows or not budget_rows:
            unmatched.append({
                "period": period, "category": category,
                "missing_scenario": "Actual" if not actual_rows else scenario
            })
            continue
        actual = sum((_decimal(row["amount"]) for row in actual_rows), Decimal(0))
        budget = sum((_decimal(row["amount"]) for row in budget_rows), Decimal(0))
        transformed.append({
            "period": period, "agency": agency, "category": category,
            "account_type": label, "budget": format(budget, "f"),
            "actual": format(actual, "f"),
            "source_ref": _source_ref(
                "yg77-3tkj", period,
                sorted(actual_rows + budget_rows,
                       key=lambda x: json.dumps(x, sort_keys=True))
            ),
        })
    if not transformed:
        raise ValueError(
            "No paired financial Actual / Adopted Budget lines. "
            f"Check scenarios={dict(scenarios)}, types={dict(type_counts)}, "
            f"exclusions={dict(excluded)} and plan-year={plan_year}."
        )
    audit = {
        "source_scenarios": dict(scenarios),
        "source_types": dict(type_counts),
        "excluded_counts": dict(excluded),
        "paired_financial_lines": len(transformed),
        "unmatched_scenario_lines": unmatched,
        "scenario": scenario, "financial_plan_year": plan_year,
        "expense_type": expense_type,
        "note": (
            "Paired individual general-ledger lines only. Aggregate reconciliation "
            "and published expense/revenue sign convention require human review."
        ),
    }
    return transformed, audit


def ridership_transform(
    rows: list[dict[str, Any]], agency: str, year: int,
) -> tuple[list[dict[str, str]], dict[str, Any]]:
    by_period: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if row.get("agency") != agency:
            raise ValueError("Unexpected ridership agency")
        by_period[_month(row["month"])].append(row)
    output = []
    missing = []
    for month in range(1, 13):
        period = f"{year}-{month:02d}"
        previous = f"{year - 1}-{month:02d}"
        current_rows, prev_rows = by_period.get(period, []), by_period.get(previous, [])
        if not current_rows or not prev_rows:
            missing.append({"period": period, "prior_year": previous})
            continue
        current = sum((_decimal(row["ridership"]) for row in current_rows), Decimal(0))
        compare = sum((_decimal(row["ridership"]) for row in prev_rows), Decimal(0))
        if min(current, compare) < 0:
            raise ValueError("Negative ridership")
        output.append({
            "period": period, "agency": agency,
            "comparison_trips": format(compare, "f"),
            "actual_trips": format(current, "f"),
            "comparison_basis": "prior_year_same_month",
            "source_ref": _source_ref(
                "xfre-bxip", period,
                sorted(current_rows + prev_rows,
                       key=lambda x: json.dumps(x, sort_keys=True))
            ),
        })
    if not output:
        raise ValueError(f"No matching prior-year ridership months for {agency!r}")
    return output, {"paired_months": len(output), "missing_comparisons": missing}


def overtime_transform(
    rows: list[dict[str, Any]], agency: str, year: int,
) -> tuple[list[dict[str, str]], dict[str, Any]]:
    by_period: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if row.get("agency") != agency:
            raise ValueError("Unexpected overtime agency")
        period = _month(row["month"])
        if period.startswith(f"{year}-"):
            by_period[period].append(row)
    output = []
    missing_zero_fields: Counter[str] = Counter()
    tolerated_rounding_rows = 0
    max_rounding_error = Decimal(0)
    tolerance = Decimal("0.000001")  # Hours, not financial dollars.
    for period, entries in sorted(by_period.items()):
        scheduled = Decimal(0)
        unscheduled = Decimal(0)
        for entry in entries:
            # Socrata omits null/zero valued overtime fields. Preserve the
            # omission counts in audit and verify the remaining total agrees.
            values = {}
            for key in ("scheduled_overtime", "unscheduled_overtime", "total_overtime"):
                raw = entry.get(key)
                if raw in (None, ""):
                    missing_zero_fields[key] += 1
                    values[key] = Decimal(0)
                else:
                    values[key] = _decimal(raw)
            a = values["scheduled_overtime"]
            b = values["unscheduled_overtime"]
            c = values["total_overtime"]
            error = abs((a + b) - c)
            if min(a, b, c) < 0 or error > tolerance:
                raise ValueError(f"Invalid overtime hours in {agency} {period}: error {error}")
            if error > 0:
                tolerated_rounding_rows += 1
                max_rounding_error = max(max_rounding_error, error)
            scheduled += a
            unscheduled += b
        # Publish a normalized, exactly reconciling total; the source's raw
        # total values and any tiny floating-point errors remain in JSONL.
        total = scheduled + unscheduled
        output.append({
            "period": period, "agency": agency,
            "scheduled_hours": format(scheduled, "f"),
            "unscheduled_hours": format(unscheduled, "f"),
            "total_hours": format(total, "f"),
            "source_ref": _source_ref(
                "jkya-6vhd", period,
                sorted(entries, key=lambda x: json.dumps(x, sort_keys=True))
            ),
        })
    if not output:
        raise ValueError(f"No overtime records for {agency!r}, {year}")
    return output, {
        "months_with_overtime": len(output),
        "contributing_rows": len(rows),
        "source_missing_fields_treated_as_zero": dict(missing_zero_fields),
        "rounding_tolerance_hours": format(tolerance, "f"),
        "rows_with_tolerated_source_rounding": tolerated_rounding_rows,
        "max_source_rounding_error_hours": format(max_rounding_error, "f"),
    }


def _write_csv(path: Path, columns: tuple[str, ...], records: list[dict[str, str]]) -> None:
    if not records:
        raise ValueError(f"Refusing to publish empty CSV: {path.name}")
    with path.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def discover(year: int) -> dict[str, Any]:
    """Metadata + source-defined agency names, no guesses and no snapshot writes."""
    result = {}
    for name, (dataset_id, _) in SOURCES.items():
        info = metadata(name)
        endpoint = f"{BASE}/resource/{dataset_id}.json"
        # Provider-owned distinct labels; not assumed to be aligned between sources.
        groups = _request(endpoint, {
            "$select": "agency,count(*) as n", "$group": "agency",
            "$where": (
                f"month >= '{year}-01-01T00:00:00' "
                f"AND month < '{year + 1}-01-01T00:00:00'"
            ),
            "$order": "agency", "$limit": 1000,
        })
        result[name] = {"metadata": info, "agencies": groups}
    return result


def ingest(args: argparse.Namespace) -> dict[str, Any]:
    prefix = validate_prefix(args.release_prefix)
    # Candidate identity is owned by the workflow run and retry attempt (or
    # random local invocation). The content digest is calculated after download.
    invocation_token = run_token()
    staging_id = f"{prefix}-{invocation_token}-staging"
    root = Path(args.data_root)
    raw_dir = root / "raw" / staging_id
    stage_dir = root / "staging" / staging_id
    releases_dir = root / "releases"
    if raw_dir.exists() or stage_dir.exists():
        raise FileExistsError(f"Invocation staging already exists: {staging_id}")
    raw_dir.mkdir(parents=True, exist_ok=False)
    stage_dir.mkdir(parents=True, exist_ok=False)
    source_audit = {}
    try:
        labels = {
            "financial": args.financial_agency,
            "ridership": args.ridership_agency,
            "overtime": args.overtime_agency,
        }
        for name in ("financial", "ridership", "overtime"):
            source_audit[name] = fetch_source(
                name, labels[name], args.year, raw_dir / f"{name}.jsonl",
                include_previous_year=(name == "ridership"),
            )
        financial, finance_audit = financial_transform(
            _read_raw(raw_dir / "financial.jsonl"),
            args.financial_agency, args.year, args.plan_year,
            args.scenario, args.expense_type,
        )
        ridership, ridership_audit = ridership_transform(
            _read_raw(raw_dir / "ridership.jsonl"),
            args.ridership_agency, args.year,
        )
        overtime, overtime_audit = overtime_transform(
            _read_raw(raw_dir / "overtime.jsonl"),
            args.overtime_agency, args.year,
        )
        # Enforce explicit mapping: all curated rows use the nominated financial agency.
        # This relabeling is controlled by the CLI args and recorded in provenance.
        for record in ridership + overtime:
            record["agency"] = args.financial_agency
        _write_csv(
            stage_dir / "financial.csv",
            ("period", "agency", "category", "account_type", "budget", "actual", "source_ref"),
            financial
        )
        _write_csv(
            stage_dir / "ridership.csv",
            ("period", "agency", "comparison_trips", "actual_trips",
             "comparison_basis", "source_ref"),
            ridership
        )
        _write_csv(
            stage_dir / "overtime.csv",
            ("period", "agency", "scheduled_hours", "unscheduled_hours",
             "total_hours", "source_ref"),
            overtime
        )
        # Independent source-to-curated check. Actual and budget are not
        # required to agree; each is reconciled to its own scenario in raw
        # MTA records. Missing counterparts stay in the exceptions schedule.
        reconciliation = reconcile_financial(
            _read_raw(raw_dir / "financial.jsonl"), financial,
            agency=args.financial_agency,
            fiscal_year=args.year,
            financial_plan_year=args.plan_year,
            expense_type=args.expense_type,
            budget_scenario=args.scenario,
        )
        (raw_dir / "financial_reconciliation.json").write_text(
            json.dumps(reconciliation, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        finance_periods = {r["period"] for r in financial}
        ridership_periods = {r["period"] for r in ridership}
        overtime_periods = {r["period"] for r in overtime}
        common_periods = sorted(finance_periods & ridership_periods & overtime_periods)
        if not common_periods:
            raise ValueError(
                "No fully overlapping financial/ridership/overtime periods; "
                "refusing to publish a nominally integrated dataset"
            )
        # The digest encodes all raw bytes, curated bytes, and transformation
        # options; the run token prevents reuse across identical source data.
        selection = {
            "year": args.year,
            "financial_plan_year": args.plan_year,
            "scenario": args.scenario,
            "expense_type": args.expense_type,
            "source_agency_mapping": labels,
        }
        fingerprint = content_fingerprint(
            {name: item["sha256"] for name, item in source_audit.items()},
            {
                name: sha256_file(stage_dir / f"{name}.csv")
                for name in ("financial", "ridership", "overtime")
            },
            selection,
        )
        release_id = unique_release_id(prefix, invocation_token, fingerprint)
        raw_final = root / "raw" / release_id
        if raw_final.exists() or (releases_dir / release_id).exists():
            raise FileExistsError(f"Release identity already in use: {release_id}")

        report = {
            "release_id": release_id,
            "release_identity": {
                "run_token": invocation_token,
                "data_fingerprint_sha256": fingerprint,
                "selection": selection,
                "github_repository": os.getenv("GITHUB_REPOSITORY"),
                "git_commit": os.getenv("GITHUB_SHA"),
            },
            "year": args.year,
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "canonical_agency": args.financial_agency,
            "source_agency_mapping": labels,
            "source_details": source_audit,
            "financial": finance_audit,
            "financial_reconciliation": {
                "status": reconciliation["status"],
                "counts": reconciliation["counts"],
                "report_sha256": sha256_file(raw_dir / "financial_reconciliation.json"),
                "report_file": "financial_reconciliation.json",
                "published_statement_tieout": "not_performed",
            },
            "ridership": ridership_audit,
            "overtime": overtime_audit,
            "common_periods": common_periods,
            "quality_status": "automated_checks_only_human_reconciliation_pending",
        }
        (raw_dir / "audit.json").write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        release = create_release(stage_dir, releases_dir, release_id, report)
        # The raw JSONL and audit directory is named with the exact same ID.
        raw_dir.rename(raw_final)
        return {
            "release_id": release_id,
            "data_fingerprint_sha256": fingerprint,
            "run_token": invocation_token,
            "release_directory": str(release),
            "raw_directory": str(raw_final),
            "common_periods": common_periods,
            "counts": {name: value["count"] for name, value in source_audit.items()},
            "status": "source_reconciled_candidate_awaiting_published_statement_tieout",
        }
    finally:
        if stage_dir.exists():
            shutil.rmtree(stage_dir)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build frozen NY State MTA snapshots")
    parser.add_argument("command", choices=("discover", "freeze"))
    parser.add_argument("--year", type=int, default=2024)
    parser.add_argument(
        "--release-prefix", default=None,
        help="Human-readable label; full run-unique release ID is generated"
    )
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--financial-agency", default="SIR")
    parser.add_argument("--ridership-agency", default="SIR")
    parser.add_argument("--overtime-agency", default="SIR")
    parser.add_argument("--plan-year", type=int, default=2024)
    parser.add_argument("--scenario", default="Adopted Budget")
    parser.add_argument("--expense-type", default="NREIMB")
    args = parser.parse_args()
    if args.year < 2019 or args.year > date.today().year:
        parser.error("Year must be between 2019 and current year")
    if args.command == "discover":
        result = discover(args.year)
    else:
        if not args.release_prefix:
            parser.error("freeze requires --release-prefix (static --release-id forbidden)")
        result = ingest(args)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
