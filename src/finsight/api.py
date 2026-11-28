"""Local, read-only HTTP interface. Run one worker for embedded Qdrant/DuckDB."""

from datetime import date
from pathlib import Path
from typing import Literal

import duckdb
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from finsight.config import data_path, get_settings
from finsight.facts import EvidenceError, FactQuery, FinancialFact
from finsight.readiness import readiness
from finsight.research import (
    ResearchAnswer,
    ResearchRequest,
    ResearchService,
    TableRequest,
    get_market_data,
    query_financial_facts,
    query_tables,
)
from finsight.retrieval import SearchRequest


class ApiSearchRequest(SearchRequest):
    backend: Literal["keyword", "semantic"] = "keyword"


class SearchHit(BaseModel):
    id: str
    text: str
    ticker: Literal["AAPL"]
    form: Literal["10-K", "10-Q"]
    accession: str
    report_date: date
    filing_date: date
    section: Literal["1A", "7"]
    section_title: str
    source_url: str = Field(pattern=r"^https://www\.sec\.gov/Archives/")
    sha256: str
    start_char: int = Field(ge=0)
    end_char: int = Field(gt=0)
    score: float = Field(allow_inf_nan=False)
    backend: Literal["keyword", "semantic"]


class TableRow(BaseModel):
    row: list[str]
    table_index: int
    source_url: str = Field(pattern=r"^https://www\.sec\.gov/Archives/")
    accession: str
    source_sha256: str
    status: str


class MarketStatus(BaseModel):
    status: Literal["unavailable"]
    symbol: Literal["AAPL"]
    reason: str


def create_app(service=None, *, filings_root=None):
    service = service or ResearchService()
    filings_root = Path(filings_root) if filings_root is not None else data_path("filings")
    app = FastAPI(title="FinSight AI", version="0.1.0")

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "company": "AAPL",
            "artifacts_present": {
                "facts": service.db_path.is_file(),
                "chunks": (service.index_dir / "chunks.json").is_file(),
                "index_manifest": (service.index_dir / "index.json").is_file(),
            },
            "llm_configured": get_settings().llm_configured,
            "note": "File presence only; data integrity and quality are checked separately.",
        }

    @app.get("/ready")
    def ready():
        result = readiness(service.db_path, service.index_dir)
        return JSONResponse(result, status_code=200 if result["status"] == "ready" else 503)

    @app.post("/ask", response_model=ResearchAnswer)
    def ask(request: ResearchRequest):
        return service.answer(request)

    @app.post("/facts", response_model=FinancialFact)
    def facts(request: FactQuery):
        try:
            return query_financial_facts(request, db_path=service.db_path)
        except EvidenceError as exc:
            raise HTTPException(404, str(exc)) from exc
        except (OSError, duckdb.Error) as exc:
            raise HTTPException(503, "Financial store unavailable; run finsight prepare.") from exc

    @app.post("/search", response_model=list[SearchHit])
    def search(request: ApiSearchRequest):
        try:
            query = SearchRequest.model_validate(request.model_dump(exclude={"backend"}))
            return service.search(query, request.backend)
        except (OSError, ValueError, RuntimeError) as exc:
            raise HTTPException(
                503, "Retrieval unavailable; verify the local index/model cache."
            ) from exc

    @app.post("/tables", response_model=list[TableRow])
    def tables(request: TableRequest):
        try:
            return query_tables(request, root=filings_root)
        except FileNotFoundError as exc:
            raise HTTPException(404, "No extracted tables for this filing.") from exc

    @app.get("/market-data", response_model=MarketStatus)
    def market_data():
        return get_market_data()

    return app


app = create_app()
