# FinSight AI — Final Consolidated Decision Record

**Record ID:** FINAL-DECISION · **Date:** 30 November 2026

**Scope:** Documentation consolidation of accepted corrections; no new feature milestone.

## Decision and authorization boundary

**Preserve the accepted, Codex-tested local correction candidate. External release remains on HOLD.** Acceptance covers the bounded corrections and their recorded evidence. It does not establish a general-purpose financial parser, production readiness or acceptance of residual vulnerabilities.

The rebuilt application already has a fresh correction-pass scan and reconciled image identity. **No further vulnerability scan is required solely to consolidate these results.** This record makes no claim about vulnerability intelligence newer than the recorded database. No security exception is granted or inferred.

| Action | Current decision |
| --- | --- |
| Preserve accepted local candidate and review evidence | Confirmed |
| Consolidate documentation | Completed by this record |
| Change application code, add features or broaden parser support | Not authorized |
| Publish or push externally | Not authorized |
| Provision/deploy, enable paid providers or incur charges | Not authorized |
| Accept the 13 residual high advisory risks | Not authorized; explicit owner decision remains outstanding |

This record supersedes earlier release-decision summaries **for candidate identity and current authorization status**. Earlier reports remain historical evidence. Their conditional demonstration recommendations are not execution authority.

## Candidate and evidence identity

- Review base: `e78647e41c71f7315db0287c5b567544fe9e38a6`.
- Tested implementation: `4be1413d38f822bacac338c57709ba33e7362e68`.
- Final correction candidate, including evidence: **`8ada571aad9f99ee60056c458b1ea743b39f7f1a`**.
- Changes-only bundle: `FinSight_AI_REVIEW_CORRECTIONS.zip`; SHA-256 **`f22591e3aabfa1408521bd6316a30fc7de84a3bd1c5b9fff5445c93902f3c22d`**. It contains 40 changed/added files and review metadata, 50 archive files total. Packaging verified that its patch reconstructs all 189 candidate tracked files from the review base. This is packaging evidence, not a test-suite rerun.

The bundle and release lock remain unchanged. This later documentation-only record is not included in that immutable bundle and does not create a new application image. The [correction handoff](milestone-review-corrections.md), [verification manifest](evidence/review-corrections/verification-manifest.json) and [command record](evidence/review-corrections/commands.json) are the detailed execution evidence.

## Accepted correction results

1. **Container presentation:** the existing `.streamlit/config.toml` is included in the Docker context/image; only that safe Streamlit configuration file is allowed through. Formula text explicitly uses the existing ink color. Actual corrected-container desktop, 390px and 320px checks show readable text and wrapping without formula overflow. Sampled formula/muted contrast was 13.66:1/5.93:1; this is not a complete accessibility audit.
2. **Bounded financial handling:** the tested net-profit-margin-growth, EUR-revenue and revenue-plus-EPS requests return explicit unsupported responses, with no partial facts, citations or calculation. Supported USD values and existing exact Decimal arithmetic remain unchanged. Fourteen added collected regression cases cover these behaviors and retrieval cutoffs.
3. **Retrieval eligibility:** inclusive filing-date `as_of` eligibility is applied before ranking/top-k in both keyword and vector retrieval. Synthetic multi-filing tests prove future results cannot consume the eligible result limit. The genuine corpus is unchanged.
4. **Image evidence:** scanner `ArtifactID` is separated from `Metadata.ImageID` and OCI index/config identities. The corrected application was rebuilt and scanned; the unchanged Qdrant image was also scanned against the same refreshed database. The previous image-specific approval is not inherited.

The correction touched `.dockerignore`, `Dockerfile`, `assets/research.css`, `src/finsight/research.py`, `src/finsight/retrieval.py`, their two test modules, the release lock/template and documentation. The functional changes are in `ResearchService._financial`, `ResearchService._qualitative`, `SearchRequest`, `keyword_search` and `search_filings`. `/search` gained an optional validated `as_of` field; existing response shapes are unchanged. No database schema, financial calculation, SEC extraction or citation-generation logic was changed.

## Recorded verification — reused, not rerun for this record

| Correction-pass check, 30 November 2026 | Actual recorded result |
| --- | --- |
| Full native pytest | **193 passed**, 1 existing deprecation warning, 3.49s |
| Full Linux ARM64 pytest | **193 passed**, 1 warning, 5.93s; JUnit: 0 failures/errors/skips |
| Real-container HTTP | **18 standard + 8 correction checks passed** |
| Cache integrity | **10/10**, 924 observations and 144 chunks |
| Financial/source evaluation | **7/7 numerical**, **27/27 citation integrity** |
| Answers | **6/6 quote support**, **6/6 reference coverage**, **7/7 abstention** |
| Retrieval development set | Keyword hit@3 **6/6**, semantic **5/6**; assembly miss remains |
| Authentication/readiness | Qdrant no-key 401, read-key read 200/write 403; readiness 200 → 503 → 200 on outage/recovery |
| Other integration evidence | Separate backup restoration, offline preparation, image/source checks and actual-container desktop/390px/320px browser checks passed |

Exact commands, exit codes and failed/superseded attempts remain in [commands.json](evidence/review-corrections/commands.json); actual [ARM64 JUnit](evidence/review-corrections/pytest-arm64.xml), [native terminal](evidence/review-corrections/regression-native-final-terminal.txt), [ARM64 terminal](evidence/review-corrections/regression-arm64-final-terminal.txt), [evaluation](evidence/review-corrections/evaluation.json), [cache](evidence/review-corrections/cache.json), [standard HTTP](evidence/review-corrections/http.json), [correction HTTP](evidence/review-corrections/correction-http-results.json), [browser](evidence/review-corrections/browser.json) and [runtime controls](evidence/review-corrections/runtime-security.json) are preserved.

Unit/in-process regressions use synthetic or mocked fixtures; container evaluations use genuine existing SEC caches. No new live SEC retrieval or independent human evaluation is claimed. The 179-test baseline predates the correction pass. Six development retrieval questions do not establish generalized performance.

## Parser, retrieval and provider limitations

The financial router is deterministic pattern matching, **not comprehensive intent validation**. The accepted result is limited to the demonstrated requests and tested variants. Source inspection confirms these remaining boundaries; no new execution results are claimed for them:

- The currency guard uses a finite vocabulary and symbols. Unrecognized currency wording can escape it; it is not an ISO-currency validator or conversion service.
- Margin-growth detection recognizes `growth`, year-over-year variants and `yoy`. Other wording is not exhaustively interpreted. EPS detection likewise depends on specified spellings/patterns.
- Compound-request handling counts four supported metric families and explicitly rejects EPS. It does not enumerate every unsupported secondary metric. Therefore arbitrary combinations can still be incompletely interpreted; acceptance does not certify that every partial-answer case is prevented.
- Qualitative prefixes influence routing before financial guards. Broad paraphrases, mixed narrative/numerical requests and unusual wording remain outside the validated question set.
- Numerical questions require Apple/AAPL and supported fiscal periods. Natural-language calculations use annual periods; reporting year and `as_of` filing cutoff are distinct. No currency conversion, EPS, segment calculation or margin-growth calculation is implemented.

Use the documented supported examples for the local demonstration and inspect reported units, periods, operation and sources. New parser coverage requires a separate authorized task, not an implied change from this review.

Keyword remains the default. The genuine single-company corpus is unchanged. Qdrant date eligibility uses an eligible-ID list from existing ISO filing dates; this avoids schema/reindex changes but scales linearly with corpus size. Multi-filing correctness here is synthetic evidence, not a larger genuine-corpus evaluation. The semantic assembly miss remains documented.

Local filing extraction and the deterministic research workflow are implemented. **Live LlamaParse and LLM-assisted reasoning remain unverified; RAGAS faithfulness is unmeasured; market-data capability is unavailable; remote deployment is not implemented.** Browser evidence is limited to the tested browser/viewports.

## Exact release images

Both runtime images are **Linux ARM64**, UID **10001:10001**. These are local immutable OCI identities, not a claim of registry publication. The [release lock](../deploy/release-images.json) also records filesystem layer IDs. Correction-pass verification matched loaded/running images and 37 runtime source/configuration hashes.

| Image | OCI index / deployment reference | OCI config |
| --- | --- | --- |
| Application (FastAPI, Streamlit, preparation) | `sha256:cffaeaf6eaa188920953cd5ab90806ddd71d8285896caf18dcd0cb748a66e82e` | `sha256:2f9a518d5bd7916c9f8f7b06c727604456c36e0171debfbd1534accb354e6e7d` |
| Qdrant | `sha256:f10c11bbc1f74a2c6b4a7ccd09a62a6975899bd6761a6a998983abd5ef1096d4` | `sha256:704c902db8c55b2a5baa849f2c12e946f604c833381f85072c3c8506e0000541` |

The separate ARM64 test image is `sha256:50c591649e69062e7c4623214786cb9ada469a9e2c932cd8334dde27191db0bc`; it is not a deployment image. [Image reconciliation](evidence/review-corrections/image-identity-reconciliation.json) records the old label error and exact scanner identifiers. Deployment identity must not be substituted with Trivy `ArtifactID`.

## Residual security assessment

**Recorded scanner:** Trivy 0.76.2. **Database:** updated `2026-11-30T07:04:32.377828278Z`, downloaded `2026-11-30T13:34:43.99666Z`. Final application/Qdrant scans completed at 19:07:22/19:07:46 IST on 30 November. Their metadata and layer IDs match the release lock. No scans or vendor-page refreshes were performed for this consolidation.

Application: **0 critical / 53 high occurrences**. Qdrant: **0 critical / 52 high occurrences**. Combined: **13 distinct high IDs / 105 occurrences**, all triaged. **No fixed versions were reported for these findings in that database**; this is not a claim that no supported patch can subsequently become available. Lower-severity findings remain in the complete scan files.

All 13 IDs appear in both image scans. The table summarizes the existing assessments; exact binary-package names, installed versions, occurrence records and source links remain in [security-assessment.json](evidence/review-corrections/security-assessment.json).

| Advisory | Affected family/version | Recorded practical exposure and control |
| --- | --- | --- |
| CVE-2025-69720 | ncurses `6.5+20250216-2` | `infocmp` installed but not invoked by the workflow; no terminfo input endpoint. |
| CVE-2026-107494 | OpenSSL app `3.5.9-1~deb13u1`; Qdrant image `3.5.7-1~deb13u3` | QUIC memory-exhaustion precondition; configured workflows use TCP HTTP/HTTPS, not QUIC. |
| CVE-2026-124709 | Same OpenSSL versions | QUIC server resource exhaustion; no QUIC server configured. |
| CVE-2026-119373 | SQLite `3.46.1-7+deb13u2` | FTS5 is compiled in; no arbitrary SQLite-query endpoint. Financial queries use bounded DuckDB SQL; vectors use Qdrant server. Vulnerable code remains. |
| CVE-2026-119374 | Same SQLite version | Malformed FTS5/index risk; no database upload endpoint, only verified caches restored. Hashes do not protect against a malicious trusted operator. |
| CVE-2026-119379 | Same SQLite version | SESSION is compiled in; no changeset ingestion or session API exposed. Vulnerable code remains. |
| CVE-2026-16742 | systemd libraries `257.13-1~deb13u1` | Affected `systemd-homed` executable absent from containers; no homed login workflow. Future host status is unverified. |
| CVE-2026-54369 | libacl `2.3.2-2+b1` | No privileged ACL-changing application endpoint; non-root, dropped capabilities and read-only root constrain exposure. |
| CVE-2026-9538 | perl-base `5.40.1-6+deb13u1` | Affected Archive::Tar module absent in recorded probes; backup uses Python tarfile. Scanner source-package match retained. |
| CVE-2026-76642 | util-linux family `2.41.5-0+deb13u1` | No application mount-helper workflow or SYS_ADMIN capability; no host devices mounted. |
| CVE-2026-78408 | Same util-linux family | No privileged `nsenter`, namespace-joining or host-cgroup workflow. |
| CVE-2026-78409 | Same util-linux family | No relevant authorized fstab/subdirectory-mount operation inside services. |
| CVE-2026-78410 | Same util-linux family | No restricted bind-mount operation driven by untrusted container input. |

Locally verified controls include non-root users, read-only roots, dropped capabilities, no-new-privileges, file-mounted secrets, authenticated Qdrant with separate permissions, no API/Qdrant host ports and loopback-only UI access. These reduce exposure; they do not patch the packages or confer risk acceptance. SQLite vulnerable code is retained for compatibility. Trusted host/operator compromise can still expose secrets/data, and changed workflows could make previously unused code reachable. Qdrant's private same-host HTTP is not TLS, and the application has no independently verified multi-user authorization boundary.

The proposed Mumbai ARM64 EC2/Compose architecture, encrypted storage, zero-ingress security group and private SSM access remain **plans**, not verified deployed controls. Host/AMI security, effective IAM, network policy, capacity and cloud restore remain unverified. No present cloud-release recommendation or spending approval is inferred from the local evidence.

## Privacy, ownership and document verification

The recorded privacy audit found only the intentionally synthetic credential-in-URL fixture in actual JUnit names, repeated across Git scopes. Its raw exit code remains 1; [the explicit false-positive assessment](evidence/review-corrections/privacy-review.json) does not suppress a real credential or grant a security exception. Private configuration/history, databases and model weights remain outside the review package. Package checksums and the candidate commit are preserved.

**Only public file created for this task:** `reports/milestone-final-decision.md`. Application functions/classes, endpoints, database schemas, dependencies, runtime configuration, evidence and ZIP files are unchanged. Codex authored this consolidation and the earlier corrections; the user supplied requirements, manager decisions and independently reported review findings. No independently user-written code or new human evaluation is claimed.

**Fresh checks for this record:** `git status --short`, `git rev-parse HEAD`, targeted source/evidence reads, `git diff --check`, and `PYTHONPATH=src <existing-venv>/bin/python .private/review-corrections/verify_decision_record.py`. The local read-only document validator verifies all 13 IDs, both runtime index/config identities, scan/lock agreement, source/evidence immutability, 25 evidence checksums, the ZIP checksum, local document links and absence of known private values/patterns in this record. These checks passed; they are documentation/integrity checks, not pytest, browser, Docker or vulnerability-scan executions. No network service or paid API was contacted.

Interview concepts retained for later study: lexical parsing versus complete intent validation; filtering before top-k; exact arithmetic versus presentation; image identity versus scan identity; synthetic tests versus genuine-source evaluation; and risk assessment versus authorization. No learner assessment is requested now.

## Next single action

Deliver this final record to the master project manager and stop. There is no automatically scheduled next feature or deployment milestone. Any later external action needs explicit scope/authorization; deployment additionally needs explicit residual-risk acceptance and resource/cost approval. A later material advisory, supported patch, image/configuration change or access expansion would reopen the relevant security review. None authorizes work automatically or justifies repeating the current completed scan solely for this documentation task.

## Evidence Needed for Verification

Use the unchanged corrections bundle, final candidate hash and linked handoff to review the accepted results. Confirm recorded images against the lock and scan metadata; review the bounded parser coverage and all 13 residual findings. No further local execution evidence is claimed necessary solely for this consolidation. Before any future deployment, obtain explicit approvals and collect new-host identity, IAM/network, integrity, smoke and recovery evidence within that separately authorized task. Those approvals and cloud results do not exist in this record.
