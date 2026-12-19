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

    def followup_data(self):
        arm = dict(population="all", unit="order", currency="CNY", days=14,
                   audit_method="v1", eligible=100, human_minutes=20, labor_per_hour=60,
                   infra_total=20, outcome_window_days=30)
        return {
            "baseline": dict(arm, min_followup_days=35,
                             risks={"late": {"verified": 10, "missed": 3}}),
            "pilot": dict(arm, min_followup_days=30,
                          risks={"late": {"verified": 10, "missed": 0}}),
        }

    def test_same_enrollment_duration_does_not_establish_maturity(self):
        for arm, days in (("pilot", 5), ("baseline", 0)):
            with self.subTest(arm=arm):
                data = self.followup_data()
                data[arm]["min_followup_days"] = days
                self.assert_rejected(data, f"{arm}.*min_followup_days.*outcome_window_days")

    def test_common_window_allows_longer_followup_and_warns_when_unspecified(self):
        data = self.followup_data()
        result = self.compare(data)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["scope"]["days"], 14)
        self.assertIn("30-day", report["note"])
        self.assertAlmostEqual(report["pilot_minus_baseline"]["miss_rate"]["late"], -0.3)

        for row in data.values():
            del row["outcome_window_days"], row["min_followup_days"]
        legacy = self.compare(data)
        self.assertEqual(legacy.returncode, 0, legacy.stderr)
        provisional = json.loads(legacy.stdout)
        self.assertIn("maturity unverified", provisional["note"])
        self.assertEqual(provisional["pilot_minus_baseline"], report["pilot_minus_baseline"])

    def test_incomplete_or_invalid_followup_is_rejected(self):
        fields = ("outcome_window_days", "min_followup_days")
        for missing in (fields, fields[:1], fields[1:]):
            with self.subTest(missing=missing):
                data = self.followup_data()
                for field in missing:
                    del data["baseline"][field]
                self.assert_rejected(data, "baseline.*outcome_window_days.*min_followup_days")
        for field in fields:
            for value in (None, True, -1, 30.0, "30", 0):
                with self.subTest(field=field, value=value):
                    data = self.followup_data()
                    data["pilot"][field] = value
                    self.assert_rejected(data, f"pilot.*{field}")
        data = self.followup_data()
        data["pilot"]["outcome_window_days"] = 28
        self.assert_rejected(data, "different outcome_window_days")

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

    def assert_rejected(self, data, error=None):
        result = self.compare(data)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)
        if error:
            self.assertRegex(result.stderr, error)


if __name__ == "__main__":
    unittest.main()
