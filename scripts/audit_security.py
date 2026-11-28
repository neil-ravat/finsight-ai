"""Read-only local Git audit. Reports locations/counts, never matching secret values."""

import argparse
import json
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from finsight.config import PROJECT_ROOT, get_settings, redact

KEY_PATTERNS = {
    "provider_key_pattern": rb"\b(?:sk-(?:proj-)?|llx-)[A-Za-z0-9_-]{20,}",
    "github_token_pattern": rb"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})",
    "aws_access_key_pattern": rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
    "private_key_pattern": rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    "credential_in_url": rb"https?://[^\s/:]+:[^\s/@]+@",
}
PRIVATE_PATHS = re.compile(rb"/(?:Users|home)/[^/\s]+/")
PRIVATE_FILES = re.compile(
    r"(^|/)(\.env(?:\..*)?|secrets[^/]*\.toml|credentials[^/]*\.json)$"
    r"|\.(?:pem|key|p12|pfx|duckdb|sqlite3?|onnx|safetensors)(?:\.wal)?$"
    r"|^(?:data|\.venv)/"
)
EXCLUSION_PROBES = [
    ".env",
    ".env.production",
    ".env.backup",
    "local.env",
    ".envrc",
    ".streamlit/secrets.toml",
    ".streamlit/secrets.production.toml",
    ".streamlit/config.local.toml",
    "secrets/provider.json",
    "credentials/service.json",
    "private.key",
    "private.pem",
    "data/sec/response.json",
    "data/finsight.duckdb",
    "data/qdrant/storage.sqlite",
    "data/models/model.onnx",
    ".venv/pyvenv.cfg",
    "logs/server.log",
]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=PROJECT_ROOT)


def scan_content(content, private_values):
    findings = set()
    for kind, values in private_values.items():
        if any(value and value.lower() in content.lower() for value in values):
            findings.add(kind)
    findings.update(kind for kind, pattern in KEY_PATTERNS.items() if re.search(pattern, content))
    if PRIVATE_PATHS.search(content):
        findings.add("workstation_path")
    # Review static credential assignments; explicit synthetic placeholders are not credentials.
    for match in re.finditer(
        rb"""(?i)(?:api[_-]?key|password|access[_-]?token|client[_-]?secret)\s*[=:]\s*["']([^"'\r\n]+)["']""",
        content,
    ):
        value = match[1]
        if not re.match(
            rb"(?i)(?:test|fixture|synthetic|dummy|example|your[-_]|<|\$|\{[a-z_]\w*\})", value
        ):
            findings.add("credential_literal_for_review")
    return sorted(findings)


def audit():
    settings = get_settings()
    identity = settings.sec_user_agent.get_secret_value()
    private_values = {
        "configured_sec_identity": [identity.encode()] if identity else [],
        "configured_contact": [v.encode() for v in re.findall(r"\S+@\S+\.\S+", identity)],
        "configured_provider_key": [
            value.encode()
            for value in (
                settings.openai_api_key.get_secret_value(),
                settings.llama_cloud_api_key.get_secret_value(),
                settings.qdrant_api_key.get_secret_value(),
            )
            if value
        ],
    }
    findings = []

    def inspect(content, location):
        for kind in scan_content(content, private_values):
            findings.append({**location, "kind": kind})

    paths = git("ls-files", "--cached", "--others", "--exclude-standard", "-z").split(b"\0")
    current_count = 0
    for raw in paths:
        if not raw:
            continue
        path = raw.decode()
        target = PROJECT_ROOT / path
        if target.is_file():
            current_count += 1
            inspect(target.read_bytes(), {"scope": "working_tree", "path": redact(path)})
        if path != ".env.example" and PRIVATE_FILES.search(path):
            findings.append({"scope": "working_tree", "path": redact(path), "kind": "private_path"})

    indexed = git("ls-files", "--stage", "-z").split(b"\0")
    for raw in indexed:
        if not raw:
            continue
        header, path = raw.decode().split("\t", 1)
        inspect(
            git("cat-file", "blob", header.split()[1]), {"scope": "index", "path": redact(path)}
        )

    names = {}
    for row in git("rev-list", "--objects", "--all", "--reflog").decode().splitlines():
        oid, _, path = row.partition(" ")
        if path:
            names[oid] = path
            if path != ".env.example" and PRIVATE_FILES.search(path):
                findings.append(
                    {
                        "scope": "history",
                        "object": oid,
                        "path": redact(path),
                        "kind": "private_path",
                    }
                )

    counts = {"blob": 0, "commit": 0, "tag": 0}
    # Include dangling local objects as well as reachable history; do not fetch remote data.
    objects = git("cat-file", "--batch-all-objects", "--batch-check=%(objectname) %(objecttype)")
    for row in objects.decode().splitlines():
        oid, kind = row.split()
        if kind not in counts:
            continue
        counts[kind] += 1
        location = {"scope": "history", "object": oid, "object_type": kind}
        if oid in names:
            location["path"] = redact(names[oid])
        inspect(git("cat-file", kind, oid), location)

    ignored = (
        subprocess.run(
            ["git", "check-ignore", "--stdin", "-z"],
            cwd=PROJECT_ROOT,
            input="\0".join(EXCLUSION_PROBES).encode() + b"\0",
            capture_output=True,
            check=False,
        )
        .stdout.decode()
        .split("\0")
    )
    exclusions = {path: path in ignored for path in EXCLUSION_PROBES}
    staged = git("diff", "--cached", "--name-only", "-z").split(b"\0")
    remote_names = git("remote").decode().splitlines()
    # Never print remote URLs; they can contain tokens.
    for name in remote_names:
        inspect(git("remote", "get-url", name), {"scope": "remote_configuration", "remote": name})
    return {
        "checked_at": datetime.now(UTC).isoformat(),
        "working_files_scanned": current_count,
        "git_objects_scanned": counts,
        "staged_changed_files": sum(bool(v) for v in staged),
        "remote_count": len(remote_names),
        "exclusions": exclusions,
        "public_template_tracked": b".env.example" in git("ls-files", "-z").split(b"\0"),
        "findings": findings,
        "publication_ready": not findings and all(exclusions.values()),
        "limitations": "Local Git objects/index/working files only; no remote fetch. "
        "Known-value and pattern checks are not a comprehensive secret-scanner certification. "
        "Binary images need separate visual review. No history was changed.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=Path("reports/evidence/security-latest.json")
    )
    args = parser.parse_args()
    result = audit()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({key: value for key, value in result.items() if key != "findings"}, indent=2))
    print("Redacted finding count:", len(result["findings"]))
    return 0 if result["publication_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
