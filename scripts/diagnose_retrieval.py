"""One bounded diagnostic comparison; no parameter search or per-question tuning."""

import json
from pathlib import Path

from tokenizers import Tokenizer

from finsight.config import data_path
from finsight.retrieval import QUERY_INSTRUCTION, SearchRequest, embedding_model, search_filings


class WithoutInstruction:
    def __init__(self):
        self.model = embedding_model()

    def query_embed(self, query):
        return self.model.query_embed(query.removeprefix(QUERY_INSTRUCTION))


dataset = json.loads(Path("evaluation/retrieval_questions.json").read_text())
model_files = json.loads(Path("reports/evidence/m04-retrieval.json").read_text())[
    "embedding_model_artifacts"
]
tokenizer_file = next(row["path"] for row in model_files if row["path"].endswith("tokenizer.json"))
tokenizer = Tokenizer.from_file(str(data_path(Path(tokenizer_file).relative_to("data"))))
tokenizer.no_truncation()
chunks = json.loads(data_path("retrieval/chunks.json").read_text())
token_counts = {c["id"]: len(tokenizer.encode(c["text"]).ids) for c in chunks}
results = []
for case in dataset["cases"]:
    row = {"case": case["id"]}
    for label, embedder in [
        ("with_instruction", None),
        ("without_instruction", WithoutInstruction()),
    ]:
        hits = search_filings(
            SearchRequest(query=case["question"], accession=dataset["accession"], limit=10),
            embedder=embedder,
        )
        rank = next(
            (
                i + 1
                for i, hit in enumerate(hits)
                if case["reference_phrase"] in hit["text"] and hit["section"] == case["section"]
            ),
            None,
        )
        row[label] = {
            "reference_rank_within_10": rank,
            "hit_at_3": rank is not None and rank <= 3,
            "top_3": [
                {"id": h["id"], "section": h["section"], "score": h["score"], "text": h["text"]}
                for h in hits[:3]
            ],
        }
    results.append(row)
result = {
    "comparison": (
        "Identical sentence-aware chunks and BGE weights, with/without documented query instruction"
    ),
    "cases": results,
    "summary": {
        label: sum(row[label]["hit_at_3"] for row in results)
        for label in ["with_instruction", "without_instruction"]
    },
    "questions": len(results),
    "max_passage_tokens": max(token_counts.values()),
    "passages_exceeding_512_tokens": sum(count > 512 for count in token_counts.values()),
    "limitations": "Same six development questions; no held-out or generalized performance claim.",
}
Path("reports/evidence/m07-retrieval-diagnosis.json").write_text(
    json.dumps(result, indent=2) + "\n"
)
print(json.dumps({k: v for k, v in result.items() if k != "cases"}, indent=2))
print(
    "Reference ranks:",
    [(r["case"], r["with_instruction"]["reference_rank_within_10"]) for r in results],
)
