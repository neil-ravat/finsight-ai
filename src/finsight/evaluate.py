"""Small reproducible checks with explicit denominators; not a production benchmark."""

import json
from datetime import UTC, datetime
from pathlib import Path

from finsight.config import data_path
from finsight.retrieval import SearchRequest, search_filings


def evaluate_retrieval(path=Path("evaluation/retrieval_questions.json")):
    dataset = json.loads(path.read_text())
    chunks = json.loads(data_path("retrieval/chunks.json").read_text())
    results = []
    for case in dataset["cases"]:
        assert any(
            case["reference_phrase"] in chunk["text"] and chunk["section"] == case["section"]
            for chunk in chunks
        ), f"Reference is not in the corpus: {case['id']}"
        for backend in ("semantic", "keyword"):
            hits = search_filings(
                SearchRequest(query=case["question"], accession=dataset["accession"], limit=3),
                backend=backend,
            )
            hit = any(
                case["reference_phrase"] in item["text"] and item["section"] == case["section"]
                for item in hits
            )
            results.append(
                {
                    "case": case["id"],
                    "backend": backend,
                    "reference_hit_at_3": hit,
                    "chunk_ids": [item["id"] for item in hits],
                }
            )
    summary = {
        backend: {
            "hits": sum(row["reference_hit_at_3"] for row in results if row["backend"] == backend),
            "questions": len(dataset["cases"]),
        }
        for backend in ("semantic", "keyword")
    }
    return {
        "evaluated_at": datetime.now(UTC).isoformat(),
        "review_status": dataset["review_status"],
        "metric_definition": "hit@3: top three contain the annotated phrase in its section",
        "summary": summary,
        "cases": results,
        "limitations": "Six development questions; not held out. No LLM faithfulness score.",
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=Path("reports/evidence/retrieval-latest.json")
    )
    args = parser.parse_args()
    result = evaluate_retrieval()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["summary"], indent=2))
