"""Ingest SEC Company Facts or run a constrained, exact-period DuckDB query."""

import argparse
import json
from pathlib import Path

from finsight.config import data_path, get_settings
from finsight.facts import FactQuery, FactStore, companyfacts_snapshot
from finsight.sec import SecClient


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["ingest", "query"])
    parser.add_argument("--db", type=Path, default=data_path("finsight.duckdb"))
    parser.add_argument("--metric", choices=["revenue", "net_income", "assets", "liabilities"])
    parser.add_argument("--period-end")
    parser.add_argument("--period-start")
    parser.add_argument("--period-type", choices=["annual", "quarter", "instant"], default="annual")
    parser.add_argument("--as-of")
    parser.add_argument("--accession")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true")
    mode.add_argument("--refresh", action="store_true")
    args = parser.parse_args(argv)
    if args.action == "ingest":
        client = SecClient(
            cache_dir=data_path("sec"), user_agent=get_settings().sec_user_agent.get_secret_value()
        )
        snapshot = companyfacts_snapshot(
            client,
            mode="offline" if args.offline else "refresh" if args.refresh else "prefer-cache",
        )
        with FactStore(args.db) as store:
            output = store.ingest(snapshot)
        output.update(source_url=snapshot.source_url, retrieved_at=snapshot.retrieved_at)
    else:
        query = FactQuery(
            metric=args.metric,
            period_end=args.period_end,
            period_type=args.period_type,
            period_start=args.period_start,
            as_of=args.as_of,
            accession=args.accession,
        )
        with FactStore(args.db, read_only=True) as store:
            output = store.query(query)
    print(json.dumps(output, indent=2, default=str))
    return 0
