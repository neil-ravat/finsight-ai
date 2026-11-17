"""Apple company-wide USD facts. Preserve observations; select periods explicitly."""

import hashlib
import json
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Literal

import duckdb
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from finsight.config import data_path
from finsight.models import normalize_cik
from finsight.sec import APPLE_CIK, SecClient, SecError, Snapshot, write_snapshot

Metric = Literal["revenue", "net_income", "assets", "liabilities"]
CONCEPTS = {
    "RevenueFromContractWithCustomerExcludingAssessedTax": "revenue",
    "SalesRevenueNet": "revenue",
    "Revenues": "revenue",
    "NetIncomeLoss": "net_income",
    "Assets": "assets",
    "Liabilities": "liabilities",
}
SOURCE_URL = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{APPLE_CIK}.json"


class EvidenceError(ValueError):
    """Missing or contradictory evidence; the caller must not invent a value."""


class FinancialFact(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    metric: Metric
    concept: str
    unit: Literal["USD"]
    value: Decimal = Field(max_digits=38, decimal_places=6, allow_inf_nan=False)
    raw_value: str
    start_date: date | None
    end_date: date
    period_type: Literal["annual", "quarter", "instant"]
    filed: date
    accession: str = Field(pattern=r"^[0-9]{10}-[0-9]{2}-[0-9]{6}$")
    source_url: str
    filing_index_url: str

    @model_validator(mode="after")
    def validate_source_value(self):
        if Decimal(self.raw_value) != self.value or self.source_url != SOURCE_URL:
            raise ValueError("Stored financial value/source failed verification.")
        return self


class Observation(BaseModel):
    model_config = ConfigDict(extra="ignore")
    val: Decimal = Field(max_digits=38, decimal_places=6, allow_inf_nan=False)
    start: date | None = None
    end: date
    accn: str = Field(pattern=r"^[0-9]{10}-[0-9]{2}-[0-9]{6}$")
    fy: int | None = None
    fp: str | None = None
    form: str
    filed: date
    frame: str | None = None

    @field_validator("val", mode="before")
    @classmethod
    def reject_non_numbers(cls, value):
        if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
            raise ValueError("SEC values must be JSON numbers.")
        return Decimal(str(value))

    @model_validator(mode="after")
    def validate_period(self):
        if self.start is not None and self.start > self.end:
            raise ValueError("Fact start is after its end.")
        if self.filed < self.end:
            raise ValueError("Fact period ends after its filing date.")
        return self


class FactQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    metric: Metric
    period_end: date
    period_type: Literal["annual", "quarter", "instant"] = "annual"
    period_start: date | None = None
    as_of: date | None = None
    accession: str | None = Field(default=None, pattern=r"^[0-9]{10}-[0-9]{2}-[0-9]{6}$")

    @model_validator(mode="after")
    def validate_kind(self):
        balance = self.metric in {"assets", "liabilities"}
        if balance != (self.period_type == "instant"):
            raise ValueError(
                "Assets/liabilities are instant facts; income/revenue need a duration."
            )
        if balance and self.period_start is not None:
            raise ValueError("An instant fact cannot have a start date.")
        if self.period_start and self.period_start > self.period_end:
            raise ValueError("Start must be on or before end.")
        return self


def parse_companyfacts(payload: object) -> list[dict]:
    if not isinstance(payload, dict) or normalize_cik(payload.get("cik", "")) != APPLE_CIK:
        raise ValueError("Company Facts must describe Apple (CIK 0000320193).")
    taxonomy = payload.get("facts", {}).get("us-gaap")
    if not isinstance(taxonomy, dict):
        raise ValueError("Missing us-gaap facts.")
    rows = []
    for concept, metric in CONCEPTS.items():
        if concept not in taxonomy:
            continue  # A missing concept is unavailable, never zero.
        units = taxonomy[concept].get("units")
        if not isinstance(units, dict) or not units:
            raise ValueError(f"Missing units for {concept}.")
        for unit, observations in units.items():
            if unit != "USD":
                raise ValueError(f"Unsupported unit {unit!r} for {concept}; this MVP supports USD.")
            for raw in observations:
                observation = Observation.model_validate(raw)
                if observation.form not in {"10-K", "10-Q", "10-K/A", "10-Q/A"}:
                    continue
                if (metric in {"assets", "liabilities"}) != (observation.start is None):
                    raise ValueError(f"Unexpected instant/duration context for {concept}.")
                raw_json = json.dumps(raw, sort_keys=True, separators=(",", ":"))
                identity = f"{APPLE_CIK}|{concept}|{unit}|{raw_json}"
                days = (observation.end - observation.start).days + 1 if observation.start else None
                # Fiscal weeks vary (52/53 weeks); duration matters, not fp alone.
                kind = (
                    "instant"
                    if days is None
                    else "annual"
                    if 350 <= days <= 380
                    else "quarter"
                    if 75 <= days <= 105
                    else "other_duration"
                )
                rows.append(
                    {
                        "id": hashlib.sha256(identity.encode()).hexdigest(),
                        "metric": metric,
                        "concept": concept,
                        "unit": unit,
                        "observation": observation,
                        "raw": raw_json,
                        "raw_value": str(raw["val"]),
                        "period_type": kind,
                    }
                )
    return rows


def companyfacts_snapshot(client: SecClient, *, mode: str = "prefer-cache") -> Snapshot:
    if mode not in {"prefer-cache", "refresh", "offline"}:
        raise ValueError("Invalid cache mode.")
    path = client.cache_dir / f"companyfacts-CIK{APPLE_CIK}.json"
    if path.exists() and mode != "refresh":
        try:
            snapshot = Snapshot.model_validate_json(path.read_text())
            if snapshot.source_url != SOURCE_URL:
                raise ValueError("Incorrect source URL.")
            parse_companyfacts(snapshot.payload)
        except (ValueError, OSError) as exc:
            raise SecError("Invalid Company Facts cache; use --refresh.") from exc
        return snapshot
    if mode == "offline":
        raise SecError("No Company Facts cache. Run facts ingest once online.")
    payload = client.get(SOURCE_URL).json()
    parse_companyfacts(payload)
    snapshot = Snapshot(source_url=SOURCE_URL, retrieved_at=datetime.now(UTC), payload=payload)
    write_snapshot(path, snapshot)
    return snapshot


class FactStore:
    def __init__(self, path: Path | str | None = None, *, read_only=False):
        path = path if path is not None else data_path("finsight.duckdb")
        if str(path) != ":memory:" and not read_only:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = duckdb.connect(str(path), read_only=read_only)
        if not read_only:
            self.db.execute("""
                CREATE TABLE IF NOT EXISTS facts (
                    id VARCHAR PRIMARY KEY, cik VARCHAR NOT NULL, metric VARCHAR NOT NULL,
                    taxonomy VARCHAR NOT NULL, concept VARCHAR NOT NULL, unit VARCHAR NOT NULL,
                    raw_value VARCHAR NOT NULL, value DECIMAL(38,6) NOT NULL,
                    start_date DATE, end_date DATE NOT NULL, period_type VARCHAR NOT NULL,
                    fiscal_year INTEGER, fiscal_period VARCHAR, filed DATE NOT NULL,
                    form VARCHAR NOT NULL, accession VARCHAR NOT NULL, frame VARCHAR,
                    source_url VARCHAR NOT NULL, filing_index_url VARCHAR NOT NULL,
                    retrieved_at TIMESTAMPTZ NOT NULL, snapshot_sha256 VARCHAR NOT NULL,
                    raw_observation JSON NOT NULL
                )
            """)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.db.close()

    def ingest(self, snapshot: Snapshot) -> dict:
        if snapshot.source_url != SOURCE_URL:
            raise ValueError("Unexpected Company Facts source.")
        parsed = parse_companyfacts(snapshot.payload)
        digest = hashlib.sha256(json.dumps(snapshot.payload, sort_keys=True).encode()).hexdigest()
        before = self.db.execute("SELECT count(*) FROM facts").fetchone()[0]
        records = []
        for row in parsed:
            o = row["observation"]
            index_url = (
                f"https://www.sec.gov/Archives/edgar/data/{int(APPLE_CIK)}/"
                f"{o.accn.replace('-', '')}/{o.accn}-index.html"
            )
            records.append(
                (
                    row["id"],
                    APPLE_CIK,
                    row["metric"],
                    "us-gaap",
                    row["concept"],
                    row["unit"],
                    row["raw_value"],
                    o.val,
                    o.start,
                    o.end,
                    row["period_type"],
                    o.fy,
                    o.fp,
                    o.filed,
                    o.form,
                    o.accn,
                    o.frame,
                    snapshot.source_url,
                    index_url,
                    snapshot.retrieved_at,
                    digest,
                    row["raw"],
                )
            )
        self.db.execute("BEGIN TRANSACTION")
        try:
            if records:
                self.db.executemany(
                    "INSERT INTO facts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
                    "ON CONFLICT DO NOTHING",
                    records,
                )
            self.db.execute("COMMIT")
        except Exception:
            self.db.execute("ROLLBACK")
            raise
        total = self.db.execute("SELECT count(*) FROM facts").fetchone()[0]
        return {
            "observations_seen": len(parsed),
            "inserted": total - before,
            "total": total,
            "available_metrics": sorted({r["metric"] for r in parsed}),
        }

    def annual_period_end(self, year: int) -> date:
        """Apple-only fiscal-year resolution by annual period END, not filing fy."""
        rows = self.db.execute(
            "SELECT DISTINCT end_date FROM facts WHERE cik=? AND period_type='annual' "
            "AND metric IN ('revenue','net_income') AND year(end_date)=?",
            [APPLE_CIK, year],
        ).fetchall()
        if len(rows) != 1:
            raise EvidenceError(f"No unique Apple annual period end for fiscal year {year}.")
        return rows[0][0]

    def query(self, query: FactQuery) -> dict:
        # All SQL is authored here. User/LLM input can only supply bound values.
        cursor = self.db.execute(
            """
            SELECT * FROM facts WHERE cik=? AND metric=? AND unit='USD'
            AND end_date=? AND period_type=?
            AND (? IS NULL OR start_date=?) AND (? IS NULL OR filed<=?)
            AND (? IS NULL OR accession=?)
            AND (period_type!='annual' OR form IN ('10-K','10-K/A'))
            ORDER BY filed DESC, accession DESC, concept, id
        """,
            [
                APPLE_CIK,
                query.metric,
                query.period_end,
                query.period_type,
                query.period_start,
                query.period_start,
                query.as_of,
                query.as_of,
                query.accession,
                query.accession,
            ],
        )
        names = [column[0] for column in cursor.description]
        rows = [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]
        if not rows:
            raise EvidenceError(
                "No matching financial observation; do not substitute another period."
            )
        if len({row["start_date"] for row in rows}) != 1:
            raise EvidenceError("Conflicting start dates; specify the exact period_start.")
        newest = [row for row in rows if row["filed"] == rows[0]["filed"]]
        if len({row["value"] for row in newest}) != 1:
            raise EvidenceError("Conflicting values in the latest filing observations.")
        chosen = newest[0]
        chosen["has_revisions"] = len({row["value"] for row in rows}) > 1
        chosen["selection_policy"] = "latest filed observation within the exact requested period"
        chosen.pop("raw_observation")
        try:
            return FinancialFact.model_validate(chosen).model_dump()
        except ValueError as exc:
            raise EvidenceError("Stored financial observation failed output validation.") from exc
