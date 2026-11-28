"""Create private local Compose credentials without putting values in arguments or logs."""

import argparse
import os
import secrets
from pathlib import Path

from finsight.config import read_env
from finsight.sec import validate_user_agent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    identity = validate_user_agent(read_env(args.env_file).get("SEC_USER_AGENT"))
    args.output.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(args.output, 0o700)
    names = ("qdrant-write-key", "qdrant-read-key", "qdrant.yaml", "sec-identity")
    if any((args.output / name).exists() for name in names):
        raise SystemExit("Secret files already exist; no credentials were overwritten.")
    write_key, read_key = secrets.token_urlsafe(48), secrets.token_urlsafe(48)
    content = (
        write_key,
        read_key,
        f"service:\n  api_key: {write_key}\n  read_only_api_key: {read_key}\n",
        identity,
    )
    for name, value in zip(names, content, strict=True):
        path = args.output / name
        path.write_text(value + "\n")
        # Compose file secrets are bind mounts; uid/mode remapping is not supported.
        # The 0700 host directory protects traversal; container processes must read the mount.
        path.chmod(0o444)
    print("Created private Compose secret files; values were not printed.")


if __name__ == "__main__":
    main()
