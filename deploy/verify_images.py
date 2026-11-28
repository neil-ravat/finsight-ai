"""Fail closed unless the locally loaded release images match the audited lock.

Run after docker load and before starting services. No registry requests are made.
"""

import argparse
import json
import subprocess
from pathlib import Path


def inspect(kind, reference):
    return json.loads(subprocess.check_output(["docker", kind, "inspect", reference]))[0]


def verify(project=None):
    release = json.loads(Path(__file__).with_name("release-images.json").read_text())
    for name, expected in release.items():
        actual = inspect("image", expected["reference"])
        assert actual["Id"] == expected["reference"] == expected["index_digest"], (
            f"{name}: image content digest mismatch"
        )
        assert actual["Os"] + "/" + actual["Architecture"] == expected["platform"]
        assert actual["Config"]["User"] == expected["user"] == "10001:10001"
        assert actual["RootFS"]["Layers"] == expected["rootfs_diff_ids"]
    if project:
        for service in ("api", "ui", "qdrant"):
            expected = release["qdrant" if service == "qdrant" else "application"]
            actual = inspect("container", f"{project}-{service}-1")
            assert actual["Image"] in {expected["index_digest"], expected["config_digest"]}
            assert actual["Config"]["Image"] == expected["reference"]
            assert actual["State"]["Health"]["Status"] == "healthy"
    return {"loaded_release_images": "verified", "running_project": project}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", help="Also verify running Compose service images and health")
    args = parser.parse_args()
    print(json.dumps(verify(args.project), indent=2))
