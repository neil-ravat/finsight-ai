"""Read-only consistency audit; run while the API is stopped."""

import argparse
import hashlib
import json
import math
from datetime import UTC, datetime
from pathlib import Path

from qdrant_client import QdrantClient

from finsight.config import data_path
from finsight.documents import extract_sections
from finsight.facts import FactStore, parse_companyfacts
from finsight.retrieval import CHUNK_VERSION, MODEL_NAME, chunk_sections

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output", type=Path, default=Path("reports/evidence/cache-latest.json"))
args = parser.parse_args()

dataset = json.loads(Path("evaluation/financial_questions.json").read_text())
root = data_path("filings") / dataset["accession"]
manifest = json.loads((root / "source.json").read_text())
content = (root / "original.html").read_bytes()
sections = json.loads((root / "sections.json").read_text())
chunks = json.loads(data_path("retrieval/chunks.json").read_text())
index = json.loads(data_path("retrieval/index.json").read_text())
checks = {
    "original_hash": hashlib.sha256(content).hexdigest() == dataset["source_sha256"],
    "extraction_replays_exactly": extract_sections(content, manifest) == sections,
    "chunks_replay_exactly": chunk_sections(sections["sections"]) == chunks,
    "index_signature": hashlib.sha256(
        json.dumps([MODEL_NAME, CHUNK_VERSION, chunks], sort_keys=True).encode()
    ).hexdigest()
    == index["signature"],
}
snapshot = json.loads(data_path("sec/companyfacts-CIK0000320193.json").read_text())
expected = {row["id"]: row for row in parse_companyfacts(snapshot["payload"])}
with FactStore(read_only=True) as store:
    rows = store.db.execute("SELECT id, raw_observation, value, unit FROM facts").fetchall()
checks["duckdb_ids"] = {row[0] for row in rows} == set(expected)
checks["duckdb_values_and_raw_observations"] = all(
    json.loads(raw) == json.loads(expected[id_]["raw"])
    and value == expected[id_]["observation"].val
    and unit == expected[id_]["unit"]
    for id_, raw, value, unit in rows
)
client = QdrantClient(path=str(data_path("qdrant")))
try:
    points, cursor = client.scroll(
        index["collection"], limit=len(chunks) + 1, with_payload=True, with_vectors=True
    )
    expected_chunks = {chunk["id"]: chunk for chunk in chunks}
    checks["qdrant_point_count_ids"] = cursor is None and {p.id for p in points} == set(
        expected_chunks
    )
    checks["qdrant_payloads"] = all(p.payload == expected_chunks[p.id] for p in points)
    checks["qdrant_vectors"] = all(
        len(p.vector) == index["dimensions"] and all(math.isfinite(v) for v in p.vector)
        for p in points
    )
finally:
    client.close()
model_files = json.loads(Path("reports/evidence/m04-retrieval.json").read_text())[
    "embedding_model_artifacts"
]
checks["model_hashes_unchanged"] = all(
    hashlib.sha256(data_path(Path(artifact["path"]).relative_to("data")).read_bytes()).hexdigest()
    == artifact["sha256"]
    for artifact in model_files
)
result = {
    "checked_at": datetime.now(UTC).isoformat(),
    "checks": checks,
    "passed": all(checks.values()),
    "observations": len(rows),
    "chunks": len(chunks),
    "collection": index["collection"],
}
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))
raise SystemExit(0 if result["passed"] else 1)
