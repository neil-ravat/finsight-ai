import json

import httpx

from finsight.cli import main
from finsight.sec import SecClient


def test_offline_cli_filters_without_hiding_latest_annual(
    tmp_path, submissions_payload, capsys, monkeypatch
):
    SecClient(
        cache_dir=tmp_path,
        user_agent="FinSightAI-Test/0.1 test@example.com",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json=submissions_payload)
        ),
    ).submissions()
    monkeypatch.delenv("SEC_USER_AGENT", raising=False)
    status = main(
        ["--cache-dir", str(tmp_path), "--offline", "--form", "10-Q", "--limit", "1", "--json"]
    )
    output = json.loads(capsys.readouterr().out)
    assert status == 0
    assert output["cache_hit"] is True
    assert len(output["filings"]) == 1
    assert output["filings"][0]["form"] == "10-Q"
    assert output["latest_10k"]["primary_document"] == "annual.htm"


def test_cli_reports_missing_cache(tmp_path, capsys):
    assert main(["--cache-dir", str(tmp_path), "--offline"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "No cached" in captured.err


def test_cli_reports_no_matching_records(tmp_path, submissions_payload, capsys):
    submissions_payload["filings"]["recent"]["form"] = ["8-K"] * 5
    SecClient(
        cache_dir=tmp_path,
        user_agent="FinSightAI-Test/0.1 test@example.com",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json=submissions_payload)
        ),
    ).submissions()
    assert main(["--cache-dir", str(tmp_path), "--offline"]) == 1
    assert "No matching filings" in capsys.readouterr().err
