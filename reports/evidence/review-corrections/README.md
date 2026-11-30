# Independent review correction evidence — 30 November 2026

Start with [the correction handoff](../../milestone-review-corrections.md). This directory contains fresh execution evidence for the corrected candidate, not another complete project ZIP. Private local paths and known private values are removed from shared terminal records. Actual JUnit testcase content is preserved.

## Evidence map

| Artifact | Meaning |
| --- | --- |
| `commands.json` | Actual subprocess command, UTC completion time, duration, exit code and output. Includes failed/superseded attempts; records ending `-final` identify final builds/scans/tests. |
| `regression-*-final-terminal.txt`, `pytest-arm64.xml`, `junit-verification.json` | Actual final native and ARM64 pytest results; synthetic/mocked unit and in-process tests, not live-provider evidence. |
| `cache.json`, `evaluation.json` | Fresh corrected-container execution against existing genuine SEC caches; not fresh SEC downloads or an expanded corpus. |
| `http.json`, `correction-http-results.json` | 18 existing and 8 additional real container HTTP checks. |
| `correction-http-probe.txt` | Exact Python program supplied over stdin for the extra eight checks; stored as evidence, not runtime application code. |
| `runtime-security.json`, `context-security.json` | Actual image/source/config matches, isolation settings, log checks, and safe Docker-context theme inclusion. |
| `browser.json`, five JPEGs | Actual corrected-container browser states, computed styles/geometries and screenshots at desktop/390/320px. |
| `application-scan.sanitized.json`, `qdrant-scan.sanitized.json` | Full current vulnerability results; upstream package-maintainer contact fields omitted, advisory records unchanged. |
| `security-assessment.json` | Current database timestamp, image identities, raw/sanitized hashes, occurrence/distinct counts, package versions and exposure assessments. No residual risk is accepted. |
| `image-identity-reconciliation.json` | Corrects the historical package's use of scanner ArtifactID as image ID; preserves distinct OCI index/config/scan identifiers. |
| `privacy-review.json` | Supplemental privacy review, with the actual scanner's synthetic JUnit URL-fixture finding explicitly retained. |
| `SHA256SUMS` | SHA-256 for every other file in this evidence directory. |

## Command interpretation and reproduction

Commands were run from the sanitized repository with `PYTHONPATH=src`. Local executable, backup, evidence and secret-file paths are represented by role placeholders; substitute your own approved locations. Container environment selected the exact images in `deploy/release-images.json`, a private secret-file directory, and UI port 8514. It did not enable live SEC ingestion, LlamaParse, LLM or RAGAS calls.

For the recorded `python - ready` and `python - outage` commands, stdin was `deploy/check_runtime.py`. For the eight extra HTTP checks, stdin was `correction-http-probe.txt`. The offline lifecycle runs existing cache audit, preparation and evaluation procedures. The backup restore used the pre-existing protected 4C archive and separate disposable Compose volumes. Reproduction requires your authorized local cache/model/secret material; none is included here.

The first private red-test run used an earlier fixture version and is omitted from this shared collection because its traceback included unnecessary local paths; the final-fixture before-fix run is included and reports 13 failures/33 passes. Initial successful test/build/scan records are retained as historical attempts within this pass; only the final frozen-source image is claimed as the release candidate. The database refresh precedes both final runtime scans; `--skip-db-update` deliberately reuses that freshly downloaded database for a consistent comparison, without disabling scanning.

The initial runtime evidence collector failed because it expected only an OCI config digest where Docker reported the locked index digest. Its corrected run validates both representations against the lock. Initial lint/format errors were fixed before the final image rebuild. The security scanner exits 1 on the synthetic JUnit URL-rejection fixture; this is explicitly reviewed in `privacy-review.json`, not silently suppressed.

Historical 4C scans, the 179-test baseline and the manager's independent review remain historical. Fresh results here are Codex-executed, and the existing six-question retrieval development set is not held out. Vendor exposure assessments were checked against unchanged package versions/workflows and current runtime controls; not every upstream advisory webpage was fetched again.
