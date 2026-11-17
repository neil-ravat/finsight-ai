"""Hash-verified SEC HTML and a reproducible, explicit local extraction fallback."""

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path

from bs4 import BeautifulSoup, Comment, NavigableString

from finsight.config import data_path, get_settings
from finsight.models import Filing
from finsight.sec import SecClient

SECTION_BOUNDARIES = {
    "1A": ("1B", "Risk Factors"),
    "7": ("7A", "Management Discussion and Analysis"),
}
EXTRACTOR_VERSION = "sec-html-toc-v2"


def clean_text(value: str) -> str:
    return " ".join(value.split())


def filing_soup(content: bytes) -> BeautifulSoup:
    soup = BeautifulSoup(content, "html.parser")
    for node in list(soup.find_all(["script", "style", "noscript", "ix:hidden", "ix:header"])):
        node.decompose()
    for node in list(soup.select('[style*="display:none"], [style*="display: none"]')):
        node.decompose()
    return soup


def validate_filing_identity(content: bytes, filing: Filing) -> None:
    soup = BeautifulSoup(content, "html.parser")
    expected = {
        "dei:DocumentType": filing.form,
        "dei:EntityCentralIndexKey": str(int(filing.cik)),
        "dei:DocumentPeriodEndDate": str(filing.report_date),
    }
    for name, value in expected.items():
        tag = soup.find(attrs={"name": name})
        if tag is None:
            raise ValueError(f"Cannot verify filing identity: missing {name}.")
        actual = clean_text(tag.get_text())
        if name.endswith("EntityCentralIndexKey"):
            actual = str(int(actual))
        if name.endswith("DocumentPeriodEndDate"):
            for date_format in ("%Y-%m-%d", "%B %d, %Y", "%b %d, %Y"):
                try:
                    actual = datetime.strptime(actual, date_format).date().isoformat()
                    break
                except ValueError:
                    continue
        if actual != value:
            raise ValueError(f"Filing identity mismatch for {name}: {actual}.")


def download_filing(client: SecClient, filing: Filing, *, root=None, offline=False):
    directory = (Path(root) if root is not None else data_path("filings")) / filing.accession_number
    html_path, manifest_path = directory / "original.html", directory / "source.json"
    if html_path.exists() and manifest_path.exists():
        manifest = json.loads(manifest_path.read_text())
        content = html_path.read_bytes()
        if (
            manifest["source_url"] != filing.filing_url
            or manifest["accession"] != filing.accession_number
        ):
            raise ValueError("Cached filing source does not match selected filing.")
        if hashlib.sha256(content).hexdigest() != manifest["sha256"]:
            raise ValueError("Cached filing hash mismatch; remove the corrupted cache and refetch.")
        validate_filing_identity(content, filing)
        return content, manifest
    if offline:
        raise ValueError("No cached original filing. Run documents once online.")
    response = client.get(filing.filing_url, accept="text/html")
    content = response.content
    validate_filing_identity(content, filing)
    manifest = {
        "source_url": filing.filing_url,
        "accession": filing.accession_number,
        "cik": filing.cik,
        "ticker": "AAPL",
        "form": filing.form,
        "filing_date": str(filing.filing_date),
        "report_date": str(filing.report_date),
        "retrieved_at": datetime.now(UTC).isoformat(),
        "sha256": hashlib.sha256(content).hexdigest(),
    }
    directory.mkdir(parents=True, exist_ok=True)
    temporary = directory / "original.html.tmp"
    temporary.write_bytes(content)
    temporary.replace(html_path)
    temporary = directory / "source.json.tmp"
    temporary.write_text(json.dumps(manifest, indent=2) + "\n")
    temporary.replace(manifest_path)
    return content, manifest


def section_anchor(soup: BeautifulSoup, item: str) -> str:
    pattern = re.compile(rf"^Item\s+{re.escape(item)}\.?$", re.I)
    for link in soup.find_all("a", href=True):
        if pattern.fullmatch(clean_text(link.get_text())) and str(link["href"]).startswith("#"):
            anchor = link["href"][1:]
            if soup.find(id=anchor) is not None:
                return anchor
    raise ValueError(f"No resolvable SEC table-of-contents anchor for Item {item}.")


def extract_sections(content: bytes, manifest: dict) -> dict:
    if hashlib.sha256(content).hexdigest() != manifest["sha256"]:
        raise ValueError("Source hash mismatch before extraction.")
    soup = filing_soup(content)
    elements = list(soup.descendants)
    positions = {id(element): index for index, element in enumerate(elements)}
    all_tables = soup.find_all("table")
    sections = []
    for item, (next_item, title) in SECTION_BOUNDARIES.items():
        anchor, end_anchor = section_anchor(soup, item), section_anchor(soup, next_item)
        start = positions[id(soup.find(id=anchor))]
        end = positions[id(soup.find(id=end_anchor))]
        if end <= start:
            raise ValueError(f"Invalid boundaries for Item {item}.")
        text = clean_text(
            " ".join(
                str(node)
                for node in elements[start:end]
                if isinstance(node, NavigableString) and not isinstance(node, Comment)
            )
        )
        if len(text) < 100:
            raise ValueError(
                f"Item {item} is too short; extraction may have found the contents list."
            )
        tables = []
        for table_index, table in enumerate(all_tables):
            if start <= positions[id(table)] < end:
                rows = [
                    [
                        clean_text(cell.get_text(" ", strip=True))
                        for cell in row.find_all(["td", "th"], recursive=False)
                    ]
                    for row in table.find_all("tr")
                ]
                tables.append(
                    {
                        "table_index": table_index,
                        "rows": rows,
                        "source_url": manifest["source_url"] + "#" + str(table.get("id", anchor)),
                    }
                )
        sections.append(
            {
                **manifest,
                "section": item,
                "section_title": title,
                "anchor": anchor,
                "source_url": manifest["source_url"] + "#" + anchor,
                "text": text,
                "tables": tables,
                "locator": "HTML anchor; offsets use whitespace-normalized section text",
            }
        )
    return {
        "extractor": EXTRACTOR_VERSION,
        "source_sha256": manifest["sha256"],
        "sections": sections,
    }


def cached_sections(content: bytes, manifest: dict, *, root=None) -> dict:
    path = (
        (Path(root) if root is not None else data_path("filings"))
        / manifest["accession"]
        / "sections.json"
    )
    if path.exists():
        cached = json.loads(path.read_text())
        if (
            cached["source_sha256"] == manifest["sha256"]
            and cached["extractor"] == EXTRACTOR_VERSION
        ):
            return cached
    result = extract_sections(content, manifest)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n")
    return result


def section_html(content: bytes, item: str) -> bytes:
    """Prepare a bounded HTML excerpt for the paid parser, retaining tables and IDs."""
    soup = filing_soup(content)
    next_item = SECTION_BOUNDARIES[item][0]
    anchors = [section_anchor(soup, name) for name in (item, next_item)]
    markup = str(soup)
    positions = []
    for anchor in anchors:
        match = re.search(r'<[^>]*\bid="' + re.escape(anchor) + r'"[^>]*>', markup)
        if not match:
            raise ValueError("Cannot locate the original section boundary in HTML.")
        positions.append(match.start())
    return ("<html><body>" + markup[positions[0] : positions[1]] + "</body></html>").encode()


def main(argv=None):
    import argparse

    from finsight.models import select_filings

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument(
        "--llamaparse", action="store_true", help="Explicitly parse a section via LlamaCloud."
    )
    parser.add_argument("--section", choices=["1A", "7"], default="7")
    args = parser.parse_args(argv)
    if args.offline and args.llamaparse:
        raise ValueError("--offline cannot start a paid parsing request.")
    client = SecClient(
        cache_dir=data_path("sec"), user_agent=get_settings().sec_user_agent.get_secret_value()
    )
    annual = select_filings(
        client.submissions(mode="offline" if args.offline else "prefer-cache").filings,
        form="10-K",
        limit=1,
    )
    if not annual:
        raise ValueError("No 10-K in the submissions snapshot.")
    content, manifest = download_filing(client, annual[0], offline=args.offline)
    result = cached_sections(content, manifest)
    if args.llamaparse:
        from finsight.llamaparse import parse_html

        path = data_path("filings") / manifest["accession"] / f"item-{args.section}.html"
        path.write_bytes(section_html(content, args.section))
        source = next(
            section for section in result["sections"] if section["section"] == args.section
        )
        parsed = parse_html(
            path,
            {k: v for k, v in source.items() if k not in {"text", "tables"}},
            cache_dir=path.parent / "llamaparse",
        )
        print(json.dumps({"llamaparse": parsed["validation_status"]}))
    print(
        json.dumps(
            {
                "extractor": result["extractor"],
                "source_sha256": result["source_sha256"],
                "sections": [
                    {k: section[k] for k in ("section", "source_url")}
                    | {"characters": len(section["text"]), "tables": len(section["tables"])}
                    for section in result["sections"]
                ],
            },
            indent=2,
        )
    )
    return 0
