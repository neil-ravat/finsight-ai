"""Synthetic observations exercise period selection; no fabricated live values."""

from copy import deepcopy
from datetime import UTC, datetime
from decimal import Decimal

import httpx
import pytest

from finsight.facts import (
    SOURCE_URL,
    EvidenceError,
    FactQuery,
    FactStore,
    companyfacts_snapshot,
    parse_companyfacts,
)
from finsight.sec import SecClient, Snapshot


@pytest.fixture
def facts_payload():
    annual = {
        "start": "2024-09-29",
        "end": "2025-09-27",
        "val": 100000000001,
        "accn": "0000320193-25-000079",
        "fy": 2025,
        "fp": "FY",
        "form": "10-K",
        "filed": "2025-10-31",
    }
    quarter = {**annual, "start": "2025-06-29", "val": 30000000000}
    ytd = {**annual, "start": "2025-03-30", "val": 60000000000}
    return {
        "cik": 320193,
        "entityName": "Synthetic test company",
        "facts": {
            "us-gaap": {
                "RevenueFromContractWithCustomerExcludingAssessedTax": {
                    "units": {"USD": [annual, quarter, ytd]}
                },
                "Assets": {"units": {"USD": [{k: v for k, v in annual.items() if k != "start"}]}},
            }
        },
    }


def snapshot(payload):
    return Snapshot(source_url=SOURCE_URL, retrieved_at=datetime.now(UTC), payload=payload)


def annual_query(**kwargs):
    return FactQuery(metric="revenue", period_end="2025-09-27", **kwargs)


def revenue_observations(payload):
    return payload["facts"]["us-gaap"]["RevenueFromContractWithCustomerExcludingAssessedTax"][
        "units"
    ]["USD"]


def test_exact_decimal_roundtrip_period_separation_and_idempotency(facts_payload):
    with FactStore(":memory:") as store:
        assert store.ingest(snapshot(facts_payload))["inserted"] == 4
        assert store.ingest(snapshot(facts_payload))["inserted"] == 0
        annual = store.query(annual_query())
        assert annual["value"] == Decimal("100000000001")
        assert annual["raw_value"] == "100000000001"
        assert annual["source_url"] == SOURCE_URL
        assert annual["accession"] == "0000320193-25-000079"
        quarter = store.query(annual_query(period_type="quarter"))
        assert quarter["value"] == Decimal("30000000000")
        assert quarter["start_date"].isoformat() == "2025-06-29"
        assert store.annual_period_end(2025).isoformat() == "2025-09-27"


def test_missing_concept_is_unavailable_not_zero(facts_payload):
    with FactStore(":memory:") as store:
        store.ingest(snapshot(facts_payload))
        with pytest.raises(EvidenceError, match="No matching"):
            store.query(FactQuery(metric="net_income", period_end="2025-09-27"))


def test_same_latest_period_with_conflicting_values_is_rejected(facts_payload):
    observations = revenue_observations(facts_payload)
    observations.append({**observations[0], "val": 999})
    with FactStore(":memory:") as store:
        store.ingest(snapshot(facts_payload))
        with pytest.raises(EvidenceError, match="Conflicting values"):
            store.query(annual_query())


def test_duplicate_observations_do_not_inflate_database(facts_payload):
    observations = revenue_observations(facts_payload)
    observations.append(deepcopy(observations[0]))
    with FactStore(":memory:") as store:
        assert store.ingest(snapshot(facts_payload))["total"] == 4


def test_conflicting_start_dates_require_explicit_selection(facts_payload):
    observations = revenue_observations(facts_payload)
    observations.append({**observations[0], "start": "2024-09-28"})
    with FactStore(":memory:") as store:
        store.ingest(snapshot(facts_payload))
        with pytest.raises(EvidenceError, match="start dates"):
            store.query(annual_query())
        assert store.query(annual_query(period_start="2024-09-29"))["value"] == 100000000001


def test_revisions_and_as_of_cutoff_preserve_original(facts_payload):
    observations = revenue_observations(facts_payload)
    observations.append(
        {
            **observations[0],
            "val": 101000000001,
            "filed": "2026-10-30",
            "accn": "0000320193-26-000079",
            "fy": 2026,
        }
    )
    with FactStore(":memory:") as store:
        store.ingest(snapshot(facts_payload))
        assert store.query(annual_query())["has_revisions"] is True
        assert store.query(annual_query())["value"] == 101000000001
        assert store.query(annual_query(as_of="2025-12-31"))["value"] == 100000000001
        assert store.annual_period_end(2025).isoformat() == "2025-09-27"
        with pytest.raises(EvidenceError):
            store.query(annual_query(as_of="2025-09-27"))


def test_invalid_units_fail_before_writes(facts_payload):
    units = facts_payload["facts"]["us-gaap"]["Assets"]["units"]
    units["shares"] = units.pop("USD")
    with FactStore(":memory:") as store:
        with pytest.raises(ValueError, match="unit"):
            store.ingest(snapshot(facts_payload))
        assert store.db.execute("SELECT count(*) FROM facts").fetchone()[0] == 0


@pytest.mark.parametrize("value", [True, "100", float("nan"), 0.0000001])
def test_invalid_or_unrepresentable_values_are_rejected(facts_payload, value):
    revenue_observations(facts_payload)[0]["val"] = value
    with pytest.raises(ValueError):
        parse_companyfacts(facts_payload)


def test_wrong_company_or_invalid_period_rejected(facts_payload):
    facts_payload["cik"] = 1
    with pytest.raises(ValueError, match="Apple"):
        parse_companyfacts(facts_payload)
    with pytest.raises(ValueError, match="instant"):
        FactQuery(metric="assets", period_end="2025-09-27", period_type="annual")
    with pytest.raises(ValueError):
        FactQuery(metric="revenue; DROP TABLE facts", period_end="2025-09-27")


def test_companyfacts_fetch_and_offline_cache(tmp_path, facts_payload):
    seen = []

    def respond(request):
        seen.append(str(request.url))
        return httpx.Response(200, json=facts_payload)

    client = SecClient(
        cache_dir=tmp_path,
        user_agent="Test test@example.com",
        transport=httpx.MockTransport(respond),
    )
    first = companyfacts_snapshot(client)
    second = companyfacts_snapshot(SecClient(cache_dir=tmp_path), mode="offline")
    assert first == second
    assert seen == [SOURCE_URL]
