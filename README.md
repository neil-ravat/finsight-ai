# FinSight AI

A local financial research assistant that answers bounded questions about Apple using SEC filings and XBRL financial facts. It combines document retrieval with exact financial calculations and links answers back to their evidence.

**Python · FastAPI · Streamlit · DuckDB · Qdrant · Docker Compose**

![FinSight research workspace showing a calculation and SEC sources](reports/evidence/review-corrections/desktop-evidence.jpg)

## What it does

- Retrieves filing passages with keyword or semantic search and filters by filing, section and date.
- Queries supported USD financial facts with bound SQL and calculates revenue/net-income growth and single-year net profit margin using `Decimal`.
- Displays source periods, SEC citations, calculation operands and formulas; exports evidence as JSON with exact decimal strings.
- Returns explicit unsupported or unavailable responses for tested out-of-scope requests, including EUR revenue, revenue plus EPS and net profit margin growth.
- Runs natively or in a local Compose stack with authenticated Qdrant, private service networking and read-only serving data.

Example questions: **“Apple revenue growth from 2025 to 2026”**, **“Apple net profit margin in 2026”**, and **“Explain Apple's tariff risks.”**

## How it works

```text
Streamlit → FastAPI → constrained Python router
                       ├─ XBRL facts → DuckDB → Decimal calculation
                       └─ filing sections → keyword / Qdrant retrieval → cited excerpts
```

SEC ingestion preserves accession numbers, reporting/filing dates, original URLs and hashes. The core workflow uses local filing extraction and deterministic answers. Keyword search is the default; semantic retrieval uses local BGE embeddings. Optional LlamaParse and LLM adapters are not required for the demonstrated workflow.

[Container architecture and operations](docs/containers.md) · [API implementation](src/finsight/api.py) · [Financial tools](src/finsight/facts.py) · [Research router](src/finsight/research.py)

## Run locally

Use Python 3.11+ and [uv](https://docs.astral.sh/uv/). Dependencies are locked in `uv.lock`.

```sh
uv sync --locked
# Preserve an existing private configuration.
test -f .env || cp .env.example .env
chmod 600 .env
```

Set `SEC_USER_AGENT` in your private `.env` to a descriptive project/name and your real contact email. SEC requires no API key. Keep optional provider keys blank; the core workflow needs no paid provider.

```sh
# First preparation downloads SEC sources and public embedding weights.
uv run finsight prepare
# Later, reuse existing sources/model caches without network downloads:
uv run finsight prepare --offline

# Run in two separate terminals:
uv run finsight serve api
uv run finsight serve ui
```

Open [the local UI](http://127.0.0.1:8501) or [API docs](http://127.0.0.1:8000/docs). Keep one native API worker and stop serving before ingestion/reindexing. A new source refresh may change the corpus; recorded results below describe the reviewed snapshot. Runtime data, credentials and model weights are intentionally absent from Git.

For Docker, follow the [Compose guide](docs/containers.md). Container preparation uses existing caches offline; source publication does not deploy the application or publish images.

## Recorded verification

The accepted local candidate was tested on **30 November 2026**. These are recorded results, not a hosted CI badge or a new run on every README update.

| Check | Result |
| --- | --- |
| Native and Linux ARM64 pytest | 193 passed in each environment |
| Actual-container HTTP checks | 18 standard + 8 correction checks passed |
| Numerical / citation integrity | 7/7 numerical cases; 27/27 citation checks |
| Cache consistency | 10/10 checks; 924 financial observations, 144 chunks |
| Six-question retrieval development set | Keyword hit@3: 6/6; semantic: 5/6 |
| Browser presentation | Desktop, 390px and 320px verified on the corrected container |

Unit tests use synthetic/mocked fixtures; separate container evaluations use genuine cached SEC evidence. The small retrieval set is not held out and does not establish general retrieval quality. One TestClient deprecation warning remains.

[Actual JUnit](reports/evidence/review-corrections/pytest-arm64.xml) · [Terminal output](reports/evidence/review-corrections/regression-arm64-final-terminal.txt) · [Evaluation](reports/evidence/review-corrections/evaluation.json) · [Correction handoff](reports/milestone-review-corrections.md)

To run the regression suite locally: `uv run pytest -q`.

## Scope and limitations

- Apple-only, dated evidence: reviewed 10-K `0000320193-26-000026`, filed 3 November 2026, with Items 1A and 7 indexed. This is not live market data or investment advice.
- The financial parser has a finite vocabulary. Arbitrary paraphrases, currencies and compound requests are not comprehensively validated. Currency conversion, EPS and margin-growth calculations are unsupported.
- Semantic retrieval still misses the assembly annotation in the development set. No hybrid retrieval or generalized quality claim is made.
- Live LlamaParse and LLM-assisted reasoning are unverified; RAGAS faithfulness is unmeasured. No market-data provider or remote deployment is implemented.
- Recorded 30 November runtime scans have zero critical findings and **13 distinct residual high advisory IDs** across both images. Their risks have not been accepted. Public source availability is not deployment or production-security approval.

[Final accepted decision and limitations](reports/milestone-final-decision.md) · [Security evidence](reports/evidence/review-corrections/security-assessment.json) · [Exact release images](deploy/release-images.json)

## Development and source use

Codex generated the implementation and tests under project-owner requirements, with manager review and documented verification. No independent human implementation or comprehensive human evaluation is claimed.

This is a public source portfolio; no open-source license has been selected for the project. Dependencies, models and cited third-party material retain their own terms. See [source and licensing notes](docs/SOURCE_AND_LICENSES.md). FinSight is not affiliated with or endorsed by Apple or the SEC.
