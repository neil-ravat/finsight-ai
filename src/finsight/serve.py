"""Start one existing local service using validated private .env settings."""

import argparse
import subprocess
import sys
from contextlib import nullcontext

from finsight.config import PROJECT_ROOT, get_settings
from finsight.lifecycle import storage_lock
from finsight.readiness import readiness


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("service", choices=["api", "ui"])
    args = parser.parse_args(argv)
    settings = get_settings()
    if args.service == "api":
        import uvicorn

        if settings.mode == "container" and not settings.qdrant_url:
            raise ValueError("Container API requires vector service configuration.")
        guard = storage_lock() if settings.mode == "container" else nullcontext()
        with guard:
            if settings.mode == "container" and readiness()["status"] == "unavailable":
                raise RuntimeError("A validated data generation is required before serving.")
            uvicorn.run(
                "finsight.api:app",
                host=settings.api_host,
                port=settings.api_port,
                workers=1,
                reload=False,
                log_level=settings.log_level,
                access_log=False,
            )
        return 0
    return subprocess.call(
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            str(PROJECT_ROOT / "streamlit_app.py"),
            "--server.address",
            settings.ui_host,
            "--server.port",
            str(settings.ui_port),
            "--server.headless",
            "true",
            "--browser.gatherUsageStats",
            "false",
            "--client.showErrorDetails",
            "none",
        ],
        cwd=PROJECT_ROOT,
    )


if __name__ == "__main__":
    raise SystemExit(main())
