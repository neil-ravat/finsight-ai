# Container release security — JTP-FS-4C (historical baseline)

**Current candidate:** the [30 November correction report](../reports/milestone-review-corrections.md) and [fresh security assessment](../reports/evidence/review-corrections/security-assessment.json) supersede the image-specific results below. Earlier acceptance is not transferred to the rebuilt application. The current lock identifies the new candidate; this document retains the dated 4C baseline.

**Recommendation: ready for explicit security-exception review, not cleared for AWS deployment.** The tested release eliminates all reported critical and fixable high findings. Thirteen distinct unpatched high advisory IDs remain, each assessed below and in the complete [triage artifact](../reports/evidence/jtp-fs-4c/vulnerability-triage.json). No exception has been accepted. Resource/cost authorization is also outstanding. No AWS resources, Git pushes, paid providers or deployment were performed.

## Comparable scans, 28 November 2026

Trivy **0.76.2**, current database updated **2026-11-28T13:03:49.996234356Z**, downloaded again at **15:06:03Z**. Both baseline and final local ARM64 runtime images were scanned with this database. The baseline rerun reproduced the recorded counts. Exit zero means the scanner completed, not that vulnerabilities are absent. No advisory ignores, severity overrides or `--ignore-unfixed` filtering were used.

| Runtime image | Critical occurrences | High occurrences | Distinct high/critical IDs | Fixable high/critical occurrences |
|---|---:|---:|---:|---:|
| Before: application | 10 | 75 | 49 | 44 |
| After: application | 0 | 53 | 13 | 0 |
| Before: Qdrant | 0 | 62 | 22 | 10 |
| After: Qdrant | 0 | 52 | 13 | 0 |

Across both images: **60 → 13 distinct high/critical IDs**; **147 → 105 occurrences**. The final 13 IDs are shared by both images. Counts deduplicate advisory identifiers, preserving GHSA labels rather than relabeling them as CVEs. Occurrences are package/target/advisory matches, not independently confirmed exploitable paths. Medium, low and unknown findings remain recorded in the artifact; this milestone prioritizes high/critical. Scanner coverage is bounded and is not a penetration test.

## Remediation and compatibility

- Python **3.14.2 / Debian Bookworm → 3.14.10 / Debian Trixie**, pinned by upstream index digest. A current Bookworm candidate still had two critical and 49 high occurrences, including old SQLite/zlib paths. Trixie avoids those older unsupported patch paths; it introduces newer util-linux/QUIC matches, explicitly retained in the assessment. One old critical zlib match, CVE-2023-45853, concerns unbuilt contrib/minizip rather than a demonstrated core-zlib execution path; the triage records that distinction. The Debian-major change is deliberate and fully regression-tested locally, not assumed ABI-compatible.
- `uv` **0.11.0 → 0.13.10** for build/test only. A true multi-stage image copies only the locked venv and application into serving. Global pip, its vendored dependencies and ensurepip payload are removed; uv, pip, pytest and a compiler are verified absent at runtime. Package metadata for installed runtime code remains intact.
- Qdrant server **1.20.0 → 1.20.2**, digest-pinned. The entire unused static dashboard is removed; the Rust binary SBOM remains. The upstream 1.20.2 candidate already resolves the earlier high Node dependency matches. Removal is of an unused feature, not deletion of scanner metadata alone.
- Targeted signed Debian updates: `libzstd1=1.5.7+dfsg-1+deb13u1` in both images and `zlib1g=1:1.3.dfsg+really1.3.1-1+deb13u1` in Qdrant. Package downloads use HTTPS. The selected Python base already contains the zlib fix. No broad apt dist-upgrade or application dependency update occurred.
- All **66 installed application name/version pairs** and `uv.lock` are unchanged. Qdrant client remains **1.20.0**; only its server changes. Exact Decimal financial logic, retrieval, API contracts and UI source are unchanged.

Upstream inputs and output image index/config digests are recorded in [the release lock](../deploy/release-images.json). Tests ran on Linux ARM64 under Docker Desktop; this is not an EC2/Ubuntu/Graviton test. See [Docker multi-stage guidance](https://docs.docker.com/build/building/multi-stage/), [uv Docker guidance](https://docs.astral.sh/uv/guides/integration/docker/) and [Qdrant releases](https://github.com/qdrant/qdrant/releases).

## Remaining risk decision

[The per-advisory assessment](container-advisories.md) lists exploit prerequisites and controls for all 13 IDs; the JSON also retains every baseline/final package name, installed version, available vendor fix, release status and source link. Some fixes exist in upstream or Debian unstable but **not supported Trixie packages**. We did not mix unstable packages into stable images or introduce custom ABI-sensitive builds merely to lower counts. For example, [SQLite's tracker](https://security-tracker.debian.org/tracker/CVE-2026-119373) identifies a fixed unstable package while Trixie remains vulnerable; [ACL's tracker](https://security-tracker.debian.org/tracker/CVE-2026-54369) documents ABI-related compatibility work.

The key residual is SQLite's three memory-corruption advisories: FTS5 and SESSION are actually compiled into the app library. The deployed path uses bounded DuckDB queries and a separate Qdrant server, with no user-supplied SQLite queries, databases or changesets. This limits observed exposure but is not a claim that the vulnerable code is patched. Native embedded-Qdrant use or accepting untrusted databases requires a new assessment. OpenSSL advisories concern QUIC, which this TCP HTTP/HTTPS workflow does not use. Privileged mount/ACL/nsenter paths lack the necessary application operations/capabilities. systemd-homed and Perl Archive::Tar are verified absent; ncurses infocmp is present but unused.

**Before cloud deployment, explicitly accept or reject these retained findings and their stated operating constraints.** If accepted, identify the responsible operator and refresh scans before deployment and when a supported fix appears. No automatic exception, arbitrary expiry waiver or generalized “safe” label is applied. If rejected, wait for maintained vendor patches or authorize a separately scoped replacement/build assessment. Do not start that work automatically.

## Release and privacy controls

Compose uses exact locally loaded `sha256:...` OCI image index IDs with `pull_policy: never`. `deploy/verify_images.py` checks architecture, non-root UID, image reference and all filesystem layer IDs, optionally against healthy running services. Systemd invokes it before startup. Save/load transfer was exercised locally; the future host must pass the same check. Nothing was pushed to a registry.

Actual running checks preserve UID 10001, read-only roots, all capabilities dropped, no-new-privileges, authenticated private Qdrant, read-only API data, and UI-only loopback publication. The UI has no credential/data mounts. Qdrant uses HTTP only on the same-host internal bridge; this is not cross-host TLS. The UI bridge permits outbound traffic. Zero-ingress AWS policy, IMDSv2, encrypted storage and SSM access remain unchanged and not cloud-tested.

The build-context, saved image layers, archive metadata, backup contents, runtime logs, source/index and local Git history are checked for known private values and relevant patterns, without displaying values. These are bounded checks, not a universal secret-scanner certification. Private development history and actual `.env` remain local. Deployment artifacts contain no application credentials; privileged host operators remain trusted.

Startup, one-writer maintenance, off-volume backup, rollback and cleanup procedures remain in [the deployment guide](aws-deployment.md). An invalid Compose `run --no-build` option was corrected: `run` uses its existing loaded image with no `--build` and with pulling disabled. `up --no-build` remains valid. The tested workflow is offline; there is no authorized/tested cloud live SEC ingestion path. Live LlamaParse/LLM, RAGAS faithfulness and remote deployment remain unverified/unmeasured/unimplemented respectively.
