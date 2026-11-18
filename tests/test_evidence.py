"""Offline adversarial and positive tests of the FP&A evidence publication boundary."""

import copy
import json
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from agentic_fpa.agent import run_investigation
from agentic_fpa.data import FinancialRow
from agentic_fpa.evidence import (
    EvidenceValidationError, observed_refs_from_messages, parse_final_json,
    validate_draft,
)
from agentic_fpa.finance import FinanceStore
from agentic_fpa.review import review_decision

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "samples" / "mta-sir-2024-01"


@pytest.fixture
def store():
    return FinanceStore.from_directory(SAMPLE)


@pytest.fixture
def example(store):
    fare = store.financial_line("SIR", "2024-01", "revenue | unclassified | Farebox Revenue")
    expense = store.financial_line("SIR", "2024-01", "expense | Labor Expenses | Overtime")
    ridership = store.ridership_metrics("SIR", "2024-01")
    hours = store.overtime_metrics("SIR", "2024-01")
    rows = [
        ("financial", fare, "actual_minus_budget_usd", "USD"),
        ("financial", expense, "actual_minus_budget_usd", "USD"),
        ("ridership", ridership, "actual_minus_comparison_trips", "trips"),
        ("overtime", hours, "total_hours", "hours"),
    ]
    return {
        "schema_version": 1, "agency": "SIR", "period": "2024-01",
        "claims": [{
            "kind": kind, "source_ref": row["source_ref"],
            "category": row["category"] if kind == "financial" else None,
            "metric": metric, "value": row[metric], "unit": unit,
        } for kind, row, metric, unit in rows],
        "investigations": [{
            "code": "ridership_revenue_association",
            "source_refs": [fare["source_ref"], ridership["source_ref"]],
        }, {
            "code": "overtime_expense_association",
            "source_refs": [expense["source_ref"], hours["source_ref"]],
        }],
        "review_questions": [
            "inspect_transaction_detail", "investigate_farebox_drivers",
            "investigate_overtime_mix",
        ],
    }


def check(store, payload, observed=None):
    refs = {claim["source_ref"] for claim in payload["claims"]}
    return validate_draft(
        payload, store, agency="SIR", period="2024-01",
        observed_source_refs=refs if observed is None else observed,
        data_identity={"mode": "locked_release", "release_id": "sample-v1"},
    )


def test_verified_facts_render_only_code_owned_commentary(store, example):
    output = check(store, example)
    assert output["status"] == "awaiting_human_review"
    assert output["approval_status"] == "unapproved_draft"
    assert output["evidence_validation"] == "passed_structured_tool_observed_claims"
    assert len(output["claims"]) == 4
    facts = output["management_commentary"]["observed_facts"]
    assert any("-86343.95 USD" in text for text in facts)
    assert all("evidence " in text for text in facts)
    assert len(output["management_commentary"]["hypotheses_to_investigate"]) == 2
    assert all("caus" in t.lower() for t in output["management_commentary"]["hypotheses_to_investigate"])
    assert "causation" in output["management_commentary"]["hypotheses_to_investigate"][0]


@pytest.mark.parametrize(("field", "replacement", "pattern"), [
    ("value", "-999999.00", "numeric value disagrees"),
    ("unit", "hours", "unit disagrees"),
    ("category", "revenue | unclassified | Other Revenue", "category does not match"),
    ("source_ref", "socrata:forged-record", "invented or missing source_ref"),
    ("metric", "total_hours", "unsupported metric"),
])
def test_fabricated_numeric_claims_blocked(store, example, field, replacement, pattern):
    value = copy.deepcopy(example)
    value["claims"][0][field] = replacement
    with pytest.raises(EvidenceValidationError, match=pattern):
        check(store, value)


def test_source_ref_exists_but_tool_never_returned_it(store, example):
    observed = {c["source_ref"] for c in example["claims"][1:]}
    with pytest.raises(EvidenceValidationError, match="not returned by an invoked tool"):
        check(store, example, observed)


def test_cross_dataset_ref_and_scope_rejected(store, example):
    bad = copy.deepcopy(example)
    bad["claims"][0]["source_ref"] = bad["claims"][2]["source_ref"]
    with pytest.raises(EvidenceValidationError, match="source kind or category"):
        check(store, bad)
    bad = copy.deepcopy(example)
    bad["period"] = "2024-02"
    with pytest.raises(EvidenceValidationError, match="scope mismatch"):
        check(store, bad)


def test_duplicate_claims_fail(store, example):
    bad = copy.deepcopy(example)
    bad["claims"].append(bad["claims"][0])
    with pytest.raises(EvidenceValidationError, match="duplicate source metric"):
        check(store, bad)


def test_model_prose_and_self_approval_blocked(store, example):
    bad = copy.deepcopy(example)
    bad["approval_status"] = "approved"
    with pytest.raises(EvidenceValidationError, match="exactly the supported"):
        check(store, bad)
    bad = copy.deepcopy(example)
    bad["claims"][0]["commentary"] = "Revenue fell because ridership fell 50%."
    with pytest.raises(EvidenceValidationError, match="unsupported or missing"):
        check(store, bad)


def test_investigation_requires_correct_pairs(store, example):
    bad = copy.deepcopy(example)
    bad["investigations"][0]["source_refs"][1] = bad["claims"][3]["source_ref"]
    with pytest.raises(EvidenceValidationError, match="Ridership investigation"):
        check(store, bad)
    bad = copy.deepcopy(example)
    bad["investigations"][0]["source_refs"][0] = bad["claims"][1]["source_ref"]
    with pytest.raises(EvidenceValidationError, match="Ridership investigation"):
        check(store, bad)


def test_review_question_must_be_whitelisted(store, example):
    bad = copy.deepcopy(example)
    bad["review_questions"][0] = "I certify these figures as audited"
    with pytest.raises(EvidenceValidationError, match="Unsupported review question"):
        check(store, bad)


def test_missing_operational_data_not_fabricated(store, example):
    restricted = FinanceStore(store.financial, (), ())
    with pytest.raises(EvidenceValidationError, match="invented or missing source_ref"):
        check(restricted, example)


def test_zero_budget_percent_undefined_not_assertable():
    row = FinancialRow(
        "2024-01", "SIR", "revenue | unclassified | New Fee", "revenue",
        Decimal("0"), Decimal("20000"), "test:zero",
    )
    store = FinanceStore((row,), (), ())
    payload = {
        "schema_version": 1, "agency": "SIR", "period": "2024-01",
        "claims": [{
            "kind": "financial", "category": row.category,
            "source_ref": row.source_ref, "metric": "variance_pct",
            "value": "100", "unit": "percent",
        }],
        "investigations": [], "review_questions": [],
    }
    with pytest.raises(EvidenceValidationError, match="undefined"):
        validate_draft(payload, store, agency="SIR", period="2024-01",
                       observed_source_refs={row.source_ref})


def test_structured_json_only(store, example):
    assert parse_final_json(json.dumps(example)) == example
    with pytest.raises(EvidenceValidationError, match="valid strict JSON"):
        parse_final_json("not-json " + json.dumps(example))
    with pytest.raises(EvidenceValidationError, match="valid strict JSON"):
        parse_final_json("The variance is material; trust me.")


def test_observed_refs_ignore_ai_text_and_tool_errors(example):
    ref = example["claims"][0]["source_ref"]
    ai = SimpleNamespace(type="ai", content=json.dumps({"source_ref": ref}))
    failed = SimpleNamespace(type="tool", content=json.dumps({"verified": False, "source_ref": ref}))
    good = SimpleNamespace(type="tool", content=json.dumps({"rows": [{"source_ref": ref}]}))
    assert observed_refs_from_messages([ai, failed]) == set()
    assert observed_refs_from_messages([ai, failed, good]) == {ref}


class FakeExecutor:
    def __init__(self, payload, record):
        self.payload = payload
        self.record = record

    def invoke(self, *_args, **_kwargs):
        return {"messages": [
            SimpleNamespace(
                type="tool", name="get_financial_line", tool_call_id="t1",
                content=json.dumps(self.record),
            ),
            SimpleNamespace(type="ai", content=json.dumps(self.payload)),
        ]}


def test_agent_boundary_accepts_tool_observed_structured_draft(store, example):
    single = copy.deepcopy(example)
    single["claims"] = single["claims"][:1]
    single["investigations"] = []
    single["review_questions"] = ["investigate_farebox_drivers"]
    row = store.financial_line("SIR", "2024-01", single["claims"][0]["category"])
    result = json.loads(run_investigation(
        store, "Investigate farebox", agency="SIR", period="2024-01",
        agent_executor=FakeExecutor(single, row),
        data_identity={"mode": "locked_release", "release_id": "frozen-test"},
    ))
    assert result["approval_status"] == "unapproved_draft"
    assert result["data_identity"]["release_id"] == "frozen-test"
    assert result["tool_trace"][0]["name"] == "get_financial_line"
    assert len(result["claims"]) == 1


def test_agent_boundary_rejects_fabricated_numeric_claim(store, example):
    single = copy.deepcopy(example)
    single["claims"] = single["claims"][:1]
    single["claims"][0]["value"] = "123456.78"
    single["investigations"] = []
    single["review_questions"] = []
    row = store.financial_line("SIR", "2024-01", single["claims"][0]["category"])
    with pytest.raises(EvidenceValidationError, match="numeric value disagrees"):
        run_investigation(
            store, "Investigate", agency="SIR", period="2024-01",
            agent_executor=FakeExecutor(single, row),
        )


def test_human_review_explicit_and_artifact_bound(store, example):
    draft = check(store, example)
    original = copy.deepcopy(draft)
    record = review_decision(
        draft, reviewer_id="analyst@example.org", decision="approve",
        rationale="I independently reviewed all the cited metrics and context.",
    )
    assert record["decision_status"] == "reviewer_approved_local_record"
    assert record["reviewed_artifact_sha256"] == draft["artifact_sha256"]
    assert "self-attested" in record["authorization_limit"]
    assert draft == original
    changed = copy.deepcopy(draft)
    changed["claims"][0]["value"] = "42"
    with pytest.raises(EvidenceValidationError, match="changed after"):
        review_decision(
            changed, reviewer_id="reviewer", decision="approve",
            rationale="I independently reviewed all the cited metrics and context.",
        )
    with pytest.raises(EvidenceValidationError, match="approve or reject"):
        review_decision(
            draft, reviewer_id="reviewer", decision="auto_approve",
            rationale="I independently reviewed all the cited metrics and context.",
        )
    with pytest.raises(EvidenceValidationError, match="at least 20"):
        review_decision(draft, reviewer_id="reviewer", decision="reject", rationale="short")



def test_duplicate_json_key_and_nonfinite_constant_fail_closed():
    with pytest.raises(EvidenceValidationError, match="valid strict JSON"):
        parse_final_json('{"schema_version":1,"schema_version":1}')
    with pytest.raises(EvidenceValidationError, match="valid strict JSON"):
        parse_final_json('{"schema_version":NaN}')


def test_nonstring_investigation_code_fails_closed(store, example):
    bad = copy.deepcopy(example)
    bad["investigations"][0]["code"] = {"illegal": "nested"}
    with pytest.raises(EvidenceValidationError, match="Unsupported investigation code"):
        check(store, bad)
