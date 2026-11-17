from datetime import date

import pytest

from finsight.models import normalize_cik, parse_recent_filings, select_filings


@pytest.mark.parametrize("cik", [320193, "320193", "0000320193"])
def test_cik_has_ten_digits(cik):
    assert normalize_cik(cik) == "0000320193"


@pytest.mark.parametrize("cik", ["", "0", "-1", "12345678901", "../320193", "１２３", True])
def test_invalid_cik_is_rejected(cik):
    with pytest.raises(ValueError, match="CIK"):
        normalize_cik(cik)


def test_exact_form_filter_sorting_and_column_alignment(submissions_payload):
    filings = parse_recent_filings(submissions_payload, expected_cik=320193)
    assert [item.primary_document for item in filings] == [
        "quarter-two.htm",
        "quarter-one.htm",
        "annual.htm",
    ]
    assert [item.form for item in filings] == ["10-Q", "10-Q", "10-K"]
    annual = select_filings(filings, form="10-K", limit=1)[0]
    assert annual.filing_date == date(2025, 10, 31)
    assert annual.report_date == date(2025, 9, 27)
    assert annual.accession_number == "0000320193-25-000003"
    assert annual.cik == "0000320193"
    assert annual.tickers == ["TEST"]


def test_source_urls_keep_accession_zeros_and_use_unpadded_cik(submissions_payload):
    annual = select_filings(
        parse_recent_filings(submissions_payload, expected_cik=320193), form="10-K"
    )[0]
    base = "https://www.sec.gov/Archives/edgar/data/320193/000032019325000003/"
    assert annual.filing_url == base + "annual.htm"
    assert annual.filing_index_url == base + "0000320193-25-000003-index.html"


def test_unequal_columns_are_rejected_instead_of_truncated(submissions_payload):
    submissions_payload["filings"]["recent"]["primaryDocument"].pop()
    with pytest.raises(ValueError, match="different lengths"):
        parse_recent_filings(submissions_payload, expected_cik=320193)


def test_missing_required_column_is_rejected(submissions_payload):
    del submissions_payload["filings"]["recent"]["reportDate"]
    with pytest.raises(ValueError, match="reportDate"):
        parse_recent_filings(submissions_payload, expected_cik=320193)


def test_response_must_match_requested_company(submissions_payload):
    with pytest.raises(ValueError, match="does not match"):
        parse_recent_filings(submissions_payload, expected_cik=1)


def test_missing_report_date_remains_unknown(submissions_payload):
    submissions_payload["filings"]["recent"]["reportDate"][1] = ""
    filings = parse_recent_filings(submissions_payload, expected_cik=320193)
    assert filings[0].report_date is None


@pytest.mark.parametrize("document", ["", "..", "../other.htm", "https://example.com/a.htm"])
def test_invalid_document_paths_are_rejected(submissions_payload, document):
    submissions_payload["filings"]["recent"]["primaryDocument"][2] = document
    with pytest.raises(ValueError, match="filename"):
        parse_recent_filings(submissions_payload, expected_cik=320193)


def test_invalid_date_is_rejected(submissions_payload):
    submissions_payload["filings"]["recent"]["filingDate"][2] = "2025-02-30"
    with pytest.raises(ValueError):
        parse_recent_filings(submissions_payload, expected_cik=320193)


def test_empty_collection_is_valid_but_contains_no_evidence(submissions_payload):
    recent = submissions_payload["filings"]["recent"]
    for field in recent:
        recent[field] = []
    assert parse_recent_filings(submissions_payload, expected_cik=320193) == []


def test_limit_and_form_are_checked():
    with pytest.raises(ValueError, match="at least 1"):
        select_filings([], limit=0)
    with pytest.raises(ValueError, match="supported"):
        select_filings([], form="8-K")
