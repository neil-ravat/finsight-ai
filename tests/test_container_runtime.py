"""Synthetic tests for container boundaries; live Compose checks are separate evidence."""

import json
from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from finsight.config import ConfigError, Settings, get_settings
from finsight.lifecycle import storage_lock
from finsight.vector_store import open_qdrant


@pytest.mark.parametrize("host", ["0.0.0.0"])
def test_native_listener_stays_private(host):
    with pytest.raises(ValidationError):
        Settings(api_host=host)
    assert Settings(mode="container", api_host=host).api_host == host


@pytest.mark.parametrize(
    "url",
    [
        "http://api:8000/path",
        "http://api:8000?secret=x",
        "http://" + "fixture:synthetic-pass@api:8000",
        "http://public.example.com",
        "http://api:0",
        "https://api:8000",
    ],
)
def test_container_api_url_is_bounded(url):
    with pytest.raises(ValidationError):
        Settings(mode="container", api_url=url)


def test_container_service_dns_is_explicit():
    assert Settings(mode="container", api_url="http://api:8000").api_base_url == "http://api:8000"
    with pytest.raises(ValidationError):
        Settings(api_url="http://api:8000")


def test_server_credentials_required():
    with pytest.raises(ValidationError):
        Settings(mode="container", qdrant_url="http://qdrant:6333")


def test_secret_file_loading_and_missing_file(tmp_path, monkeypatch):
    path = tmp_path / "key"
    path.write_text("synthetic-vector-key\n")
    monkeypatch.setenv("FINSIGHT_MODE", "container")
    monkeypatch.setenv("FINSIGHT_QDRANT_URL", "http://qdrant:6333")
    monkeypatch.setenv("FINSIGHT_QDRANT_API_KEY_FILE", str(path))
    assert get_settings().qdrant_api_key.get_secret_value() == "synthetic-vector-key"
    assert "synthetic-vector-key" not in get_settings().model_dump_json()
    monkeypatch.setenv("FINSIGHT_QDRANT_API_KEY", "synthetic-duplicate")
    with pytest.raises(ConfigError):
        get_settings()
    monkeypatch.delenv("FINSIGHT_QDRANT_API_KEY")
    path.unlink()
    with pytest.raises(ConfigError) as error:
        get_settings()
    assert str(path) not in str(error.value)


def test_factory_server_auth_and_no_silent_local_fallback(monkeypatch):
    monkeypatch.setenv("FINSIGHT_MODE", "container")
    with pytest.raises(ConfigError):
        with open_qdrant():
            pass
    monkeypatch.setenv("FINSIGHT_QDRANT_URL", "http://qdrant:6333")
    monkeypatch.setenv("FINSIGHT_QDRANT_API_KEY", "synthetic-vector-key")
    calls = []
    closed = []

    def client(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(close=lambda: closed.append(True))

    with open_qdrant(client_type=client):
        pass
    assert calls[0] == {
        "url": "http://qdrant:6333",
        "api_key": "synthetic-vector-key",
        "timeout": 5,
    }
    assert closed == [True]


def test_writer_cannot_overlap_serving_lock(tmp_path, monkeypatch):
    monkeypatch.setenv("FINSIGHT_DATA_DIR", str(tmp_path))
    with storage_lock(writer=True):
        with pytest.raises(RuntimeError, match="Storage is in use"):
            with storage_lock():
                pass
    with storage_lock():
        with pytest.raises(RuntimeError, match="Storage is in use"):
            with storage_lock(writer=True):
                pass
    with storage_lock(writer=True):
        pass


def test_missing_data_is_not_ready(tmp_path, monkeypatch):
    from finsight.api import create_app
    from finsight.research import ResearchService

    monkeypatch.setenv("FINSIGHT_DATA_DIR", str(tmp_path))
    api = TestClient(create_app(ResearchService()))
    assert api.get("/health").status_code == 200
    response = api.get("/ready")
    assert response.status_code == 503
    assert response.json()["status"] == "unavailable"
    assert not any(response.json()["capabilities"].values())
    assert str(tmp_path) not in response.text


def test_vector_outage_reports_degraded_but_keeps_keyword(service, tmp_path, monkeypatch):
    import hashlib

    from finsight.readiness import readiness
    from finsight.retrieval import CHUNK_VERSION, MODEL_NAME

    chunks = [{"text": "Synthetic evidence", "id": "fixture"}]
    signature = hashlib.sha256(
        json.dumps([MODEL_NAME, CHUNK_VERSION, chunks], sort_keys=True).encode()
    ).hexdigest()
    (tmp_path / "chunks.json").write_text(json.dumps(chunks))
    (tmp_path / "index.json").write_text(
        json.dumps(
            {
                "signature": signature,
                "collection": "filings_" + signature[:16],
                "chunks": 1,
                "dimensions": 384,
            }
        )
    )

    @contextmanager
    def unavailable():
        raise RuntimeError("synthetic-private-error")
        yield

    monkeypatch.setattr("finsight.readiness.open_qdrant", unavailable)
    result = readiness(service.db_path, tmp_path)
    assert result["status"] == "degraded"
    assert result["capabilities"] == {"financial": True, "keyword": True, "semantic": False}
    assert "synthetic-private-error" not in json.dumps(result)


def test_failed_preparation_revokes_old_generation(tmp_path, monkeypatch):
    from finsight.lifecycle import prepare_verified

    monkeypatch.setenv("FINSIGHT_DATA_DIR", str(tmp_path))
    marker = tmp_path / "generation.json"
    marker.write_text("{}")

    def fail(args):
        raise RuntimeError("synthetic interrupted preparation")

    monkeypatch.setattr("finsight.prepare.prepare_data", fail)
    with pytest.raises(RuntimeError, match="interrupted"):
        prepare_verified()
    assert not marker.exists()


def test_backup_restore_uses_empty_destination_and_invalidates_readiness(tmp_path, monkeypatch):
    from finsight.backup import INCLUDE, backup, restore
    from finsight.readiness import file_hash

    source, target = tmp_path / "source", tmp_path / "target"
    source.mkdir()
    for name in INCLUDE:
        if name not in {"finsight.duckdb", "generation.json"}:
            (source / name).mkdir()
    (source / "finsight.duckdb").write_bytes(b"synthetic backup bytes, not SEC data")
    (source / "generation.json").write_text(
        json.dumps(
            {
                "files": {"finsight.duckdb": file_hash(source / "finsight.duckdb")},
            }
        )
    )
    archive = tmp_path / "backup.tar.gz"
    monkeypatch.setenv("FINSIGHT_DATA_DIR", str(source))
    backup(archive)
    with pytest.raises(ValueError, match="empty"):
        restore(archive)
    monkeypatch.setenv("FINSIGHT_DATA_DIR", str(target))
    restore(archive)
    assert (target / "finsight.duckdb").read_bytes() == (source / "finsight.duckdb").read_bytes()
    assert not (target / "generation.json").exists()


def test_corrupt_generation_cannot_be_backed_up(tmp_path, monkeypatch):
    from finsight.backup import backup

    monkeypatch.setenv("FINSIGHT_DATA_DIR", str(tmp_path))
    (tmp_path / "finsight.duckdb").write_bytes(b"synthetic")
    (tmp_path / "generation.json").write_text(
        json.dumps(
            {
                "files": {"finsight.duckdb": "wrong-checksum"},
            }
        )
    )
    with pytest.raises(ValueError, match="checksum"):
        backup(tmp_path / "should-not-exist.tar.gz")
    assert not (tmp_path / "should-not-exist.tar.gz").exists()


def test_semantic_failure_does_not_claim_an_answer(service):
    from finsight.api import create_app

    def offline(request, backend):
        raise RuntimeError("synthetic-private-vector-error")

    service.search = offline
    client = TestClient(create_app(service))
    response = client.post(
        "/ask", json={"question": "How can tariffs harm Apple?", "backend": "semantic"}
    )
    assert response.json()["status"] == "unavailable"
    assert not response.json()["sources"]
    assert "synthetic-private-vector-error" not in response.text
    assert (
        client.post("/search", json={"query": "tariffs", "backend": "semantic"}).status_code == 503
    )
