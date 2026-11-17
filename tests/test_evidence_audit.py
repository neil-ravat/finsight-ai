import hashlib
import json
from datetime import date
from decimal import Decimal

import pytest
from bs4 import BeautifulSoup

from finsight.evidence_audit import audit_fact, calculation_matches, inline_fact
from finsight.research import calculate

HTML = """<xbrli:context id="c"><xbrli:entity><xbrli:identifier>0000320193</xbrli:identifier>
</xbrli:entity><xbrli:period><xbrli:startdate>2025-09-28</xbrli:startdate>
<xbrli:enddate>2026-09-26</xbrli:enddate></xbrli:period></xbrli:context>
<xbrli:unit id="usd"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>
<ix:nonfraction id="f" name="us-gaap:Revenue" format="ixt:num-dot-decimal"
 contextref="c" unitref="usd" scale="6">123,456</ix:nonfraction>"""


def test_inline_xbrl_scale_and_company_context():
    result = inline_fact(BeautifulSoup(HTML, "html.parser"), "f")
    assert result["value"] == Decimal("123456000000")
    assert result["start_date"] == "2025-09-28"
    assert result["end_date"] == "2026-09-26"


@pytest.mark.parametrize(
    "before,after",
    [
        ("iso4217:USD", "iso4217:EUR"),
        ("</xbrli:entity>", "<xbrli:segment>synthetic segment</xbrli:segment></xbrli:entity>"),
        ("ixt:num-dot-decimal", "unsupported-transform"),
        ('contextref="c"', 'contextref="missing"'),
    ],
)
def test_inline_audit_rejects_wrong_units_segments_formats_and_contexts(before, after):
    with pytest.raises(ValueError):
        inline_fact(BeautifulSoup(HTML.replace(before, after), "html.parser"), "f")


@pytest.mark.parametrize(
    "field,wrong",
    [
        ("start_date", date(2025, 10, 1)),
        ("end_date", date(2026, 9, 27)),
        ("unit", "EUR"),
        ("value", Decimal("123456")),
        ("accession", "wrong-accession"),
        ("fiscal_year", 2025),
    ],
)
def test_fact_audit_detects_provenance_or_period_discrepancy(field, wrong):
    reference = {
        "inline_id": "f",
        "concept": "Revenue",
        "value": "123456000000",
        "start_date": "2025-09-28",
        "end_date": "2026-09-26",
        "period_type": "annual",
    }
    row = {
        "val": 123456000000,
        "start": reference["start_date"],
        "end": reference["end_date"],
        "accn": "fixture",
        "filed": "2026-11-03",
        "form": "10-K",
        "fy": 2026,
        "fp": "FY",
    }
    snapshot = {
        "source_url": "https://data.sec.gov/example",
        "payload": {"facts": {"us-gaap": {"Revenue": {"units": {"USD": [row]}}}}},
    }
    fact = {
        "concept": "Revenue",
        "cik": "0000320193",
        "unit": "USD",
        "value": Decimal(row["val"]),
        "start_date": date(2025, 9, 28),
        "end_date": date(2026, 9, 26),
        "period_type": "annual",
        "accession": "fixture",
        "form": "10-K",
        "filed": date(2026, 11, 3),
        "fiscal_year": 2026,
        "fiscal_period": "FY",
        "source_url": snapshot["source_url"],
        "snapshot_sha256": hashlib.sha256(
            json.dumps(snapshot["payload"], sort_keys=True).encode()
        ).hexdigest(),
    }
    dataset = {
        "accession": "fixture",
        "filing_date": "2026-11-03",
        "source_url": "https://www.sec.gov/example.htm",
    }
    soup = BeautifulSoup(HTML, "html.parser")
    assert audit_fact(fact, reference, soup, snapshot, dataset)["passed"]
    assert not audit_fact({**fact, field: wrong}, reference, soup, snapshot, dataset)["passed"]


def test_calculation_audit_checks_unrounded_decimal():
    case = {"operation": "growth_percent", "expected_values": ["4", "3"]}
    calculation = calculate("growth_percent", Decimal(4), Decimal(3))
    assert calculation_matches(calculation, case)
    assert not calculation_matches(calculation.model_copy(update={"value": Decimal("33.33")}), case)
