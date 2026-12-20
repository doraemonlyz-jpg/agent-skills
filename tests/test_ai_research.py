"""Offline CLI and request contract checks for the paper metadata helper."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit


SCRIPT = Path(__file__).resolve().parents[1] / "skills/ai-research/scripts/search_arxiv.py"
SPEC = importlib.util.spec_from_file_location("search_arxiv", SCRIPT)
arxiv = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(arxiv)
ENTRY = """<entry>
  <id>http://arxiv.org/abs/1901.01234v2</id>
  <title>Example
     A &amp; B</title><author><name>样例</name></author>
  <published>2019-01-01T00:00:00Z</published><updated>2020-01-01T00:00:00Z</updated>
  <arxiv:comment>Submitted</arxiv:comment><category term="cs.SD"/>
  <summary>Example only.</summary><arxiv:doi>10.0000/example</arxiv:doi>
</entry>"""


def feed(body=ENTRY):
    return ('<feed xmlns="http://www.w3.org/2005/Atom" '
            'xmlns:arxiv="http://arxiv.org/schemas/atom">' + body + '</feed>').encode()


class ResearchTests(unittest.TestCase):
    def offline(self, raw):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample.xml"
            path.write_bytes(raw)
            return subprocess.run([sys.executable, "-I", "-B", SCRIPT, "--atom", path],
                                  capture_output=True, text=True, cwd=temp)

    def test_real_cli_retains_version_and_distinguishes_dates(self):
        result = self.offline(feed())
        self.assertEqual(result.returncode, 0, result.stderr)
        out = json.loads(result.stdout)
        self.assertTrue(out["offline"])
        row, = out["papers"]
        self.assertEqual(row["url"], "https://arxiv.org/abs/1901.01234v2")
        self.assertEqual(row["authors"], ["样例"])
        self.assertEqual(row["title"], "Example A & B")
        self.assertNotEqual(row["updated"], row["submitted"])
        self.assertEqual(row["doi"], "10.0000/example")
        self.assertEqual(row["comment"], "Submitted")
        self.assertEqual(row["categories"], ["cs.SD"])

    def test_empty_feed_differs_from_failed_request(self):
        self.assertEqual(json.loads(self.offline(feed("")).stdout)["papers"], [])
        for raw in [feed("<entry><title>Error</title></entry>"), b"<html/>", b"<feed",
                    b"<!DOCTYPE feed>" + feed()]:
            with self.subTest(raw=raw[:30]):
                result = self.offline(raw)
                self.assertEqual(result.returncode, 2)
                self.assertFalse(result.stdout)

    def test_one_encoded_request(self):
        query = 'ti:"a & b" AND cat:cs.SD'
        with patch.object(arxiv.urllib.request, "urlopen", return_value=io.BytesIO(feed())) as open_url:
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                arxiv.main(["--query", query, "--latest", "--limit", "3"])
            open_url.assert_called_once()
            url = open_url.call_args.args[0].full_url
            self.assertEqual(json.loads(output.getvalue())["request"], url)
            self.assertEqual(urlsplit(url).hostname, "export.arxiv.org")
            self.assertEqual(parse_qs(urlsplit(url).query), {
                "search_query": [query], "max_results": ["3"],
                "sortBy": ["submittedDate"], "sortOrder": ["descending"]})

    def test_batch_ids_and_version_mismatch(self):
        data = feed(ENTRY + ENTRY.replace("1901.01234v2", "cs/9901002v1"))
        rows = arxiv.parse_feed(data, ["cs/9901002", "1901.01234v2"])
        self.assertEqual(len(rows), 2)
        for missing in ["1901.01234v1", "2001.12345"]:
            with self.assertRaisesRegex(ValueError, "missing requested"):
                arxiv.parse_feed(data, ["cs/9901002", missing])

    def test_invalid_inputs_make_no_requests(self):
        with patch.object(arxiv.urllib.request, "urlopen") as open_url:
            for argv in (["--ids", "invalid"], ["--query", "  "], ["--query", "x", "--limit", "0"],
                         ["--atom", "file", "--latest"], ["--query", "x", "--ids", "1706.03762"]):
                with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                    arxiv.main(argv)
            open_url.assert_not_called()


if __name__ == "__main__":
    unittest.main()
