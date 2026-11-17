# Local release verification

Checked on 17 November 2026 by Codex on a separate sanitized source checkout.
All application source, tests, styles, scripts and dependency definitions are
unchanged from the tested local application. Only publication documentation and
the selected evidence bundle differ. This is a local MVP, not a deployment or
production-readiness assessment.

## Fresh checks on this source snapshot

The environment was recreated with `uv sync --locked`, Python 3.14.2 and the
existing dependency lockfile. No optional extras or credentials were required.
An initial sandboxed uv attempt hit a macOS system-configuration panic; offline
retries lacked a pinned wheel. The normal locked install succeeded with network
access. No dependency versions were changed.

Private configuration was supplied through process variable `FINSIGHT_ENV_FILE`
pointing outside the repository. Runtime SEC, database and model caches were
copied to a separate local validation directory, also outside this repository.
The repository contains neither that configuration nor those caches. Paths below
use `<private-validation>` instead of actual workstation locations.

| Command | Actual result |
| --- | --- |
| `.venv/bin/ruff check .` | Exit 0; all checks passed. |
| `.venv/bin/ruff format --check .` | Exit 0; 41 files already formatted at the time of the captured run. |
| `.venv/bin/pytest -q` | Exit 0; **161 passed, 1 warning in 7.51s**. |
| `.venv/bin/finsight prepare --offline` | Exit 0; 924 observations, 0 new inserts, 144 chunks; current index reused. |
| `.venv/bin/python scripts/audit_cache.py --output <private-validation>/publication-cache.json` | Exit 0; all 10 consistency checks passed. |
| `.venv/bin/python -m finsight.evaluate_mvp --output <private-validation>/publication-evaluation.json` | Exit 0; numerical 7/7, citation integrity 27/27, quote support 6/6, reference coverage 6/6, abstention 7/7. Keyword reference hit@3 6/6; semantic 5/6. |
| `.venv/bin/finsight serve api` and `.venv/bin/finsight serve ui` | Both started on separate loopback validation ports. |
| `.venv/bin/python scripts/smoke_demo.py --output <private-validation>/publication-http.json` | Exit 0; **18 local HTTP checks passed**. |
| `.venv/bin/python scripts/audit_security.py --output <private-validation>/precommit-security.json` | Exit 0; **zero findings**, all 18 exclusion probes passed on the staged snapshot. |

The security audit was supplied the real private SEC identity for known-value
matching; no identity value was recorded in its output. Additional checks found
no unexpected email addresses in the selected files and no EXIF metadata in the
four included screenshots. The screenshots depict prior local presentation
checks; they are not screenshots of a deployed service.

Unit tests use synthetic fixtures and mocked providers. Cache/evaluation/smoke
checks use genuine previously retrieved SEC evidence. No new live SEC source
download or live optional-provider call was made in this pass. The known
Starlette TestClient deprecation warning and a nonfatal sandbox ONNX telemetry-ID
warning remain. These checks are not a comprehensive security certification or
an independent human evaluation.

## Evidence

- [Captured commands and terminal output](evidence/publication-terminal.txt)
- [Fresh numerical, citation and retrieval evaluation](evidence/publication-evaluation.json)
- [Fresh cache audit](evidence/publication-cache.json)
- [Fresh HTTP smoke results](evidence/publication-http.json)
- [Earlier numerical/retrieval baseline](evidence/m07-baseline-evaluation.json)
- [Model hashes used by the cache audit](evidence/m04-retrieval.json)

The six retrieval questions form a development set. Semantic retrieval still
misses the annotated outsourcing-assembly passage; keyword search remains the
default. Live LlamaParse and LLM assistance are unverified; RAGAS faithfulness
is unmeasured. Market data and remote deployment are not implemented. Exact
Decimal calculations, SEC citations and the bounded orchestration are retained.

## Ownership

Implementation, tests and tool-operated validation were generated/performed by
Codex under user requirements. No independently human-written implementation
or independent human evaluation is claimed.
