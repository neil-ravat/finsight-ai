"""Optional current LlamaCloud v2 adapter. Live output must be separately verified."""

import hashlib
import json
from importlib.metadata import version as package_version
from pathlib import Path

from finsight.config import get_settings


def parse_html(path: Path, source: dict, *, cache_dir: Path, version="latest", client=None):
    """Cache by bytes/config/SDK; retain complete response and original source identity."""
    api_key = get_settings().llama_cloud_api_key.get_secret_value()
    if client is None and not api_key:
        raise ValueError("LLAMA_CLOUD_API_KEY is missing; use the documented local extractor.")
    try:
        sdk = package_version("llama-cloud")
    except Exception as exc:
        raise ValueError("Install the optional SDK with: uv sync --extra parse") from exc
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    settings = {"tier": "agentic", "version": version, "expand": ["markdown", "items"]}
    key = hashlib.sha256(
        json.dumps([digest, settings, sdk, source], sort_keys=True).encode()
    ).hexdigest()
    cache_path = cache_dir / f"{key}.json"
    if cache_path.exists():
        return json.loads(cache_path.read_text())
    if client is None:
        from llama_cloud import LlamaCloud

        client = LlamaCloud(api_key=api_key)
    try:
        uploaded = client.files.create(file=str(path), purpose="parse")
        result = client.parsing.parse(file_id=uploaded.id, **settings, timeout=120)
    except Exception:
        raise ValueError(
            "LlamaParse request failed; check provider configuration/service."
        ) from None
    payload = result.model_dump(mode="json")
    pages = (payload.get("markdown") or {}).get("pages", [])
    if not pages or not any(page.get("markdown", "").strip() for page in pages):
        raise ValueError("LlamaParse returned no usable Markdown; not cached.")
    output = {
        "source": source,
        "input_sha256": digest,
        "sdk_version": sdk,
        "settings": settings,
        "response": payload,
        "validation_status": "unverified; compare text and tables with the original filing",
    }
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(output, indent=2) + "\n")
    return output
