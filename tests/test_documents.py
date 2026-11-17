"""Synthetic HTML tests; live filing checks are recorded separately."""

import hashlib
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from finsight.documents import (
    cached_sections,
    clean_text,
    download_filing,
    extract_sections,
    filing_soup,
    section_html,
    validate_filing_identity,
)
from finsight.llamaparse import parse_html
from finsight.models import Filing
from finsight.sec import SecClient


@pytest.fixture
def html():
    return (
        """<html><body><ix:header><ix:hidden>HIDDEN VALUE</ix:hidden></ix:header>
    <ix:nonNumeric name="dei:DocumentType">10-K</ix:nonNumeric>
    <ix:nonNumeric name="dei:EntityCentralIndexKey">0000320193</ix:nonNumeric>
    <ix:nonNumeric name="dei:DocumentPeriodEndDate">September 27, 2025</ix:nonNumeric>
    <nav><a href="#risk">Item 1A.</a><a href="#after-risk">Item 1B.</a>
    <a href="#mda">Item 7.</a><a href="#after-mda">Item 7A.</a></nav>
    <div id="risk"></div><h2>Item 1A. Risk Factors</h2><p>"""
        + "Supplier disruptions create risk. " * 10
        + """</p>
    <div id="after-risk"></div><p>Not part of risks.</p>
    <div id="mda"></div><h2>Item 7. MD&amp;A</h2><p>"""
        + "Sales discussion and analysis. " * 10
        + """</p>
    <table id="sales"><tr><th>Year</th><th>Sales</th></tr><tr><td>2025</td><td>100</td></tr></table>
    <div id="after-mda"></div><p>Not part of MD&amp;A.</p></body></html>"""
    ).encode()


@pytest.fixture
def filing():
    return Filing(
        cik="0000320193",
        company_name="Synthetic test",
        tickers=["TEST"],
        form="10-K",
        accession_number="0000320193-25-000079",
        filing_date="2025-10-31",
        report_date="2025-09-27",
        primary_document="annual.htm",
    )


def manifest(html, filing):
    return {
        "sha256": hashlib.sha256(html).hexdigest(),
        "source_url": filing.filing_url,
        "accession": filing.accession_number,
    }


def test_heading_boundaries_original_anchors_and_table_cells(html, filing):
    result = extract_sections(html, manifest(html, filing))
    risk, mda = result["sections"]
    assert "Supplier disruptions" in risk["text"]
    assert "Not part" not in risk["text"] and "HIDDEN VALUE" not in risk["text"]
    assert risk["source_url"].endswith("#risk")
    assert mda["tables"][0]["rows"] == [["Year", "Sales"], ["2025", "100"]]
    assert mda["tables"][0]["source_url"].endswith("#sales")
    assert "Not part" not in mda["text"]
    excerpt = section_html(html, "7")
    assert clean_text(filing_soup(excerpt).get_text(" ")) == mda["text"]


def test_missing_boundary_and_wrong_hash_fail(html, filing):
    wrong = {**manifest(html, filing), "sha256": "wrong"}
    with pytest.raises(ValueError, match="hash"):
        extract_sections(html, wrong)
    modified = html.replace(b"Item 7A.", b"Unknown")
    with pytest.raises(ValueError, match="anchor"):
        extract_sections(modified, manifest(modified, filing))


def test_identity_human_date_and_mismatch(html, filing):
    validate_filing_identity(html, filing)
    with pytest.raises(ValueError, match="identity mismatch"):
        validate_filing_identity(html.replace(b"September 27, 2025", b"September 28, 2025"), filing)


def test_download_cache_and_corruption(html, filing, tmp_path):
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(200, content=html)

    client = SecClient(
        cache_dir=tmp_path,
        user_agent="Test test@example.com",
        transport=httpx.MockTransport(respond),
    )
    body, meta = download_filing(client, filing, root=tmp_path)
    assert body == html
    offline = SecClient(cache_dir=tmp_path)
    assert download_filing(offline, filing, root=tmp_path, offline=True) == (body, meta)
    assert len(calls) == 1
    cached = cached_sections(body, meta, root=tmp_path)
    assert cached_sections(body, meta, root=tmp_path) == cached
    (tmp_path / filing.accession_number / "original.html").write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="hash mismatch"):
        download_filing(offline, filing, root=tmp_path, offline=True)


def test_offline_missing_document(filing, tmp_path):
    with pytest.raises(ValueError, match="No cached"):
        download_filing(SecClient(cache_dir=tmp_path), filing, root=tmp_path, offline=True)


def test_previous_extractor_version_is_rebuilt(html, filing, tmp_path):
    import hashlib
    import json

    manifest = {
        "source_url": filing.filing_url,
        "accession": filing.accession_number,
        "sha256": hashlib.sha256(html).hexdigest(),
    }
    current = cached_sections(html, manifest, root=tmp_path)
    stale = {**current, "extractor": "sec-html-toc-v1", "sections": []}
    path = tmp_path / filing.accession_number / "sections.json"
    path.write_text(json.dumps(stale))
    assert cached_sections(html, manifest, root=tmp_path) == current


def test_llamaparse_missing_key_is_explicit(monkeypatch, tmp_path):
    monkeypatch.delenv("LLAMA_CLOUD_API_KEY", raising=False)
    with pytest.raises(ValueError, match="missing"):
        parse_html(Path("nonexistent"), {}, cache_dir=tmp_path)


def test_llamaparse_v2_adapter_cache_uses_config_and_bytes(tmp_path, monkeypatch):
    monkeypatch.setattr("finsight.llamaparse.package_version", lambda name: "test-sdk")
    path = tmp_path / "sample.html"
    path.write_text("<p>test</p>")
    calls = []

    class Client:
        def __init__(self):
            self.files = SimpleNamespace(create=self.upload)
            self.parsing = SimpleNamespace(parse=self.parse)

        def upload(self, **kwargs):
            assert kwargs["purpose"] == "parse"
            return SimpleNamespace(id="fixture-file")

        def parse(self, **kwargs):
            calls.append(kwargs)
            assert kwargs["file_id"] == "fixture-file"
            return SimpleNamespace(
                model_dump=lambda **kwargs: {"markdown": {"pages": [{"markdown": "text"}]}}
            )

    client = Client()
    first = parse_html(
        path, {"source_url": "https://www.sec.gov/example"}, cache_dir=tmp_path, client=client
    )
    assert first == parse_html(path, first["source"], cache_dir=tmp_path, client=client)
    assert len(calls) == 1
    parse_html(path, first["source"], cache_dir=tmp_path, client=client, version="another-version")
    assert len(calls) == 2
