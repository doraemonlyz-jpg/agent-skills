"""Fetch one small arXiv metadata feed, or inspect a saved Atom feed offline."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

API = "https://export.arxiv.org/api/query"
ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV = "{http://arxiv.org/schemas/atom}"
MAX_BYTES = 4 * 1024 * 1024
ID = re.compile(r"(?:\d{4}\.\d{4,5}|[a-zA-Z][a-zA-Z.\-]*/\d{7})(?:v[1-9]\d*)?", re.ASCII)


def clean(node, tag):
    return " ".join(node.findtext(tag, default="").split())


def parse_feed(raw, ids=()):
    if len(raw) > MAX_BYTES:
        raise ValueError("feed exceeds 4 MiB")
    xml = raw.decode("utf-8-sig")
    if "<!DOCTYPE" in xml:
        raise ValueError("DOCTYPE is not supported")
    feed = ET.fromstring(xml)
    if feed.tag != ATOM + "feed":
        raise ValueError("expected an Atom feed")
    rows = []
    for entry in feed.findall(ATOM + "entry"):
        identifier = clean(entry, ATOM + "id")
        paper = re.sub(r"^https?://arxiv\.org/abs/", "", identifier)
        title = clean(entry, ATOM + "title")
        summary = clean(entry, ATOM + "summary")
        if not ID.fullmatch(paper) or not title or not summary:
            raise ValueError("invalid entry or arXiv API error")
        rows.append({
            "id": paper, "url": "https://arxiv.org/abs/" + paper, "title": title,
            "authors": [clean(a, ATOM + "name") for a in entry.findall(ATOM + "author")],
            "submitted": clean(entry, ATOM + "published"),
            "updated": clean(entry, ATOM + "updated"),
            "doi": clean(entry, ARXIV + "doi"), "journal_ref": clean(entry, ARXIV + "journal_ref"),
            "comment": clean(entry, ARXIV + "comment"),
            "categories": [c.attrib["term"] for c in entry.findall(ATOM + "category") if c.get("term")],
            "abstract": summary,
        })
    found = {row["id"] for row in rows}
    found |= {re.sub(r"v\d+$", "", key) for key in found}
    missing = set(ids) - found
    if missing:
        raise ValueError("missing requested IDs or versions: " + ", ".join(sorted(missing)))
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--query", help='arXiv expression, e.g. ti:"speech recognition"')
    source.add_argument("--ids", help="comma-separated arXiv IDs, optional version suffix")
    source.add_argument("--atom", type=Path, help="read an existing UTF-8 feed without network")
    parser.add_argument("--limit", type=int, help="query page size, 1 to 50 (default 10)")
    parser.add_argument("--latest", action="store_true", help="sort query by first submission")
    args = parser.parse_args(argv)
    if args.query is None and (args.latest or args.limit is not None):
        parser.error("--latest and --limit require --query")
    ids = []
    if args.query is not None:
        limit = 10 if args.limit is None else args.limit
        if not args.query.strip() or not 1 <= limit <= 50:
            parser.error("use a non-empty query and a limit between 1 and 50")
        params = dict(search_query=args.query.strip(), max_results=limit,
                      sortBy="submittedDate" if args.latest else "relevance", sortOrder="descending")
    elif args.ids is not None:
        ids = [i.strip() for i in args.ids.split(",")]
        if len(ids) > 50 or not all(ID.fullmatch(i) for i in ids):
            parser.error("expected 1 to 50 comma-separated arXiv IDs")
        params = dict(id_list=",".join(ids), max_results=len(ids))

    try:
        if args.atom is not None:
            with args.atom.open("rb") as stream:
                raw = stream.read(MAX_BYTES + 1)
            result = {"offline": True}
        else:
            url = API + "?" + urllib.parse.urlencode(params)
            request = urllib.request.Request(url, headers={"User-Agent": "ai-research/1.0.0"})
            with urllib.request.urlopen(request, timeout=20) as response:
                raw = response.read(MAX_BYTES + 1)
            result = {"request": url, "retrieved_utc": datetime.now(timezone.utc).isoformat()}
        result["papers"] = parse_feed(raw, ids)
    except (OSError, ValueError, ET.ParseError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
