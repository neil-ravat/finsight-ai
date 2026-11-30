# FinSight AI

A working local Apple research assistant. Numerical questions use SEC XBRL facts
in DuckDB and Decimal calculations. Local stabilization and evidence checks were
recorded on November 17, 2026. Qualitative questions retrieve source-linked
excerpts from the original 10-K. FastAPI serves a compact Streamlit research
workspace with exact financial tables, formulas, and a linked SEC evidence panel.

**Verified corpus:** Apple 10-K accession `0000320193-26-000026`, filed November 3,
2026, period ended September 26, 2026. Items 1A and 7 produce 144 chunks. The
Company Facts snapshot contributes 924 observations across four supported metrics.
This is a dated research snapshot, not live market data.

## Start the demo

Run commands from the repository root. Use Python 3.11+ and
[uv](https://docs.astral.sh/uv/); native tests used Python 3.14.2; the hardened Linux ARM64 image uses Python 3.14.10.
Dependencies are pinned in `uv.lock`.

```bash
uv sync --locked
# On a new checkout only; preserve any existing .env.
test -f .env || cp .env.example .env
chmod 600 .env
```

Set `SEC_USER_AGENT` in `.env` to `FinSightAI/0.1 Your Name your-email@example.com`
using your actual contact identity. SEC needs no API key. Set your own identity
locally. Never commit `.env`.

```bash
# Fetch/cache SEC sources, ingest facts, extract sections, and build Qdrant.
# The first build downloads public BGE weights; no paid key is required.
uv run finsight prepare

# Replay with existing SEC/model caches:
uv run finsight prepare --offline

# Terminal 1: exactly one worker for embedded Qdrant/DuckDB.
uv run finsight serve api

# Terminal 2:
uv run finsight serve ui
```

Open [the local demo](http://127.0.0.1:8501) or
[API documentation](http://127.0.0.1:8000/docs). Stop servers with Ctrl+C.
Nothing is deployed publicly. Do not ingest/rebuild while serving requests.
If port 8501 is occupied, set `FINSIGHT_STREAMLIT_PORT="8502"` in `.env` and open
[the alternate local demo](http://127.0.0.1:8502). Installed commands also work via `.venv/bin/...`.

## Examples

```bash
uv run finsight ask 'Apple revenue in 2026'
uv run finsight ask 'Apple revenue growth from 2025 to 2026'
uv run finsight ask 'Apple net profit margin in 2026'
uv run finsight ask 'Why did iPhone net sales increase in 2026?'
uv run finsight ask 'Where does Apple rely on outsourced manufacturing?' --backend semantic
uv run finsight facts query --metric assets --period-end 2026-09-26 --period-type instant
uv run finsight --offline --form 10-K --limit 1 --json
```

The checked snapshot returns FY2026 revenue USD 478,834,000,000, revenue growth
from FY2025 of 15.06%, and FY2026 net profit margin of 27.60%. Answers retain
dated filing citations, observations, and calculation operands/formulas.
JSON preserves exact decimals as strings.

## Research workspace

Choose an example or enter a question, keep **Keyword** as the default filing
search, and select **Research**. **Research options** contains an optional latest
filing date and AI-assisted excerpt selection (disabled when unconfigured).
The date is a filing cutoff, not the financial reporting period.

Reported amounts appear in right-aligned USD tables with their actual period
dates. Calculated percentages have a clear text headline. Visible formulas group
digits and remove insignificant trailing zeros; on mobile they break before the
division step. The service's original formula, operands and full Decimal result
remain unchanged in JSON. The UI never recomputes ratios or scales amounts. Citation numbers lead to the
adjacent evidence panel, whose links open original SEC filing records or sections.
**Inspect source records** exposes XBRL concepts/Company Facts links or verbatim
excerpts, source offsets and hashes. **Export answer & evidence (JSON)** preserves
the API response, including exact Decimal strings.

Each result identifies its submitted question and filters. Editing a question
does not relabel the previous answer; a failed submission clears it. On narrow
screens, panels stack and reporting periods move below metric names to keep
the values visible. **Data coverage** documents scope and unavailable capabilities.
The filing header is derived from one indexed API search hit, cached for 60 seconds;
it is not a filing catalog or a statement that all facts use that accession.
Each fact/source carries its own filing and reporting dates.

Screenshots from the local presentation checks: [desktop result](reports/evidence/m08-polish-desktop.jpg),
[filing evidence](reports/evidence/m08-desktop-evidence.jpg),
[390px result](reports/evidence/m08-polish-390.jpg),
[320px result](reports/evidence/m08-polish-320.jpg).
These show the local application, not a hosted deployment.

## Minimal architecture

```text
SEC submissions -> dated metadata -> original HTML + SHA-256
                                       |
                          local extraction: Items 1A and 7
                                       |
                               source-aware chunks
                                 |-> BGE embeddings -> local Qdrant
                                 |-> BM25 keyword baseline

SEC Company Facts -> validated observations -> DuckDB DECIMAL

Streamlit -> FastAPI -> constrained Python router
                         |-> exact facts + Decimal calculations
                         |-> retrieval + verified verbatim excerpts
                         |-> explicit unavailable/unsupported responses
```

The optional LlamaParse adapter caches an independent parse for verification;
it has not replaced the local extraction. Optional LLM assistance selects only
existing verbatim quotes. There is no unrestricted generated SQL or code,
prediction system, hybrid search, or autonomous agent framework.

| Module / dependency | Purpose and choice |
| --- | --- |
| `sec.py`, `models.py` / HTTPX, Pydantic | SEC-only HTTPS, validation, provenance, mockable HTTP. |
| `facts.py` / DuckDB, Decimal, pytz | Bound SQL and exact money; pytz supports timestamp conversion. |
| `documents.py` / BeautifulSoup | Local extraction using original TOC anchors and raw table cells. |
| `llamaparse.py` / optional llama-cloud | Current v2 API; cache input hash, settings, SDK version, response. |
| `retrieval.py` / FastEmbed, Qdrant | Local vectors, metadata filters, separate keyword baseline. |
| `research.py`, `responses.py` | Bounded routing, exact calculations, sourced excerpts, optional LLM. |
| `api.py`, `streamlit_app.py`, `ui.py` / FastAPI, Streamlit | Typed HTTP boundary, presentation-only research workspace, citations and export. |
| `evaluate*.py`, `ragas_eval.py` / pytest, optional RAGAS | Deterministic checks and an opt-in LLM judge. |
| Ruff, Hatchling, uv | Lint/formatting, package build, dependency lock. |

Embedding model: [BAAI/bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5),
MIT license, 384 dimensions. Recorded build: FastEmbed 0.9.1, Qdrant client 1.20.0.
Model hashes are in `reports/evidence/m04-retrieval.json`.

Chunks preserve complete sentence spans and their original normalized-text offsets,
with a 180-word limit and whole-sentence overlap targeting 30 words. Overlong runs
are split for retrieval but excluded from complete-sentence quotations. Abbreviation
handling is conservative and can join adjacent sentences. Excerpts are selected
across the top three retrieved chunks and deduplicated. The query uses the
[BGE model card's instruction](https://huggingface.co/BAAI/bge-small-en-v1.5);
a bounded comparison found no hit@3 difference from that instruction on our six
questions. No model, reranker, hybrid framework or question-specific rule was added.

## HTTP interface

| Endpoint | Input / behavior |
| --- | --- |
| `GET /health` | Process status, artifact presence, LLM configuration; not a quality check. |
| `POST /ask` | `question`, `backend`, optional `as_of`, `use_llm`. |
| `POST /facts` | Whitelisted metric, exact end/type, optional start/accession/as-of. |
| `POST /search` | Query plus ticker, form, section, report date, accession, limit, backend. |
| `POST /tables` | Accession, section 7, exact row label; raw cells require unit/header verification. |
| `GET /market-data` | Explicitly unavailable; no licensed provider configured. |

Invalid/extra input fields return HTTP 422; missing facts return 404, unavailable
stores 503. `/ask` returns a typed status/explanation for missing evidence.
No endpoint accepts SQL or downloads arbitrary URLs.

## Private environment configuration

All application entry points read the root `.env` through `config.py`; no separate
demo environment is needed. Process variables override the file. The supported
file syntax is literal `KEY=value`, with quotes for spaces or `#`, and comments.
Shell expansion, `export`, duplicate/unknown settings and multiline values are
rejected. Do not source this file as a shell script. Restart both services after
editing configuration. This setup is verified in an editable repository checkout.

The setup commands make the local private file owner-readable/writable only;
it is ignored by Git. The public `.env.example` contains empty credentials and
safe local defaults. Your SEC identity stays in the private file; no SEC signup
or key is needed.

| Actual variable | Purpose |
| --- | --- |
| `SEC_USER_AGENT` | Descriptive project/name and real contact identity, sent only with SEC downloads. |
| `FINSIGHT_DATA_DIR` | Shared root for SEC/filing caches, DuckDB, Qdrant, retrieval artifacts and model weights. |
| `FINSIGHT_API_HOST`, `FINSIGHT_API_PORT` | API listener used by `finsight serve api`. |
| `FINSIGHT_API_URL` | Streamlit's API connection; blank derives from the API host/port. |
| `FINSIGHT_STREAMLIT_HOST`, `FINSIGHT_STREAMLIT_PORT` | UI listener used by `finsight serve ui`. |
| `FINSIGHT_LOG_LEVEL` | API log level; access logging is disabled by the launcher. |
| `LLAMA_CLOUD_API_KEY` | Optional LlamaParse credential. |
| `OPENAI_API_KEY` | Optional OpenAI credential for quote selection or RAGAS judging. |
| `FINSIGHT_LLM_MODEL` | Optional Responses structured-output model accessible to the configured account. |
| `FINSIGHT_EVAL_MODEL` | Optional RAGAS judge model; blank falls back to the LLM model. |
| `FINSIGHT_ENV_FILE` | Process-only selector for another private environment file; omit from `.env`. |
| `RAGAS_DO_NOT_TRACK` | Existing process-only RAGAS telemetry opt-out; the evaluator defaults it to `true` before importing RAGAS. |

Relative storage paths resolve from the repository root. Use ignored `data/`
(or its subdirectories) or an absolute directory outside the repository. Existing
CLI path overrides remain available; keep their outputs private. Loopback-only
listeners and a credential-free HTTP loopback API URL are enforced by the supplied
launchers/configuration. One API worker protects embedded storage. There is no
authentication or remote-deployment configuration.

Credentials use Pydantic `SecretStr`; configured credentials and SEC contact are
redacted from standard logging messages/tracebacks. Configuration errors omit
values, provider errors are sanitized, and Streamlit hides exception details.
Configuration is never added to research answers or JSON exports. These controls
do not sanitize arbitrary user-supplied questions, shell history, third-party
native output or external telemetry. Keep keys out of questions and command lines.
Do not enable provider debug logging or place secrets in screenshots.

`.gitignore` excludes environment variants, Streamlit secrets, local overrides,
private-key files, databases, model files, logs and runtime `data/`. Public SEC
URLs and normal source/evaluation files remain tracked. No cloud Qdrant or market
data provider is implemented, so neither has a credential slot.

## Optional credentials

| Setting | Required when |
| --- | --- |
| `SEC_USER_AGENT` | Downloading SEC data; no SEC key. |
| `LLAMA_CLOUD_API_KEY` | Explicit LlamaParse calls. |
| `OPENAI_API_KEY`, `FINSIGHT_LLM_MODEL` | Opt-in quote selection; choose an accessible Responses structured-output model. |
| `FINSIGHT_EVAL_MODEL` | Optional separate judge model; defaults to `FINSIGHT_LLM_MODEL`. |
| Qdrant cloud key | Not needed: embedded local storage. |
| Market-data key | No provider integrated; licensing/timestamp handling remains future work. |

```bash
uv sync --locked --extra parse --extra llm --extra eval
uv run --no-sync finsight documents --llamaparse --section 7
uv run --no-sync finsight ask 'Why did iPhone net sales increase in 2026?' --llm
uv run --no-sync python -m finsight.evaluate_mvp --ragas
```

Explicit optional flags may make paid calls when configured. Normal operation
uses neither a parser API nor an LLM. Without credentials, LLM selection falls
back with a visible status; RAGAS records `not_run`, with no invented score.
SDK surfaces checked: LlamaCloud 2.19.0, OpenAI 2.54.0, RAGAS 0.4.4.
**Live LlamaParse, LLM-assisted answers, and RAGAS scores remain unverified.**
RAGAS brings LangChain/LangGraph transitively into the optional eval environment;
FinSight's orchestration uses plain Python and imports neither framework.

## Verification and measured results

The sanitized source snapshot is tested separately before publication. Commands
and results are recorded in [local release verification](reports/validation.md).
Optional provider credentials are not required for these checks.

```bash
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
# Requires prepared local SEC sources, models, DuckDB, and Qdrant:
uv run python -m finsight.evaluate --output reports/evidence/retrieval-latest.json
uv run python -m finsight.evaluate_mvp --output reports/evidence/evaluation-latest.json
# Stop API before the read-only cache audit; never overlap it with prepare:
uv run python scripts/audit_cache.py
# Optional live SEC URL/source check; four rate-limited requests:
uv run python scripts/audit_sec_sources.py
# Requires both demo servers running:
uv run python scripts/smoke_demo.py
# Read-only publication audit; exit 1 means findings require review:
uv run python scripts/audit_security.py
```

Unit tests use synthetic fixtures and mocked transports; UI tests use AppTest.
Separate end-to-end evaluation uses genuine cached SEC sources. Reference values
and passages were inspected by Codex. Independent human verification is not
claimed. The source snapshot includes recorded numerical and retrieval evidence
in [the publication evaluation artifact](reports/evidence/publication-evaluation.json).

| Check | Actual result | Definition |
| --- | --- | --- |
| Numerical exactness | 7/7 | Exact operands and unrounded calculations; inline XBRL context/unit/scale and Company Facts records checked. |
| Citation integrity | 27/27 | SEC observation identity/URL or section hash/URL/offset match. |
| Verbatim quote support | 6/6 answers | Every quote appears exactly at its source offsets. |
| Answer reference coverage | 6/6 | Answer includes the annotated reference phrase. |
| Abstention | 7/7 | Missing/ambiguous/unsupported evidence gets the expected status. |
| Keyword reference hit@3 | 6/6 | Top three include the reference phrase in its section. |
| Semantic reference hit@3 | 5/6 | Same definition; sentence-aware chunking fixed the tariffs miss. |
| RAGAS faithfulness | Not run | No evaluator credentials. |

These are small **development-set checks**, not a held-out benchmark. Quote
matching does not establish semantic faithfulness or complete answers. Keyword
retrieval remains default. The tariffs answer now contains complete supporting
sentences. Semantic retrieval still misses the annotated outsourcing-assembly
passage in the top ten, preferring related manufacturing-risk passages. Keyword
search retrieves it and the default answer includes it. Every case is saved in
`reports/evidence/m09-evaluation.json`; the earlier baseline remains in
`reports/evidence/m07-baseline-evaluation.json` and `m07-baseline-retrieval.json`.
No held-out or independent human evaluation is claimed.

The source snapshot includes the original model artifact hashes used by the cache
audit. The audit checks all 924 observation records, all 144 Qdrant payloads and
vectors, original HTML, regenerated sections/chunks, signatures and model hashes.
Source downloads need network access and a valid SEC identity. Runtime SEC files,
databases and model weights are intentionally not distributed in this repository.
One nonfatal Starlette TestClient deprecation warning remains.

## Boundaries and failure modes

- SEC requests use a real contact identity, at least one second spacing per
  shared client, and explicit 403/429/errors without retries. Multiple clients
  are not coordinated. Refresh is explicit: `finsight --refresh`, then
  `finsight facts ingest --refresh`. A failed refresh preserves the old snapshot
  without silently treating it as fresh.
- Only `filings.recent` is searched. `prepare` chooses the newest annual report
  in the cached snapshot; refresh can change the corpus and requires new review.
- XBRL coverage: company-wide USD revenue, net income, assets, liabilities.
  Original observations, units, dates, fiscal labels, accession, retrieval time,
  and snapshot hash are retained. Segments and additional metrics are unsupported.
- Annual/quarter/instant contexts are distinct. Period dates take precedence
  over raw `fy` labels on comparative observations. Latest filing within a cutoff
  wins; conflicting values/periods fail. Cutoffs use filing dates, not intraday
  timestamps. Growth discloses differing fiscal-year lengths without normalizing.
- Natural language supports bounded annual questions. Quarterly tools require
  exact dates. Multi-company, segment, forecast and investment advice queries
  are unsupported; general out-of-domain detection is limited.
- Extraction is tested on this Apple layout. Missing TOC boundaries fail; some
  repeated headings/page headers remain. Raw tables need header/unit review.
  The evaluation also checks the five unique numeric references by exact inline-XBRL
  element ID, scale, USD unit, company context, dates, accession and fiscal labels.
- Local Qdrant is serialized in one process. No multiworker/load claim, reranker,
  hybrid fusion or comprehensive retrieval-quality guarantee. Rebuild after
  model/artifact changes. Local derived caches are trusted, not tamper-resistant.
- No authentication or deployment infrastructure; bind to loopback as shown.
  Keys stay server-side. No live market quote or market-data licensing claim.

## Ownership and release scope

All implementation and tests were generated by Codex under user-supplied
requirements. No independently user-written implementation or human evaluation
is claimed. Trace an answer from original evidence through period selection,
DuckDB, calculation, API serialization and citation before presenting the system.

This repository is a sanitized source snapshot. Local private configuration,
runtime caches and internal development reports are excluded. No remote deployment,
production-readiness or live optional-provider verification is claimed. The
application remains a bounded Apple-only local research MVP.

## Official references

- [SEC APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces), [fair access](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)
- [Current LlamaParse SDK](https://developers.llamaindex.ai/llamaparse/parse/getting_started/)
- [Qdrant client](https://github.com/qdrant/qdrant-client), [FastEmbed](https://github.com/qdrant/fastembed)
- [OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
- [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/)
- [Streamlit AppTest](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest)
- [RAGAS faithfulness API](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/faithfulness/)

## Local Docker Compose

An authenticated local Qdrant server, FastAPI, Streamlit and one-off offline preparation are available on the container branch. Follow [the container setup and operations guide](docs/containers.md). The frontend alone binds a host loopback port; runtime data and secrets stay outside images and Git. Native commands remain supported. See the JTP-FS-4A handoff for actual platform, tests and limitations.
# Private AWS deployment preparation

The operator-only AWS plan, security gates and commands are in
[docs/aws-deployment.md](docs/aws-deployment.md). No cloud resources have been created.
Image vulnerability findings must be resolved or explicitly reviewed before deployment.

The JTP-FS-4C container remediation passed the unchanged 179-test suite and local release checks. The candidate images have zero critical and zero fixable high scanner findings; 13 distinct unpatched high advisory IDs remain explicitly assessed. [Security assessment](docs/aws-security.md), [image lock](deploy/release-images.json), and [milestone handoff](reports/milestone-jtp-fs-4c.md). AWS provisioning remains unauthorized and blocked pending residual-risk acceptance.


## Independent review corrections — 30 November 2026

The corrected container includes the existing Streamlit theme and explicit formula text color.
Numerical questions requesting margin growth, non-USD currency conversion or EPS together
with supported facts now return an explicit unsupported response without a partial amount.
Supported single-year margins and revenue/net-income growth calculations are unchanged.
Filing-date `as_of` eligibility is applied before keyword/vector ranking; synthetic multiple-filing
cases test this without adding a genuine filing to the corpus. The `/search` request accepts
an optional validated `as_of` date; existing requests and response shapes remain compatible.

The prior review ZIP is historical. Its scan-summary `image_id` labels used Trivy `ArtifactID`
instead of the deployment identity. The [correction handoff](reports/milestone-review-corrections.md)
and [identity reconciliation](reports/evidence/review-corrections/image-identity-reconciliation.json)
record the distinction and newly scanned candidate. No previous security approval transfers
to a rebuilt image. [Current image lock](deploy/release-images.json).
