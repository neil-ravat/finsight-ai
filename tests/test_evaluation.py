import asyncio

from finsight.evaluate_mvp import quote_supported
from finsight.ragas_eval import evaluate_faithfulness
from finsight.research import Citation


def test_citation_check_rejects_changed_quote_offset_url_and_hash():
    source = {
        "text": "A verified sentence.",
        "source_url": "https://www.sec.gov/Archives/test.htm#item7",
        "accession": "fixture",
        "sha256": "hash",
    }
    citation = Citation(
        id="test",
        url=source["source_url"],
        accession="fixture",
        label="test",
        quote=source["text"],
        start_char=0,
        end_char=len(source["text"]),
        source_sha256="hash",
    )
    assert quote_supported(citation, [source])
    for changes in [
        {"quote": "Made up."},
        {"start_char": 1},
        {"url": "https://www.sec.gov/Archives/wrong.htm"},
        {"source_sha256": "wrong"},
    ]:
        assert not quote_supported(citation.model_copy(update=changes), [source])


def test_ragas_missing_key_reports_no_score(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    result = asyncio.run(evaluate_faithfulness([]))
    assert result["status"] == "not_run" and result["scores"] == []
