"""Read SEC submissions with explicit identity, pacing, and a local snapshot cache."""

import os
import re
import tempfile
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import httpx
from pydantic import AwareDatetime, BaseModel, ConfigDict

from finsight.models import Filing, normalize_cik, parse_recent_filings

APPLE_CIK = "0000320193"


class SecError(RuntimeError):
    """A failed request or an unusable source/cache, safe to show to the user."""


class Snapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    source_url: str
    retrieved_at: AwareDatetime
    # Preserve the entire SEC JSON object, including fields not yet used by FinSight.
    payload: dict[str, Any]


@dataclass(frozen=True)
class SubmissionsResult:
    snapshot: Snapshot
    filings: list[Filing]
    cache_path: Path
    cache_hit: bool


def validate_user_agent(value: str | None) -> str:
    agent = (value or "").strip()
    if (
        not re.fullmatch(r"[\x20-\x7e]+", agent)
        or not re.search(r"\S+@\S+\.\S+", agent)
        or len(agent.split()) < 2
    ):
        raise SecError("Set SEC_USER_AGENT to your project/name and a real contact email.")
    return agent


def write_snapshot(path: Path, snapshot: Snapshot) -> None:
    """Replace one complete cache envelope atomically, avoiding partial JSON files."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as handle:
            temporary_path = Path(handle.name)
            handle.write(snapshot.model_dump_json(indent=2))
            handle.write("\n")
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


class SecClient:
    """Serial client. Share one instance; do not run parallel SEC download workers."""

    def __init__(
        self,
        *,
        cache_dir: Path,
        user_agent: str | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.cache_dir = Path(cache_dir)
        self.user_agent = user_agent
        self.transport = transport
        self._last_request_at: float | None = None

    def submissions(
        self,
        cik: str | int = APPLE_CIK,
        *,
        mode: Literal["prefer-cache", "refresh", "offline"] = "prefer-cache",
    ) -> SubmissionsResult:
        cik = normalize_cik(cik)
        if mode not in ("prefer-cache", "refresh", "offline"):
            raise ValueError("Unknown cache mode.")
        source_url = f"https://data.sec.gov/submissions/CIK{cik}.json"
        cache_path = self.cache_dir / f"CIK{cik}.json"

        if mode != "refresh" and cache_path.exists():
            try:
                snapshot = Snapshot.model_validate_json(cache_path.read_text(encoding="utf-8"))
                if snapshot.source_url != source_url:
                    raise ValueError("Cached source URL does not match the requested company.")
                filings = parse_recent_filings(snapshot.payload, expected_cik=cik)
            except (OSError, ValueError) as exc:
                raise SecError(
                    "Cached metadata is invalid. Run with --refresh to replace it."
                ) from exc
            return SubmissionsResult(snapshot, filings, cache_path, cache_hit=True)

        if mode == "offline":
            raise SecError("No cached submissions are available. Fetch once without --offline.")

        response = self.get(source_url)

        try:
            payload = response.json()
            filings = parse_recent_filings(payload, expected_cik=cik)
            snapshot = Snapshot(
                source_url=source_url, retrieved_at=datetime.now(UTC), payload=payload
            )
        except ValueError as exc:
            raise SecError("SEC returned invalid submissions metadata; it was not cached.") from exc

        try:
            write_snapshot(cache_path, snapshot)
        except OSError as exc:
            raise SecError(f"Could not write submissions cache to {cache_path}.") from exc
        return SubmissionsResult(snapshot, filings, cache_path, cache_hit=False)

    def get(self, url: str, *, accept: str = "application/json") -> httpx.Response:
        """Paced SEC-only HTTP access shared by metadata, facts, and documents."""
        from urllib.parse import urlsplit

        parsed = urlsplit(url)
        if parsed.scheme != "https" or parsed.netloc not in {"data.sec.gov", "www.sec.gov"}:
            raise SecError("Only official HTTPS SEC sources are allowed.")
        user_agent = validate_user_agent(self.user_agent)
        headers = {"User-Agent": user_agent, "Accept": accept}
        try:
            with httpx.Client(
                headers=headers,
                timeout=httpx.Timeout(30.0),
                transport=self.transport,
                follow_redirects=False,
            ) as client:
                # One request/second within this serial client, including failed attempts.
                if self._last_request_at is not None:
                    time.sleep(max(0.0, 1.0 - (time.monotonic() - self._last_request_at)))
                self._last_request_at = time.monotonic()
                response = client.get(url)
                response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            if code == 403:
                message = (
                    "SEC denied access (HTTP 403). Check SEC_USER_AGENT and wait before retrying."
                )
            elif code == 429:
                retry_after = exc.response.headers.get("Retry-After", "not supplied")
                message = f"SEC rate limit (HTTP 429). Stop and wait. Retry-After: {retry_after}."
            else:
                message = f"SEC returned HTTP {code}; no response was cached."
            raise SecError(message) from exc
        except httpx.RequestError as exc:
            raise SecError(
                f"SEC request failed ({type(exc).__name__}). Check the connection and retry later."
            ) from exc

        return response
