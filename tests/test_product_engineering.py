"""The five PM entry points must also work outside the full Codex profile."""

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
NAMES = {"pm-discovery", "pm-research-synthesis", "pm-prioritization",
         "pm-product-design", "pm-metrics"}


class ProductEngineeringTests(unittest.TestCase):
    def test_codex_only_without_required_siblings(self):
        specs = json.loads((ROOT / "skills-manifest.json").read_text(encoding="utf-8"))["skills"]
        products = {spec["name"]: spec for spec in specs if spec["name"].startswith("pm-")}
        self.assertEqual(set(products), NAMES)
        for name, spec in products.items():
            with self.subTest(name=name):
                self.assertEqual(spec["scope"], "user")
                self.assertEqual(spec["targets"], ["codex"])
                self.assertEqual(spec["dependencies"], [])

    def test_behavior_cases_cover_each_skill_and_have_separate_criteria(self):
        cases = json.loads((ROOT / "evals/pm/cases.json").read_text(encoding="utf-8"))
        self.assertEqual({case["skill"] for case in cases}, NAMES)
        self.assertEqual(len({case["id"] for case in cases}), len(cases))
        for case in cases:
            with self.subTest(case=case["id"]):
                self.assertTrue(case["prompt"].strip())
                self.assertIsInstance(case["checks"], list)
                self.assertTrue(case["checks"] and all(k.strip() for k in case["checks"]))

    def test_installed_prompts_and_local_links(self):
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run(
                [sys.executable, "-B", ROOT / "scripts/skillctl.py", "--home", home,
                 "install", *sorted(NAMES), "--target", "codex"],
                cwd=home, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            root = Path(home) / ".codex/skills"
            self.assertEqual({path.name for path in root.iterdir()}, NAMES)
            metrics = root / "pm-metrics"
            run = subprocess.run(
                [sys.executable, "-I", "-B", metrics / "scripts/compare_pilot.py",
                 metrics / "examples/pilot.json"],
                cwd=home, capture_output=True, text=True, timeout=20,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("pilot_minus_baseline", json.loads(run.stdout))
            for name in sorted(NAMES):
                with self.subTest(name=name):
                    skill = root / name
                    ui = (skill / "agents/openai.yaml").read_text(encoding="utf-8")
                    self.assertIn(f'default_prompt: "${name} ', ui)
                    for path in skill.rglob("*.md"):
                        body = path.read_text(encoding="utf-8")
                        for link in re.findall(r"\]\(([^)\s]+)\)", body):
                            if link.startswith(("https://", "#")):
                                continue
                            target = (path.parent / link.split("#")[0]).resolve()
                            self.assertTrue(target.is_relative_to(skill.resolve()), (path, link))
                            self.assertTrue(target.is_file(), (path, link))


if __name__ == "__main__":
    unittest.main()
