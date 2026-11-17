"""Replay real cached SEC evidence. Evaluation questions are development cases."""

import argparse
import asyncio
import hashlib
import json
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from bs4 import BeautifulSoup

from finsight.config import data_path
from finsight.evaluate import evaluate_retrieval
from finsight.evidence_audit import audit_fact, calculation_matches
from finsight.research import ResearchRequest, ResearchService


def quote_supported(citation, sections):
    return any(
        citation.url == section["source_url"]
        and citation.accession == section["accession"]
        and citation.source_sha256 == section["sha256"]
        and citation.start_char is not None
        and citation.end_char is not None
        and section["text"][citation.start_char : citation.end_char] == citation.quote
        for section in sections
    )


def evaluate_mvp(*, run_ragas=False):
    dataset = json.loads(Path("evaluation/financial_questions.json").read_text())
    retrieval_dataset = json.loads(Path("evaluation/retrieval_questions.json").read_text())
    filing_root = data_path("filings") / dataset["accession"]
    content = (filing_root / "original.html").read_bytes()
    if hashlib.sha256(content).hexdigest() != dataset["source_sha256"]:
        raise ValueError("Evaluation corpus differs from the source-checked filing.")
    sections = json.loads((filing_root / "sections.json").read_text())["sections"]
    snapshot = json.loads(data_path("sec/companyfacts-CIK0000320193.json").read_text())
    source_facts = snapshot["payload"]["facts"]["us-gaap"]
    soup = BeautifulSoup(content, "html.parser")
    source_tables = soup.find_all("table")
    service = ResearchService()
    numerical = []
    citations = []
    for case in dataset["cases"]:
        answer = service.answer(ResearchRequest(question=case["question"]))
        passed = answer.status == "answered" and [f["value"] for f in answer.facts] == [
            Decimal(value) for value in case["expected_values"]
        ]
        audits = [
            audit_fact(fact, dataset["references"][key], soup, snapshot, dataset)
            for fact, key in zip(answer.facts, case["reference_ids"], strict=True)
        ]
        passed = passed and bool(audits) and all(audit["passed"] for audit in audits)
        if "operation" in case:
            calc = answer.calculation
            passed = passed and calculation_matches(calc, case)
            passed = passed and calc.operands == [Decimal(v) for v in case["expected_values"]]
            passed = (
                passed
                and str(calc.value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
                == case["expected_percent_2dp"]
            )
        else:
            rows = source_tables[case["table_index"]].find_all("tr")
            expected = f"{int(Decimal(case['expected_values'][0]) / 1000000):,}"
            table_match = any(
                (cells := [" ".join(c.get_text().split()) for c in row.find_all(["td", "th"])])
                and cells[0] == case["row_label"]
                and expected in cells[1:]
                for row in rows
            )
            passed = passed and table_match
        for fact, citation in zip(answer.facts, answer.sources, strict=True):
            matching = any(
                Decimal(str(row["val"])) == fact["value"]
                and row.get("start") == (str(fact["start_date"]) if fact["start_date"] else None)
                and row["end"] == str(fact["end_date"])
                and row["accn"] == citation.accession == fact["accession"]
                and row["filed"] == str(fact["filed"])
                for row in source_facts[fact["concept"]]["units"][fact["unit"]]
            )
            expected_url = (
                "https://www.sec.gov/Archives/edgar/data/320193/"
                + fact["accession"].replace("-", "")
                + "/"
                + fact["accession"]
                + "-index.html"
            )
            citations.append(
                {
                    "case": case["id"],
                    "type": "financial",
                    "passed": matching and citation.url == expected_url,
                }
            )
        numerical.append(
            {
                "id": case["id"],
                "passed": bool(passed),
                "source_audits": audits,
                "answer": answer.model_dump(mode="json"),
            }
        )
    qualitative = []
    samples = []
    chunks = json.loads(data_path("retrieval/chunks.json").read_text())
    chunk_lookup = {chunk["id"]: chunk for chunk in chunks}
    for case in retrieval_dataset["cases"]:
        answer = service.answer(ResearchRequest(question=case["question"]))
        checks = [quote_supported(citation, sections) for citation in answer.sources]
        citations.extend(
            {"case": case["id"], "type": "quote", "passed": passed} for passed in checks
        )
        qualitative.append(
            {
                "id": case["id"],
                "supported_quotes": bool(checks) and all(checks),
                "reference_in_answer": case["reference_phrase"] in answer.answer,
                "answer": answer.model_dump(mode="json"),
            }
        )
        samples.append(
            {
                "id": case["id"],
                "question": case["question"],
                "answer": answer.answer,
                "contexts": [chunk_lookup[source.id]["text"] for source in answer.sources],
            }
        )
    abstentions = []
    for case in dataset["abstentions"]:
        answer = service.answer(ResearchRequest(**{k: v for k, v in case.items() if k != "status"}))
        abstentions.append(
            {
                "question": case["question"],
                "expected": case["status"],
                "actual": answer.status,
                "passed": answer.status == case["status"]
                and not answer.facts
                and not answer.sources,
            }
        )
    ragas = {
        "status": "not_run",
        "reason": "Requires explicit --ragas flag and credentials",
        "scores": [],
    }
    if run_ragas:
        from finsight.ragas_eval import evaluate_faithfulness

        ragas = asyncio.run(evaluate_faithfulness(samples))
    summary = {
        "numerical_exactness": {
            "passed": sum(c["passed"] for c in numerical),
            "cases": len(numerical),
        },
        "citation_integrity": {
            "passed": sum(c["passed"] for c in citations),
            "citations": len(citations),
        },
        "verbatim_quote_support": {
            "passed": sum(c["supported_quotes"] for c in qualitative),
            "answers": len(qualitative),
        },
        "answer_reference_coverage": {
            "hits": sum(c["reference_in_answer"] for c in qualitative),
            "questions": len(qualitative),
        },
        "abstention": {"passed": sum(c["passed"] for c in abstentions), "cases": len(abstentions)},
    }
    passed = all(c["passed"] for c in numerical + citations + abstentions) and all(
        c["supported_quotes"] for c in qualitative
    )
    return {
        "evaluated_at": datetime.now(UTC).isoformat(),
        "passed_integrity_checks": passed,
        "review_status": dataset["review_status"],
        "source_sha256": dataset["source_sha256"],
        "summary": summary,
        "retrieval": evaluate_retrieval(),
        "ragas": ragas,
        "numerical": numerical,
        "qualitative": qualitative,
        "citations": citations,
        "abstentions": abstentions,
        "definitions": {
            "numerical_exactness": (
                "Exact Decimal operands; percentages rounded to two decimals; "
                "source table cells checked for direct facts."
            ),
            "citation_integrity": (
                "Financial value/dates/accession match cached SEC observations and archive URL; "
                "quotes match original section URL/hash/offsets."
            ),
            "verbatim_quote_support": (
                "Every quoted passage exactly matches the normalized source section. "
                "Not a semantic faithfulness score."
            ),
            "answer_reference_coverage": (
                "Answer contains the source-checked reference phrase; no claim of complete answers."
            ),
        },
        "limitations": [
            "Small development set, not held out; independent human review pending.",
            "SEC snapshots are dated local evidence, not a fresh live evaluation.",
            "Live LlamaParse and LLM-assisted answers have not been evaluated.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ragas", action="store_true", help="Opt into paid judge calls when configured."
    )
    parser.add_argument(
        "--output", type=Path, default=Path("reports/evidence/evaluation-latest.json")
    )
    args = parser.parse_args()
    result = evaluate_mvp(run_ragas=args.ragas)
    destination = args.output
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(result, indent=2) + "\n")
    print(
        json.dumps(
            {
                "summary": result["summary"],
                "retrieval": result["retrieval"]["summary"],
                "ragas": result["ragas"],
            },
            indent=2,
        )
    )
    return 0 if result["passed_integrity_checks"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
