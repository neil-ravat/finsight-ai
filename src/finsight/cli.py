"""Milestone 1: inspect recent SEC filings and locate the newest annual report."""

import argparse
import json
import sys
from pathlib import Path

from finsight.config import data_path, get_settings, redact
from finsight.models import select_filings
from finsight.sec import APPLE_CIK, SecClient, SecError


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "serve":
        from finsight.serve import main as serve_main

        try:
            return serve_main(argv[1:])
        except (ValueError, OSError) as exc:
            print(f"Error: {redact(str(exc))}", file=sys.stderr)
            return 1
    if argv and argv[0] == "prepare":
        from finsight.prepare import main as prepare_main

        try:
            return prepare_main(argv[1:])
        except (ValueError, SecError, OSError) as exc:
            print(f"Error: {redact(str(exc))}", file=sys.stderr)
            return 1
    if argv and argv[0] == "ask":
        from finsight.research import main as research_main

        try:
            return research_main(argv[1:])
        except (ValueError, OSError) as exc:
            print(f"Error: {redact(str(exc))}", file=sys.stderr)
            return 1
    if argv and argv[0] == "index":
        from finsight.retrieval import main as retrieval_main

        try:
            return retrieval_main(argv[1:])
        except (ValueError, OSError) as exc:
            print(f"Error: {redact(str(exc))}", file=sys.stderr)
            return 1
    if argv and argv[0] == "documents":
        from finsight.documents import main as documents_main

        try:
            return documents_main(argv[1:])
        except (ValueError, SecError, OSError) as exc:
            print(f"Error: {redact(str(exc))}", file=sys.stderr)
            return 1
    if argv and argv[0] == "facts":
        from finsight.facts_cli import main as facts_main

        try:
            return facts_main(argv[1:])
        except (ValueError, SecError, OSError) as exc:
            print(f"Error: {redact(str(exc))}", file=sys.stderr)
            return 1
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cik", default=APPLE_CIK, help="Company CIK (default: Apple).")
    parser.add_argument("--form", choices=["10-K", "10-Q"], help="Filter by exact form type.")
    parser.add_argument("--limit", type=int, default=5, help="Maximum filings to display.")
    parser.add_argument("--cache-dir", type=Path, default=data_path("sec"))
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")
    cache_mode = parser.add_mutually_exclusive_group()
    cache_mode.add_argument("--refresh", action="store_true", help="Replace the cached snapshot.")
    cache_mode.add_argument("--offline", action="store_true", help="Never access the network.")
    args = parser.parse_args(argv)
    if args.limit < 1:
        parser.error("--limit must be at least 1")

    mode = "offline" if args.offline else "refresh" if args.refresh else "prefer-cache"
    try:
        result = SecClient(
            cache_dir=args.cache_dir, user_agent=get_settings().sec_user_agent.get_secret_value()
        ).submissions(args.cik, mode=mode)
        filings = select_filings(result.filings, form=args.form, limit=args.limit)
        if not filings:
            raise SecError(
                "No matching filings in filings.recent. Older history files were not searched."
            )
    except (SecError, ValueError) as exc:
        print(f"Error: {redact(str(exc))}", file=sys.stderr)
        return 1

    # Select BEFORE applying the display filter/limit; a recent 10-Q must not hide the 10-K.
    annual = select_filings(result.filings, form="10-K", limit=1)
    latest_10k = annual[0] if annual else None
    if args.json:
        print(
            json.dumps(
                {
                    "source_url": result.snapshot.source_url,
                    "retrieved_at": result.snapshot.retrieved_at.isoformat(),
                    "cache_hit": result.cache_hit,
                    "cache_path": str(result.cache_path.resolve()),
                    "scope": "filings.recent only; amendments excluded",
                    "filings": [item.model_dump(mode="json") for item in filings],
                    "latest_10k": latest_10k.model_dump(mode="json") if latest_10k else None,
                },
                indent=2,
            )
        )
    else:
        print(f"{filings[0].company_name} | CIK {filings[0].cik}")
        print(f"Source: {result.snapshot.source_url}")
        print(f"Retrieved (UTC): {result.snapshot.retrieved_at.isoformat()}")
        print(f"Cache: {'hit' if result.cache_hit else 'saved'} | {result.cache_path}")
        print("Scope: filings.recent only; amendments excluded.\n")
        print(f"{'Form':<6} {'Filed':<12} {'Period end':<12} {'Accession':<22} Document")
        for item in filings:
            period = str(item.report_date) if item.report_date else "unavailable"
            print(
                f"{item.form:<6} {str(item.filing_date):<12} {period:<12} "
                f"{item.accession_number:<22} {item.primary_document}"
            )
        if latest_10k:
            print(f"\nNewest 10-K in this snapshot: {latest_10k.filing_url}")
            print(f"Filing index: {latest_10k.filing_index_url}")
        else:
            print("\nNo 10-K found in this snapshot's recent history.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
