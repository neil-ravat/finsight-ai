"""Synthetic unit-test data only. Real SEC responses live in ignored data/sec/."""

from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from finsight.config import ENV_FIELDS
from finsight.facts import SOURCE_URL, FactStore
from finsight.research import ResearchService
from finsight.sec import Snapshot


def pytest_configure(config):
    # API modules construct their app during collection, before autouse fixtures.
    config._private_env_directory = TemporaryDirectory(prefix="finsight-test-config-")
    config._private_env_file = Path(config._private_env_directory.name) / "test.env"
    config._private_env_file.write_text("")
    config._private_env_patch = pytest.MonkeyPatch()
    config._private_env_patch.setenv("FINSIGHT_ENV_FILE", str(config._private_env_file))
    for key in ENV_FIELDS:
        config._private_env_patch.delenv(key, raising=False)


def pytest_unconfigure(config):
    config._private_env_patch.undo()
    config._private_env_directory.cleanup()


@pytest.fixture(autouse=True)
def private_configuration_isolation(request, monkeypatch):
    """Never use developer credentials or private storage overrides in unit tests."""
    monkeypatch.setenv("FINSIGHT_ENV_FILE", str(request.config._private_env_file))
    for key in ENV_FIELDS:
        monkeypatch.delenv(key, raising=False)


@pytest.fixture
def submissions_payload():
    # Intentionally out of order, with an amendment and an unrelated form.
    return {
        "cik": 320193,
        "name": "Synthetic Example Inc. (test fixture)",
        "tickers": ["TEST"],
        "unusedField": {"preserve": True},
        "filings": {
            "recent": {
                "form": ["10-K/A", "10-Q", "10-K", "8-K", "10-Q"],
                "accessionNumber": [
                    "0000320193-26-000005",
                    "0000320193-26-000004",
                    "0000320193-25-000003",
                    "0000320193-26-000006",
                    "0000320193-26-000002",
                ],
                "filingDate": [
                    "2026-05-01",
                    "2026-04-30",
                    "2025-10-31",
                    "2026-06-01",
                    "2026-01-30",
                ],
                "reportDate": ["2025-09-27", "2026-03-28", "2025-09-27", "", "2025-12-27"],
                "primaryDocument": [
                    "amended.htm",
                    "quarter-two.htm",
                    "annual.htm",
                    "event.htm",
                    "quarter-one.htm",
                ],
                "isXBRL": [1, 1, 1, 0, 1],
            },
            "files": [{"name": "synthetic-older-history.json"}],
        },
    }


@pytest.fixture
def service(tmp_path):
    facts = {}
    for concept, values in {
        "RevenueFromContractWithCustomerExcludingAssessedTax": [100, 125],
        "NetIncomeLoss": [20, 25],
        "Assets": [200, 250],
        "Liabilities": [80, 100],
    }.items():
        observations = []
        for year, value in zip([2024, 2025], values, strict=True):
            row = {
                "val": value,
                "end": f"{year}-09-27",
                "fy": year,
                "fp": "FY",
                "form": "10-K",
                "accn": f"0000320193-{str(year)[2:]}-000079",
                "filed": f"{year}-10-31",
            }
            if concept not in {"Assets", "Liabilities"}:
                row["start"] = f"{year - 1}-09-28"
            observations.append(row)
        facts[concept] = {"units": {"USD": observations}}
    path = tmp_path / "facts.duckdb"
    with FactStore(path) as store:
        store.ingest(
            Snapshot(
                source_url=SOURCE_URL,
                retrieved_at=datetime.now(UTC),
                payload={"cik": 320193, "facts": {"us-gaap": facts}},
            )
        )
    return ResearchService(db_path=path, search=lambda request, backend: [])
