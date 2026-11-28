"""Offline data backup/restore; vector server storage is rebuilt, never file-copied."""

import argparse
import json
import tarfile
from pathlib import Path

from finsight.config import get_settings
from finsight.lifecycle import storage_lock
from finsight.readiness import file_hash

INCLUDE = ("sec", "filings", "models", "finsight.duckdb", "retrieval", "generation.json")


def validate_files(root):
    manifest = json.loads((root / "generation.json").read_text())
    for name, expected in manifest["files"].items():
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()) or file_hash(path) != expected:
            raise ValueError("Backup generation checksum failed.")


def backup(path):
    with storage_lock(writer=True):
        root = get_settings().data_dir
        validate_files(root)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with tarfile.open(path, "x:gz", dereference=True) as archive:
            for name in INCLUDE:
                archive.add(root / name, arcname=name)


def restore(path):
    with storage_lock(writer=True):
        root = get_settings().data_dir
        if any(p.name != ".access.lock" for p in root.iterdir()):
            raise ValueError("Restore requires an empty disposable data volume.")
        try:
            with tarfile.open(path, "r:gz") as archive:
                if any(Path(m.name).parts[0] not in INCLUDE for m in archive.getmembers()):
                    raise ValueError("Unexpected backup entry.")
                archive.extractall(root, filter="data")
            validate_files(root)
        finally:
            # File restoration does not certify the separate vector server generation.
            (root / "generation.json").unlink(missing_ok=True)
    print("Files restored. Run verified preparation before starting the API.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["backup", "restore"])
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    (backup if args.action == "backup" else restore)(args.archive)


if __name__ == "__main__":
    main()
