"""Prepare the local Apple demo, using one rate-limited SEC client."""

import argparse
import json

from finsight.config import data_path, get_settings
from finsight.documents import cached_sections, download_filing
from finsight.facts import FactStore, companyfacts_snapshot
from finsight.models import select_filings
from finsight.retrieval import build_index
from finsight.sec import SecClient


def prepare_data(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Require existing SEC/model caches.")
    args = parser.parse_args(argv)
    client = SecClient(
        cache_dir=data_path("sec"), user_agent=get_settings().sec_user_agent.get_secret_value()
    )
    mode = "offline" if args.offline else "prefer-cache"
    filings = client.submissions(mode=mode).filings
    annual = select_filings(filings, form="10-K", limit=1)
    if not annual:
        raise ValueError("No annual filing in the recent submissions snapshot.")
    snapshot = companyfacts_snapshot(client, mode=mode)
    with FactStore(data_path("finsight.duckdb")) as store:
        facts = store.ingest(snapshot)
    content, manifest = download_filing(client, annual[0], offline=args.offline)
    document = cached_sections(content, manifest)
    index = build_index(document["sections"], allow_download=not args.offline)
    print(
        json.dumps({"accession": manifest["accession"], "facts": facts, "index": index}, indent=2)
    )
    return 0


def main(argv=None):
    if get_settings().mode == "container":
        if argv not in (None, [], ["--offline"]):
            raise ValueError("Container preparation is offline and validated.")
        from finsight.lifecycle import prepare_verified

        prepare_verified()
        return 0
    return prepare_data(argv)
