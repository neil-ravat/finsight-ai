"""Local semantic retrieval plus a separate keyword baseline; no hybrid fusion."""

import hashlib
import json
import math
import re
import threading
import uuid
from collections import Counter
from datetime import date
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from qdrant_client import QdrantClient, models

from finsight.config import data_path
from finsight.text_spans import is_complete, sentence_spans
from finsight.vector_store import open_qdrant

MODEL_NAME = "BAAI/bge-small-en-v1.5"
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "
CHUNK_VERSION = "sentence-spans-v2"
_qdrant_lock = threading.Lock()
STOPWORDS = set(
    (
        "a an the what which how does do did is are was were apple company its s "
        "of in on to and or for with about why explain"
    ).split()
)


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=3, max_length=2000)
    ticker: Literal["AAPL"] = "AAPL"
    form: Literal["10-K", "10-Q"] | None = None
    section: Literal["1A", "7"] | None = None
    report_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    accession: str | None = Field(default=None, pattern=r"^[0-9]{10}-[0-9]{2}-[0-9]{6}$")
    as_of: date | None = None
    limit: int = Field(default=3, ge=1, le=10)


def chunk_sections(sections: list[dict], *, words=180, overlap=30) -> list[dict]:
    if not 0 <= overlap < words:
        raise ValueError("Chunk overlap must be smaller than chunk size.")
    chunks = []
    for section in sections:
        source = section["text"]
        units = []
        for start, end in sentence_spans(source):
            word_spans = list(re.finditer(r"\S+", source[start:end]))
            # Long table-like runs remain retrievable, but fragments are never quoted as sentences.
            for offset in range(0, len(word_spans), words):
                window = word_spans[offset : offset + words]
                units.append(
                    (
                        start + window[0].start(),
                        start + window[-1].end(),
                        len(window),
                        len(word_spans) <= words and is_complete(source[start:end]),
                    )
                )
        offset = 0
        while offset < len(units):
            stop, count = offset, 0
            while stop < len(units) and count + units[stop][2] <= words:
                count += units[stop][2]
                stop += 1
            start, end = units[offset][0], units[stop - 1][1]
            text = section["text"][start:end]
            identity = f"{section['sha256']}:{section['section']}:{start}:{end}:{text}"
            chunks.append(
                {
                    **{
                        k: section[k]
                        for k in (
                            "ticker",
                            "form",
                            "accession",
                            "report_date",
                            "filing_date",
                            "section",
                            "section_title",
                            "source_url",
                            "sha256",
                        )
                    },
                    "id": str(uuid.uuid5(uuid.NAMESPACE_URL, identity)),
                    "text": text,
                    "start_char": start,
                    "end_char": end,
                    "sentence_spans": [
                        [s, e] for s, e, _, complete in units[offset:stop] if complete
                    ],
                }
            )
            if stop == len(units):
                break
            # Overlap whole sentences; always advance even for an oversized sentence fragment.
            next_offset, overlap_count = stop, 0
            while next_offset > offset + 1 and overlap_count < overlap:
                next_offset -= 1
                overlap_count += units[next_offset][2]
            offset = next_offset
    return chunks


@lru_cache(maxsize=2)
def embedding_model(allow_download=False):
    from fastembed import TextEmbedding

    return TextEmbedding(
        MODEL_NAME,
        cache_dir=str(data_path("models")),
        threads=2,
        local_files_only=not allow_download,
    )


def tokens(text):
    return [word for word in re.findall(r"[a-z0-9]+", text.lower()) if word not in STOPWORDS]


def keyword_search(chunks: list[dict], request: SearchRequest) -> list[dict]:
    """BM25 keyword baseline on exactly the same source chunks; not a semantic model."""
    selected = [
        chunk
        for chunk in chunks
        if all(
            value is None or chunk[key] == value
            for key, value in request.model_dump(exclude={"query", "limit", "as_of"}).items()
        )
        and (request.as_of is None or date.fromisoformat(chunk["filing_date"]) <= request.as_of)
    ]
    if not selected:
        return []
    documents = [Counter(tokens(chunk["text"])) for chunk in selected]
    average = sum(sum(doc.values()) for doc in documents) / len(documents)
    query_words = set(tokens(request.query))
    scores = []
    for chunk, doc in zip(selected, documents, strict=True):
        score = 0.0
        length = sum(doc.values())
        for word in query_words:
            df = sum(word in item for item in documents)
            idf = math.log(1 + (len(documents) - df + 0.5) / (df + 0.5))
            frequency = doc[word]
            if frequency:
                score += (
                    idf
                    * frequency
                    * 2.5
                    / (frequency + 1.5 * (0.25 + 0.75 * length / max(average, 1)))
                )
        if score > 0:
            scores.append({**chunk, "score": score, "backend": "keyword"})
    return sorted(scores, key=lambda item: (-item["score"], item["id"]))[: request.limit]


def build_index(
    sections: list[dict],
    *,
    index_dir=None,
    qdrant_dir=None,
    embedder=None,
    allow_download=True,
) -> dict:
    chunks = chunk_sections(sections)
    if not chunks:
        raise ValueError("No filing text to index.")
    signature = hashlib.sha256(
        json.dumps([MODEL_NAME, CHUNK_VERSION, chunks], sort_keys=True).encode()
    ).hexdigest()
    collection = "filings_" + signature[:16]
    index_dir = Path(index_dir) if index_dir is not None else data_path("retrieval")
    index_dir.mkdir(parents=True, exist_ok=True)
    with _qdrant_lock:
        with open_qdrant(qdrant_dir, client_type=QdrantClient) as client:
            existing = index_dir / "index.json"
            if existing.exists():
                old = json.loads(existing.read_text())
                cached_chunks = index_dir / "chunks.json"
                if (
                    old["signature"] == signature
                    and client.collection_exists(collection)
                    and cached_chunks.exists()
                    and json.loads(cached_chunks.read_text()) == chunks
                ):
                    if client.count(collection, exact=True).count == len(chunks):
                        return {**old, "cache_hit": True}
            model = embedder or embedding_model(allow_download=allow_download)
            vectors = list(model.passage_embed([chunk["text"] for chunk in chunks]))
            if len(vectors) != len(chunks):
                raise ValueError("Embedding count does not match source chunks.")
            if not client.collection_exists(collection):
                client.create_collection(
                    collection,
                    vectors_config=models.VectorParams(
                        size=len(vectors[0]), distance=models.Distance.COSINE
                    ),
                )
            points = [
                models.PointStruct(id=chunk["id"], vector=list(map(float, vector)), payload=chunk)
                for chunk, vector in zip(chunks, vectors, strict=True)
            ]
            client.upsert(collection, points=points, wait=True)
            manifest = {
                "collection": collection,
                "signature": signature,
                "chunks": len(chunks),
                "embedding_model": MODEL_NAME,
                "dimensions": len(vectors[0]),
                "fastembed_version": version("fastembed"),
                "qdrant_version": version("qdrant-client"),
                "source_hashes": sorted({chunk["sha256"] for chunk in chunks}),
                "chunk_words": 180,
                "overlap_words": 30,
                "chunk_version": CHUNK_VERSION,
                "query_instruction": QUERY_INSTRUCTION,
            }
            (index_dir / "chunks.json").write_text(json.dumps(chunks, indent=2) + "\n")
            (index_dir / "index.json").write_text(json.dumps(manifest, indent=2) + "\n")
            return {**manifest, "cache_hit": False}


def search_filings(
    request: SearchRequest,
    *,
    backend="semantic",
    index_dir=None,
    qdrant_dir=None,
    embedder=None,
) -> list[dict]:
    index_dir = Path(index_dir) if index_dir is not None else data_path("retrieval")
    chunks = json.loads((index_dir / "chunks.json").read_text())
    if backend == "keyword":
        return keyword_search(chunks, request)
    if backend != "semantic":
        raise ValueError("Unknown retrieval backend.")
    filters = [
        models.FieldCondition(key=key, match=models.MatchValue(value=value))
        for key, value in request.model_dump(exclude={"query", "limit", "as_of"}).items()
        if value is not None
    ]
    if request.as_of:
        # Existing payloads contain ISO dates, not indexed RFC3339 timestamps.
        # For this bounded corpus, filter eligible point IDs without a schema/reindex change.
        eligible = [
            chunk["id"]
            for chunk in chunks
            if date.fromisoformat(chunk["filing_date"]) <= request.as_of
        ]
        if not eligible:
            return []
        filters.append(models.HasIdCondition(has_id=eligible))
    manifest = json.loads((index_dir / "index.json").read_text())
    model = embedder or embedding_model()
    vector = list(next(iter(model.query_embed(QUERY_INSTRUCTION + request.query))))
    with _qdrant_lock:
        with open_qdrant(qdrant_dir, client_type=QdrantClient) as client:
            result = client.query_points(
                collection_name=manifest["collection"],
                query=list(map(float, vector)),
                query_filter=models.Filter(must=filters),
                limit=request.limit,
                with_payload=True,
            )
            return [
                {**point.payload, "score": point.score, "backend": "semantic"}
                for point in result.points
            ]


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["build", "search"])
    parser.add_argument("--question")
    parser.add_argument("--section", choices=["1A", "7"])
    parser.add_argument("--backend", choices=["semantic", "keyword"], default="semantic")
    args = parser.parse_args(argv)
    if args.action == "build":
        paths = sorted(data_path("filings").glob("*/sections.json"))
        sections = [
            section for path in paths for section in json.loads(path.read_text())["sections"]
        ]
        result = build_index(sections)
    else:
        result = search_filings(
            SearchRequest(query=args.question, section=args.section), backend=args.backend
        )
    print(json.dumps(result, indent=2))
    return 0
