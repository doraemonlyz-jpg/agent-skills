"""Compare tiny offline presentation packages without opening an office app."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

SCRIPT = Path(__file__).resolve().parents[1] / "skills/presentation-report-styles/scripts/compare_pptx.py"
NS = ('xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" '
      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"')


def para(s):
    return '<a:p><a:r><a:t>' + s + '</a:t></a:r></a:p>'


def write(path, title="计划上线", cells=("1", "2"), number="10", note="仅限试点",
          extra="", order=(2, 1), cache=True, hidden=False):
    with ZipFile(path, "w") as z:
        def rels(part, rows):
            body = ''.join(f'<Relationship Id="{i}" Target="{target}" Type="test/{kind}"/>'
                           for i, target, kind in rows)
            z.writestr("ppt/" + part + ".rels", "<Relationships>" + body + "</Relationships>")

        ids = ''.join(f'<p:sldId r:id="r{i}"/>' for i in order)
        z.writestr("ppt/presentation.xml", f'<p:presentation {NS}><p:sldIdLst>{ids}</p:sldIdLst></p:presentation>')
        rels("_rels/presentation.xml", [(f"r{i}", f"slides/slide{i}.xml", "slide") for i in (1, 2)])
        rels("slides/_rels/slide1.xml", [("c", "../charts/chart3.xml", "chart"),
                                          ("n", "/ppt/notesSlides/notesSlide4.xml", "notesSlide")])
        row = "".join(f'<a:tc><a:txBody>{para(t)}</a:txBody></a:tc>' for t in cells)
        content = (f'<p:sp><p:txBody>{para(title)}</p:txBody></p:sp>'
                   f'<a:graphicData><a:tbl><a:tr>{row}</a:tr></a:tbl></a:graphicData>'
                   '<a:graphicData><c:chart r:id="c"/></a:graphicData>' + extra)
        for part, body in [("slides/slide1", content), ("slides/slide2", para("封面")),
                           ("notesSlides/notesSlide4", para(note))]:
            show = 0 if hidden and part == "slides/slide1" else 1
            z.writestr("ppt/" + part + ".xml",
                       f'<p:sld {NS} show="{show}"><p:cSld><p:spTree>{body}</p:spTree></p:cSld></p:sld>')
        pts = f'<c:numCache><c:pt idx="0"><c:v>{number}</c:v></c:pt></c:numCache>' if cache else ""
        z.writestr("ppt/charts/chart3.xml", f'<c:chartSpace {NS}><c:chart><c:ser><c:val>'
                   f'<c:numRef><c:f>Sheet!A1</c:f>{pts}</c:numRef></c:val></c:ser></c:chart></c:chartSpace>')


class DeckCheck(unittest.TestCase):
    def check(self, status, **options):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a.pptx", Path(tmp) / "b.pptx"
            write(a)
            write(b, **options)
            before = a.read_bytes(), b.read_bytes()
            r = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), str(a), str(b)],
                               text=True, capture_output=True)
            self.assertEqual(r.returncode, status, r.stdout + r.stderr)
            self.assertEqual(before, (a.read_bytes(), b.read_bytes()))
            return json.loads(r.stdout)

    def test_invalid_input_reports_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.pptx"
            path.write_bytes(b"plain text")
            r = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), str(path), str(path)],
                               text=True, capture_output=True)
            self.assertEqual(r.returncode, 2)
            self.assertIn("error", json.loads(r.stderr))
            self.assertEqual(r.stdout, "")

    def test_hidden_slide_counts_as_changed(self):
        self.assertEqual(self.check(1, hidden=True)["differences"],
                         [{"page": 2, "changed": ["visible"]}])

    def test_run_split_preserves_text(self):
        self.assertFalse(self.check(0, title="计划</a:t></a:r><a:r><a:t>上线")["differences"])

    def test_cache_and_notes_use_actual_slide_order(self):
        diffs = self.check(1, number="11", note="全量")["differences"]
        self.assertEqual(diffs, [{"page": 2, "changed": ["notes", "slide/chart2"]}])

    def test_cell_boundaries_and_order(self):
        diffs = self.check(1, cells=("2", "1"))["differences"]
        self.assertIn("slide/table1", diffs[0]["changed"])
        self.assertEqual(self.check(1, order=(2,))["differences"], [{"page": 2, "changed": ["page"]}])

    def test_differences_and_blind_spots(self):
        report = self.check(2, title="已上线", extra='<p:pic/><a:graphicData uri="diagram"/>')
        self.assertIn("slide", report["differences"][0]["changed"])
        self.assertEqual(len(report["manual_review"]["revised"]), 2)
        self.assertTrue(self.check(2, cache=False)["manual_review"]["revised"])


if __name__ == "__main__":
    unittest.main()
