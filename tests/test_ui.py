"""Presentation/interaction checks using synthetic API responses, not SEC verification."""

from datetime import date
from pathlib import Path

import httpx
import pytest
import streamlit as st
from bs4 import BeautifulSoup
from streamlit.testing.v1 import AppTest

from finsight.research import ResearchRequest
from finsight.ui import (
    answer_html,
    calculated_answer_html,
    context_html,
    fact_table_html,
    format_amount,
    formula_html,
    period_label,
)

APP = Path("streamlit_app.py").resolve()
CONTEXT = {
    "form": "10-K",
    "report_date": "2025-09-27",
    "filing_date": "2025-10-31",
    "accession": "0000320193-25-000079",
}


@pytest.fixture(autouse=True)
def clear_context_cache():
    st.cache_data.clear()
    yield
    st.cache_data.clear()


@pytest.fixture
def ui_api(monkeypatch, service):
    calls = []

    def get(url, **kwargs):
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json={
                "artifacts_present": {"facts": True, "chunks": True, "index_manifest": True},
                "llm_configured": False,
            },
        )

    def post(url, *, json, **kwargs):
        calls.append((url, json))
        data = (
            [CONTEXT]
            if url.endswith("/search")
            else service.answer(ResearchRequest.model_validate(json)).model_dump(mode="json")
        )
        return httpx.Response(200, request=httpx.Request("POST", url), json=data)

    monkeypatch.setattr(httpx, "get", get)
    monkeypatch.setattr(httpx, "post", post)
    return calls


def submit(app, question):
    app.text_area(key="question").set_value(question)
    app.button[0].click().run()
    assert not app.exception
    return app


def markup(app):
    return "\n".join(item.value for item in app.markdown)


def test_answer_sources_export_and_example_keep_submitted_question(ui_api):
    app = AppTest.from_file(APP).run()
    assert not app.exception
    assert app.checkbox(key="use_llm").disabled
    assert app.selectbox(key="backend").value == "Keyword"
    submit(app, "Apple revenue in 2025")
    assert "USD 125" in markup(app)
    assert 'href="#source-1"' in markup(app)
    assert "0000320193-25-000079-index.html" in markup(app)
    assert len(app.get("download_button")) == 1
    assert app.session_state.answer["facts"][0]["value"] == "125.000000"
    app.selectbox(key="example").set_value("Apple net profit margin in 2026").run()
    assert app.text_area(key="question").value == "Apple net profit margin in 2026"
    assert app.session_state.submitted_request["question"] == "Apple revenue in 2025"
    assert "Result for <strong>Apple revenue in 2025" in markup(app)


def test_calculation_preserves_api_formula_and_decimal(ui_api, service):
    question = "Apple revenue growth from 2024 to 2025"
    expected = service.answer(ResearchRequest(question=question)).model_dump(mode="json")
    app = submit(AppTest.from_file(APP).run(), question)
    assert any(item.value == "Calculated result" for item in app.subheader)
    rendered = BeautifulSoup(markup(app), "html.parser")
    assert rendered.select_one(".fs-formula").get_text() == "(125 - 100) / 100 × 100"
    assert rendered.select_one(".fs-calculated-value").get_text() == "25.00%"
    assert app.session_state.answer == expected
    assert "28 Sep 2023 – 27 Sep 2024" in markup(app)
    assert "28 Sep 2024 – 27 Sep 2025" in markup(app)


def test_semantic_and_cutoff_sent_as_typed_arguments(ui_api):
    app = AppTest.from_file(APP).run()
    app.selectbox(key="backend").set_value("Semantic")
    app.date_input(key="cutoff").set_value(date(2025, 9, 27))
    submit(app, "Apple revenue in 2025")
    assert ui_api[-1][1] == {
        "question": "Apple revenue in 2025",
        "backend": "semantic",
        "as_of": "2025-09-27",
        "use_llm": False,
    }
    assert app.session_state.answer["status"] == "unavailable"
    assert "27 Sep 2025" in " ".join(item.value for item in app.caption)


@pytest.mark.parametrize(
    "question,status",
    [
        ("Apple stock price today", "unavailable"),
        ("Microsoft revenue in 2025", "unsupported"),
        ("Apple revenue", "needs_clarification"),
    ],
)
def test_nonanswers_do_not_show_financial_table(ui_api, question, status):
    app = submit(AppTest.from_file(APP).run(), question)
    assert app.session_state.answer["status"] == status
    assert 'class="fs-facts"' not in markup(app)
    assert app.info
    assert len(app.get("download_button")) == 1


def test_short_question_clears_stale_answer_without_request(ui_api):
    app = submit(AppTest.from_file(APP).run(), "Apple revenue in 2025")
    before = len(ui_api)
    submit(app, "  ")
    assert len(ui_api) == before
    assert "at least 3" in app.error[0].value
    assert len(app.get("download_button")) == 0


@pytest.mark.parametrize(
    "failure,message",
    [
        ("timeout", "timed out"),
        ("connection", "connection failed"),
        ("422", "rejected these inputs"),
        ("503", "could not complete"),
        ("invalid", "invalid research response"),
    ],
)
def test_failed_request_clears_previous_answer(ui_api, monkeypatch, failure, message):
    app = submit(AppTest.from_file(APP).run(), "Apple revenue in 2025")

    def fail(url, **kwargs):
        if failure == "timeout":
            raise httpx.ReadTimeout("synthetic")
        if failure == "connection":
            raise httpx.ConnectError("synthetic")
        return httpx.Response(
            200 if failure == "invalid" else int(failure),
            request=httpx.Request("POST", url),
            json={"bad": "response"},
        )

    monkeypatch.setattr(httpx, "post", fail)
    submit(app, "Apple revenue in 2024")
    assert message in app.error[0].value
    assert len(app.get("download_button")) == 0
    assert 'class="fs-facts"' not in markup(app)


def test_invalid_fact_value_not_rendered(ui_api, monkeypatch, service):
    app = AppTest.from_file(APP).run()
    data = service.answer(ResearchRequest(question="Apple revenue in 2025")).model_dump(mode="json")
    data["facts"][0]["value"] = "999"
    monkeypatch.setattr(
        httpx,
        "post",
        lambda url, **kw: httpx.Response(200, request=httpx.Request("POST", url), json=data),
    )
    submit(app, "Apple revenue in 2025")
    assert "invalid research response" in app.error[0].value
    assert len(app.get("download_button")) == 0


def test_demo_api_outage_is_readable(monkeypatch):
    def fail(*args, **kwargs):
        raise httpx.ConnectError("synthetic connection failure")

    monkeypatch.setattr(httpx, "get", fail)
    app = AppTest.from_file(APP).run()
    assert not app.exception
    assert "API is unavailable" in app.error[0].value


def test_missing_context_does_not_block_financial_query(ui_api, monkeypatch, service):
    def post(url, *, json, **kwargs):
        if url.endswith("/search"):
            raise httpx.ConnectError("synthetic search outage")
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json=service.answer(ResearchRequest.model_validate(json)).model_dump(mode="json"),
        )

    monkeypatch.setattr(httpx, "post", post)
    app = submit(AppTest.from_file(APP).run(), "Apple revenue in 2025")
    assert "Indexed filing context unavailable" in markup(app)
    assert "USD 125" in markup(app)


@pytest.mark.parametrize(
    "value,expected",
    [
        ("478834000000.000000", "478,834,000,000"),
        (
            "12345678901234567890123456789012.123456",
            "12,345,678,901,234,567,890,123,456,789,012.123456",
        ),
        ("-1250.050000", "-1,250.05"),
        ("0.000001", "0.000001"),
    ],
)
def test_exact_display_never_rounds_through_float(value, expected):
    assert format_amount(value) == expected


def test_periods_use_actual_dates_not_filing_fiscal_year():
    assert (
        period_label({"start_date": "2024-09-29", "end_date": "2025-09-27", "fiscal_year": 2026})
        == "29 Sep 2024 – 27 Sep 2025"
    )
    assert period_label({"start_date": None, "end_date": "2025-09-27"}) == "As at 27 Sep 2025"
    assert "27 Sep 2025" in context_html(CONTEXT)


def test_fact_table_escapes_markup_and_maps_source_by_id():
    html = fact_table_html(
        [
            {
                "metric": "<script>alert</script>",
                "start_date": None,
                "end_date": "2025-09-27",
                "value": "125",
                "id": "b",
            }
        ],
        [{"id": "a"}, {"id": "b"}],
    )
    assert "<script>" not in html
    assert "&lt;Script&gt;" in html
    assert 'href="#source-2"' in html and 'href="#source-1"' not in html


def test_qualitative_citation_links_preserve_escaped_evidence():
    html = answer_html('[1] Revenue < costs & "risk". [2] Unsupported reference.', 1)
    assert 'href="#source-1"' in html and 'href="#source-2"' not in html
    assert "Revenue &lt; costs &amp; &quot;risk&quot;." in html
    assert "[2] Unsupported reference." in html


@pytest.mark.parametrize(
    "formula,expected",
    [
        (
            "(478834000000.000000 - 416161000000.000000) / 416161000000.000000 × 100",
            "(478,834,000,000 - 416,161,000,000) / 416,161,000,000 × 100",
        ),
        (
            "132175000000.000000 / 478834000000.000000 × 100",
            "132,175,000,000 / 478,834,000,000 × 100",
        ),
        ("(-1250.050000 - 0.000001) / 1000.000000 × 100", "(-1,250.05 - 0.000001) / 1,000 × 100"),
        (
            "12345678901234567890123456789012.123456 / 1E+3 × 100",
            "12,345,678,901,234,567,890,123,456,789,012.123456 / 1,000 × 100",
        ),
    ],
)
def test_formula_display_preserves_every_significant_digit_and_operator(formula, expected):
    rendered = BeautifulSoup(formula_html(formula), "html.parser")
    assert rendered.get_text() == expected
    terms = [term.get_text() for term in rendered.select(".fs-formula-term")]
    assert not any(term in {"-", "/", "×"} for term in terms)
    assert terms[-1] == "× 100"


def test_result_emphasis_uses_backend_rounding_and_falls_back_safely():
    rendered = BeautifulSoup(
        calculated_answer_html("Apple revenue growth: -15.06%."), "html.parser"
    )
    assert rendered.select_one(".fs-calculated-value").get_text() == "-15.06%"
    assert rendered.select_one(".fs-calculated-label").get_text() == "Apple revenue growth"
    assert calculated_answer_html("New <summary> wording") == "New &lt;summary&gt; wording"
    assert "<script>" not in formula_html("<script>1000.000000</script>")
