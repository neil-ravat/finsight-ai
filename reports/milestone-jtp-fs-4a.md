# FinSight AI — JTP-FS-4A Milestone Handoff Report

**Date:** 28 November 2026 (Asia/Kolkata). Evidence timestamps use UTC.

**Outcome:** Codex-tested local Compose integration. API, Streamlit and authenticated Qdrant run successfully on Linux ARM64. Offline preparation and a disposable restore preserve 924 financial observations, 144 source-aware chunks, seven numerical checks and 27 citation checks. No AWS resources, paid inference, deployment or Git push occurred. Development stops at this handoff.

## 1. Planned requirements and repository safety

Implement a shared application image, four Compose services, explicit container configuration, private service discovery, authenticated network Qdrant, read-only DuckDB serving, controlled preparation/restore, readiness checks and measured verification. Preserve financial behavior, frontend design, provenance and keyword-default retrieval.

- Base: sanitized public root commit `0fc80a566319c208dedac8d7ffd405c880e31ff3`.
- Dedicated local branch: `codex/jtp-fs-4a-containers`.
- Runtime implementation checkpoint: `3635790cd1bb640141b504d254f54a95fe49fc77`.
- A final local handoff checkpoint additionally contains the tightened Docker-context exclusions and this report/evidence. Its exact hash is supplied with the delivery; a report cannot contain its own Git commit hash.
- Work took place in a separate repository cloned from sanitized public history. The original private repository, its historical checkpoints, local environment file and runtime caches were preserved. Its history was not merged, rewritten or pushed. Private historical hashes and workstation paths are deliberately omitted here.
- `origin` names the existing public repository, but this branch remains local. Final privacy and repository checks are recorded in `evidence/jtp-fs-4a/repository-safety.json`.

## 2. Implemented behavior and final architecture

```mermaid
flowchart LR
    B[Host browser] -->|127.0.0.1:8510 to port 8501| U
    subgraph F[Frontend bridge: UI only; outbound access possible]
        U[Streamlit container]
    end
    subgraph R[Internal research network: no published API or database ports]
        U -->|http://api:8000| A[FastAPI: one worker]
        A -->|Read key; HTTP port 6333| Q[Qdrant server]
        A -->|Read-only mount; shared lock| D[(Data volume: DuckDB, chunks, sources, models)]
        P[One-off offline preparation] -->|Exclusive lock; serving stopped| D
        P -->|Write key; rebuild verified vectors| Q
        Q --> V[(Separate vector-server volume)]
    end
    S[Private file-backed secrets] -.-> P
    S -.-> A
    S -.-> Q
```

Only Streamlit publishes a host port, bound to loopback. Port 8510 was used because another local process occupied 8501; the existing process was left untouched. The Compose default remains 8501. UI joins both networks, receives no secrets and has no financial-data mount. API, preparation and Qdrant join only the internal research network. This is local isolation, not TLS or enterprise access control; the UI bridge permits UI egress.

All services run as UID/GID 10001, with read-only root filesystems, dropped capabilities and no-new-privileges. Temporary writes use tmpfs. API/UI/preparation share the application image. Qdrant uses a small derived official image to initialize storage ownership. The test image separately includes locked development tools.

The frontend still sends HTTP requests to FastAPI. DuckDB selects exact financial observations with bounded SQL; Decimal arithmetic produces calculations. Qdrant ranks 384-dimensional embeddings with Cosine similarity and source metadata. Keyword retrieval reads the existing chunks and remains the default. SQL, calculation policy, SEC ingestion behavior, extraction rules, evaluation questions and frontend assets were not changed.

## 3. Files, interfaces and storage changes

Paths below are relative to the separate sanitized development checkout.

| File | Change |
|---|---|
| `Dockerfile` | Digest-pinned Python/uv/Qdrant stages; frozen lock installation; shared non-root runtime and separate test target. |
| `.dockerignore` | Exclude private/runtime data and unrelated reports; include only the model-hash reference required by cache auditing. |
| `compose.yaml` | API, UI, Qdrant and maintenance-profile preparation; secrets, volumes, networks, health checks and memory limits. |
| `.env.example` | Safe container/server configuration slots; no real identities or credentials. |
| `README.md` | Link to local container setup. |
| `docs/containers.md` | Setup, section-by-section Docker/Compose explanation, maintenance, recovery, troubleshooting and learner exercise. |
| `scripts/container_secrets.py` | Generate distinct random read/write Qdrant keys and private server config; read the authorized SEC identity from a local file; refuse overwrites. |
| `scripts/audit_cache.py` | Use the shared vector-client boundary for embedded/server checks. |
| `scripts/audit_security.py` | Include the configured vector credential in known-value scanning. |
| `src/finsight/config.py` | Explicit container mode; constrained service URLs/listeners; secret-file loading and safe errors/redaction. |
| `src/finsight/vector_store.py` | `open_qdrant()` context manager supports embedded mode or authenticated server mode, closes clients and gives safe service errors. |
| `src/finsight/retrieval.py` | Route vector-client creation through that factory; retain collection identity, chunking, ranking, filters and thread locking. |
| `src/finsight/api.py` | Add `GET /ready`; existing endpoints/contracts retained. |
| `src/finsight/readiness.py` | `readiness()` validates financial data, manifests, generation checksums, model-file presence and expected vector index. |
| `src/finsight/lifecycle.py` | `storage_lock()` and `prepare_verified()` coordinate readers/writer and publish a validated generation atomically. |
| `src/finsight/prepare.py` | Retain native preparation; container preparation must use the offline validated lifecycle. |
| `src/finsight/serve.py` | Container preflight, required vector settings and serving-lifetime shared storage lock. |
| `src/finsight/backup.py` | `backup()`, `restore()` and `validate_files()` implement exclusive, checksum-checked backup/empty-volume restoration. |
| `tests/test_container_runtime.py` | 18 additional synthetic regression cases covering configuration, factory, locking, readiness, failure handling and recovery. |
| `reports/milestone-jtp-fs-4a.md` | This handoff. |
| `reports/evidence/jtp-fs-4a/` | Current verification artifacts and probe sources; every artifact is enumerated in `manifest.json`. |

No DuckDB schema migration. Added runtime artifacts: `.access.lock`, `generation.json`, validation results and separate server storage. Main named volumes are `finsight-local_data` and `finsight-local_vectors`. Disposable restore volumes are `finsight-restore_data` and `finsight-restore_vectors`; their containers were stopped/removed after verification, and volumes were retained locally.

New settings: `FINSIGHT_MODE`, `FINSIGHT_QDRANT_URL`, `FINSIGHT_QDRANT_API_KEY`, `FINSIGHT_QDRANT_API_KEY_FILE`, `SEC_USER_AGENT_FILE`. Compose additionally uses `FINSIGHT_SECRETS_DIR` and `FINSIGHT_UI_PORT`. Native defaults remain loopback and embedded Qdrant. Container mode permits the intended `api` and `qdrant` service names; missing vector settings do not silently fall back to embedded storage.

## 4. Versions and reproducible setup

Tested host: macOS ARM64, 16 GiB RAM. Docker VM: 8 CPUs, 8,217,600,000 bytes RAM, kernel `6.12.67-linuxkit`. Docker Engine `29.2.0`; Compose `v5.0.2`. Containers: Linux ARM64, Debian 12 bookworm, Python `3.14.2`, uv `0.11.0`, Qdrant server/client `1.20.0`. Important locked packages: DuckDB `1.5.6`, FastEmbed `0.9.1`, ONNX Runtime `1.32.0`, FastAPI `0.163.1`, Streamlit `1.67.0`.

The unchanged lockfile SHA-256 is `795e10a2064e07af85d7a0d0ef7001b99fa71c12757825428a9550923317a133`. All 66 installed runtime distributions matched locked versions. Optional OpenAI, llama-cloud, RAGAS and diskcache packages, plus pytest/ruff, were absent from the serving image. Exact image digests are in `Dockerfile`; actual local image IDs, sizes and platform are in `network-images.json`.

Follow `docs/containers.md` from this checkout. An empty source clone intentionally has no SEC/model caches. Reuse the existing verified caches through a read-only seed bind mount; do not copy embedded Qdrant storage. Host symlinks must be resolved when staging the seed. Private secrets live outside Git and Docker context. With those documented prerequisites:

```sh
export FINSIGHT_UI_PORT=8510
# FINSIGHT_SECRETS_DIR points to the private directory created by container_secrets.py.
docker compose build api qdrant
docker compose up -d --wait qdrant
docker compose run --rm -v "$PWD/.private/seed:/seed:ro" prepare \
  python -m finsight.lifecycle --seed /seed
docker compose up -d --wait api ui
```

Local demonstration: `http://127.0.0.1:8510`. Ask for Apple revenue growth from 2025 to 2026, inspect the calculation and SEC sources, then try tariffs with keyword search. This is the cached filing generation, not a claim of newly fetched market or SEC data.

## 5. Tests and actual current results

All results in this section were executed for this milestone on 28 November, not inferred from November 17 metrics. `commands.json` retains exact command arguments, exit codes, durations and terminal output. Host-specific roots are replaced with explicit placeholders; secret values are never included. Native commands used the existing locked private virtual environment, with `PYTHONPATH=src` pointing at this checkout.

| Command/check | Actual result |
|---|---|
| `PYTHONPATH=src <private-repository>/.venv/bin/python -m pytest -q` | **179 passed, 1 warning in 3.23s**. Original 161 cases retained; 18 added. |
| `<private-repository>/.venv/bin/ruff check .` | All checks passed. |
| `docker compose build api qdrant` | Successful Linux dependency installation/build using frozen lock; final packaging rebuild also exit 0. |
| `docker build --target test -t finsight-ai:test .` | Successful locked Linux test-image build. |
| `docker run --rm --network none finsight-ai:test` | **179 passed, 1 warning in 4.82s**; no network or provider credentials. |
| `docker compose up -d --wait api ui` | All three services healthy after recreation; persisted data reused. |
| `docker compose exec -T ui python scripts/smoke_demo.py --api-url http://api:8000 --ui-url http://127.0.0.1:8501 --output /tmp/http.json` | **18 HTTP checks passed**, including existing endpoints, sources, calculation, invalid inputs and unavailable features. |
| One-off `python -m finsight.lifecycle --seed /seed` | **924 seen / 924 inserted / 924 total; 144 chunks**, new server collection built. |
| Lifecycle child: `python scripts/audit_cache.py --output /data/validation/cache.json` | **10/10 cache checks passed**: source replay/hashes, DuckDB values/IDs, chunk/index identity, vector IDs/payloads/vectors, model hashes. |
| Lifecycle child: `python -m finsight.evaluate_mvp --output /data/validation/evaluation.json` | **7/7 numerical, 27/27 citations, 6/6 supported quotes, 6/6 reference coverage, 7/7 abstention**. |
| Baseline comparison by question/backend | **12/12 pairs preserve hit result and ordered top-three chunk IDs**. Keyword hit@3 **6/6**; semantic **5/6**. |
| Container AppTest against the real HTTP API | No render exceptions; **15.06%**, readable operands and SEC accession displayed. No HTTP mocks. This was not a human/browser screenshot review. |
| 20 sequential alternating financial/semantic HTTP requests | All succeeded; DNS resolved peers; `/ready` reported all capabilities true, 924/144. This is a smoke workload, not a performance benchmark. |
| Host `GET /_stcore/health` at loopback port 8510 | HTTP **200**. |
| Qdrant authorization probe | No key: **401**; read key query: **200**; read key attempted write: **403**. Confirmed 144 points, 384 dimensions, Cosine. |

The pytest warning is an existing Starlette TestClient/httpx deprecation; no dependency was added to suppress it. Qdrant reports its expected plain-HTTP API-key warning. AppTest emits its documented bare-context warning. None was presented as a failed test or hidden.

The seven numerical cases replay the existing cached SEC filing and Company Facts records, with period/unit/source validation. Financial formulas and full-precision JSON exports remain unchanged. The six retrieval questions are development cases, not a held-out or independently human-evaluated dataset. The semantic assembly miss remains; no generalized retrieval-performance claim is made.

## 6. Failure handling, persistence and restore evidence

`/health` remains liveness. `/ready` is 200 only when all capabilities are ready; 503 distinguishes degraded vector availability from unavailable required data. Full payload/vector/source integrity is checked during preparation; periodic readiness checks index structure/count, generation file hashes and model-file presence rather than recomputing every embedding.

- Stopping the actual Qdrant container left `/health` at **200**, `/ready` at **503/degraded**, and financial/keyword capabilities available. Keyword and facts requests succeeded. Semantic search returned **503**; a semantic `/ask` explicitly returned unavailable with no sources. Restart restored readiness.
- Incorrect API service URL, missing secret file and missing vector URL each rejected startup with exit **1**. An empty-data container check returned **503/unavailable**, zero observations/chunks and false capabilities. No running data was deleted for this test.
- Starting preparation while API held its serving lock returned exit **1** with the intended storage-in-use error before modification.
- Serving mounts data read-only and opens DuckDB read-only. Preparation removes the prior generation marker, holds an exclusive `flock`, runs offline ingestion/reindex plus validation, then atomically publishes the new marker. Failed preparation cannot leave the old marker claiming success.
- After stopping API/UI, `python -m finsight.backup backup /data/backups/jtp-fs-4a.tar.gz` succeeded. Restore into the empty **separate** restore project verified archive checksums, removed the old marker and rebuilt a fresh server index. Restore validation reported **924 seen / 0 inserted / 924 total, 144 chunks**, all ten cache checks and the same numerical/citation/retrieval results.
- The main API/UI/Qdrant were recreated and passed health/HTTP checks using the original named volumes. No embedded-client database directory was mounted into Qdrant server storage.

Backup archives exclude credentials and vector-server storage; verified chunks/model inputs rebuild the latter. The demonstrated archive is in the main data volume, so it is a recovery test artifact, **not protection from losing that volume**. An accepted operational backup needs a separate protected copy. Locks are advisory and single-host; administrators bypassing the supplied commands can violate the protocol. This is not a distributed transaction system.

## 7. Security findings and corrections

- M09 known-value/pattern scanning passed for the implementation stage: zero findings, all 18 Git exclusion probes true. Final handoff scanning is recorded separately in the evidence directory. Scanning includes Git metadata/objects and the staged tree; no private historical objects or tags were imported.
- An actual Docker `COPY .` export verified **53 context files**, with zero private-file/known-secret matches. Only `reports/evidence/m04-retrieval.json` enters the report subtree. The first check revealed older public reports were included by directory reinclusion; `.dockerignore` was corrected and the export/build repeated.
- Serving-image checks found no `.git`, `.env`, `.private` or baked runtime data. Source-file hashes in the image matched this checkout. Optional paid providers were absent. UI had no secret mounts/credential environment names or DuckDB mount.
- Final effective Docker network inspection confirms only `127.0.0.1:8510` is published; API and Qdrant publish nothing. All services are non-root with the intended filesystem/capability restrictions.
- Known SEC identity/contact and generated vector-key scans of current API/UI/Qdrant logs returned **zero matches**. Raw logs and private secret values were not copied into public evidence.
- Secrets are supplied as files only to recipients: SEC identity/write key to preparation; read key to API; authentication configuration to Qdrant; none to UI. Host secret directory mode is 0700; file mode is 0444 for the non-root Compose bind-mounted recipient. The containing directory's privacy is essential.
- One synthetic credential-URL fixture triggered the heuristic scanner; the fixture construction was made unambiguous and scanning repeated. No real credential leak was found.
- Initially, attaching UI only to an `internal` network produced a configured but ineffective host mapping on this Docker runtime. The dedicated UI-only frontend bridge corrected actual host reachability. No backend port was opened.
- Docker Desktop needed a startup retry, and the occupied host port required the documented override. Neither was an application/data defect.

No new comprehensive OS-image CVE scan or penetration test was run. JTP-FS-1's recorded optional/older-Python lockfile advisory limitations remain; those branches were absent from this serving environment. Digest pinning and a passing secret scan are not security certification. HTTP within the bridge is not encrypted; the backend is unsuitable for direct public exposure without additional design.

## 8. Measured resources and limits

Docker CLI memory samples were captured approximately every 2 seconds plus a 0.25-second loop pause. Windows were selected using actual command timestamps, not potentially stale phase labels. These are sampled container memory values, not macOS RSS or guaranteed peaks. One API worker, CPU ONNX, one Apple filing, 924 observations and 144 chunks. Some image builds/unit tests ran concurrently. Individual maxima are not necessarily simultaneous.

| Window | API MiB | UI MiB | Qdrant MiB | Preparation MiB |
|---|---:|---:|---:|---:|
| Qdrant startup, 3 samples | — | — | 191.0 | — |
| Offline preparation, 12 samples/service | — | — | 237.4 | **1695.74** |
| Internal application startup, 7–8 samples/service | 155.2 | 182.9 | 252.0 | — |
| 20 sequential warm requests, 2 samples/service | 275.9 | 195.7 | 262.4 | — |
| UI AppTest, 2 samples/service | 295.3 | 217.5 | 264.2 | — |
| Disposable restore/revalidation, 11 samples/service | — | — | 237.6 (restore server) | 1624.06 |

The startup resource window predates the final frontend bridge fix and measured internally healthy processes. Final healthy networking is verified separately. Short warm-request windows can miss brief peaks. AppTest adds a temporary process in the UI container. Full windows and raw samples accompany the report.

Configured memory ceilings: API 1 GiB; UI 512 MiB; Qdrant 768 MiB; preparation 2 GiB. Preparation approached its limit much more closely than serving. A small always-on serving footprint must not be used to size ingestion. No capacity, concurrency or cloud-cost guarantee follows from these observations.

Allocated storage (`du -sk` inside containers): data **387,440 KiB** including the test backup; models **196,208 KiB**; DuckDB **780 KiB**; backup **179,828 KiB**; vector volume **1,296 KiB**. Data excluding backup is about **202.75 MiB**. Resolving model-cache symlinks created duplicate regular files in the seed; this explains the roughly 191.61 MiB model allocation. It was retained for offline reproducibility, not presented as a storage optimization.

Docker-reported image sizes are recorded separately; shared layers mean they must not be summed as unique disk usage. Builds and tests were verified on Linux ARM64 only. Multi-architecture upstream manifests do not prove AMD64 compatibility.

## 9. Remaining limitations and feature status

Local filing extraction, deterministic research, exact calculations, keyword/semantic tools, authenticated local network Qdrant and controlled container lifecycle are implemented and exercised. No fresh SEC download or new human financial review was performed in this milestone; cached evidence was replayed. The original provider and retrieval limitations remain:

- Live LlamaParse and live LLM inference: **not verified**.
- RAGAS faithfulness: **not measured**; no scores invented.
- Semantic retrieval: assembly development case still misses at three; keyword remains default.
- Market data: unavailable in the current local workflow.
- Remote/cloud deployment, public authentication, TLS, distributed locking, multi-host recovery and production readiness: **not implemented or claimed**.
- Browser visual regression: no new screenshot/manual visual review; actual Streamlit AppTest and HTTP checks performed, frontend files unchanged.
- A clean setup requires private local identity/secrets and the documented SEC/model cache prerequisites; runtime data is deliberately absent from Git/images.

## 10. Ownership and concepts to understand

Codex generated the Docker/configuration/lifecycle changes, synthetic tests, documentation and evidence scripts, and executed the reported checks. No independently user-written implementation or independently completed learner exercise was observed during JTP-FS-4A. Earlier manager decisions and financial review are historical context, not new independent evaluation here.

The operating guide explains each Dockerfile and Compose section. Interview concepts: images package files while containers run processes; service DNS resolves peers while `localhost` refers to the current container; a published loopback host port differs from an internal container port; named volumes survive container recreation while bind mounts expose chosen host paths; environment configuration is distinct from secret files; startup dependencies do not manage later outages; liveness is not readiness; DuckDB answers structured exact-value queries while Qdrant retrieves text evidence; read-only mounts, shared/exclusive locks and validated generations serve different purposes.

**One independent exercise, assigned and not completed:** use `docker compose exec ui python -c "import socket; print(socket.gethostbyname('api'))"`, compare it with `docker compose port ui 8501`, then request API `/health` and `/ready` from the UI container. Save your commands/output and explain the two addresses and two health meanings. Do not print credentials or publish additional ports. Keep this learner evidence separate from Codex's checks.

## 11. Recommended next single milestone

**Proposed JTP-FS-4B — AWS deployment design and security review**, subject to the manager's authorization. First task: translate this measured single-host lifecycle into a reviewed deployment plan covering private service networking, authentication/TLS, persistent storage, off-volume backups, maintenance downtime and cost assumptions. Do not provision resources or change financial behavior as part of that planning task. No next milestone has started.

## Evidence Needed for Verification

- Review `commands.json`, `cache.json`, `evaluation.json`, `http.json` and `retrieval-parity.json`; distinguish genuine cached SEC checks from synthetic unit fixtures.
- Check `network-images.json`, context/image/privacy scans and final repository audit; compare local checkpoint hashes with the delivered Git status. Original private history should remain separate.
- Review resource windows/raw samples and the controlled failure, backup and restore terminal records. Reproduce the documented setup on your own supported host; AMD64 and independent browser review remain unverified.
- Independently complete the networking exercise and inspect the displayed numerical sources/formula. No independent user implementation or evaluation is claimed until that evidence exists.
- `manifest.json` provides hashes for the evidence artifacts. Private environment files, actual credentials, source caches, database volumes and raw private logs remain local and are intentionally excluded from this handoff.
