"""Synthetic configuration/privacy checks. No live provider calls or private .env reads."""

import logging
import runpy
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from finsight import prepare, retrieval, serve
from finsight.api import create_app
from finsight.config import ConfigError, data_path, get_settings, read_env
from finsight.facts import FactStore
from finsight.llamaparse import parse_html
from finsight.research import ResearchService
from finsight.responses import select_quotes
from finsight.sec import SecClient, validate_user_agent


def environment(tmp_path, monkeypatch, body):
    path = tmp_path / "private.env"
    path.write_text(body)
    monkeypatch.setenv("FINSIGHT_ENV_FILE", str(path))
    return path


def test_env_literals_and_process_precedence(tmp_path, monkeypatch):
    path = environment(
        tmp_path,
        monkeypatch,
        '# comment\nSEC_USER_AGENT="Synthetic Project test@example.com"\n'
        'OPENAI_API_KEY="synthetic#literal$(never_execute)" # comment\nFINSIGHT_API_PORT=8100\n',
    )
    assert read_env(path)["OPENAI_API_KEY"] == "synthetic#literal$(never_execute)"
    monkeypatch.setenv("FINSIGHT_API_PORT", "8200")
    settings = get_settings()
    assert settings.api_base_url == "http://127.0.0.1:8200"
    assert validate_user_agent(settings.sec_user_agent.get_secret_value())
    assert "test@example.com" not in repr(settings)
    assert "synthetic#literal" not in settings.model_dump_json()
    assert not settings.llm_configured


@pytest.mark.parametrize(
    "body",
    [
        'OPENAI_API_KEY="synthetic-unclosed',
        "OPENAI_API_KEY=synthetic one two",
        "OPENAI_API_KEY=synthetic\nOPENAI_API_KEY=duplicate",
        "UNKNOWN=synthetic-private-value",
        "FINSIGHT_API_PORT=synthetic-private-value",
        "FINSIGHT_API_HOST=0.0.0.0",
        "FINSIGHT_API_URL=https://public.example.com",
        'FINSIGHT_DATA_DIR=""',
    ],
)
def test_invalid_configuration_never_echoes_value(tmp_path, monkeypatch, body):
    environment(tmp_path, monkeypatch, body)
    with pytest.raises(ConfigError) as error:
        get_settings()
    assert "synthetic" not in str(error.value)


def test_url_credentials_and_public_runtime_directory_rejected(tmp_path, monkeypatch):
    path = environment(
        tmp_path,
        monkeypatch,
        'FINSIGHT_API_URL="http://' + 'user:synthetic-private@localhost:8000"',
    )
    with pytest.raises(ConfigError, match="Invalid environment"):
        get_settings()
    path.write_text('FINSIGHT_DATA_DIR="src"')
    with pytest.raises(ConfigError, match="ignored data"):
        get_settings()


def test_storage_configuration_reaches_duckdb_retrieval_and_sec(tmp_path, monkeypatch):
    storage = tmp_path / "runtime"
    environment(
        tmp_path,
        monkeypatch,
        f'FINSIGHT_DATA_DIR="{storage}"\nSEC_USER_AGENT="Synthetic Project test@example.com"\n',
    )
    monkeypatch.chdir(tmp_path)
    with FactStore() as store:
        assert store.db.execute("SELECT count(*) FROM facts").fetchone() == (0,)
    assert (storage / "finsight.duckdb").is_file()
    service = ResearchService()
    assert service.db_path == storage / "finsight.duckdb"
    assert service.index_dir == storage / "retrieval"
    assert data_path("models") == storage / "models"
    service.index_dir.mkdir()
    (service.index_dir / "chunks.json").write_text("[]")
    (service.index_dir / "index.json").write_text('{"collection":"synthetic"}')
    seen = []
    monkeypatch.setattr(
        retrieval,
        "QdrantClient",
        lambda **kw: (
            seen.append(kw)
            or SimpleNamespace(
                query_points=lambda **kw: SimpleNamespace(points=[]), close=lambda: None
            )
        ),
    )
    embedder = SimpleNamespace(query_embed=lambda text: iter([[0.1, 0.2]]))
    assert (
        retrieval.search_filings(retrieval.SearchRequest(query="supplier"), embedder=embedder) == []
    )
    assert seen == [{"path": str(storage / "qdrant")}]
    clients = []
    monkeypatch.setattr(
        prepare,
        "SecClient",
        lambda **kw: (
            clients.append(kw)
            or SimpleNamespace(submissions=lambda **kw: SimpleNamespace(filings=[]))
        ),
    )
    with pytest.raises(ValueError, match="No annual"):
        prepare.main(["--offline"])
    assert clients[0]["cache_dir"] == storage / "sec"
    assert clients[0]["user_agent"] == "Synthetic Project test@example.com"


def test_sec_identity_loaded_into_request_not_logged(tmp_path, monkeypatch, caplog):
    environment(tmp_path, monkeypatch, 'SEC_USER_AGENT="Synthetic Project test@example.com"')
    settings = get_settings()
    seen = []
    client = SecClient(
        cache_dir=tmp_path,
        user_agent=settings.sec_user_agent.get_secret_value(),
        transport=httpx.MockTransport(lambda req: seen.append(req) or httpx.Response(200)),
    )
    with caplog.at_level(logging.INFO):
        client.get("https://data.sec.gov/submissions/CIK0000320193.json")
    assert seen[0].headers["User-Agent"] == settings.sec_user_agent.get_secret_value()
    assert "test@example.com" not in caplog.text


def test_secrets_redacted_from_logs_tracebacks_and_http(tmp_path, monkeypatch, caplog, service):
    key = "synthetic-provider-private-value"
    environment(
        tmp_path,
        monkeypatch,
        f'OPENAI_API_KEY="{key}"\nSEC_USER_AGENT="Synthetic Project test@example.com"\n',
    )
    settings = get_settings()
    with caplog.at_level(logging.WARNING):
        logging.warning("Contact %s; credential %s", "test@example.com", key)
        try:
            raise RuntimeError(key)
        except RuntimeError:
            logging.exception("Provider failed")
    assert key not in caplog.text and "test@example.com" not in caplog.text
    assert "[redacted]" in caplog.text
    assert all(record.exc_info is None for record in caplog.records)
    client = TestClient(create_app(service))
    for response in (
        client.get("/health"),
        client.post("/ask", json={"question": "Apple revenue in 2025"}),
    ):
        assert (
            key not in response.text
            and settings.sec_user_agent.get_secret_value() not in response.text
        )
    assert not client.get("/health").json()["llm_configured"]


def test_optional_provider_errors_are_sanitized(tmp_path, monkeypatch):
    environment(tmp_path, monkeypatch, 'OPENAI_API_KEY="synthetic-private-key"\n')

    def fail(**kwargs):
        raise RuntimeError("synthetic-private-key")

    with pytest.raises(ValueError, match="provider request failed") as error:
        select_quotes(
            "question",
            [],
            client=SimpleNamespace(responses=SimpleNamespace(parse=fail)),
            model="fixture",
        )
    assert "synthetic-private-key" not in str(error.value)
    monkeypatch.setattr("finsight.llamaparse.package_version", lambda name: "fixture")
    path = tmp_path / "section.html"
    path.write_text("<p>Public synthetic evidence</p>")
    with pytest.raises(ValueError, match="LlamaParse request failed") as error:
        parse_html(
            path, {}, cache_dir=tmp_path, client=SimpleNamespace(files=SimpleNamespace(create=fail))
        )
    assert "synthetic-private-key" not in str(error.value)


def test_missing_stores_do_not_expose_private_paths_in_http(tmp_path):
    private_root = tmp_path / "synthetic-private-config"
    service = ResearchService(
        db_path=private_root / "missing.duckdb", index_dir=private_root / "index"
    )
    client = TestClient(create_app(service))
    for question in ("Apple revenue in 2026", "Apple tariffs in 2026"):
        response = client.post("/ask", json={"question": question})
        assert response.status_code == 200 and response.json()["status"] == "unavailable"
        assert str(private_root) not in response.text
        assert "synthetic-private-config" not in response.text
        assert "verify configuration" in response.json()["answer"]


def test_openai_receives_private_key_only_as_client_configuration(tmp_path, monkeypatch):
    environment(
        tmp_path,
        monkeypatch,
        'OPENAI_API_KEY="synthetic-provider-key"\nFINSIGHT_LLM_MODEL="fixture-model"',
    )
    seen = []

    def client(**kwargs):
        seen.append(kwargs)
        return SimpleNamespace(
            responses=SimpleNamespace(
                parse=lambda **kw: SimpleNamespace(status="completed", output_parsed={"quotes": []})
            )
        )

    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=client))
    assert select_quotes("Question", []) == []
    assert seen[0]["api_key"] == "synthetic-provider-key"


def test_llamaparse_receives_credential_not_cache_hash(tmp_path, monkeypatch):
    environment(tmp_path, monkeypatch, 'LLAMA_CLOUD_API_KEY="synthetic-parser-key"')
    monkeypatch.setattr("finsight.llamaparse.package_version", lambda name: "fixture")
    seen = []
    payload = {"markdown": {"pages": [{"markdown": "Synthetic public evidence"}]}}

    def client(**kwargs):
        seen.append(kwargs)
        return SimpleNamespace(
            files=SimpleNamespace(create=lambda **kw: SimpleNamespace(id="fixture-file")),
            parsing=SimpleNamespace(
                parse=lambda **kw: SimpleNamespace(model_dump=lambda **kw: payload)
            ),
        )

    monkeypatch.setitem(sys.modules, "llama_cloud", SimpleNamespace(LlamaCloud=client))
    path = tmp_path / "section.html"
    path.write_text("<p>Synthetic public evidence</p>")
    output = parse_html(path, {}, cache_dir=tmp_path / "cache")
    assert seen == [{"api_key": "synthetic-parser-key"}]
    assert output["response"] == payload
    assert "synthetic-parser-key" not in str(output)
    assert "synthetic-parser-key" not in next((tmp_path / "cache").glob("*.json")).read_text()


def test_launchers_use_env_ports_and_keep_secrets_out_of_arguments(tmp_path, monkeypatch):
    environment(
        tmp_path,
        monkeypatch,
        "FINSIGHT_API_PORT=8100\nFINSIGHT_STREAMLIT_PORT=8502\n"
        'OPENAI_API_KEY="synthetic-provider-key"',
    )
    api, ui = [], []
    monkeypatch.setattr("uvicorn.run", lambda *args, **kw: api.append(kw))
    monkeypatch.setattr(serve.subprocess, "call", lambda command, **kw: ui.append(command) or 0)
    assert serve.main(["api"]) == serve.main(["ui"]) == 0
    assert api[0]["port"] == 8100 and api[0]["workers"] == 1 and api[0]["access_log"] is False
    assert "8502" in ui[0] and "synthetic-provider-key" not in " ".join(ui[0])


def test_security_scanner_reports_kinds_without_secret_contents():
    module = runpy.run_path(str(Path(__file__).parents[1] / "scripts/audit_security.py"))
    key = b"sk-" + b"a" * 32
    scan = module["scan_content"]
    result = scan(key + b" test@example.com", {"configured_contact": [b"test@example.com"]})
    assert result == ["configured_contact", "provider_key_pattern"]
    assert "test@example.com" not in str(result) and key.decode() not in str(result)
    assert scan(b'OPENAI_API_KEY=""', {}) == []
    assert scan(b'OPENAI_API_KEY="{key}"', {}) == []
    assert scan(b"llx-" + b"a" * 32, {}) == ["provider_key_pattern"]
