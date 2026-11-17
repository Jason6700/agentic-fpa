"""Published MTA report controls compare like-for-like scenarios, not Actual to Budget."""

from agentic_fpa.published_controls import compare_published_controls


def _row(scenario, amount, gl="Claims"):
    return {
        "month": "2024-01-01T00:00:00.000",
        "agency": "SIR",
        "fiscal_year": "2024",
        "financial_plan_year": "2024",
        "expense_type": "NREIMB",
        "scenario": scenario,
        "type": "Total Expenses Before Non-Cash Liability Adjs.",
        "subtype": "Non-Labor Expenses",
        "general_ledger": gl,
        "amount": amount,
    }


def _control(actual, budget):
    return {
        "published_report_url": "https://www.mta.info/document/173941",
        "published_report_date": "2025-04-15",
        "scope": {
            "fiscal_year": 2024, "financial_plan_year": 2024,
            "agency": "SIR", "expense_type": "NREIMB",
            "budget_scenario": "Adopted Budget", "units": "millions_usd_3dp"
        },
        "controls": [{
            "published_label": "Claims",
            "source_type": "Total Expenses Before Non-Cash Liability Adjs.",
            "source_subtype": "Non-Labor Expenses",
            "source_general_ledger": "Claims",
            "published_actual_millions": actual,
            "published_budget_millions": budget,
        }],
    }


def test_actual_and_budget_are_not_expected_to_equal():
    data = [_row("Actual", "1234000"), _row("Adopted Budget", "1000000")]
    result = compare_published_controls(data, _control("1.234", "1.000"))
    assert result["status"] == "source_vs_published_controls_match_report_precision"
    assert result["exception_controls"] == 0
    assert result["rows"][0]["actual"]["published_precision_match"]
    assert result["rows"][0]["budget"]["published_precision_match"]


def test_api_actual_disagrees_with_published_actual_and_is_flagged():
    data = [_row("Actual", "7231000"), _row("Adopted Budget", "885000")]
    result = compare_published_controls(data, _control("2.731", "0.885"))
    assert result["status"] == "source_vs_published_exceptions_require_review"
    assert result["exception_controls"] == 1
    row = result["rows"][0]
    assert row["actual"]["api_minus_published_usd"] == "4500000.000"
    assert row["budget"]["published_precision_match"] is True


def test_published_precision_million_rounding_applied_to_each_side():
    data = [_row("Actual", "2000499"), _row("Adopted Budget", "1234500")]
    result = compare_published_controls(data, _control("2.000", "1.235"))
    assert result["exception_controls"] == 0
