"""Exercise the pilot comparison CLI on synthetic aggregates only."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1] / "skills/pm-metrics"
EXAMPLE = SKILL / "examples/pilot.json"


class PilotTests(unittest.TestCase):
    def run_cli(self, path):
        return subprocess.run(
            [sys.executable, "-I", "-B", SKILL / "scripts/compare_pilot.py", path],
            cwd=path.parent, capture_output=True, text=True,
        )

    def compare(self, data):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.json"
            path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
            return self.run_cli(path)

    def test_different_exposures_must_not_invert_savings_or_hide_risk(self):
        result = self.run_cli(EXAMPLE)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["baseline"]["eligible"], 1000)
        self.assertEqual(report["pilot"]["eligible"], 2000)
        self.assertEqual(report["pilot"]["risks"]["high"], {"verified": 20, "missed": 1})
        self.assertEqual(report["pilot"]["cost_per_1000"], 600)
        delta = report["pilot_minus_baseline"]
        self.assertEqual(delta["human_minutes_per_1000"], -200)
        self.assertEqual(delta["cost_per_1000"], -100)
        self.assertAlmostEqual(delta["miss_rate"]["high"], 0.05)

    def test_unknowns_propagate_only_to_affected_metrics(self):
        data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        pilot = data["pilot"]
        pilot["infra_total"] = None
        pilot["risks"]["high"] = {"verified": 0, "missed": 0}
        report = self.compare(data)
        self.assertEqual(report.returncode, 0, report.stderr)
        delta = json.loads(report.stdout)["pilot_minus_baseline"]
        self.assertEqual(delta["human_minutes_per_1000"], -200)
        self.assertIsNone(delta["cost_per_1000"])
        self.assertIsNone(delta["miss_rate"]["high"])

        pilot.update(eligible=0, human_minutes=0, infra_total=15)
        pilot["risks"] = {key: {"verified": None, "missed": None} for key in pilot["risks"]}
        report = self.compare(data)
        self.assertEqual(report.returncode, 0, report.stderr)
        delta = json.loads(report.stdout)["pilot_minus_baseline"]
        self.assertIsNone(delta["human_minutes_per_1000"])
        self.assertIsNone(delta["cost_per_1000"])
        self.assertIsNone(delta["miss_rate"]["high"])

    def test_missing_counts_and_unknown_minutes_are_not_zeros(self):
        data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        data["pilot"].update(human_minutes=None, eligible=None)
        data["pilot"]["risks"]["high"]["missed"] = None
        report = self.compare(data)
        self.assertEqual(report.returncode, 0, report.stderr)
        delta = json.loads(report.stdout)["pilot_minus_baseline"]
        self.assertIsNone(delta["human_minutes_per_1000"])
        self.assertIsNone(delta["cost_per_1000"])
        self.assertIsNone(delta["miss_rate"]["high"])
        self.assertAlmostEqual(delta["miss_rate"]["other"], -0.06)

    def test_invalid_or_incomparable_arm_is_rejected(self):
        for patch in [
            {"population": "other"}, {"unit": "other"}, {"audit_method": "other"},
            {"currency": "USD"}, {"days": 999}, {"days": True}, {"eligible": -3},
            {"eligible": 2.5}, {"eligible": 20}, {"labor_per_hour": float("nan")},
            {"infra_total": float("inf")}, {"human_minutes": -1}, {"risks": {}},
            {"risks": {"high": {"verified": 1, "missed": 0}}},
            {"risks": {"high": {"verified": 1, "missed": 2},
                       "other": {"verified": 50, "missed": 2}}},
            {"notes": "unexpected"},
        ]:
            with self.subTest(patch=patch):
                data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
                data["pilot"].update(patch)
                self.assert_rejected(data)

    def test_invalid_input_has_no_partial_report(self):
        duplicate = EXAMPLE.read_text(encoding="utf-8").replace(
            '"eligible": 2000', '"eligible": 4000, "eligible": 2000'
        )
        for data in (duplicate, "[]", "{", {}, {"pilot": [], "baseline": {}}):
            self.assert_rejected(data)

    def assert_rejected(self, data):
        result = self.compare(data)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
