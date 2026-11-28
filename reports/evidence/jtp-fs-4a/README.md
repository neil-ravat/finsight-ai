# JTP-FS-4A verification evidence

Recorded by Codex on 28 November 2026; UTC timestamps. This is local automated evidence, not independent human evaluation or a production certification.

`commands.json` contains exact argument strings, terminal output and exit codes from the build, preparation, test, smoke, outage and recovery commands. Host-specific directory roots are replaced with `<private-repository>`, `<public-development>` or `<user-home>`; no actual credential values are included. Native tests used `PYTHONPATH=src` and the existing locked virtual environment. Compose commands used `FINSIGHT_UI_PORT=8510` and a private `FINSIGHT_SECRETS_DIR`.

The only expected nonzero exit in that command ledger is the active-serving lock rejection. Configuration-failure results are separately listed in `config-failures.json`; three rejected startup attempts intentionally exited 1. All successful checks have their own actual output. Older interim runs are clearly distinguished by phase/time; the final tests are `final-linux-tests` and `final-native-tests`, and the final HTTP run is `final-packaged-http`.

The stdin probe bodies corresponding to `docker compose exec -T ... python -` are preserved without real secrets:

| Phase | Container | Stdin source |
|---|---|---|
| `warm-requests` | `ui` | `probes/integration.py.txt` |
| `ui-render` | `ui` | `probes/ui_probe.py.txt` |
| `release-auth` | `api` | `probes/vector_auth.py.txt` |
| `vector-outage` | `ui` | `probes/outage.py.txt` (only after stopping Qdrant, then recovering it) |
| Image content inspection | Standalone runtime image, no mounts/network | `probes/image_probe.py.txt` |

Example replay of a nondestructive probe: `docker compose exec -T ui python - < reports/evidence/jtp-fs-4a/probes/integration.py.txt`. Follow `docs/containers.md` for setup and maintenance. Do not run outage/restore steps against an unrelated project.

`cache.json` and `evaluation.json` were produced by the validated offline generation; full results include genuine cached SEC provenance and exact Decimal strings. `retrieval-parity.json` compares the six-question JTP-FS-1 run against this generation, including ordered chunk IDs. This is development-set parity, not a general performance claim. `http.json` captures a completed 18-check run; the later final packaged run reproduced its pass count.

`resource-samples.json` holds the raw Docker CLI samples. Phase labels may lag the actual operation; use `resources.json`, which selects windows from measured command timestamps. It states sampling limitations, environment and concurrency conditions. `storage.json` uses allocated KiB; image size fields are Docker-reported, not unique disk usage.

`implementation-security.json` is the pre-implementation-commit scan. `handoff-security.json` is the later handoff-stage scan, and `repository-safety.json` checks original history/configuration preservation and known private values. Security findings are redacted/count-only. Docker context, image environment, log privacy and network inspection have separate artifacts. Secret values, runtime databases, models and original private Git objects are excluded.

`manifest.json` hashes all other artifacts in this directory (the manifest intentionally excludes itself). The final local checkpoint hash is given in the delivery message, not recursively embedded in its own contents.
