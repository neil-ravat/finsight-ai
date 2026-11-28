"""Read-only capability checks; no secret values or host paths in HTTP output."""

import hashlib
import json
from pathlib import Path

from finsight.config import data_path, get_settings
from finsight.facts import FactStore
from finsight.retrieval import CHUNK_VERSION, MODEL_NAME, _qdrant_lock
from finsight.vector_store import open_qdrant


def file_hash(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def readiness(db_path=None, index_dir=None):
    db_path = Path(db_path) if db_path is not None else data_path("finsight.duckdb")
    index_dir = Path(index_dir) if index_dir is not None else data_path("retrieval")
    capabilities = dict(financial=False, keyword=False, semantic=False)
    failures = []
    observations, chunks = 0, []
    try:
        with FactStore(db_path, read_only=True) as store:
            observations = store.db.execute("SELECT count(*) FROM facts").fetchone()[0]
            metrics = {
                row[0] for row in store.db.execute("SELECT DISTINCT metric FROM facts").fetchall()
            }
            capabilities["financial"] = observations > 0 and metrics == {
                "assets",
                "liabilities",
                "net_income",
                "revenue",
            }
        if not capabilities["financial"]:
            failures.append("financial_data_invalid")
    except Exception:
        failures.append("financial_data_unavailable")
    try:
        chunks = json.loads((index_dir / "chunks.json").read_text())
        manifest = json.loads((index_dir / "index.json").read_text())
        signature = hashlib.sha256(
            json.dumps([MODEL_NAME, CHUNK_VERSION, chunks], sort_keys=True).encode()
        ).hexdigest()
        valid = (
            bool(chunks)
            and manifest["signature"] == signature
            and manifest["collection"] == "filings_" + signature[:16]
            and manifest["chunks"] == len(chunks)
            and manifest["dimensions"] == 384
        )
        if not valid:
            raise ValueError
        capabilities["keyword"] = True
    except Exception:
        failures.append("retrieval_manifest_invalid")
        manifest = None
    if get_settings().mode == "container":
        try:
            root = db_path.parent
            generation = json.loads((root / "generation.json").read_text())
            if generation["observations"] != observations or generation["chunks"] != len(chunks):
                raise ValueError
            if not {"finsight.duckdb", "retrieval/chunks.json", "retrieval/index.json"}.issubset(
                generation["files"]
            ):
                raise ValueError
            for name, expected in generation["files"].items():
                path = (root / name).resolve()
                if not path.is_relative_to(root.resolve()) or file_hash(path) != expected:
                    raise ValueError
        except Exception:
            capabilities = dict.fromkeys(capabilities, False)
            failures.append("validated_generation_missing_or_changed")
    model_available = True
    if get_settings().mode == "container" and capabilities["keyword"]:
        model_available = bool(generation.get("models")) and all(
            (db_path.parent / name).is_file() for name in generation["models"]
        )
        if not model_available:
            failures.append("embedding_cache_unavailable")
    if manifest and capabilities["keyword"] and model_available:
        try:
            with _qdrant_lock, open_qdrant() as client:
                info = client.get_collection(manifest["collection"])
                vectors = info.config.params.vectors
                capabilities["semantic"] = (
                    vectors.size == 384
                    and vectors.distance.value == "Cosine"
                    and client.count(manifest["collection"], exact=True).count == len(chunks)
                )
            if not capabilities["semantic"]:
                failures.append("vector_index_mismatch")
        except Exception:
            failures.append("vector_service_unavailable")
    status = (
        "ready"
        if all(capabilities.values())
        else (
            "degraded" if capabilities["financial"] and capabilities["keyword"] else "unavailable"
        )
    )
    return {
        "status": status,
        "capabilities": capabilities,
        "failures": failures,
        "observations": observations,
        "chunks": len(chunks),
    }
