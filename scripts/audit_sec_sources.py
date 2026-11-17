"""Recheck the pinned public SEC URLs without replacing the research snapshots."""

import hashlib
import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from finsight.config import data_path, get_settings
from finsight.facts import SOURCE_URL
from finsight.sec import SecClient

reference = json.loads(Path("evaluation/financial_questions.json").read_text())
accession = reference["accession"]
index_url = reference["source_url"].rsplit("/", 1)[0] + "/" + accession + "-index.html"
client = SecClient(
    cache_dir=data_path("sec"), user_agent=get_settings().sec_user_agent.get_secret_value()
)
requests = []
responses = {}
for label, url in [
    ("filing", reference["source_url"]),
    ("index", index_url),
    ("companyfacts", SOURCE_URL),
    ("submissions", "https://data.sec.gov/submissions/CIK0000320193.json"),
]:
    response = client.get(url)
    responses[label] = response
    requests.append({"source": label, "url": url, "status": response.status_code})
checks = {
    "filing_bytes_unchanged": hashlib.sha256(responses["filing"].content).hexdigest()
    == reference["source_sha256"],
    "index_mentions_accession_and_document": accession in responses["index"].text
    and reference["source_url"].rsplit("/", 1)[1] in responses["index"].text,
}
submissions = responses["submissions"].json()["filings"]["recent"]
position = submissions["accessionNumber"].index(accession)
checks["submissions_identity"] = (
    submissions["form"][position] == "10-K"
    and submissions["filingDate"][position] == reference["filing_date"]
    and submissions["reportDate"][position] == "2026-09-26"
    and submissions["primaryDocument"][position] == reference["source_url"].rsplit("/", 1)[1]
)
facts = responses["companyfacts"].json()
for key, expected in reference["references"].items():
    checks[key] = any(
        Decimal(str(row["val"])) == Decimal(expected["value"])
        and row.get("start") == expected["start_date"]
        and row["end"] == expected["end_date"]
        and row["accn"] == accession
        and row["filed"] == reference["filing_date"]
        and row["form"] == "10-K"
        for row in facts["facts"]["us-gaap"][expected["concept"]]["units"]["USD"]
    )
result = {
    "checked_at": datetime.now(UTC).isoformat(),
    "requests": requests,
    "checks": checks,
    "passed": all(checks.values()),
    "note": "Four serial requests via the shared SEC client; stored research snapshots unchanged.",
}
Path("reports/evidence/m07-live-sec.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))
raise SystemExit(0 if result["passed"] else 1)
