"""Constrained Python routing, exact financial answers, and cited filing excerpts."""

import json
import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext
from itertools import pairwise
from pathlib import Path
from typing import Literal

import duckdb
from pydantic import BaseModel, ConfigDict, Field

from finsight.config import data_path
from finsight.facts import EvidenceError, FactQuery, FactStore
from finsight.retrieval import SearchRequest, search_filings, tokens
from finsight.text_spans import is_complete, sentence_spans


class ResearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=3, max_length=2000)
    backend: Literal["keyword", "semantic"] = "keyword"
    as_of: date | None = None
    use_llm: bool = False


class Citation(BaseModel):
    id: str
    url: str = Field(pattern=r"^https://www\.sec\.gov/Archives/")
    accession: str
    label: str
    quote: str | None = None
    start_char: int | None = None
    end_char: int | None = None
    source_sha256: str | None = None


class Calculation(BaseModel):
    operation: Literal["growth_percent", "margin_percent"]
    operands: list[Decimal]
    formula: str
    value: Decimal
    unit: Literal["percent"] = "percent"


class ResearchAnswer(BaseModel):
    status: Literal["answered", "unavailable", "unsupported", "needs_clarification"]
    route: Literal["financial", "filings", "market_data", "unsupported"]
    answer: str
    sources: list[Citation] = Field(default_factory=list)
    facts: list[dict] = Field(default_factory=list)
    calculation: Calculation | None = None
    limitations: list[str] = Field(default_factory=list)
    llm_status: str = "not requested"


def calculate(
    operation: Literal["growth_percent", "margin_percent"], left: Decimal, right: Decimal
):
    left, right = Decimal(left), Decimal(right)
    if not left.is_finite() or not right.is_finite() or right <= 0:
        raise EvidenceError("Calculation requires finite operands and a positive denominator.")
    with localcontext() as context:
        context.prec = 38
        if operation == "growth_percent":
            value = (left - right) / right * 100
            formula = f"({left} - {right}) / {right} × 100"
        elif operation == "margin_percent":
            value = left / right * 100
            formula = f"{left} / {right} × 100"
        else:
            raise ValueError("Unsupported calculation.")
    return Calculation(operation=operation, operands=[left, right], formula=formula, value=value)


def query_financial_facts(query: FactQuery, *, db_path=None):
    with FactStore(db_path, read_only=True) as store:
        return store.query(query)


class TableRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    accession: str = Field(pattern=r"^[0-9]{10}-[0-9]{2}-[0-9]{6}$")
    section: Literal["7"] = "7"
    row_label: str = Field(min_length=3, max_length=100)


def query_tables(request: TableRequest, *, root=None) -> list[dict]:
    root = Path(root) if root is not None else data_path("filings")
    document = json.loads((root / request.accession / "sections.json").read_text())
    matches = []
    for section in document["sections"]:
        if section["section"] != request.section:
            continue
        for table in section["tables"]:
            for row in table["rows"]:
                if row and row[0].casefold() == request.row_label.casefold():
                    matches.append(
                        {
                            "row": row,
                            "table_index": table["table_index"],
                            "source_url": table["source_url"],
                            "accession": request.accession,
                            "source_sha256": section["sha256"],
                            "status": "raw cells; verify headers and units before calculation",
                        }
                    )
    return matches


def get_market_data(symbol: Literal["AAPL"] = "AAPL") -> dict:
    if symbol != "AAPL":
        raise ValueError("Only AAPL is supported.")
    return {
        "status": "unavailable",
        "symbol": symbol,
        "reason": "No licensed market-data provider is configured; current quotes are unavailable.",
    }


def _fact_citation(fact):
    return Citation(
        id=fact["id"],
        url=fact["filing_index_url"],
        accession=fact["accession"],
        label=(
            f"{fact['concept']} · {fact['start_date'] or 'instant'} to {fact['end_date']}"
            f" · filed {fact['filed']}"
        ),
        source_sha256=fact["snapshot_sha256"],
    )


def choose_excerpts(question: str, hits: list[dict]) -> list[dict]:
    terms = set(tokens(question))
    query_tokens = tokens(question)
    bigrams = set(pairwise(query_tokens))

    def relevance(text):
        words = tokens(text)
        adjacent = set(pairwise(words))
        return len(terms.intersection(words)) + 2 * len(bigrams.intersection(adjacent))

    selected = []
    seen = set()
    for hit in hits:
        spans = hit.get("sentence_spans")
        if spans is None:  # Synthetic fixtures / older external callers.
            spans = sentence_spans(hit["text"])
        else:
            spans = [(s - hit["start_char"], e - hit["start_char"]) for s, e in spans]
        for start, end in spans:
            quote = hit["text"][start:end]
            if (
                len(quote) < 30
                or not is_complete(quote)
                or not terms.intersection(tokens(quote))
                or quote in seen
            ):
                continue
            seen.add(quote)
            selected.append({"source_id": hit["id"], "quote": quote})
    return sorted(selected, key=lambda item: (-relevance(item["quote"]), len(item["quote"])))[:3]


class ResearchService:
    def __init__(self, *, db_path=None, index_dir=None, search=None):
        self.db_path = Path(db_path) if db_path is not None else data_path("finsight.duckdb")
        self.index_dir = Path(index_dir) if index_dir is not None else data_path("retrieval")
        self.search = search or (
            lambda request, backend: search_filings(
                request, backend=backend, index_dir=self.index_dir
            )
        )

    def answer(self, request: ResearchRequest) -> ResearchAnswer:
        question = request.question.lower()
        if re.search(
            r"\b(microsoft|msft|nvidia|nvda|tesla|tsla|amazon|alphabet|google)\b", question
        ):
            return ResearchAnswer(
                status="unsupported", route="unsupported", answer="This corpus covers Apple only."
            )
        if re.search(r"stock price|share price|market cap|current quote", question):
            return ResearchAnswer(
                status="unavailable", route="market_data", answer=get_market_data()["reason"]
            )
        if re.search(r"predict|forecast|next year|should i (buy|sell)", question):
            return ResearchAnswer(
                status="unsupported",
                route="unsupported",
                answer="Historical filings and calculations are supported; predictions are not.",
            )
        if re.search(r"\bas of\b", question):
            return ResearchAnswer(
                status="needs_clarification",
                route="financial",
                answer="Use the as_of cutoff field and state the reporting year separately.",
            )
        qualitative = bool(
            re.search(
                r"^\s*(why|how does|how can|where|explain|describe)"
                r"|what (risks|factors|manufacturing)|which (risks|factors|macro)",
                question,
            )
        )
        metric = next(
            (
                metric
                for pattern, metric in [
                    (r"net income|net profit", "net_income"),
                    (r"revenue|net sales", "revenue"),
                    (r"\bassets\b", "assets"),
                    (r"\bliabilities\b", "liabilities"),
                ]
                if re.search(pattern, question)
            ),
            None,
        )
        numerical = not qualitative and (metric is not None or "margin" in question)
        try:
            if numerical:
                return self._financial(request, metric)
            if not qualitative and re.search(
                r"\b(ebitda|eps|earnings|cash|income|profit|ratio|debt|dividend|expense|capital)\b",
                question,
            ):
                raise EvidenceError(
                    "That numerical metric is not supported by the current validated facts."
                )
            return self._qualitative(request)
        except (EvidenceError, FileNotFoundError, duckdb.Error) as exc:
            return ResearchAnswer(
                status="unavailable",
                route="financial" if numerical else "filings",
                answer=(
                    str(exc)
                    if isinstance(exc, EvidenceError)
                    else "Local evidence store unavailable; "
                    "verify configuration and run finsight prepare."
                ),
                limitations=["No value or claim was substituted."],
            )

    def _financial(self, request: ResearchRequest, metric) -> ResearchAnswer:
        question = request.question.lower()
        if not re.search(r"\b(apple|aapl)\b", question):
            return ResearchAnswer(
                status="needs_clarification",
                route="financial",
                answer="Specify Apple or AAPL in the numerical question; only Apple is supported.",
            )
        if re.search(r"\beps\b|earnings[ -]+per[ -]+share", question):
            return ResearchAnswer(
                status="unsupported",
                route="financial",
                answer=(
                    "EPS and other per-share metrics are unsupported; no partial answer returned."
                ),
            )
        if re.search(
            r"\b(eur|euros?|gbp|pounds?|inr|rupees?|jpy|yen|cny|rmb|yuan|cad|aud|chf"
            r"|canadian dollars?|australian dollars?|swiss francs?|convert|conversion)\b|[€£¥₹]",
            question,
        ):
            return ResearchAnswer(
                status="unsupported",
                route="financial",
                answer=(
                    "Financial facts are reported in USD only; currency conversion is unsupported."
                ),
            )
        if re.search(
            r"iphone|\bmac\b|ipad|services|segment|china|europe|americas"
            r"|gross|operating|per share|adjusted",
            question,
        ):
            raise EvidenceError(
                "Segment, adjusted, per-share, gross, and operating metrics are not supported."
            )
        years = sorted(set(int(year) for year in re.findall(r"\b(20\d{2})\b", question)))
        margin = "margin" in question
        growth = bool(re.search(r"growth|year.over.year|\byoy\b", question))
        if margin and growth:
            return ResearchAnswer(
                status="unsupported",
                route="financial",
                answer=(
                    "Growth in net profit margin is unsupported. "
                    "Ask for net profit margin for one fiscal year."
                ),
            )
        direction = re.search(r"from\s+(?:fy\s*)?(20\d{2})\s+to\s+(?:fy\s*)?(20\d{2})", question)
        if growth and direction and int(direction[1]) >= int(direction[2]):
            raise EvidenceError("Growth comparison requires the later year after the earlier year.")
        requested_metrics = sum(
            bool(re.search(pattern, question))
            for pattern in (
                r"revenue|net sales",
                r"net income|net profit",
                r"\bassets\b",
                r"\bliabilities\b",
            )
        )
        if requested_metrics > 1 and not margin:
            return ResearchAnswer(
                status="needs_clarification",
                route="financial",
                answer="Ask for one metric per question, or explicitly request net profit margin.",
            )
        if margin and not re.search(r"net (profit|income) margin", question):
            raise EvidenceError(
                "Specify net profit margin; other margin definitions are unsupported."
            )
        if not years or len(years) > (2 if growth else 1):
            return ResearchAnswer(
                status="needs_clarification",
                route="financial",
                answer="Specify one fiscal year, or two fiscal years for growth.",
            )
        if re.search(r"quarter|\bq[1-4]\b|ytd|months", question):
            return ResearchAnswer(
                status="needs_clarification",
                route="financial",
                answer=(
                    "Natural-language calculations use annual periods. "
                    "Query facts with exact period dates for quarterly observations."
                ),
            )
        if "change" in question and not growth:
            return ResearchAnswer(
                status="needs_clarification",
                route="financial",
                answer="Specify percentage growth if that is the comparison you need.",
            )
        if growth and metric not in {"revenue", "net_income"}:
            raise EvidenceError("Growth is supported for annual revenue or net income only.")
        with FactStore(self.db_path, read_only=True) as store:

            def fact(name, year):
                return store.query(
                    FactQuery(
                        metric=name,
                        period_end=store.annual_period_end(year),
                        period_type="instant" if name in {"assets", "liabilities"} else "annual",
                        as_of=request.as_of,
                    )
                )

            if margin:
                facts = [fact("net_income", years[0]), fact("revenue", years[0])]
                if any(
                    facts[0][key] != facts[1][key]
                    for key in ("start_date", "end_date", "accession")
                ):
                    raise EvidenceError("Margin operands have different source periods or filings.")
                calculation = calculate("margin_percent", facts[0]["value"], facts[1]["value"])
                label = f"Apple FY{years[0]} net profit margin"
            elif growth:
                if len(years) == 1:
                    years = [years[0] - 1, years[0]]
                facts = [fact(metric, years[1]), fact(metric, years[0])]
                calculation = calculate("growth_percent", facts[0]["value"], facts[1]["value"])
                label = f"Apple {metric.replace('_', ' ')} growth from FY{years[0]} to FY{years[1]}"
            else:
                facts, calculation = [fact(metric, years[0])], None
                label = f"Apple FY{years[0]} {metric.replace('_', ' ')}"
        limitations = []
        if any(f["has_revisions"] for f in facts):
            limitations.append("Revisions exist; the latest filing within the cutoff was selected.")
        if calculation:
            rounded = calculation.value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            answer = f"{label}: {rounded}%. Calculation: {calculation.formula}."
            if growth:
                durations = {(f["end_date"] - f["start_date"]).days for f in facts}
                if len(durations) > 1:
                    limitations.append(
                        "Fiscal-year lengths differ; reported totals are not normalized by weeks."
                    )
        else:
            amount = f"{facts[0]['value']:,.6f}".rstrip("0").rstrip(".")
            answer = f"{label}: USD {amount} (period end {facts[0]['end_date']})."
        return ResearchAnswer(
            status="answered",
            route="financial",
            answer=answer,
            facts=facts,
            sources=[_fact_citation(f) for f in facts],
            calculation=calculation,
            limitations=limitations,
            llm_status="deterministic calculation; no LLM used",
        )

    def _qualitative(self, request: ResearchRequest) -> ResearchAnswer:
        years = set(re.findall(r"\b20\d{2}\b", request.question))
        report_date = None
        if years:
            chunks = json.loads((self.index_dir / "chunks.json").read_text())
            dates = {c["report_date"] for c in chunks if c["report_date"][:4] in years}
            if len(dates) != 1 or len(years) != 1:
                raise EvidenceError("No single indexed filing for the requested year(s).")
            report_date = dates.pop()
        try:
            hits = self.search(
                SearchRequest(
                    query=request.question, report_date=report_date, as_of=request.as_of, limit=3
                ),
                request.backend,
            )
        except (ValueError, RuntimeError, OSError) as exc:
            raise EvidenceError(
                "Filing retrieval unavailable; verify the local index/model cache."
            ) from exc
        if request.as_of:
            # Defensive check for injected/custom search implementations; normal retrieval
            # applies eligibility before ranking so future hits cannot consume the limit.
            hits = [h for h in hits if date.fromisoformat(h["filing_date"]) <= request.as_of]
        selections = choose_excerpts(request.question, hits)
        llm_status = "not requested"
        if request.use_llm:
            from finsight.responses import select_quotes

            try:
                selections = select_quotes(request.question, hits)
                llm_status = (
                    "LLM-assisted quote selection; quotes verified against supplied evidence"
                )
            except Exception:
                llm_status = "LLM unavailable or output rejected; local excerpt selection used"
        by_id = {h["id"]: h for h in hits}
        citations = []
        for selection in selections:
            hit, quote = by_id[selection["source_id"]], selection["quote"]
            if not quote or quote not in hit["text"]:
                raise EvidenceError("Quote does not match the cited source.")
            start = hit["start_char"] + hit["text"].index(quote)
            citations.append(
                Citation(
                    id=hit["id"],
                    url=hit["source_url"],
                    accession=hit["accession"],
                    label=f"Item {hit['section']} · report {hit['report_date']}",
                    quote=quote,
                    start_char=start,
                    end_char=start + len(quote),
                    source_sha256=hit["sha256"],
                )
            )
        if not citations:
            raise EvidenceError("No supporting passage found in the indexed filing sections.")
        answer = "Retrieved filing excerpts:\n\n" + "\n\n".join(
            f"[{i}] {c.quote}" for i, c in enumerate(citations, 1)
        )
        return ResearchAnswer(
            status="answered",
            route="filings",
            answer=answer,
            sources=citations,
            llm_status=llm_status,
            limitations=[
                "Extractive evidence from indexed Items 1A and 7; not a complete-company analysis."
            ],
        )


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--backend", choices=["keyword", "semantic"], default="keyword")
    parser.add_argument("--as-of")
    parser.add_argument("--llm", action="store_true")
    args = parser.parse_args(argv)
    result = ResearchService().answer(
        ResearchRequest(
            question=args.question, backend=args.backend, as_of=args.as_of, use_llm=args.llm
        )
    )
    print(result.model_dump_json(indent=2))
    return 0
