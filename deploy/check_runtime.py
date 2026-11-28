"""Read-only release probes, executed inside the API container via Python stdin.

Usage: docker compose ... exec -T api python - ready < deploy/check_runtime.py
Stop only the disposable project's Qdrant before running the 'outage' probe.
"""

import json
import os
import sys
from pathlib import Path

import httpx

from finsight.config import get_settings

phase = sys.argv[1]
assert phase in {"ready", "outage"}
assert os.geteuid() == 10001
status = Path("/proc/self/status").read_text().splitlines()
assert "CapEff:\t0000000000000000" in status and "NoNewPrivs:\t1" in status
with httpx.Client(base_url="http://127.0.0.1:8000", timeout=40) as api:
    assert api.get("/health").status_code == 200
    ready = api.get("/ready")
    result = {"phase": phase, "readiness_http": ready.status_code, "readiness": ready.json()}
    assert ready.status_code == (200 if phase == "ready" else 503)
    assert ready.json()["capabilities"] == {
        "financial": True,
        "keyword": True,
        "semantic": phase == "ready",
    }
    facts = api.post("/facts", json={"metric": "revenue", "period_end": "2026-09-26"})
    assert facts.status_code == 200 and facts.json()["value"] == "478834000000.000000"
    assert api.post("/search", json={"query": "tariffs", "backend": "keyword"}).status_code == 200
    semantic = api.post("/search", json={"query": "tariffs", "backend": "semantic"})
    assert semantic.status_code == (200 if phase == "ready" else 503)
    if phase == "outage":
        answer = api.post(
            "/ask", json={"question": "How can tariffs harm Apple?", "backend": "semantic"}
        )
        assert answer.json()["status"] == "unavailable" and not answer.json()["sources"]
        result["outage_fails_closed"] = True
    else:
        settings = get_settings()
        headers = {"api-key": settings.qdrant_api_key.get_secret_value()}
        with httpx.Client(base_url=str(settings.qdrant_url), timeout=10) as vector:
            unauth = vector.get("/collections")
            read = vector.get("/collections", headers=headers)
            # POST count is a non-mutating request classified as a read by Qdrant.
            collection = read.json()["result"]["collections"][0]["name"]
            count = vector.post(
                f"/collections/{collection}/points/count", headers=headers, json={"exact": True}
            )
            # DELETE a deliberately nonexistent collection tests write authorization
            # without creating or changing financial evidence, even on a regression.
            probe = "finsight_permission_probe_nonexistent"
            assert probe not in {row["name"] for row in read.json()["result"]["collections"]}
            forbidden = vector.delete(
                f"/collections/{probe}", headers=headers
            )
            assert (unauth.status_code, read.status_code, forbidden.status_code) == (401, 200, 403)
            assert count.json()["result"]["count"] == 144
            result["qdrant_auth"] = {
                "no_key": 401,
                "read_key_read": 200,
                "read_key_write": 403,
                "points": 144,
            }
    result["uid_nonroot_capabilities_dropped_no_new_privileges"] = True
print(json.dumps(result, indent=2))
