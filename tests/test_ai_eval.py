"""Exercise the offline evaluator through its public CLI with synthetic data."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1] / "skills" / "ai-eval"


class OfflineEvaluationTests(unittest.TestCase):
    def compare(self, directory, runs=1):
        command = [sys.executable, "-B", str(SKILL / "scripts/evaluate.py"), "--runs", str(runs)]
        for role in ("gold", "baseline", "candidate"):
            command.extend([f"--{role}", str(directory / f"{role}.jsonl")])
        return subprocess.run(command, text=True, capture_output=True, check=False)

    def run_rows(self, gold, baseline, candidate, runs=1):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for role, rows in (("gold", gold), ("baseline", baseline), ("candidate", candidate)):
                content = "".join((r if isinstance(r, str) else json.dumps(r)) + "\n" for r in rows)
                (directory / f"{role}.jsonl").write_text(content, encoding="utf-8")
            return self.compare(directory, runs)

    def test_example_preserves_pairing_when_rows_reordered(self):
        result = self.compare(SKILL / "examples")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        overall = report["overall"]
        self.assertEqual(overall["baseline"]["risk_recall"], 2 / 3)
        self.assertEqual(overall["candidate"]["risk_recall"], 2 / 3)
        self.assertEqual(overall["baseline"]["false_positive_rate"], 1 / 3)
        self.assertEqual(overall["candidate"]["false_positive_rate"], 0)
        self.assertEqual(overall["candidate"]["review_rate"], 2 / 6)
        self.assertEqual(overall["candidate"]["auto_accuracy"], 3 / 4)
        self.assertEqual(overall["paired"]["wrong_to_correct"], 1)
        self.assertEqual(overall["paired"]["correct_to_wrong"], 1)
        self.assertEqual(sum(overall["paired"].values()), 6)
        self.assertEqual(report["slices"]["boundary"]["candidate"]["missed_risk"], 1)
        self.assertEqual(report["slices"]["routine"]["candidate"]["missed_risk"], 0)
        self.assertAlmostEqual(overall["baseline"]["total_cost"], 0.009)
        self.assertEqual(overall["candidate"]["p95_latency_ms"], 200)

    def test_all_review_and_absent_class_are_not_success(self):
        gold = [{"id": "hidden-id", "gold": "risk"}]
        rows = [{"id": "hidden-id", "decision": "abstain"}]
        result = self.run_rows(gold, rows, rows)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("hidden-id", result.stdout + result.stderr)
        metrics = json.loads(result.stdout)["overall"]["candidate"]
        self.assertEqual(metrics["risk_reviews"], 1)
        for key in ("risk_recall", "miss_rate", "auto_coverage", "first_correct"):
            self.assertEqual(metrics[key], 0)
        for key in ("risk_precision", "false_positive_rate", "auto_accuracy", "unstable_samples"):
            self.assertIsNone(metrics[key])
        self.assertNotIn("total_cost", metrics)
        self.assertNotIn("p95_latency_ms", metrics)

    def test_stability_and_first_run_use_distinct_samples(self):
        gold = [{"id": "a", "gold": "risk"}, {"id": "b", "gold": "normal"}]
        baseline = [{"id": item["id"], "run": run, "decision": item["gold"]}
                    for item in gold for run in (2, 1)]
        candidate = [dict(row) for row in baseline]
        candidate[1]["decision"] = "normal"
        result = self.run_rows(gold, baseline, candidate, runs=2)
        self.assertEqual(result.returncode, 0, result.stderr)
        overall = json.loads(result.stdout)["overall"]
        self.assertEqual((overall["samples"], overall["trials"]), (2, 4))
        metrics = overall["candidate"]
        self.assertEqual(metrics["unstable_samples"], 1)
        self.assertEqual(metrics["first_correct"], 1)
        self.assertEqual(metrics["any_correct"], 2)
        self.assertEqual(metrics["all_correct"], 1)
        self.assertEqual(metrics["miss_rate"], 0.5)
        self.assertEqual(overall["paired"]["correct_to_wrong"], 1)

    def test_incomplete_invalid_or_ambiguous_comparisons_fail_closed(self):
        gold = [{"id": "hidden-id", "gold": "normal"}]
        row = {"id": "hidden-id", "decision": "normal"}
        valid = [row]
        cases = [
            ([], valid, valid, 1), (gold * 2, valid, valid, 1),
            (gold, valid * 2, valid, 1), (gold, valid, [], 1),
            (gold, valid, [dict(row, id="extra")], 1),
            (gold, valid, valid, 0), (gold, valid, valid, 2),
            (gold, valid, ['{"id":"hidden-id","decision":"risk","decision":"normal"}'], 1),
            (gold, valid, ["hidden-id"], 1),
            ([dict(gold[0], gold="review")], valid, valid, 1),
        ]
        for patch in ({"decision": "unknown"}, {"run": True}, {"run": 2}, {"cost": -1},
                      {"latency_ms": float("nan")}, {"cost": 0}, {"text": "hidden-id"}):
            cases.append((gold, valid, [dict(row, **patch)], 1))
        for index, args in enumerate(cases):
            with self.subTest(case=index):
                result = self.run_rows(*args)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("hidden-id", result.stderr)
                self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
