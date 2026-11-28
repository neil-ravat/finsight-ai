# Milestone Handoff Report — FinSight AI / JTP-FS-4C

**Date:** 28 November 2026  
**Scope:** Container security remediation and local release verification.  
**Decision:** Remediation and local verification completed within scope. **Cloud deployment is not cleared:** 13 distinct unpatched high advisory IDs require explicit residual-risk acceptance, followed by separate AWS resource/cost authorization. No new milestone was started.

## 1. Planned requirements

Review and deduplicate the 4B application (10 critical/75 high) and Qdrant (0 critical/62 high) findings; update maintained digest-pinned ARM64 images; remove unnecessary runtime tooling; rescan with a current database; preserve the 179-test application baseline and financial/retrieval/UI behavior; verify Compose, HTTP, cache, financial/citation integrity, Qdrant authentication, readiness recovery and backup/restore; update the private Mumbai/ARM64 AWS preparation without provisioning or pushing.

## 2. Implemented behavior and vulnerability results

The current-database baseline rerun reproduced the earlier reported occurrence counts. Final scans and running-container checks identify the same tested image contents.

| Image | Before critical / high occurrences | After critical / high occurrences | Before / after distinct high-critical IDs | Final fixable high-critical occurrences |
|---|---:|---:|---:|---:|
| Application | 10 / 75 | 0 / 53 | 49 / 13 | 0 |
| Qdrant | 0 / 62 | 0 / 52 | 22 / 13 | 0 |

Combined: **60 → 13 distinct advisory IDs**, **147 → 105 occurrences**. The same final 13 IDs occur in both images. Counts represent target/package/advisory matches, not confirmed reachable exploits. **Zero untriaged high/critical findings. No exception has been accepted.** Medium/low/unknown counts remain in the [complete triage evidence](evidence/jtp-fs-4c/vulnerability-triage.json).

Trivy **0.76.2** used database update **2026-11-28T13:03:49.996234356Z**, freshly downloaded at **15:06:03Z**. No vulnerability suppression, severity override or ignore-unfixed filter was used. Scanner exit zero is scan completion, not a clean security verdict.

Changes:

- Python **3.14.10 / Debian Trixie** replaces **3.14.2 / Bookworm**. Current Bookworm and Trixie candidates were both evaluated; the supported Trixie base removes older affected components. Newer util-linux/QUIC findings are explicitly assessed.
- `uv` **0.13.10** is limited to dependency-build/test stages. Runtime contains the locked venv and source, without uv, global pip, ensurepip payload, pytest or a compiler. All **66 installed application name/version pairs remain identical**.
- Qdrant server **1.20.2** replaces **1.20.0**. Its unused dashboard is removed in full; the Rust SBOM is retained. Client **1.20.0** remains locked and was exercised against the patched server.
- Both images install `libzstd1=1.5.7+dfsg-1+deb13u1`; Qdrant also installs `zlib1g=1:1.3.dfsg+really1.3.1-1+deb13u1`. The Python base already has the zlib fix. Signed package metadata and HTTPS downloads are used; no blanket dependency upgrade occurred.
- Deployment configuration now selects immutable local OCI image content IDs, disables pulling and verifies loaded images before systemd startup. Save/load transfer was tested locally. This is not a registry publication.
- Corrected the demonstrated invalid `docker compose run --no-build` documentation. `up --no-build` remains valid; `run` uses existing images without `--build`, with pulling disabled.

Each significant baseline/final finding has package, installed/fixed version, primary source, runtime need, exposure and remediation in the JSON evidence. [The readable remaining-advisory review](../docs/container-advisories.md) covers all 13 IDs. [Package changes](evidence/jtp-fs-4c/package-changes.json) also record removed build/dashboard dependencies; no metadata-only hiding was used.

## 3. Files created or modified

Modified: `Dockerfile`, `README.md`, `deploy/compose.ec2.yaml`, `deploy/deployment.env.example`, `deploy/finsight.service`, `deploy/verify.py`, `docs/aws-deployment.md`, `docs/aws-security.md`, `docs/containers.md`.

Created: `deploy/release-images.json`, `deploy/verify_images.py`, `deploy/check_runtime.py`, `docs/container-advisories.md`, this report, and `reports/evidence/jtp-fs-4c/` containing command transcripts, scan triage, package deltas, exact evaluation/HTTP/cache results, archive and runtime privacy checks, deployment policy results and a SHA-256 manifest. Ignored raw scans, private archives, scanner cache and capture helpers remain local.

Unchanged against 4B: all `src/`, application tests, frontend/assets, evaluation questions, `pyproject.toml`, `uv.lock`, base `compose.yaml`, AWS infrastructure template and Ubuntu installation script. No database schema, financial, SEC retrieval, source-provenance, API contract or retrieval-algorithm change.

## 4. Important functions, interfaces and image identities

`deploy.verify_images.verify(project=None)` checks loaded image content ID, ARM64 platform, UID 10001 and every root-filesystem layer ID; optional running-project checks also require the exact configured image and healthy services. `deploy.verify.verify()` additionally rejects mutable image tags and automatic pulling. `deploy/check_runtime.py` probes readiness, financial/keyword continuity, semantic fail-closed behavior, non-root capabilities and Qdrant read/write authorization. These are deployment checks, not application endpoints. There are no new APIs or database migrations.

**Tested candidate deployment IDs, not accepted risk exceptions:**

```text
Application OCI index:
sha256:ad2ab6e9c83a12b75681835283f479846c858e784904b2bc00d9e1e3ce437751
Application config:
sha256:7aa1eb7a6471e35891e92918c2f7ebe091454890c01f53dcde533fb6130658d6
Qdrant OCI index:
sha256:f10c11bbc1f74a2c6b4a7ccd09a62a6975899bd6761a6a998983abd5ef1096d4
Qdrant config:
sha256:704c902db8c55b2a5baa849f2c12e946f604c833381f85072c3c8506e0000541
```

[The release lock](../deploy/release-images.json) records all layers. These are **local content IDs**, not claimed published registry digests. Digest-only archives can load without repository aliases; using the content IDs avoids that ambiguity. The future host must pass verification after loading, with a compatible containerd image store. No fallback to a tag or unreviewed rebuild is allowed.

## 5. Tests executed and actual results

All results below are **fresh JTP-FS-4C runs** on 28 November, unless explicitly labeled historical. Commands and actual outputs, including failed attempts, are preserved in [commands.json](evidence/jtp-fs-4c/commands.json). Private paths are replaced with role placeholders. Local wrappers supplied private secret-file paths, exact image IDs and loopback ports; no credentials were command-line values.

| Check / command | Actual result |
|---|---|
| `PYTHONPATH=src <existing-venv>/bin/python -m pytest -q` | **179 passed, 1 warning in 3.80s** on native macOS/Python 3.14.2. |
| `docker build --platform linux/arm64 --target test -t finsight-ai:4c-test .` then `docker run --rm --network none --platform linux/arm64 finsight-ai:4c-test` | Build successful; **179 passed, 1 warning in 5.19s** on Linux ARM64/Python 3.14.10. |
| Runtime and vector builds with `--platform linux/arm64 --target runtime` / `--target vector-server` | Both successful; actual architecture and non-root image configuration verified. |
| `.private/jtp-fs-4b/trivy image --scanners vuln --image-src docker --timeout 5m --cache-dir .private/jtp-fs-4c/trivy-cache --format json --output <report.json> <image>` | Baseline, candidates and final runtimes scanned; exact filenames/tags and bound content IDs in the transcript and triage. Final critical=0; fixable high=0. |
| `docker compose -p finsight-4c-restore -f compose.yaml -f deploy/compose.ec2.yaml up -d --no-build --wait api ui` | Full final content-ID stack healthy; only UI on host loopback 8513. Separate initial release project used 8512. |
| `docker compose -p finsight-4c-restore -f compose.yaml -f deploy/compose.ec2.yaml exec -T ui python scripts/smoke_demo.py --api-url http://api:8000 --ui-url http://127.0.0.1:8501 --output /tmp/http-final-4c.json` | **18/18 HTTP checks** covering endpoints, exact Decimal serialization, sources, invalid SQL/input and unavailable features. |
| `docker compose -p finsight-4c-restore -f compose.yaml -f deploy/compose.ec2.yaml run --rm prepare python -m finsight.lifecycle` | Restored offline corpus: **924 observations, 144 chunks; 10/10 cache checks; 7/7 numerical cases; 27/27 citations; 6/6 quote support; 7/7 abstentions**. Initial release preparation also passed. |
| Same lifecycle evaluation, `finsight.evaluate_mvp` | Keyword **6/6**, semantic **5/6** hit@3; answer-reference coverage **6/6** on the same small development set. No generalized performance or independent human evaluation claim. |
| `... exec -T api python - ready < deploy/check_runtime.py` | No-key Qdrant request **401**, read-key read **200**, read-key write **403**, **144 points**; UID/capability/no-new-privileges checks passed. Successful preparation separately exercised write-key access. |
| Actual disposable Qdrant stop, `... python - outage`, restart, `... python - ready` | `/ready` **200 → 503 → 200**. Financial/keyword continued; semantic search failed 503 and semantic answers returned unavailable without sources. Recovery passed. |
| Preparation while API serving | Expected exit **1**, storage-lock refusal **before writes**. |
| New off-volume backup → empty disposable restore → offline preparation → HTTP/auth checks | Successful. Restored exact cache/numerical/citation checks and **18 HTTP checks** passed. Backup **184,135,245 bytes**, mode **0600**, directory **0700**; 33 regular files scanned. |
| `docker save` / `docker load`, `python3 deploy/verify_images.py --project finsight-4c-restore` | Archive and loaded/running image identities matched the scanned content. Transfer archive **297,614,336 bytes**; 23 layers and 16,076 layer files checked for known private values, zero matches. |
| `python3 deploy/verify.py .private/jtp-fs-4c/merged-compose.private.json` | Prepared AWS/Compose policy passed. **9 negative policy mutations** and **7 synthetic image-verifier failures** were rejected. These are separate from the 179-test suite. |
| `uvx --offline --from cfn-lint==1.61.0 cfn-lint deploy/aws-stack.json --regions ap-south-1` | Exit **0** after sandbox-related uv initialization retry. No AWS service call. |
| Existing `scripts/audit_security.py`, Docker context/image/log/archive audits; `ruff check .`; `git diff --check` | Privacy checks passed with zero reported known-value/pattern findings; lint and whitespace checks passed. |

The 179-test warning is the existing Starlette/httpx TestClient deprecation; it was not suppressed or addressed with an unrelated dependency change. Initial native collection used the original editable install without `PYTHONPATH`; the corrected public-source run passed. The invalid Compose flag, an overbroad archive-path heuristic matching the public Qdrant model publisher, and sandbox uv panic were corrected/retried and remain in the evidence. These are not silently counted as successful runs.

Tests use synthetic fixtures where appropriate. Cache and financial/citation checks use the genuine **cached** Apple filing and Company Facts records, accession **0000320193-26-000026**; this is not a new SEC network fetch. Qdrant manifest version 1.20.0 is the locked **client** version, not a claim that the patched server is still 1.20.0.

## 6. Remaining security findings and limitations

The 13 retained IDs cover three SQLite FTS5/session memory-corruption cases, two OpenSSL QUIC resource-exhaustion cases, four util-linux privileged mount/namespace cases, ACL symlink handling, infocmp parsing, systemd-homed and Perl Archive::Tar. No fixed **Trixie** package is available in the checked feed. Some upstream/unstable fixes exist; their versions are recorded. Mixing unstable packages or maintaining custom ABI-sensitive builds was not introduced.

SQLite FTS5/SESSION are demonstrably compiled in. The deployed tools use bounded DuckDB SQL and server-mode Qdrant, with no SQLite SQL/database/changeset upload path. That constrains exposure; it does not patch the code. QUIC and privileged mount/ACL workflows are unused; capabilities are dropped and root filesystems read-only. systemd-homed and Archive::Tar are absent. See the per-ID assessments before deciding whether to accept the retained risk.

No independent penetration test, host/kernel/AMI vulnerability clearance or production-readiness claim. No live LlamaParse or LLM verification, no RAGAS faithfulness measurement, no market provider activation, no remote deployment. Cloud live SEC ingestion remains untested and intentionally unavailable in offline preparation. Internal HTTP carries Qdrant keys only on the same-host private bridge; this is not application TLS. The UI's frontend bridge can egress. Trusted host administrators remain able to access secrets.

## 7. Architecture and operational decisions

The existing Streamlit → FastAPI → authenticated Qdrant / read-only DuckDB architecture is preserved. ARM64, Ubuntu 24.04, Mumbai, encrypted 30 GB gp3, zero-ingress security group, IMDSv2 and private SSM access remain the prepared target. Host/infrastructure configuration was not executed. All four services retain non-root operation and the existing volume/network restrictions; secret recipient boundaries remain unchanged.

The build-tool split reduces serving contents without removing metadata for retained code. Supported patch releases and two explicit OS package fixes avoid application dependency churn. Digest locking makes the scanned/tested image the deployment candidate, while fail-closed checks prevent accidental substitution. Stable Debian ABI compatibility is preferred over mixing unstable packages; residual risk remains an explicit decision.

Backup is outside the named primary data volume and restored into separate disposable storage. It still shares the local workstation failure domain; future S3 off-host upload/restore is not claimed tested. Both disposable projects were stopped after verification, with volumes retained. **The original loopback demo was preserved on its prior images and passed 18 HTTP checks; this is not a claim that every pre-existing local container was upgraded.** No candidate promotion or cloud deployment was performed.

One local post-smoke `docker stats` sample observed API **249.2 MiB**, UI **166.3 MiB**, Qdrant **255.8 MiB**. This is not a peak/load benchmark or proof of EC2 capacity; the 4 GiB planning assumption still needs host validation.

## 8. AWS estimate and authorization boundary

The unchanged Mumbai plan reuses the **28 November 4B official price evidence**, not a new billing/account query: t4g.medium **$0.0224/hour**, gp3 **$0.0912/GB-month**, IPv4 **$0.005/hour**, plus assumed S3 usage/requests. Estimated **$22.90/month at 730 running hours**, or **$4.54/month at 60 running hours** while retaining storage. Assumptions include 30 GB EBS, average 6 GB S3, 1,000 PUT and 10,000 GET requests. Taxes, exchange rates, unusual transfer and extra services are excluded. [Cost details and official sources](../docs/aws-costs.md).

**Do not provision yet.** Required decisions: accept/reject the 13 reviewed residual findings and constraints; separately authorize resource plan/cost. After authorization, refresh security/price inputs, verify the exact Canonical ARM64 AMI, host patches, effective IAM/SSM behavior and image load check before private deployment. Startup, maintenance, rollback, shutdown and retained-storage cleanup instructions are updated in the deployment guide. No resource commands were run.

## 9. Checkpoints, repository privacy and ownership

Sanitized implementation checkpoint: **`05d433a4f3742239badb7456c3b4e4a3446c10a7`**. Base: **`33c755c50e391958a0aa0f2d0e335189ce41226f`**. Branch: **`codex/jtp-fs-4c-security-remediation`**. This report is recorded in a following local documentation checkpoint; its final hash is returned in the chat to avoid a self-referential commit hash.

The original private repository's HEAD, tracked files and actual `.env` hash remained unchanged. No original private commit objects were imported. Sanitized history retains the public root, GitHub noreply author/committer metadata and no tags; local origin/main tracking reference is unchanged. No force-push, history rewrite, registry upload or external Git push occurred. The actual `.env`, keys, caches, databases and image/backup archives remain local/ignored. Privacy checks are bounded known-value/pattern checks, not a guarantee against unknown secrets.

**Codex-generated:** Dockerfile/deployment verification changes, advisory assessment, test execution, documentation and evidence/report generation in this milestone. **Independently user-written in JTP-FS-4C:** none observed or claimed. The user supplied scope, constraints and authorization. Functional results are Codex-tested, not independent human evaluation.

## 10. Concepts for later interview preparation

Understand occurrence counts versus distinct advisory IDs and reachable exploit prerequisites; why supported vendor fixes differ from upstream versions; multi-stage runtime minimization; tag versus OCI index/config/layer identity; non-root/capability/read-only controls and their limits; readiness versus liveness; read/write Qdrant credentials; and verified restoration versus merely producing an archive. Learner assessment and questions remain deferred.

## 11. Exact next task and stop condition

No next development milestone is authorized. The single recommended next task is **manager review of this release-security assessment and explicit acceptance or rejection of the 13 retained advisories**. AWS resource authorization is a separate required decision. Do not infer either approval from functional tests. If risks are rejected, scope a new remediation request; if accepted and resources authorized, scope the private AWS deployment milestone. Stop development here.

## Evidence Needed for Verification

- Review [the evidence manifest](evidence/jtp-fs-4c/manifest.json), exact command outcomes, all per-advisory assessments and the immutable image lock. Raw scanner reports remain local and are bound by recorded hashes.
- Independently reproduce Linux ARM64 tests, image verification, offline restore, cache/numerical/citation checks and Qdrant outage/recovery using private configuration. This report is not independent human verification.
- Record explicit residual-risk ownership/acceptance and separate AWS budget/resource approval before any provisioning; neither exists yet.
- After approval, verify fresh host/AMI advisories, effective IAM/SSM access, containerd image loading, encrypted storage, real host resource use and an actual off-host S3 restore. These cloud behaviors remain untested.
