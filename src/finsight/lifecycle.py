"""Container storage guard and verified offline preparation. No live providers."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

from finsight.config import PROJECT_ROOT, data_path, get_settings
from finsight.readiness import file_hash


@contextmanager
def storage_lock(*, writer=False):
    import fcntl

    root = get_settings().data_dir
    if writer:
        root.mkdir(parents=True, exist_ok=True)
    try:
        handle = (root / ".access.lock").open("a+" if writer else "r")
    except OSError:
        raise RuntimeError("Prepare the persistent data volume before serving.") from None
    try:
        try:
            fcntl.flock(handle, (fcntl.LOCK_EX if writer else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Storage is in use; stop serving before preparation.") from None
        yield
    finally:
        handle.close()


def prepare_verified(seed=None):
    """Publish a generation marker only after cache and numerical/citation checks pass."""
    with storage_lock(writer=True):
        marker = data_path("generation.json")
        marker.unlink(missing_ok=True)
        if seed is not None:
            seed = Path(seed)
            # Explicit source allowlist: never import embedded Qdrant, logs or credentials.
            for name in ("sec", "filings", "models"):
                if not (seed / name).is_dir():
                    raise RuntimeError("Seed must contain SEC, filing and model caches.")
                shutil.copytree(seed / name, data_path(name), dirs_exist_ok=True)
        from finsight.prepare import prepare_data as prepare

        prepare(["--offline"])
        checks = data_path("validation")
        checks.mkdir(exist_ok=True)
        for args in (
            ["scripts/audit_cache.py", "--output", str(checks / "cache.json")],
            ["-m", "finsight.evaluate_mvp", "--output", str(checks / "evaluation.json")],
        ):
            subprocess.run([sys.executable, *args], cwd=PROJECT_ROOT, check=True)
        cache = json.loads((checks / "cache.json").read_text())
        evaluation = json.loads((checks / "evaluation.json").read_text())
        if not cache["passed"] or not evaluation["passed_integrity_checks"]:
            raise RuntimeError("Prepared generation failed validation.")
        root = get_settings().data_dir
        paths = [data_path("finsight.duckdb"), *data_path("retrieval").glob("*.json")]
        paths.extend(p for p in data_path("filings").rglob("*") if p.is_file())
        generation = {
            "observations": cache["observations"],
            "chunks": cache["chunks"],
            "files": {str(p.relative_to(root)): file_hash(p) for p in sorted(paths)},
            "models": [
                str(p.relative_to(root))
                for p in sorted(data_path("models").rglob("*"))
                if p.is_file()
            ],
        }
        temporary = marker.with_suffix(".tmp")
        temporary.write_text(json.dumps(generation, indent=2) + "\n")
        os.replace(temporary, marker)
        print("Validated generation published.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=Path)
    args = parser.parse_args()
    prepare_verified(args.seed)


if __name__ == "__main__":
    main()
