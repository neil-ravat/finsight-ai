# FinSight AI — Independent Review Corrections

**Milestone ID:** REVIEW-CORRECTIONS · **Date:** 30 November 2026

**Outcome:** Requested corrections verified locally. Candidate implementation: `4be1413d38f822bacac338c57709ba33e7362e68`, on `codex/independent-review-corrections`, following `e78647e41c71f7315db0287c5b567544fe9e38a6`. This report and its evidence are recorded in the subsequent evidence-only checkpoint. Nothing was pushed; no AWS resources, paid provider calls or new review ZIP were created.

## 1. Planned requirements

Include the existing Streamlit theme in the container; correct formula/muted contrast; verify desktop and 390/320px views. Reject the three demonstrated unsupported financial requests without partial answers. Apply filing-date eligibility before retrieval ranking. Reconcile scan/image identifiers, scan the rebuilt candidate, and rerun regression, numerical, citation and container checks without expanding the genuine corpus.

## 2. Implemented behavior

- The Docker context allows only `.streamlit/config.toml` from that directory, and the runtime copies it. Existing light-theme typography/colors now load in the actual container. Formula text explicitly uses the existing ink color. Sampled contrast: formula **13.66:1**, muted text **5.93:1**; not a complete accessibility audit.
- Net profit margin growth, revenue in EUR and revenue plus EPS return `status: unsupported`, an explanation, empty facts/sources and no calculation. Explicit USD revenue still works. No currency conversion, EPS calculation or margin-growth calculation was added.
- `as_of` is inclusive and applied before ranking/limiting in both backends. Synthetic multi-filing tests deliberately rank three future passages ahead of an eligible older passage, then verify that the older passage survives the cutoff. Other filters and no-eligible-document behavior remain covered.
- Scan records now distinguish Trivy `ArtifactID`, `Metadata.ImageID`, OCI index and config digests. The old package mislabeled `ArtifactID` as the deployment image ID; its raw `Metadata.ImageID` already matched the old release lock. The old ZIP is preserved; the new reconciliation record supersedes that label.

## 3. Changed files

| Files | Purpose |
| --- | --- |
| `.dockerignore`, `Dockerfile`, `assets/research.css` | Theme inclusion and formula contrast |
| `src/finsight/research.py`, `tests/test_research.py` | Unsupported-request handling and regression cases |
| `src/finsight/retrieval.py`, `tests/test_retrieval.py` | Eligibility before ranking and synthetic multi-filing cases |
| `deploy/release-images.json`, `deploy/deployment.env.example` | Exact rebuilt application identity |
| `README.md`, `docs/containers.md`, `docs/aws-security.md`, `docs/aws-deployment.md` | Behavior, cutoff tradeoff and current release/security references |
| This report; `reports/evidence/review-corrections/` | Terminal output, JUnit, evaluations, scans, runtime/browser/privacy evidence and checksums |

## 4. Functions, contracts and storage

Changed `ResearchService._financial`, `ResearchService._qualitative`, `SearchRequest`, `keyword_search` and `search_filings`. `/search` accepts the additive optional date field `as_of`; `/ask` passes its existing cutoff through. Response schemas are unchanged. No financial arithmetic, SQL, database schema, document extraction, citation-generation or embedding-model changes. No new dependency or framework.

## 5. Actual execution results

All results below were executed for this correction pass on **30 November 2026**, unless explicitly labeled historical. [commands.json](evidence/review-corrections/commands.json) records commands, timestamps, exit codes, durations and captured output, including superseded attempts. Private executable/mount locations are replaced with role placeholders. `PYTHONPATH=src` and private secret-file locations were supplied locally, never committed.

| Check | Actual result |
| --- | --- |
| Before-fix focused regression, final fixtures | **13 failed, 33 passed** in 1.26s; demonstrates the defects |
| Native full suite | **193 passed, 1 warning**, 3.49s, exit 0 |
| Final Linux ARM64 test image | **193 passed, 1 warning**, 5.93s, exit 0; actual JUnit has 193 cases, 0 failures/errors/skips |
| Ruff / formatting / Git whitespace | Passed; 4 changed Python files already formatted |
| Separate backup restore + offline lifecycle | Restore succeeded into disposable storage; **10/10** cache checks, **924** observations, **144** chunks |
| Numerical and citation evaluation | **7/7** exact numerical cases; **27/27** citation-integrity checks |
| Answer evaluation | **6/6** quote support; **6/6** reference coverage; **7/7** abstention |
| Retrieval development set | Keyword hit@3 **6/6**; semantic **5/6**, known assembly miss remains |
| Existing actual-container HTTP smoke | **18 passed** |
| Additional actual-container HTTP checks | **8 passed**: three unsupported requests, four cutoff/backend combinations and invalid-date rejection |
| Qdrant authentication/permissions | No key: **401**; read key: read **200**, write **403**; 144 indexed points |
| Readiness outage/recovery | **200 → 503 → 200**; unavailable semantic retrieval fails closed while financial/keyword capabilities remain available |
| Browser on corrected container | Desktop **1280px**, mobile **390px/320px** verified; wrapping without formula overflow; EUR response clears prior calculation |

Core executed commands (replace the documented private-location placeholders before reuse):

```sh
PYTHONPATH=src <existing-venv>/bin/python -m pytest -q
docker build --platform linux/arm64 --target runtime -t finsight-ai:review-corrections-arm64 .
docker build --platform linux/arm64 --target test -t finsight-ai:review-corrections-test .
docker run --rm --network none --platform linux/arm64 --mount type=bind,source=<private-evidence-dir>,target=/evidence sha256:50c591649e69062e7c4623214786cb9ada469a9e2c932cd8334dde27191db0bc python -m pytest -q --junitxml=/evidence/pytest-arm64.xml
docker compose -p finsight-review-corrections -f compose.yaml -f deploy/compose.ec2.yaml run --rm prepare python -m finsight.lifecycle
docker compose -p finsight-review-corrections -f compose.yaml -f deploy/compose.ec2.yaml exec -T ui python scripts/smoke_demo.py --api-url http://api:8000 --ui-url http://127.0.0.1:8501 --output /tmp/http-review-corrections.json
python3 deploy/verify_images.py --project finsight-review-corrections
```

The historical 179-test baseline is preserved and expanded by 14 collected regression cases. Unit tests use synthetic financial fixtures, synthetic multi-filing documents and deterministic test embeddings; passing them is not live-provider validation. Container evaluations use the existing genuine cached Apple evidence. No fresh SEC ingestion occurred. The manager's independent review is historical/user-reported; this pass is Codex-executed, not independent human evaluation.

Both suite runs report the existing Starlette/httpx TestClient deprecation warning. Initial lint/format checks failed and were corrected before the final rebuild. An evidence collector initially assumed Docker always reported the config digest; it was corrected to handle the locked index/config representations and rerun. These attempts are retained, not counted as final success.

## 6. Image identity and fresh security results

| Image | Tested/scanned deployment index/reference | OCI config digest |
| --- | --- | --- |
| Application | `sha256:cffaeaf6eaa188920953cd5ab90806ddd71d8285896caf18dcd0cb748a66e82e` | `sha256:2f9a518d5bd7916c9f8f7b06c727604456c36e0171debfbd1534accb354e6e7d` |
| Qdrant | `sha256:f10c11bbc1f74a2c6b4a7ccd09a62a6975899bd6761a6a998983abd5ef1096d4` | `sha256:704c902db8c55b2a5baa849f2c12e946f604c833381f85072c3c8506e0000541` |

Both are Linux ARM64. Final ARM64 test image: `sha256:50c591649e69062e7c4623214786cb9ada469a9e2c932cd8334dde27191db0bc`. Running API/UI source and configuration matched **37 working-tree file hashes**. Loaded/running image identities and layer digests match the lock. The earlier working local demo and prior release images were preserved separately.

Trivy **0.76.2**, database updated **2026-11-30T07:04:32Z**, downloaded during this pass. Both final runtime images were scanned against that same freshly downloaded database, without severity exclusions or advisory ignores. Application: **0 critical, 53 high occurrences**. Qdrant: **0 critical, 52 high occurrences**. Combined: **13 distinct high advisory IDs**, **105 occurrences**, **0 fixed versions reported**. All high findings have recorded applicability/control assessments. Lower-severity findings also remain in the full scan results.

[security-assessment.json](evidence/review-corrections/security-assessment.json) records package/version, advisory, fix availability, runtime need, exposure, controls and source links. Package/version records match 4C; that historical exposure assessment was reviewed against unchanged workflows and freshly verified controls. This is not a fresh review of every vendor webpage or a guarantee that no patch exists outside the scanner database. [image-identity-reconciliation.json](evidence/review-corrections/image-identity-reconciliation.json) records the exact old/new mapping.

The **new application image has no inherited security acceptance**. The 13 residual advisories remain risks for explicit review; no cloud risk acceptance or resource/cost authorization was inferred. Existing controls were retested: non-root users, read-only roots, dropped capabilities, no-new-privileges, secret isolation, authenticated Qdrant, no API/Qdrant host ports and a loopback-only UI. AWS remains unprovisioned.

## 7. Privacy and repository verification

The existing security audit checks working files, staged files and Git objects. Its raw exit code is **1** because the actual JUnit testcase name contains an intentionally synthetic credential-in-URL rejection fixture from `tests/test_container_runtime.py`. That one fixture can appear in multiple Git scopes. The original JUnit is retained unchanged; no scanner ignore was added. Supplemental review verifies this specific false positive and scans known private values, workstation paths and screenshot metadata. See [privacy-review.json](evidence/review-corrections/privacy-review.json) for exact scopes/counts and exclusions.

No actual SEC contact, private secret, workstation path or private-history import was found in this bounded review. All 18 tested Git exclusions hold. Original private HEAD, tracked files and `.env` are unchanged; new commits use GitHub noreply identity. Docker's exported build context contains the safe theme and excludes a synthetic Streamlit-secrets probe. Runtime logs contain no tested private values. Scan copies remove upstream package-maintainer contact metadata only; vulnerability records remain unchanged, with raw/sanitized hashes recorded.

## 8. Limitations and design tradeoffs

Keyword remains the default. The genuine corpus is unchanged; six retrieval development questions do not establish generalized quality. Semantic assembly retrieval still misses its annotation. Date eligibility uses existing ISO filing dates and Qdrant eligible-ID filtering before ranking, avoiding schema/reindex changes; generating an ID list is linear in corpus size and is suitable only for this bounded corpus. A larger corpus would merit indexed date payloads in a separately authorized change.

Routing is a bounded deterministic parser, not a complete natural-language capability checker. The demonstrated unsupported operations and specified variants are covered; arbitrary paraphrases/currencies are not exhaustively recognized. No currency conversion, EPS or margin-growth calculation is implemented. Live LlamaParse and live LLM reasoning remain unverified; RAGAS is not measured; remote deployment is not implemented. Browser evidence covers the tested viewports/browser, not every browser or a full accessibility audit.

## 9. Implementation ownership

Codex generated these code changes, regression tests, documentation and evidence collectors and executed the checks. The user supplied requirements and the manager's independent findings. No user-written implementation is claimed for this pass. Existing independently reported financial/checksum review is not relabeled as a fresh Codex or human review here.

## 10. Interview concepts

Eligibility filtering must precede top-k ranking to preserve historical recall. Unsupported compound requests must not silently produce partial financial answers. Presentation formatting is separate from exact Decimal arithmetic. Container theme files, image index/config digests and scanner artifact identifiers have different roles. Synthetic regression, genuine cached-source evaluation and independent human review support different claims.

## 11. Next single action

Return this bounded correction candidate and evidence to the project manager for independent review. Development stops here. No new feature milestone is started. Publication requires explicit authorization; AWS additionally requires explicit residual-risk acceptance and resource/cost authorization. The preserved local demo remains available for review; its corrected isolated UI was verified at loopback port 8514.

## Evidence Needed for Verification

- Parse [pytest-arm64.xml](evidence/review-corrections/pytest-arm64.xml) and compare both final terminal outputs with [commands.json](evidence/review-corrections/commands.json).
- Review the source candidate `4be1413d38f822bacac338c57709ba33e7362e68` and the 14 added collected regression cases; independently rerun the desired subset.
- Compare [evaluation.json](evidence/review-corrections/evaluation.json), [cache.json](evidence/review-corrections/cache.json), [HTTP results](evidence/review-corrections/http.json), [correction HTTP results](evidence/review-corrections/correction-http-results.json), and [runtime controls](evidence/review-corrections/runtime-security.json).
- Inspect [desktop](evidence/review-corrections/desktop-evidence.jpg), [390px](evidence/review-corrections/mobile-390.jpg), [320px](evidence/review-corrections/mobile-320.jpg), [unsupported EUR](evidence/review-corrections/unsupported-currency.jpg), and [browser measurements](evidence/review-corrections/browser.json).
- Reconcile the full sanitized scans against the release lock and independently assess residual risks. Check [SHA256SUMS](evidence/review-corrections/SHA256SUMS); the final evidence checkpoint hash is delivered with this handoff.
