"""Typed filing metadata; every document URL points back to SEC EDGAR."""

import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator, model_validator

Form = Literal["10-K", "10-Q"]


def normalize_cik(value: str | int) -> str:
    """The submissions API requires a ten-digit, zero-padded CIK."""
    text = str(value).strip()
    if not re.fullmatch(r"[0-9]{1,10}", text) or int(text) == 0:
        raise ValueError("CIK must contain 1–10 digits and be greater than zero.")
    return text.zfill(10)


class Filing(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    cik: str = Field(pattern=r"^[0-9]{10}$")
    company_name: str = Field(min_length=1)
    tickers: list[str]
    form: Form
    accession_number: str = Field(pattern=r"^[0-9]{10}-[0-9]{2}-[0-9]{6}$")
    filing_date: date
    # SEC reportDate is a period END, not a start date or a fiscal-year label.
    report_date: date | None
    primary_document: str

    @field_validator("primary_document")
    @classmethod
    def validate_document_name(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", value) or value in {".", ".."}:
            raise ValueError("primaryDocument must be a plain SEC document filename.")
        return value

    @computed_field
    @property
    def filing_url(self) -> str:
        directory = self.accession_number.replace("-", "")
        return (
            f"https://www.sec.gov/Archives/edgar/data/{int(self.cik)}/"
            f"{directory}/{self.primary_document}"
        )

    @computed_field
    @property
    def filing_index_url(self) -> str:
        directory = self.accession_number.replace("-", "")
        return (
            f"https://www.sec.gov/Archives/edgar/data/{int(self.cik)}/"
            f"{directory}/{self.accession_number}-index.html"
        )


class RecentFilings(BaseModel):
    """Validate SEC's columnar arrays before converting positions into records."""

    form: list[str]
    accession_number: list[str] = Field(alias="accessionNumber")
    filing_date: list[str] = Field(alias="filingDate")
    report_date: list[str] = Field(alias="reportDate")
    primary_document: list[str] = Field(alias="primaryDocument")

    @model_validator(mode="after")
    def check_column_lengths(self) -> "RecentFilings":
        lengths = {len(getattr(self, name)) for name in type(self).model_fields}
        if len(lengths) != 1:
            raise ValueError("SEC recent filing columns have different lengths.")
        return self


class FilingHistory(BaseModel):
    recent: RecentFilings
    # Older history is deliberately not downloaded during milestone 1.
    files: list[dict] = Field(default_factory=list)


class Submissions(BaseModel):
    cik: int = Field(gt=0, le=9_999_999_999)
    name: str = Field(min_length=1)
    tickers: list[str] = Field(default_factory=list)
    filings: FilingHistory


def parse_recent_filings(payload: object, *, expected_cik: str | int) -> list[Filing]:
    submissions = Submissions.model_validate(payload)
    cik = normalize_cik(submissions.cik)
    if cik != normalize_cik(expected_cik):
        raise ValueError("The SEC response CIK does not match the requested company.")

    recent = submissions.filings.recent
    filings = []
    for index, form in enumerate(recent.form):
        # Exact matching excludes 10-K/A and 10-Q/A amendments.
        if form not in ("10-K", "10-Q"):
            continue
        filings.append(
            Filing(
                cik=cik,
                company_name=submissions.name,
                tickers=submissions.tickers,
                form=form,
                accession_number=recent.accession_number[index],
                filing_date=recent.filing_date[index],
                report_date=recent.report_date[index] or None,
                primary_document=recent.primary_document[index],
            )
        )
    return sorted(filings, key=lambda item: (item.filing_date, item.accession_number), reverse=True)


def select_filings(
    filings: list[Filing], *, form: Form | None = None, limit: int = 5
) -> list[Filing]:
    if limit < 1:
        raise ValueError("The filing limit must be at least 1.")
    if form not in (None, "10-K", "10-Q"):
        raise ValueError("Only 10-K and 10-Q forms are supported.")
    matching = [filing for filing in filings if form is None or filing.form == form]
    return sorted(
        matching, key=lambda item: (item.filing_date, item.accession_number), reverse=True
    )[:limit]
