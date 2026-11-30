from decimal import Decimal
from types import SimpleNamespace

import pytest

from finsight.research import (
    ResearchRequest,
    ResearchService,
    calculate,
    choose_excerpts,
    get_market_data,
)
from finsight.responses import QuoteSelection, select_quotes


def test_financial_exact_value_and_provenance(service):
    result = service.answer(ResearchRequest(question="What was Apple's revenue in 2025?"))
    assert result.status == "answered" and result.route == "financial"
    assert result.facts[0]["value"] == Decimal("125")
    assert "USD 125" in result.answer
    assert result.sources[0].accession == "0000320193-25-000079"


def test_growth_and_margin_show_explicit_calculations(service):
    growth = service.answer(ResearchRequest(question="Apple revenue growth from 2024 to 2025"))
    assert growth.calculation.value == Decimal("25")
    assert growth.calculation.operands == [Decimal("125"), Decimal("100")]
    margin = service.answer(ResearchRequest(question="Apple net profit margin 2025"))
    assert margin.calculation.value == Decimal("20")
    assert len(margin.sources) == 2


@pytest.mark.parametrize(
    "question,explanation",
    [
        ("Apple net profit margin growth from 2024 to 2025", "margin"),
        ("Apple net income margin year-over-year 2025", "margin"),
        ("Apple net profit margin YoY 2025", "margin"),
        ("Apple revenue in EUR in 2025", "USD"),
        ("Apple revenue in euros 2025", "USD"),
        ("Apple revenue 2025 in €", "USD"),
        ("Apple revenue and EPS 2025", "per-share"),
        ("Apple EPS and revenue 2025", "per-share"),
        ("Apple revenue and earnings per share 2025", "per-share"),
    ],
)
def test_unsupported_question_parts_are_not_silently_ignored(service, question, explanation):
    result = service.answer(ResearchRequest(question=question))
    assert result.status == "unsupported"
    assert explanation in result.answer
    assert result.facts == [] and result.sources == [] and result.calculation is None


def test_explicit_usd_still_returns_supported_exact_facts(service):
    result = service.answer(ResearchRequest(question="Apple revenue in USD in 2025"))
    assert result.status == "answered"
    assert result.facts[0]["unit"] == "USD" and result.facts[0]["value"] == Decimal("125")


@pytest.mark.parametrize("right", [Decimal("0"), Decimal("-1"), Decimal("NaN")])
def test_bad_denominator_rejected(right):
    with pytest.raises(ValueError):
        calculate("growth_percent", Decimal("1"), right)


@pytest.mark.parametrize(
    "question,status",
    [
        ("Apple revenue", "needs_clarification"),
        ("Apple Q1 revenue 2025", "needs_clarification"),
        ("Apple revenue and net income 2025", "needs_clarification"),
        ("Apple revenue growth from 2025 to 2024", "unavailable"),
        ("Apple iPhone revenue 2025", "unavailable"),
        ("Apple gross margin 2025", "unavailable"),
        ("Apple operating income 2025", "unavailable"),
        ("Apple revenue 2030", "unavailable"),
        ("Microsoft revenue 2025", "unsupported"),
        ("Predict Apple revenue next year", "unsupported"),
        ("Apple stock price today", "unavailable"),
    ],
)
def test_unsupported_missing_or_ambiguous_questions_do_not_invent(service, question, status):
    result = service.answer(ResearchRequest(question=question))
    assert result.status == status
    assert result.facts == [] and result.calculation is None


def test_as_of_blocks_future_information(service):
    answer = service.answer(ResearchRequest(question="Apple revenue 2025", as_of="2025-09-27"))
    assert answer.status == "unavailable"


def test_qualitative_quotes_are_verbatim_and_have_offsets(tmp_path):
    quote = "Apple relies on supplier manufacturing and final assembly for its products."
    hit = {
        "id": "fixture",
        "text": quote,
        "start_char": 10,
        "section": "1A",
        "report_date": "2026-09-26",
        "filing_date": "2026-11-03",
        "accession": "0000320193-26-000026",
        "sha256": "hash",
        "source_url": "https://www.sec.gov/Archives/example.htm#risks",
    }
    service = ResearchService(search=lambda request, backend: [hit])
    result = service.answer(ResearchRequest(question="How does Apple use supplier manufacturing?"))
    assert result.sources[0].quote == quote
    assert result.sources[0].start_char == 10
    assert result.sources[0].end_char == 10 + len(quote)
    assert (
        service.answer(
            ResearchRequest(question="How does Apple use suppliers?", as_of="2025-12-31")
        ).status
        == "unavailable"
    )


@pytest.mark.parametrize(
    "quote,source_id", [("invented 999 dollars", "source"), ("original text", "wrong-id")]
)
def test_llm_fabrication_or_bad_citation_is_rejected(quote, source_id):
    response = SimpleNamespace(
        status="completed",
        output_parsed=QuoteSelection(quotes=[{"quote": quote, "source_id": source_id}]),
    )
    client = SimpleNamespace(responses=SimpleNamespace(parse=lambda **kwargs: response))
    with pytest.raises(ValueError, match="citation|verbatim"):
        select_quotes(
            "Question",
            [{"id": "source", "text": "original text"}],
            client=client,
            model="test-model",
        )


def test_llm_missing_credentials_and_refusal(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        select_quotes("Question", [])
    client = SimpleNamespace(
        responses=SimpleNamespace(
            parse=lambda **kwargs: SimpleNamespace(status="incomplete", output_parsed=None)
        )
    )
    with pytest.raises(ValueError, match="incomplete"):
        select_quotes("Question", [], client=client, model="test-model")
    assert get_market_data()["status"] == "unavailable"


def test_direct_product_explanation_precedes_geographic_mentions():
    hits = [
        {
            "id": "region",
            "text": "Europe net sales increased due to higher sales of iPhone and Mac.",
        },
        {
            "id": "product",
            "text": "iPhone net sales increased due to higher net sales of Pro models.",
        },
    ]
    assert choose_excerpts("Why did iPhone net sales increase?", hits)[0]["source_id"] == "product"


def test_llm_valid_quote_is_accepted():
    parsed = QuoteSelection(quotes=[{"source_id": "s", "quote": "original text"}])
    response = SimpleNamespace(status="completed", output_parsed=parsed)
    client = SimpleNamespace(responses=SimpleNamespace(parse=lambda **kwargs: response))
    assert select_quotes(
        "Question", [{"id": "s", "text": "original text"}], client=client, model="fixture-model"
    ) == [{"source_id": "s", "quote": "original text"}]


def test_missing_semantic_model_returns_unavailable(service):
    def missing_model(request, backend):
        raise RuntimeError("synthetic missing model cache")

    service.search = missing_model
    answer = service.answer(
        ResearchRequest(question="Where does Apple manufacture products?", backend="semantic")
    )
    assert answer.status == "unavailable" and not answer.sources
    assert "index/model cache" in answer.answer
