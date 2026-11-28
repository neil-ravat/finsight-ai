# FinSight AI — JTP-FS-4B Milestone Handoff Report

**Date:** 28 November 2026 (Asia/Kolkata). Evidence timestamps are UTC.

**Status:** AWS preparation delivered and locally verified. **No AWS resources were created, no charges were initiated, and nothing was pushed.** Actual cloud deployment remains blocked by image security findings and explicit resource authorization. The accepted local demo remains working at loopback port 8510.

## 1. Planned requirements

Select and verify an EC2-compatible Linux architecture; prepare minimal Ubuntu/EC2/VPC/security-group/IAM/encrypted-EBS/Compose configuration with private SSM access; provide setup, secrets, maintenance, restart, rollback and cleanup instructions; demonstrate a backup outside the primary volume and restore into disposable storage; review dependencies and image advisories; estimate regional costs; preserve the 179-test application, exact financial behavior and authenticated Qdrant. Stop at the AWS authorization boundary, with learner assessment deferred.

## 2. Repository and implemented behavior

- Sanitized root: `0fc80a566319c208dedac8d7ffd405c880e31ff3`.
- Accepted JTP-FS-4A base: `715e22765ce2bfa216158a16914979990f3e14be`.
- JTP-FS-4B implementation: **`720cb9f27c4ba1b0aa0d22497f0e797860b2a3c5`**.
- Local branch: `codex/jtp-fs-4b-cloud-preparation`.
- The final handoff/evidence checkpoint hash is provided with delivery. No private history was imported, merged, rewritten or pushed. Original private HEAD, tracked files and `.env` hash were verified unchanged; private checkpoint hashes/contact/workstation paths are omitted from public artifacts.

Prepared CloudFormation defines one Ubuntu ARM64 t4g.medium, a VPC/subnet/outbound internet route, **zero ingress** security group, minimal SSM/S3 instance permissions, IMDSv2 with hop limit one, encrypted 30 GB gp3, a private encrypted/versioned retained S3 bucket and a fixed-port UI tunnel policy/document. No secrets or UserData payload are embedded.

Compose overrides select ARM64 release images, restart policies, bounded local logs and a protected external backup mount. The original base Compose file is unchanged. The setup script and systemd unit prepare the Linux host and start an already validated generation. Source, images and offline corpus are transferred separately; no original `.git` or private `.env` is packaged.

No application API, database schema, financial calculation, SEC ingestion, retrieval, frontend, test fixture or dependency-lock change was made. No new application dependency was introduced. Trivy and cfn-lint were temporary local audit tools, excluded from Git/images.

## 3. Files and important interfaces

| File | Purpose |
|---|---|
| `.gitignore` | Allow only the safe deployment settings example while retaining private configuration exclusions. |
| `README.md` | Link to the cloud preparation guide and security gate. |
| `deploy/aws-stack.json` | Reviewed infrastructure plan; creates nothing until an authorized change set is executed. |
| `deploy/compose.ec2.yaml` | ARM64 image selection, service restart and log rotation; inherits secure base settings. |
| `deploy/compose.backup.yaml` | Explicit host bind mount `/backups`, outside the data volume; no automatic host-directory creation. |
| `deploy/deployment.env.example` | Safe image/path/port/project placeholders, no credentials. |
| `deploy/setup-ubuntu.sh` | Ubuntu 24.04/ARM64 guards, pinned official Docker packages, protected directories and verification commands. |
| `deploy/finsight.service` | Boot/start/stop integration; no builds or ingestion at boot. |
| `deploy/verify.py` | `verify(template, compose)` checks infrastructure/network/secret/storage constraints without AWS calls. |
| `docs/aws-deployment.md` | Architecture, network/permissions policy, exact future commands, operational explanations and recovery. |
| `docs/aws-costs.md` | Regional prices, computed costs, assumptions and charge/cleanup caveats. |
| `docs/aws-security.md` | Image advisory review, scope and required deployment gates. |
| `reports/milestone-jtp-fs-4b.md` | This handoff. |
| `reports/evidence/jtp-fs-4b/` | Command ledger, prices, validation, restoration, scan findings and privacy evidence; `manifest.json` enumerates artifacts. |

Existing `finsight.backup.backup/restore` already support arbitrary archive paths, so extending the mount/procedure was sufficient; no duplicate backup implementation was added. `prepare_verified`, shared/exclusive storage locks, `/health` and `/ready` are reused without contract changes. Cloud policy resources are prepared definitions, not live AWS endpoints or databases.

## 4. Target architecture and network policy

```mermaid
flowchart LR
    O[Authorized operator] -->|SSO and TLS| S[SSM Session Manager]
    S <-->|Agent outbound HTTPS| H[Ubuntu EC2 ARM64: 4 GiB]
    H -->|Loopback UI tunnel: 8501| U[Streamlit]
    subgraph R[Private Compose research network]
        U -->|api:8000| A[FastAPI]
        A -->|Read key| Q[Qdrant server]
        P[Offline prepare] -->|Write key| Q
        P -->|Exclusive lock| D[(Encrypted EBS data volume)]
        A -->|Read-only| D
        Q --> V[(Separate vector volume)]
    end
    H -->|Prefix-limited HTTPS| B[Private versioned encrypted S3 backups/artifacts]
```

The single subnet has an internet gateway route and the instance an auto-assigned IPv4 for outbound traffic; the **application is private**, not a publicly reachable service. No inbound SSH/UI/API/Qdrant rules exist. Only UI publishes loopback port 8501 on the intended host. UI also retains the frontend bridge needed for Docker publication, so UI egress is possible; it receives no secrets or database mounts.

Host SSM needs outbound HTTPS; package/artifact maintenance uses 443 plus signed Ubuntu repository access on 80. API/Qdrant/preparation use only the internal network. **Cloud live SEC ingestion is not implemented or tested.** The EC2 role cannot provision resources/delete backups; its S3 actions are restricted to the generated bucket's required prefixes. The UI operator policy is unattached and enforces session-document access; remote port is fixed at 8501. Separate trusted maintenance privileges are required. Actual IAM/SSM/account-policy behavior must be verified after authorization.

## 5. Architecture compatibility

Selected **Linux ARM64 / aarch64**, Ubuntu 24.04 LTS on Graviton2 t4g.medium (2 vCPU/4 GiB). It matches the locally exercised ISA. AMD64 alternatives t3a.medium/t3.medium were evaluated for price, but **AMD64 application execution was not tested**; multi-architecture upstream tags are not treated as compatibility evidence.

Explicit `--platform linux/arm64` test, application and Qdrant builds succeeded using the unchanged Dockerfile/lock. Linux runtime tests and the real restored network-Qdrant workflow succeeded. Builds reused verified cached layers; this is not a new empty-cache installation claim. The selected application filesystem layers match the scanned accepted application image.

Actual environment: macOS ARM64 host with Docker's Linux VM, kernel `6.12.67-linuxkit`, Docker Engine 29.2.0 and Compose v5.0.2; application Python 3.14.2/Debian 12, Qdrant 1.20.0/Debian 13. Target Ubuntu is the **host** OS, not the image OS. No Ubuntu EC2 boot, Graviton CPU-specific run, host systemd installation or SSM tunnel was performed. Exact image IDs/architecture/layers are in `runtime-verification.json`.

## 6. Exact current verification results

All results below were executed during JTP-FS-4B on 28 November. Older JTP-FS-4A memory observations are identified separately. `commands.json` preserves commands, exit codes and terminal results; workstation roots are redacted. Native tests used `PYTHONPATH=src` with the existing locked private virtual environment. Synthetic unit fixtures are not represented as new SEC data.

| Command/check | Actual result |
|---|---|
| `docker build --platform linux/arm64 --target test -t finsight-ai:4b-test .` | Exit 0. |
| `docker run --rm --network none --platform linux/arm64 finsight-ai:4b-test` | **179 passed, 1 warning in 4.56s**. |
| `docker build --platform linux/arm64 --target runtime -t finsight-ai:4b-arm64 .` | Exit 0. |
| `docker build --platform linux/arm64 --target vector-server -t finsight-qdrant:4b-arm64 .` | Exit 0. |
| `PYTHONPATH=src <private-repository>/.venv/bin/python -m pytest -q` | **179 passed, 1 warning in 3.29s**. |
| `<private-repository>/.venv/bin/ruff check .` | All checks passed. |
| `bash -n deploy/setup-ubuntu.sh` | Exit 0; syntax only, not host installation. |
| `uvx --from cfn-lint==1.61.0 cfn-lint deploy/aws-stack.json --regions ap-south-1` | Exit 0, no template diagnostics. Local schema validation, not AWS execution. |
| `docker compose --profile maintenance -f compose.yaml -f deploy/compose.ec2.yaml -f deploy/compose.backup.yaml config --format json` then `python3 deploy/verify.py <resolved-private-json>` | Parse and policy checks pass; **seven** deliberately unsafe mutations rejected. |
| External backup after stopping API/UI | Exit 0; archive **184,135,268 bytes**, UID 10001, mode **0600**, directory **0700**. |
| Restore into `finsight-4b-restore` and `python -m finsight.lifecycle` | Exit 0; **924 seen / 0 inserted / 924 total, 144 chunks**. |
| Lifecycle cache and MVP evaluation commands | **10/10 cache checks, 7/7 numerical cases, 27/27 citations, 6/6 quote support, 6/6 reference coverage, 7/7 abstention**. |
| Restored UI `python scripts/smoke_demo.py --api-url http://api:8000 --ui-url http://127.0.0.1:8501 --output /tmp/http.json` | **18 HTTP checks passed**. |
| Restored Qdrant authorization probe | No key **401**, read key read **200**, attempted write **403**; 384-dimensional Cosine collection with 144 points. |
| Original local stack HTTP smoke after recovery test | **18 HTTP checks passed**; original UI remains available on host loopback 8510. |
| Docker context export and private-value scans | **53 files**, no private file/known-secret matches. |

The existing pytest warning is Starlette/httpx deprecation; Qdrant retains its truthful same-host HTTP warning. Keyword hit@3 remains **6/6**, semantic **5/6**; all twelve question/backend ordered-result comparisons and evaluation summaries equal JTP-FS-4A. The semantic assembly miss persists. This six-question development set is not generalized performance evidence or independent human evaluation. Numerical/source checks replay the cached original SEC/Company Facts evidence; no fresh download occurred.

## 7. Backup and persistence evidence

The new archive was created in a protected **host directory outside the primary Docker data volume**, then restored into new disposable data/vector volumes. It includes exact financial data, SEC sources, extracted text and model inputs. It excludes Qdrant database files and credentials. A content scan of **33 regular archive members** found zero matches for the actual local SEC identity/contact and generated vector keys. SHA-256: `73c8c9886b6695e00ba6765e76331c3d1626cfc487285f050dcf1105d5c8ab28`.

Restore removed readiness, rebuilt Qdrant from verified chunks and published a validated generation only after checks passed. Effective runtime inspection confirmed non-root UID 10001, read-only root filesystems, dropped capabilities, internal backend networking, loopback-only restored UI port 8511, bounded logs and restart policies. No original volume was overwritten. Disposable containers/networks were removed after checks; their volumes and private backup remain local. The original stack was restored to its base configuration.

A separate host directory still shares the host-disk failure domain. The **planned** encrypted versioned S3 destination supplies off-host separation; S3 upload/download/restore and EBS encryption have not been exercised in AWS. Do not call this a tested cloud disaster-recovery system.

## 8. Security findings and remaining blockers

The current image scan is a material new finding, not a clean security result. Trivy 0.76.2 with database updated 28 November reports:

- Application image: **10 critical / 75 high package-advisory occurrences**, plus medium/low/unknown findings. These include Debian packages and uv's embedded dependencies; system pip also has medium/low findings.
- Qdrant image: **0 critical / 62 high occurrences**, plus other findings, across Debian and bundled metadata.
- The separate current OSV query covered 137 locked name/version pairs, including all 66 installed venv packages. No matches were returned for those installed 66; findings remain in uninstalled diskcache/older-Python Soup Sieve branches. This does not cover or negate OS/system-pip/binary findings.

Counts are occurrences, not distinct exploitable CVEs. Scanner exit 0 means successful scanning, not a passing deployment gate. Full IDs/versions/fixes are recorded, with primary-source spot checks in `docs/aws-security.md`. Cloud rollout must wait for reviewed remediation or explicit justified exceptions, then full verification of the resulting images. No blanket upgrades, financial changes or claims of exploitability were made.

Other blockers: explicit AWS cost/resource approval; intended account/SSO/provisioner permissions; a verified Canonical ARM64 AMI ID; actual Ubuntu/Graviton/Docker startup; SSM agent/tunnel and IAM behavior; off-host S3 restore; and capacity confirmation on 4 GiB. No paid provider, LlamaParse/LLM live path, RAGAS faithfulness, internet-facing service or production-readiness claim was added.

M09 scanning of the implementation found zero private-value/pattern findings and all 18 Git exclusion probes passed. Restored-container logs had zero known secret matches. The original private configuration/history remains separate. Final staged/history auditing is included in the evidence. Its `publication_ready` field concerns source privacy only; it is **not** AWS authorization or a vulnerability clearance.

## 9. Costs, resources and tradeoffs

Mumbai public price-list reads: t4g.medium **$0.0224/hour**, gp3 **$0.0912/GB-month**, one public IPv4 **$0.005/hour**. Six GB average S3 plus 1,000 PUT and 10,000 GET requests yields a **730-hour estimate of $22.897 ≈ $22.90/month**, or **$4.539 ≈ $4.54 at 60 running hours**, with storage retained all month. These are estimates, not incurred charges. [Detailed assumptions and official sources](../docs/aws-costs.md) include tax/transfer/retention exclusions and AMD64 comparison rates.

No new load benchmark was run. JTP-FS-4A's sampled preparation usage was about **1.66 GiB plus Qdrant**, on a larger local VM. Four GiB is therefore a starting capacity assumption, with API/UI stopped during preparation; it is not an EC2 guarantee. CPU credits are standard to avoid surplus charges, accepting possible throttling. Thirty GB includes host/images/cache/data; source images are built locally and transferred to avoid large cloud builds.

Tradeoffs: one instance avoids orchestration complexity but is a single failure domain; DuckDB keeps exact bounded queries while Qdrant handles semantic evidence; a public IPv4 with zero ingress avoids NAT/endpoint costs while leaving application access private; same-host HTTP is confined to Docker but is not TLS; advisory locks are single-host coordination, not distributed transactions. The retained versioned S3 bucket improves recovery options but continues billing after stack deletion and is not immutable storage.

## 10. Ownership, learning and operational handoff

Codex generated the deployment configuration, operating guides, verifier and evidence collection, and executed the reported local checks. No independent user-written implementation or learner assessment occurred in this milestone. Assessments remain deferred as requested.

Important concepts are explained in the operating guide: ARM64 vs AMD64 and host-vs-image OS; service DNS vs localhost; loopback publication vs subnet reachability; outbound SSM control channels; minimal IAM and instance-role protection; encryption vs access control; process restart vs readiness; named-volume persistence vs off-host recovery; and stopping compute vs deleting billable storage. No questions or assessment tasks are assigned during the sprint.

## 11. Exact next milestone and authorization boundary

**Recommended JTP-FS-4C — Image security remediation and release revalidation**, before any cloud resource creation. Start with the recorded high/critical image findings, select patched digest-pinned candidates and rerun the unchanged financial/retrieval/restore checks. This next milestone has not started.

After the security gate is cleared and AWS provisioning is explicitly approved, the exact account/AMI/change-set commands are in `docs/aws-deployment.md`, followed by release transfer, host setup, private-secret generation, offline restoration, health checks and the fixed-port SSM tunnel. The first billable boundary is executing the reviewed CloudFormation change set. Shutdown, rollback and retained-resource cleanup procedures are also documented. No AWS account CLI commands or changes were performed in this milestone; only unauthenticated public documentation/price-list reads occurred.

## Evidence Needed for Verification

- Inspect `commands.json`, the current cache/evaluation/HTTP results and `runtime-verification.json`; compare with the implementation checkpoint and final delivery hash.
- Review the full image finding list and version fixes. Independent exploitability review, patched-image evidence and final risk acceptance remain outstanding.
- Inspect `backup-verification.json`, replay restoration from the separate protected archive, and separately verify an actual S3 round trip after authorization.
- Reproduce the offline CloudFormation/Compose checks and inspect the future AWS change set, account, AMI owner/architecture, SG, role policies, EBS and S3 settings before execution.
- Verify SSM/IAM/Ubuntu behavior and resource capacity on the approved EC2 host; local ARM64 success is not that evidence. Independent human/browser evaluation remains unclaimed.
- `manifest.json` hashes the handoff artifacts. Private credentials, runtime archives, model/database volumes, raw local tool caches and original private Git objects are deliberately excluded.
