"""Mechanical index tests use tiny synthetic vectors, not a claim of model quality."""

import json

import numpy as np
import pytest

from finsight.research import ResearchRequest, ResearchService, choose_excerpts
from finsight.retrieval import (
    QUERY_INSTRUCTION,
    SearchRequest,
    build_index,
    chunk_sections,
    keyword_search,
    search_filings,
)
from finsight.text_spans import sentence_spans


@pytest.fixture
def sections():
    common = {
        "ticker": "AAPL",
        "form": "10-K",
        "accession": "0000320193-26-000026",
        "report_date": "2026-09-26",
        "filing_date": "2026-11-03",
        "sha256": "fixture-hash",
    }
    return [
        {
            **common,
            "section": "1A",
            "section_title": "Risk Factors",
            "source_url": "https://www.sec.gov/Archives/example.htm#risk",
            "text": "Supplier disruptions can affect manufacturing. " * 80,
        },
        {
            **common,
            "section": "7",
            "section_title": "MD&A",
            "source_url": "https://www.sec.gov/Archives/example.htm#mda",
            "text": "Sales increased during the reporting year. " * 80,
        },
    ]


class TinyEmbedder:
    def passage_embed(self, texts):
        return (
            np.array([1.0, 0.0]) if "Supplier" in text else np.array([0.0, 1.0]) for text in texts
        )

    def query_embed(self, text):
        yield np.array([1.0, 0.0])


def test_chunks_keep_exact_text_offsets_and_cover_end(sections):
    chunks = chunk_sections(sections)
    assert chunks == chunk_sections(sections)
    assert len({c["id"] for c in chunks}) == len(chunks)
    for section in sections:
        subset = [c for c in chunks if c["section"] == section["section"]]
        assert subset[0]["start_char"] == 0
        assert subset[-1]["end_char"] == len(section["text"].rstrip())
        for chunk in subset:
            assert chunk["text"] == section["text"][chunk["start_char"] : chunk["end_char"]]


def test_qdrant_search_filters_and_idempotent_build(tmp_path, sections):
    paths = {"index_dir": tmp_path / "index", "qdrant_dir": tmp_path / "qdrant"}
    first = build_index(sections, **paths, embedder=TinyEmbedder())
    second = build_index(sections, **paths, embedder=TinyEmbedder())
    assert first["chunks"] == second["chunks"]
    assert second["cache_hit"] is True
    request = SearchRequest(
        query="supplier risk", section="1A", form="10-K", report_date="2026-09-26"
    )
    hits = search_filings(request, **paths, embedder=TinyEmbedder())
    assert hits and all(h["section"] == "1A" and h["source_url"].endswith("#risk") for h in hits)
    assert (
        search_filings(
            SearchRequest(query="supplier risk", form="10-Q"), **paths, embedder=TinyEmbedder()
        )
        == []
    )


def test_keyword_baseline_obeys_filters_and_empty_results(sections):
    chunks = chunk_sections(sections)
    assert (
        keyword_search(chunks, SearchRequest(query="supplier manufacturing"))[0]["section"] == "1A"
    )
    assert keyword_search(chunks, SearchRequest(query="supplier manufacturing", section="7")) == []
    assert keyword_search(chunks, SearchRequest(query="unicorn zeppelin")) == []


@pytest.fixture
def dated_index(tmp_path, sections):
    """Synthetic older/newer filings; future passages deliberately rank first."""
    older = {
        **sections[0],
        "accession": "0000320193-25-000001",
        "report_date": "2025-09-27",
        "filing_date": "2025-11-03",
        "sha256": "synthetic-older",
        "text": "Supplier tariffs can harm production through changes to international networks.",
    }
    newer = [
        {
            **sections[0],
            "sha256": f"synthetic-newer-{i}",
            "text": f"Future tariffs harm production. Tariffs harm suppliers in region {i}.",
        }
        for i in range(3)
    ]

    class DatedEmbedder(TinyEmbedder):
        def passage_embed(self, texts):
            return (
                np.array([1.0, 0.0]) if "Future" in text else np.array([0.6, 0.8]) for text in texts
            )

    options = {
        "index_dir": tmp_path / "index",
        "qdrant_dir": tmp_path / "qdrant",
        "embedder": DatedEmbedder(),
    }
    build_index([older, *newer], **options)
    return options, older


@pytest.mark.parametrize("backend", ["keyword", "semantic"])
def test_filing_cutoff_precedes_top_k_and_is_inclusive(dated_index, backend):
    options, older = dated_index
    query = {"query": "tariffs harm", "section": "1A", "limit": 1}
    unrestricted = search_filings(SearchRequest(**query), backend=backend, **options)
    assert unrestricted[0]["filing_date"] == "2026-11-03"
    eligible = search_filings(
        SearchRequest(**query, as_of="2025-11-03"), backend=backend, **options
    )
    assert len(eligible) == 1 and eligible[0]["accession"] == older["accession"]
    assert (
        search_filings(SearchRequest(**query, as_of="2025-11-02"), backend=backend, **options) == []
    )
    assert (
        search_filings(
            SearchRequest(**query, as_of="2025-11-03", form="10-Q"), backend=backend, **options
        )
        == []
    )


@pytest.mark.parametrize("backend", ["keyword", "semantic"])
def test_research_passes_cutoff_before_ranking(dated_index, backend):
    options, older = dated_index
    service = ResearchService(
        search=lambda request, chosen: search_filings(request, backend=chosen, **options)
    )
    result = service.answer(
        ResearchRequest(
            question="Explain how tariffs harm Apple.", as_of="2025-11-03", backend=backend
        )
    )
    assert result.status == "answered"
    assert result.sources and all(s.accession == older["accession"] for s in result.sources)
    assert "Future" not in result.answer


def test_invalid_filters_and_chunk_settings():
    with pytest.raises(ValueError):
        SearchRequest(query="risk", ticker="MSFT")
    with pytest.raises(ValueError):
        SearchRequest(query="risk", limit=100)
    with pytest.raises(ValueError):
        chunk_sections([], words=10, overlap=10)


def test_sentence_boundaries_abbreviations_and_decimal_offsets():
    text = "Sales in the U.S. rose 3.25 percent. Costs at Example Inc. remained stable."
    spans = sentence_spans(text)
    assert [text[s:e] for s, e in spans] == [
        "Sales in the U.S. rose 3.25 percent.",
        "Costs at Example Inc. remained stable.",
    ]


def test_chunks_never_mark_truncated_sentences_as_complete(sections):
    sentence = "Import restrictions can increase supplier costs and disrupt production."
    section = {**sections[0], "text": (sentence + " ") * 9}
    chunks = chunk_sections([section], words=23, overlap=5)
    for chunk in chunks:
        assert len(chunk["text"].split()) <= 23
        assert all(section["text"][s:e] == sentence for s, e in chunk["sentence_spans"])
    long_run = {**sections[0], "text": "supplier " * 35 + "costs."}
    chunks = chunk_sections([long_run], words=15, overlap=3)
    assert all(not chunk["sentence_spans"] for chunk in chunks)
    assert choose_excerpts("supplier costs", chunks) == []


def test_all_relevant_complete_sentences_can_be_selected_from_one_hit():
    text = (
        "Import restrictions can increase costs for a supplier. "
        "Import restrictions also delay goods at borders. "
        "Import restrictions can"
    )
    selections = choose_excerpts(
        "How do import restrictions affect a supplier?",
        [
            {"id": "a", "text": text},
            {"id": "b", "text": text},
        ],
    )
    assert len(selections) == 2
    assert all(s["quote"].endswith(".") for s in selections)
    assert any("borders" in s["quote"] for s in selections)


def test_build_repairs_missing_chunk_cache_and_query_uses_model_instruction(tmp_path, sections):
    paths = {"index_dir": tmp_path / "index", "qdrant_dir": tmp_path / "qdrant"}
    model = TinyEmbedder()
    build_index(sections, **paths, embedder=model)
    (paths["index_dir"] / "chunks.json").unlink()
    repaired = build_index(sections, **paths, embedder=model)
    assert not repaired["cache_hit"]
    assert json.loads((paths["index_dir"] / "chunks.json").read_text()) == chunk_sections(sections)
    seen = []
    original = model.query_embed
    model.query_embed = lambda text: seen.append(text) or original(text)
    search_filings(SearchRequest(query="supplier risk"), **paths, embedder=model)
    assert seen == [QUERY_INSTRUCTION + "supplier risk"]
