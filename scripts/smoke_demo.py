"""Check the running local API/UI against the prepared, source-checked corpus."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx

from finsight.config import get_settings

settings = get_settings()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output", type=Path, default=Path("reports/evidence/http-latest.json"))
parser.add_argument("--ui-url", default=settings.ui_base_url)
parser.add_argument("--api-url", default=settings.api_base_url)
args = parser.parse_args()
checks = []
with httpx.Client(base_url=args.api_url, timeout=90) as client:
    response = client.get("/health")
    response.raise_for_status()
    assert all(response.json()["artifacts_present"].values())
    checks.append({"check": "health artifacts", "status": response.status_code})
    for question, expected in [
        ("Apple revenue in 2026", "USD 478,834,000,000"),
        ("Apple revenue growth from 2025 to 2026", "15.06%"),
        ("Why did iPhone net sales increase in 2026?", "higher net sales of Pro models"),
        (
            "How can restrictions on international trade harm Apple's business?",
            "Restrictions on international trade, such as tariffs",
        ),
    ]:
        response = client.post("/ask", json={"question": question})
        response.raise_for_status()
        body = response.json()
        assert body["status"] == "answered" and expected in body["answer"] and body["sources"]
        checks.append({"check": question, "status": response.status_code, "result": body})
    response = client.post("/facts", json={"metric": "revenue", "period_end": "2026-09-26"})
    response.raise_for_status()
    assert response.json()["value"] == "478834000000.000000"
    checks.append({"check": "exact decimal HTTP serialization", "status": response.status_code})
    for backend in ("keyword", "semantic"):
        response = client.post(
            "/search",
            json={
                "query": "Why did iPhone net sales increase in 2026?",
                "section": "7",
                "backend": backend,
            },
        )
        response.raise_for_status()
        assert response.json() and all(hit["section"] == "7" for hit in response.json())
        checks.append({"check": f"{backend} filtered search", "status": response.status_code})
    response = client.post(
        "/tables",
        json={
            "accession": "0000320193-26-000026",
            "row_label": "Total net sales",
        },
    )
    response.raise_for_status()
    assert any("478,834" in row["row"] for row in response.json())
    checks.append({"check": "original raw table cells", "status": response.status_code})
    response = client.post("/facts", json={"sql": "SELECT 1"})
    assert response.status_code == 422
    checks.append({"check": "arbitrary SQL rejected", "status": response.status_code})
    for payload in [
        {"question": "Apple revenue in 2026", "backend": "invalid"},
        {"question": "Apple revenue in 2026", "sql": "SELECT 1"},
    ]:
        response = client.post("/ask", json=payload)
        assert response.status_code == 422
        checks.append({"check": "invalid ask input", "status": response.status_code})
    for question, status in [
        ("Apple stock price today", "unavailable"),
        ("Apple revenue 2030", "unavailable"),
        ("Apple Q1 revenue 2026", "needs_clarification"),
    ]:
        response = client.post("/ask", json={"question": question})
        assert response.status_code == 200 and response.json()["status"] == status
        assert not response.json()["facts"] and not response.json()["sources"]
        checks.append(
            {"check": question, "status": response.status_code, "research_status": status}
        )
    response = client.get("/market-data")
    response.raise_for_status()
    assert response.json()["status"] == "unavailable"
    checks.append({"check": "market provider unavailable", "status": response.status_code})
    response = client.get("/docs")
    response.raise_for_status()
    checks.append({"check": "OpenAPI docs", "status": response.status_code})
    response = client.get(f"{args.ui_url.rstrip('/')}/_stcore/health")
    response.raise_for_status()
    checks.append({"check": "Streamlit health", "status": response.status_code})

result = {"checked_at": datetime.now(UTC).isoformat(), "passed": len(checks), "checks": checks}
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(json.dumps(result, indent=2) + "\n")
print(f"{len(checks)} local HTTP checks passed. Evidence: {args.output}")
