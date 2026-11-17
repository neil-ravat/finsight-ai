import json

import httpx
import pytest

from finsight.sec import SecClient, SecError

TEST_AGENT = "FinSightAI-Test/0.1 test@example.com"


def forbidden_network(request):
    pytest.fail("An offline or cached operation attempted a network request.")


def test_fetch_preserves_payload_provenance_and_uses_cache(tmp_path, submissions_payload):
    requests = []

    def respond(request):
        requests.append(request)
        assert request.headers["User-Agent"] == TEST_AGENT
        assert str(request.url) == "https://data.sec.gov/submissions/CIK0000320193.json"
        assert request.extensions["timeout"]["read"] == 30.0
        return httpx.Response(200, json=submissions_payload)

    client = SecClient(
        cache_dir=tmp_path, user_agent=TEST_AGENT, transport=httpx.MockTransport(respond)
    )
    result = client.submissions()
    assert result.cache_hit is False
    assert len(requests) == 1
    assert result.snapshot.payload == submissions_payload
    assert result.snapshot.retrieved_at.utcoffset().total_seconds() == 0
    assert json.loads(result.cache_path.read_text())["payload"] == submissions_payload

    # A fresh client needs neither identity nor network access to read the snapshot.
    offline = SecClient(cache_dir=tmp_path, transport=httpx.MockTransport(forbidden_network))
    for mode in ("offline", "prefer-cache"):
        cached = offline.submissions(mode=mode)
        assert cached.cache_hit is True
        assert cached.snapshot == result.snapshot
        assert cached.filings == result.filings


def test_offline_missing_cache_never_uses_network(tmp_path):
    client = SecClient(cache_dir=tmp_path, transport=httpx.MockTransport(forbidden_network))
    with pytest.raises(SecError, match="No cached"):
        client.submissions(mode="offline")


@pytest.mark.parametrize("agent", [None, "", "anonymous", "name email@example.com\nInjected: yes"])
def test_missing_or_invalid_identity_fails_before_network(tmp_path, agent):
    client = SecClient(
        cache_dir=tmp_path, user_agent=agent, transport=httpx.MockTransport(forbidden_network)
    )
    with pytest.raises(SecError, match="SEC_USER_AGENT"):
        client.submissions()


@pytest.mark.parametrize("status", [301, 403, 429, 500])
def test_http_errors_are_not_retried_or_cached(tmp_path, status):
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(status, headers={"Retry-After": "60"}, text="not filing data")

    client = SecClient(
        cache_dir=tmp_path, user_agent=TEST_AGENT, transport=httpx.MockTransport(respond)
    )
    with pytest.raises(SecError, match=str(status)):
        client.submissions()
    assert len(calls) == 1
    assert not list(tmp_path.iterdir())


def test_timeout_has_clear_error_and_no_cache(tmp_path):
    def timeout(request):
        raise httpx.ReadTimeout("test timeout", request=request)

    client = SecClient(
        cache_dir=tmp_path, user_agent=TEST_AGENT, transport=httpx.MockTransport(timeout)
    )
    with pytest.raises(SecError, match="ReadTimeout"):
        client.submissions()
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("body", ["not JSON", "{}", "[]"])
def test_invalid_success_response_is_not_cached(tmp_path, body):
    client = SecClient(
        cache_dir=tmp_path,
        user_agent=TEST_AGENT,
        transport=httpx.MockTransport(lambda request: httpx.Response(200, text=body)),
    )
    with pytest.raises(SecError, match="invalid submissions"):
        client.submissions()
    assert not list(tmp_path.iterdir())


def test_failed_refresh_preserves_previous_snapshot(tmp_path, submissions_payload):
    responses = [httpx.Response(200, json=submissions_payload), httpx.Response(500)]
    transport = httpx.MockTransport(lambda request: responses.pop(0))
    client = SecClient(cache_dir=tmp_path, user_agent=TEST_AGENT, transport=transport)
    first = client.submissions()
    original_bytes = first.cache_path.read_bytes()
    # Separate instance makes the test independent of pacing; pacing is tested below.
    refresher = SecClient(cache_dir=tmp_path, user_agent=TEST_AGENT, transport=transport)
    with pytest.raises(SecError, match="500"):
        refresher.submissions(mode="refresh")
    assert first.cache_path.read_bytes() == original_bytes


def test_corrupt_cache_fails_explicitly_without_network(tmp_path):
    (tmp_path / "CIK0000320193.json").write_text("incomplete")
    client = SecClient(cache_dir=tmp_path, transport=httpx.MockTransport(forbidden_network))
    with pytest.raises(SecError, match="--refresh"):
        client.submissions()


def test_cache_source_must_match_requested_company(tmp_path, submissions_payload):
    client = SecClient(
        cache_dir=tmp_path,
        user_agent=TEST_AGENT,
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json=submissions_payload)
        ),
    )
    result = client.submissions()
    envelope = json.loads(result.cache_path.read_text())
    envelope["source_url"] = "https://example.com/untrusted.json"
    result.cache_path.write_text(json.dumps(envelope))
    with pytest.raises(SecError, match="Cached metadata is invalid"):
        client.submissions(mode="offline")


def test_consecutive_requests_are_paced(tmp_path, submissions_payload, monkeypatch):
    sleeps = []
    monkeypatch.setattr("finsight.sec.time.monotonic", lambda: 10.0)
    monkeypatch.setattr("finsight.sec.time.sleep", sleeps.append)
    client = SecClient(
        cache_dir=tmp_path,
        user_agent=TEST_AGENT,
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json=submissions_payload)
        ),
    )
    client.submissions()
    client.submissions(mode="refresh")
    assert sleeps == [1.0]
