from fastapi.testclient import TestClient

from finsight.api import create_app


def test_http_financial_roundtrip_and_exact_decimal_json(service):
    client = TestClient(create_app(service))
    response = client.post("/ask", json={"question": "Apple revenue growth from 2024 to 2025"})
    assert response.status_code == 200
    body = response.json()
    assert body["calculation"]["value"] == "25.00"
    assert body["calculation"]["operands"] == ["125.000000", "100.000000"]
    assert len(body["sources"]) == 2
    response = client.post("/facts", json={"metric": "revenue", "period_end": "2025-09-27"})
    assert response.status_code == 200
    assert response.json()["value"] == "125.000000"


def test_http_rejects_sql_unknown_fields_and_invalid_periods(service):
    client = TestClient(create_app(service))
    for payload in [
        {"sql": "DROP TABLE facts"},
        {"metric": "revenue", "period_end": "bad"},
        {"metric": "assets", "period_end": "2025-09-27", "period_type": "annual"},
    ]:
        assert client.post("/facts", json=payload).status_code == 422
    assert (
        client.post("/ask", json={"question": "Apple revenue 2025", "sql": "SELECT 1"}).status_code
        == 422
    )
    assert (
        client.post("/search", json={"query": "Apple risk", "backend": "magic"}).status_code == 422
    )
    assert (
        client.post("/tables", json={"accession": "../../etc", "row_label": "Total"}).status_code
        == 422
    )


def test_http_missing_evidence_is_explicit(service, tmp_path):
    client = TestClient(create_app(service, filings_root=tmp_path))
    assert (
        client.post("/facts", json={"metric": "revenue", "period_end": "2030-09-28"}).status_code
        == 404
    )
    assert (
        client.post(
            "/tables", json={"accession": "0000320193-26-000026", "row_label": "Total net sales"}
        ).status_code
        == 404
    )
    assert client.get("/market-data").json()["status"] == "unavailable"
    service.db_path = tmp_path / "missing.duckdb"
    assert (
        client.post("/facts", json={"metric": "revenue", "period_end": "2025-09-27"}).status_code
        == 503
    )
    assert not client.get("/health").json()["artifacts_present"]["facts"]


def test_http_search_preserves_filters(service):
    seen = []
    service.search = lambda query, backend: seen.append((query, backend)) or []
    client = TestClient(create_app(service))
    response = client.post(
        "/search", json={"query": "supply risk", "section": "1A", "backend": "semantic"}
    )
    assert response.status_code == 200 and response.json() == []
    assert seen[0][0].section == "1A" and seen[0][1] == "semantic"
