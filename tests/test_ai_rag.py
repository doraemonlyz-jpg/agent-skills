"""Exercise the offline retrieval evaluator through its installed CLI contract."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1] / "skills" / "ai-rag"
SCRIPT = SKILL / "scripts" / "evaluate_retrieval.py"


def run_cli(path, *args):
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPT), str(path), *args],
        text=True, capture_output=True, check=False,
    )


def row(query, gold, retrieved):
    return json.dumps(dict(query_id=query, relevant_ids=gold, retrieved_ids=retrieved))


class RetrievalTests(unittest.TestCase):
    def invoke(self, payload, *args):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "queries.jsonl"
            path.write_text(payload, encoding="utf-8")
            return run_cli(path, *args)

    def test_synthetic_example(self):
        run = run_cli(SKILL / "examples" / "retrieval.jsonl", "--k", "2")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout), {
            "k": 2, "queries": 4, "answerable": 3, "unanswerable": 1,
            "hit_at_k": 2 / 3, "recall_at_k": 0.5, "mrr_at_k": 0.5,
            "full_recall_at_k": 1 / 3, "unanswerable_nonempty_rate": 1.0,
        })

    def test_duplicates_consume_slots_and_do_not_inflate_recall(self):
        payload = row("双证据", ["a", "b"], ["x", "x", "b", "b", "a"])
        result = json.loads(self.invoke(payload, "--k", "4").stdout)
        self.assertEqual(result["hit_at_k"], 1)
        self.assertEqual(result["recall_at_k"], 0.5)
        self.assertEqual(result["mrr_at_k"], 1 / 3)
        self.assertEqual(result["full_recall_at_k"], 0)
        self.assertIsNone(result["unanswerable_nonempty_rate"])
        result = json.loads(self.invoke(payload).stdout)
        self.assertEqual(result["k"], 5)
        self.assertEqual(result["full_recall_at_k"], 1)

    def test_unanswerable_queries_are_separate(self):
        payload = row("u1", [], []) + "\n\n" + row("u2", [], ["x"])
        result = json.loads(self.invoke(payload).stdout)
        self.assertEqual(result["unanswerable_nonempty_rate"], 0.5)
        for name in ("hit_at_k", "recall_at_k", "mrr_at_k", "full_recall_at_k"):
            self.assertIsNone(result[name])

    def test_missing_results_and_wrong_versions_are_misses(self):
        payload = row("q1", ["a-v2"], ["a-v1"]) + "\n" + row("q2", ["b"], [])
        result = json.loads(self.invoke(payload).stdout)
        self.assertEqual(result["answerable"], 2)
        for name in ("hit_at_k", "recall_at_k", "mrr_at_k", "full_recall_at_k"):
            self.assertEqual(result[name], 0)

    def test_bad_record_reports_line_and_does_not_emit_partial_scores(self):
        good = row("q1", ["a"], ["a"])
        for bad in (good, "{", "null", "[]", '{"query_id":"q2","relevant_ids":[]}',
                    row("q2", ["a", "a"], []), row("", [], []), row("q2", [], [" "]),
                    row("q2", "a", []), row("q2", [], [1]), row("q2", None, [])):
            with self.subTest(record=bad):
                run = self.invoke(good + "\n" + bad)
                self.assertEqual(run.returncode, 2)
                self.assertIn("第 2 行", run.stderr)
                self.assertEqual(run.stdout, "")

    def test_reject_duplicate_fields_and_unrequested_content(self):
        for bad in ('{"query_id":"q","relevant_ids":["a"],"retrieved_ids":[],"retrieved_ids":["a"]}',
                    '{"query_id":"q","relevant_ids":[],"retrieved_ids":[],"text":"private-value"}'):
            with self.subTest(record=bad):
                result = self.invoke(bad)
                self.assertEqual(result.returncode, 2)
                self.assertFalse(result.stdout)
                self.assertNotIn("private-value", result.stderr)

    def test_empty_input_and_invalid_cutoffs(self):
        self.assertEqual(self.invoke("\n").returncode, 2)
        for k in ("0", "-1", "2.5"):
            with self.subTest(k=k):
                self.assertEqual(self.invoke(row("q", [], []), "--k", k).returncode, 2)


if __name__ == "__main__":
    unittest.main()
