"""Audit known reference facts against inline XBRL in the original filing.

This is a verifier for this corpus, not a second financial ingestion pipeline.
Unsupported inline formats fail instead of being interpreted heuristically.
"""

import hashlib
import json
from decimal import Decimal, localcontext

from bs4 import BeautifulSoup


def inline_fact(soup: BeautifulSoup, element_id: str) -> dict:
    tag = soup.find("ix:nonfraction", id=element_id)
    if tag is None or tag.get("format") != "ixt:num-dot-decimal":
        raise ValueError("Missing reference fact or unsupported inline numeric format.")
    context = soup.find("xbrli:context", id=tag["contextref"])
    unit = soup.find("xbrli:unit", id=tag["unitref"])
    if context is None or unit is None:
        raise ValueError("Missing context or unit.")
    if context.find(["xbrli:segment", "xbrli:scenario"]):
        raise ValueError("Segment/scenario context is not a company-wide reference.")
    if unit.find("xbrli:divide") or unit.get_text(strip=True) != "iso4217:USD":
        raise ValueError("Reference unit is not plain USD.")
    start = context.find("xbrli:startdate")
    end = context.find("xbrli:enddate") or context.find("xbrli:instant")
    if end is None:
        raise ValueError("Missing period end.")
    with localcontext() as decimal_context:
        decimal_context.prec = 38
        value = Decimal(tag.get_text(strip=True).replace(",", "")) * (
            Decimal(10) ** int(tag.get("scale", "0"))
        )
        if tag.get("sign") == "-":
            value = -value
    return {
        "element_id": element_id,
        "concept": tag["name"].removeprefix("us-gaap:"),
        "cik": context.find("xbrli:identifier").get_text(strip=True),
        "start_date": start.get_text(strip=True) if start else None,
        "end_date": end.get_text(strip=True),
        "unit": "USD",
        "scale": int(tag.get("scale", "0")),
        "displayed_value": tag.get_text(strip=True),
        "value": value,
    }


def audit_fact(fact: dict, reference: dict, soup, snapshot, dataset) -> dict:
    inline = inline_fact(soup, reference["inline_id"])
    checks = {
        "concept": fact["concept"] == inline["concept"] == reference["concept"],
        "company": fact["cik"] == inline["cik"] == "0000320193",
        "unit": fact["unit"] == inline["unit"] == "USD",
        "scale": inline["scale"] == 6,
        "value": fact["value"] == inline["value"] == Decimal(reference["value"]),
        "period_start": (
            (str(fact["start_date"]) if fact["start_date"] else None)
            == inline["start_date"]
            == reference["start_date"]
        ),
        "period_end": str(fact["end_date"]) == inline["end_date"] == reference["end_date"],
        "period_kind": fact["period_type"] == reference["period_type"],
        "filing": fact["accession"] == dataset["accession"]
        and fact["form"] == "10-K"
        and str(fact["filed"]) == dataset["filing_date"],
        "snapshot_hash": fact["snapshot_sha256"]
        == hashlib.sha256(json.dumps(snapshot["payload"], sort_keys=True).encode()).hexdigest(),
        "source_url": fact["source_url"] == snapshot["source_url"],
    }
    observations = snapshot["payload"]["facts"]["us-gaap"][reference["concept"]]["units"]["USD"]
    checks["companyfacts_record"] = any(
        Decimal(str(row["val"])) == fact["value"]
        and row.get("start") == reference["start_date"]
        and row["end"] == reference["end_date"]
        and row["accn"] == fact["accession"]
        and row["filed"] == str(fact["filed"])
        and row["form"] == fact["form"]
        and row.get("fy") == fact["fiscal_year"]
        and row.get("fp") == fact["fiscal_period"]
        for row in observations
    )
    return {
        "passed": all(checks.values()),
        "checks": checks,
        "inline": {**inline, "value": str(inline["value"])},
        "source_url": dataset["source_url"] + "#" + reference["inline_id"],
        "raw_fiscal_year": fact["fiscal_year"],
        "raw_fiscal_period": fact["fiscal_period"],
    }


def calculation_matches(calculation, case) -> bool:
    if calculation is None or calculation.operation != case["operation"]:
        return False
    left, right = [Decimal(value) for value in case["expected_values"]]
    with localcontext() as context:
        context.prec = 38
        expected = (
            (left - right) / right * 100
            if case["operation"] == "growth_percent"
            else left / right * 100
        )
    return calculation.operands == [left, right] and calculation.value == expected
