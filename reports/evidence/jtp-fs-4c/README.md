# JTP-FS-4C evidence

Fresh local checks performed on 28 November 2026. `commands.json` contains captured argv, exit codes, durations and redacted output, including unsuccessful attempts. File paths identifying the workstation are replaced with role placeholders; credential values never enter reports. The ignored capture helper supplies private secret-file paths, the exact release image IDs, and loopback test ports (8512 for the release project, 8513 for the restore project). Native corrected regression requires `PYTHONPATH=src`; security audit also uses private `FINSIGHT_ENV_FILE`. Commands using Python stdin read `deploy/check_runtime.py`.

- `vulnerability-triage.json`: baseline/current counts, all 252 high/critical occurrence records, 60 baseline and 13 final distinct IDs, versions, fixes, runtime assessments, Debian stable/unstable status and source links. Raw scan SHA-256 values bind the ignored local Trivy reports. Full raw reports and refreshed DB remain local under `.private/jtp-fs-4c`; no severity ignore/filter was used.
- `build-inputs.json`, `deploy/release-images.json`: pinned upstream inputs and exact tested output OCI index/config/layer identities. The same IDs appear in Trivy and actual running-container evidence.
- `cache.json`, `evaluation.json`, `http.json`: final restored-data checks. The evaluation uses genuine cached SEC filings/companyfacts and a small development question set; not a new live SEC fetch or independent human evaluation. No RAGAS score is claimed.
- `runtime-security.json`: actual running isolation, image IDs, private network and secret-log checks before disposable stack shutdown.
- `backup-verification.json`, `image-archive-verification.json`: private archive hashes, permissions and known-value scanning. Backup host UID 501 reflects Docker Desktop file sharing, not the container UID; serving and backup processes run as UID 10001. All retained archives are ignored/local, not committed/uploaded.
- `negative-policy-tests.json`, `image-negative-tests.json`: 9 policy mutations and 7 synthetic image-verifier failures, separate from the unchanged 179-test regression suite.
- `working-security-result.json`, `repository-safety.json`: bounded privacy/history checks; `publication_ready` in the existing scanner means its privacy checks passed, not authorization to push or clearance for cloud security.
- `deployment-gate.json`: explicit remaining risk/resource authorization boundary.
- `manifest.json`: hashes of evidence files, excluding itself.

Known failed attempts: initial native run selected the original editable package without `PYTHONPATH`; corrected run passed. Compose `run --no-build` is invalid and the guide is corrected. An archive path heuristic matched the public Qdrant model publisher name; corrected checks use the precise runtime directory allowlist and scan file contents. Offline uvx initially panicked inside the macOS sandbox; the cached linter passed outside it. Maintenance during serving deliberately exits 1 before writing. None of these is silently reported as a successful first run.

The final image findings are not accepted exceptions. See the [security assessment](../../../docs/aws-security.md) and [handoff](../../milestone-jtp-fs-4c.md). No cloud resource, paid provider, registry publication or Git push occurred.
