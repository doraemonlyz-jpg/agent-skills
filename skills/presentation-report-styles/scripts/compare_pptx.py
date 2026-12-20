"""Read-only comparison of common OOXML slide content in presentation order."""

import argparse
import json
import posixpath
import sys
from itertools import zip_longest
from urllib.parse import unquote
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
C = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def paragraphs(node):
    # Ignore styling run boundaries, but keep paragraph boundaries, breaks and spaces.
    return ["".join("\n" if n.tag == A + "br" else n.text or ""
                    for n in p.iter() if n.tag in (A + "t", A + "br"))
            for p in node.iter(A + "p")]


def chart_values(root):
    if root.tag != C + "chartSpace" or root.find(C + "chart") is None:
        raise ValueError("Unsupported chart")
    # Preserve point indices, levels, series order, formulas and cached values.
    data = []
    for n in root.iter():
        key = n.tag.removeprefix(C)
        if key in {"ser", "cat", "val", "xVal", "yVal", "lvl", "tx", "bubbleSize"}:
            data.append(key)
        elif key in {"pt", "idx", "ptCount", "order", "dPt"}:
            data.append((key, n.get("idx"), n.get("val")))
        elif key in {"v", "f", "formatCode"}:
            data.append((key, n.text))
    return data, paragraphs(root)


def read_deck(path):
    warnings = []
    pages = []
    with ZipFile(path) as archive:
        names = set(archive.namelist())
        if len(names) != len(archive.infolist()):
            raise ValueError("Duplicate ZIP entries")

        remaining = 128 * 1024 * 1024

        def xml(part):
            nonlocal remaining
            size = archive.getinfo(part).file_size
            remaining -= size
            if size > 16 * 1024 * 1024 or remaining < 0:
                raise ValueError("XML size limit exceeded (16 MiB per part, 128 MiB per deck)")
            raw = archive.read(part)
            if b"<!DOCTYPE" in raw.replace(b"\x00", b""):
                raise ValueError("Unexpected DOCTYPE in presentation")
            return ET.fromstring(raw)

        def links(part):
            base, filename = posixpath.split(part)
            rel = posixpath.join(base, "_rels", filename + ".rels")
            if rel not in names:
                return {}
            return {item.attrib["Id"]: (item.attrib["Type"].rsplit("/", 1)[-1],
                    posixpath.normpath(posixpath.join(base, unquote(item.attrib["Target"]))).lstrip("/"))
                    for item in xml(rel) if item.get("TargetMode") != "External"}

        pres = "ppt/presentation.xml"
        ids = xml(pres).findall(f"{P}sldIdLst/{P}sldId")
        if not ids:
            raise ValueError("Missing slide list or unsupported presentation format")
        order = links(pres)
        for number, sid in enumerate(ids, 1):
            kind, part = order[sid.attrib[R + "id"]]
            if kind != "slide":
                raise ValueError("Invalid slide relationship")
            page = {}
            pages.append(page)

            def scan(part, section):
                root = xml(part)
                if section == "slide":
                    if root.tag != P + "sld":
                        raise ValueError("Invalid slide content")
                    page["visible"] = root.get("show", "1") not in {"false", "0"}
                tree = root.find(f"{P}cSld/{P}spTree")
                if tree is None:
                    raise ValueError("Missing shape tree")
                rels = links(part)
                page[section] = paragraphs(tree)
                for item in root.iter():
                    if item.tag in (P + "pic", A + "blip", P + "oleObj", P + "contentPart",
                                    A + "hlinkClick", A + "hlinkHover") or item.tag.endswith("}AlternateContent"):
                        warnings.append((number, section, item.tag.rsplit("}", 1)[-1]))
                for index, frame in enumerate(tree.iter(A + "graphicData"), 1):
                    table = frame.find(A + "tbl")
                    chart = frame.find(C + "chart")
                    if table is not None:
                        page[f"{section}/table{index}"] = [
                            [(dict(cell.attrib), paragraphs(cell)) for cell in row.findall(A + "tc")]
                            for row in table.findall(A + "tr")]
                    elif chart is not None:
                        kind, target = rels[chart.attrib[R + "id"]]
                        if kind != "chart":
                            raise ValueError("Invalid chart relationship")
                        obj = xml(target)
                        page[f"{section}/chart{index}"] = chart_values(obj)
                        if obj.find(C + "externalData") is not None:
                            warnings.append((number, section, f"chart{index} workbook"))
                        if any(t.tag in {C + "strRef", C + "numRef", C + "multiLvlStrRef"}
                               and not any(v.tag.endswith("Cache") for v in t) for t in obj.iter()):
                            warnings.append((number, section, f"chart{index} missing cache"))
                    else:
                        warnings.append((number, section, frame.get("uri", "unknown graphic")))
                return rels

            for kind, target in scan(part, "slide").values():
                if kind == "notesSlide":
                    scan(target, "notes")
    return pages, sorted(set(warnings))


def compare(before, after):
    original, a = read_deck(before)
    revised, b = read_deck(after)
    changes = []
    for i, (x, y) in enumerate(zip_longest(original, revised), 1):
        keys = ["page"] if x is None or y is None else sorted(
            k for k in x.keys() | y.keys() if x.get(k) != y.get(k))
        if keys:
            changes.append({"page": i, "changed": keys})
    print(json.dumps({"pages": [len(original), len(revised)], "differences": changes,
                      "manual_review": {"original": a, "revised": b}}, ensure_ascii=False))
    return 2 if a or b else int(bool(changes))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original")
    parser.add_argument("revised")
    args = parser.parse_args()
    try:
        sys.exit(compare(args.original, args.revised))
    except (BadZipFile, ET.ParseError, ValueError, LookupError, OSError, RuntimeError) as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        sys.exit(2)
