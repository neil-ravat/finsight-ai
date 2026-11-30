# Local containers and network integration

This stack runs the existing Apple research workflow locally. It does not deploy to AWS, enable a paid provider, or expose the API publicly. Native configuration still defaults to loopback and embedded Qdrant.

## Architecture

```mermaid
flowchart LR
    Browser[Browser] -->|Host loopback port| UI[Streamlit - ui:8501]
    subgraph Private[Internal Compose network]
        UI -->|http://api:8000| API[FastAPI - one worker]
        API -->|Read key / REST 6333| Q[Qdrant server]
        API -->|Read-only mount and shared lock| D[(Data volume: DuckDB, chunks, sources, models)]
        P[One-off prepare] -->|Exclusive lock; API stopped| D
        P -->|Write key| Q
        Q --> V[(Separate vector-server volume)]
    end
```

The UI receives no SEC identity, provider keys, vector key or financial-data mount. API gets a read-only Qdrant key; preparation gets a write key and private SEC identity. The SEC identity is used by the existing offline preparation client even though no SEC network request occurs. API, preparation and Qdrant use an `internal: true` network with no ordinary outbound route. UI also joins a frontend bridge so Docker can publish its loopback port; that bridge permits UI egress. UI has no credentials or data mount.

DuckDB selects exact financial observations using bounded SQL. Qdrant ranks embeddings of source-aware text. Keyword search still uses JSON chunks; numerical calculations still use Decimal. Network Qdrant is reindexed from verified chunks and model files. Its volume is never populated with embedded-client database files.

## First setup

Start Docker Desktop or a Linux Docker Engine with Compose. Work from the sanitized public history. Prepare native SEC/model caches using the README's existing native workflow first. The following steps reuse those caches offline; a repository clone intentionally contains no runtime corpus.

Set shell variables for your source cache directory, existing private configuration file and new private secrets directory. Do not put real identity/key values into terminal arguments or Git:

```sh
export FINSIGHT_SECRETS_DIR="$PWD/.private/compose-secrets"
export FINSIGHT_UI_PORT=8510
uv run --frozen python scripts/container_secrets.py \
  --env-file "$PRIVATE_ENV_FILE" --output "$FINSIGHT_SECRETS_DIR"
```

`PRIVATE_ENV_FILE` must point to an existing private literal `.env` with the authorized `SEC_USER_AGENT`. The script generates two random local Qdrant keys and refuses to overwrite existing secrets. Its directory is mode 0700. Files are mode 0444 because Compose file-backed secrets preserve host ownership rather than applying a requested container UID; the private directory protects host traversal. Do not relocate those files into a shared/readable directory. Values are never printed.

Stage only the source/model cache, resolving host symlinks before bind mounting. `NATIVE_DATA_DIR` must be exported as the existing native data directory:

```sh
python3 - <<'PY'
import os, shutil
from pathlib import Path
source = Path(os.environ['NATIVE_DATA_DIR'])
for name in ('sec', 'filings', 'models'):
    shutil.copytree(source / name, Path('.private/seed') / name, dirs_exist_ok=True)
PY
docker compose build api qdrant
docker compose up -d --wait qdrant
docker compose run --rm -v "$PWD/.private/seed:/seed:ro" prepare \
  python -m finsight.lifecycle --seed /seed
docker compose up -d --wait api ui
```

Open `http://127.0.0.1:8510` when using the port above. The default is 8501; change `FINSIGHT_UI_PORT` if that host port is occupied. API and Qdrant have no published ports. A bare `compose up` on an empty volume is intentionally insufficient: validated preparation is required first.

## Dockerfile explained

| Section | Purpose |
|---|---|
| Pinned `FROM` images and syntax frontend | Fix the exact Python 3.14.10/Trixie, build-only uv 0.13.10, Qdrant 1.20.2 and build-frontend inputs by digest. Multi-architecture manifests select the host's Linux architecture. |
| Shared `base` stage | Keep `/app` source layout so the existing UI script/assets resolve correctly. Set Python/PATH and disable bytecode writes and dependency cache retention. |
| `COPY pyproject.toml uv.lock` then frozen sync | Install the existing locked core packages. No optional AI extras, no dependency resolution updates. Source imports use `/app/src`; no wheel-layout assumption or extra package build is required. |
| Explicit source/assets/evaluation/script copies | Include runtime code and the source-checking reference needed by preparation. `.dockerignore` is an allowlist: `.git`, private files, caches, logs and unrelated reports never enter the build context. |
| `/data` ownership | Initialize new named volumes for UID/GID 10001. |
| `test` target | Add locked pytest/ruff tools and synthetic tests only to a separate test image. |
| `vector-server` target | Derive from the pinned official Qdrant image; give its private storage directory to UID/GID 10001. |
| `runtime` target | Run the application as UID/GID 10001 with the shared image used by API, UI and preparation. |

An **image** is the packaged filesystem/configuration. A **container** is a running instance of that image with its own processes and writable mounts. Recreating a container does not replace a named data volume.

## Compose explained

| Section | Purpose |
|---|---|
| `x-app` / `x-vector` anchors | Reuse common settings without creating additional services. |
| `read_only`, `tmpfs`, `cap_drop`, `security_opt` | Keep image files immutable, allow bounded temporary files, drop Linux capabilities and prevent gaining privileges. Services run as UID 10001. |
| `qdrant` | Own its vector volume, load authentication from a mounted secret, disable telemetry, check `/readyz`, and use a 768 MiB memory limit. |
| `prepare`, maintenance profile | Run offline preparation on demand with a writable data mount and write key. It is not a background agent or automatically scheduled ingestion process. Limit: 2 GiB. |
| `api` | One worker, read-only data mount, read key, shared storage lock and `/ready` health check. Limit: 1 GiB. |
| `ui` | Connect to `http://api:8000` without receiving secrets or databases. Only this service publishes a host port. Limit: 512 MiB. |
| `depends_on: service_healthy` | Wait for dependency health during startup. This does not automatically stop dependent services after a later failure. |
| Networks | Internal `research` provides service discovery for API/Qdrant without an outbound route. UI alone also uses `frontend`, which enables the loopback host port and permits UI egress. |
| `data` / `vectors` volumes | Docker-managed persistent stores independent of container writable layers. |
| File-backed `secrets` | Mount credentials only into named recipient services; no real values in the Compose file or image environment. |

`localhost` inside UI means the UI container itself. `api:8000` means the API service on the shared network. The browser uses the **published host port** (8510 in the example), while UI uses the **container port** (8000). A bind mount maps a chosen host directory, such as the read-only seed; a named volume is managed by Docker and persists across recreation.

Plain HTTP and authentication keys are confined to this same-host private bridge. The Qdrant client truthfully warns about HTTP. This is not TLS or enterprise identity; do not widen the network or publish API/Qdrant without a separate security design.

## Preparation, health and maintenance

`/health` keeps its old liveness response for compatibility. `/ready` opens DuckDB read-only, checks supported facts, validates chunks/signature and the published generation checksums, checks model-file presence, and queries the expected Qdrant collection dimension, distance and exact count. Full readiness is HTTP 200. A vector outage produces HTTP 503 with `status: degraded`, financial/keyword capabilities true and semantic false. Semantic requests explicitly fail; they never silently change to keyword retrieval.

The launcher takes a shared `flock` on `/data/.access.lock` for its lifetime. Preparation/backup/restore require an exclusive lock and fail before writing if serving is active. These advisory locks coordinate the supplied commands on one local Docker host; administrators bypassing those commands can still violate the protocol. Native file-backed DuckDB's own locks remain in force. Do not introduce multiple writers, shared network filesystems or arbitrary direct SQL jobs.

```sh
docker compose stop ui api
docker compose run --rm prepare python -m finsight.lifecycle
docker compose up -d --wait api ui
```

Preparation removes the old readiness marker, runs ingestion/indexing, cache-integrity auditing and numerical/citation evaluation, then atomically publishes `generation.json`. If it fails, serving cannot resume as ready. Cached SEC data remains dated evidence; this command does not fetch newer filings.

## Backup and controlled restore

Stop API/UI before backup. The archive includes SEC sources, extracted sections, model files, exact financial data and manifests. It contains no credentials and excludes embedded/server Qdrant storage. It is still a private runtime artifact and must not enter Git or an image.

```sh
docker compose stop ui api
docker compose run --rm prepare python -m finsight.backup backup /data/backups/demo.tar.gz
docker compose -p finsight-restore up -d --wait qdrant
docker compose -p finsight-restore run --rm -v finsight-local_data:/source:ro prepare \
  python -m finsight.backup restore /source/backups/demo.tar.gz
docker compose -p finsight-restore run --rm prepare python -m finsight.lifecycle
docker compose up -d --wait api ui
```

Restore requires an empty destination, checks archive extraction safety and file hashes, and removes the old marker. Verified preparation must rebuild the separate server collection before publishing a new marker. The example validates a disposable restore project; it does not overwrite the original. Keep the main volume until recovery evidence is accepted. A backup stored in the same volume is a test artifact, not protection from losing that volume: copy accepted archives to a separate protected location for real recovery.

`docker compose down` keeps named volumes. `down -v` deletes them; do not use it on the main project casually. Disposable restore volumes may be removed only after confirming the project and verification results. Never manually replace DuckDB/index files while API is running.

## Verification and troubleshooting

```sh
docker compose ps
docker compose logs --tail=80 api qdrant ui
docker compose exec -T ui python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/ready').read().decode())"
docker compose exec -T ui python scripts/smoke_demo.py \
  --api-url http://api:8000 --ui-url http://127.0.0.1:8501 --output /tmp/http.json
docker build --target test -t finsight-ai:test .
docker run --rm --network none finsight-ai:test
docker stats --no-stream
```

For failed readiness, inspect capability/reason fields first. Missing data needs preparation; a missing generation marker needs full validation; a vector outage needs Qdrant/service-authentication diagnosis. A DNS failure suggests the wrong network or service name. A bind error suggests an occupied host port. Do not fix these by publishing database ports, copying secrets into images or disabling authentication. Secret-file errors omit secret values; inspect file presence/permissions without printing contents.

The test target has no provider credentials. Image/platform compatibility is established only for platforms actually exercised in the milestone report. The unchanged lock includes inactive advisory-bearing optional/older-Python branches documented in JTP-FS-1; core serving does not install them. No production security certification or AWS readiness is implied.

## Independent learner exercise — assigned, not completed

With this local stack running, run `docker compose exec ui python -c "import socket; print(socket.gethostbyname('api'))"` and inspect `docker compose port ui 8501`. Explain why the first value is a container-network address while the second is a loopback host mapping, then use the UI container to request API `/health` and `/ready` and explain the distinction. Do not print credentials or open new ports. Record your commands/output and explanation separately from Codex's verification.

Official references: [uv Docker integration](https://docs.astral.sh/uv/guides/integration/docker/), [Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/), [startup dependencies](https://docs.docker.com/compose/how-tos/startup-order/), [Qdrant security](https://qdrant.tech/documentation/security/).

The JTP-FS-4C candidates and outstanding risk acceptance are documented in [the release security review](aws-security.md). The local test target retains uv/pytest; serving images do not. No cloud clearance is implied by successful local tests.


## Review correction: container theme and filing-date eligibility

The Docker context allows only `.streamlit/config.toml` from the Streamlit directory;
private `secrets*.toml` and local configuration variants remain excluded. The application
stage copies the existing light-theme configuration into `/app/.streamlit/config.toml`.
Formula foreground is explicit and uses the existing ink color. Browser verification uses
the corrected container, not a native process or the older preserved demo.

`as_of` is an inclusive **filing-date** cutoff, separate from the reporting period.
Keyword search removes ineligible chunks before computing BM25 scores. Semantic search
passes eligible point IDs as a Qdrant `has_id` condition alongside metadata filters before
`limit` is applied. This bounded approach works with existing date-only payloads without a
schema migration or reindex. Its ID list grows with the indexed corpus; large multi-company
collections would warrant a separately designed indexed date filter. That expansion is not
implemented here. Tests use synthetic old/new filings; the genuine corpus remains one filing.

References: [Streamlit configuration](https://docs.streamlit.io/develop/api-reference/configuration/config.toml),
[Qdrant filtering](https://qdrant.tech/documentation/search/filtering/).
