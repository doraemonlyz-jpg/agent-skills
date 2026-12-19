"""Exercise the read-only profile using an isolated Codex home."""

from collections import Counter
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

if sys.version_info < (3, 11):
    raise unittest.SkipTest("The Codex profile requires Python 3.11+")

ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
    import codex_profile as profile


class CodexProfileTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.enterContext(patch.dict(os.environ, HOME=str(self.home)))
        self.entries = profile.inventory(ROOT)

    def test_complete_profile(self):
        self.assertEqual(len(self.entries), 54)
        self.assertEqual(Counter(r["action"] for r in self.entries.values()),
                         {"keep": 40, "merge": 7, "off": 7})
        self.assertNotIn("citrix-vdi-ops", self.entries)
        self.assertNotIn("mystockagent-delivery-workflow", self.entries)
        for name, rule in self.entries.items():
            if rule["action"] == "merge":
                self.assertEqual(self.entries[rule["use"]]["action"], "keep", name)

    def test_guide_covers_each_active_skill_once(self):
        guide = (ROOT / "docs/codex-skills-guide.zh-CN.md").read_text(encoding="utf-8")
        headings = re.findall(r"^### (\d+)\. `([a-z0-9-]+)`", guide, re.M)
        active = [name for name, rule in self.entries.items() if rule["action"] == "keep"]
        self.assertCountEqual([name for _, name in headings], active)
        self.assertEqual([int(number) for number, _ in headings], list(range(1, len(active) + 1)))
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"换机一键安装 {len(active)} 个 Codex 技能", readme)
        self.assertIn(f"换机一键安装-{len(active)}-个-codex-技能", guide)

    @patch.object(profile, "load_manifest", return_value=[])
    def test_invalid_rules_rejected(self, _manifest):
        original = {k: self.entries[k] for k in ("review", "omm-push", "production-readiness")}
        for bad in ({"action": "delete"}, {"use": "unknown"}, {"use": "omm-push"},
                    {"use": "review"}, {"entry": ".agents/skills/../review/SKILL.md"}):
            with self.subTest(bad=bad):
                rule = dict(original["review"], **bad)
                data = {"version": 1, "external": {**original, "review": rule}}
                (self.home / "codex-profile.json").write_text(json.dumps(data))
                with self.assertRaisesRegex(ValueError, "review"):
                    profile.inventory(self.home)

    def test_rendered_exclusions_are_exact_and_read_only(self):
        shared = self.home / ".agents/skills"
        shared.mkdir(parents=True)
        package = self.home / '图表 "package"'
        package.mkdir()
        (shared / "oh-my-mermaid").symlink_to(package, target_is_directory=True)
        excluded = {}
        for name, rule in self.entries.items():
            file = self.home / rule["entry"]
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(name)
            rule["sha256"] = profile.tree_hash(file.parent)
            if rule["action"] != "keep":
                excluded[file.resolve()] = False
        config = self.home / ".codex/config.toml"
        custom = '# user\n[[skills.config]]\npath = "~/other/SKILL.md"\nenabled = false\n'
        config.write_text(custom)
        fragment = subprocess.check_output(
            [sys.executable, "-B", str(profile.__file__), "--show-exclusions"], text=True)
        self.assertEqual(config.read_text(), custom)
        self.assertEqual(profile.configured(fragment), excluded)
        self.assertIn(package / "omm-push/SKILL.md", excluded)
        self.assertEqual(list(profile.audit(self.home, self.entries, custom + fragment)), [])
        config.write_text(custom + fragment)
        # The CLI compares these placeholder files against the real profile hashes.
        check = subprocess.run([sys.executable, "-B", str(profile.__file__)],
                               text=True, capture_output=True)
        self.assertEqual(check.returncode, 1, check.stderr)
        self.assertEqual(check.stdout.count("CHANGED "), len(self.entries))
        self.assertEqual(config.read_text(), custom + fragment)
        alias = custom.replace("~/other", "~/.agents/skills/oh-my-mermaid/omm-push")
        with self.assertRaisesRegex(ValueError, "duplicate override"):
            profile.configured(fragment + alias)

    def test_drift_missing_wrong_overrides_and_unmanaged(self):
        rules = {k: self.entries[k] for k in ("grill-me", "archify", "review", "find-skills")}
        for rel in ("grill-me", "extra", ".system/builtin"):
            file = self.home / ".codex/skills" / rel / "SKILL.md"
            file.parent.mkdir(parents=True)
            file.write_text(rel)
        review = self.home / rules["review"]["entry"]
        review.parent.mkdir(parents=True)
        review.write_text("review")
        rules["review"]["sha256"] = profile.tree_hash(review.parent)
        config = '[[skills.config]]\npath = "~/.codex/skills/grill-me/SKILL.md"\nenabled = false\n'
        with patch.dict(os.environ, HOME=str(self.home / "other-home")):
            self.assertCountEqual(profile.audit(self.home, rules, config), [
                "CHANGED grill-me", "ENABLE grill-me", "MISSING archify", "DISABLE review",
                "UNMANAGED .codex/skills/extra/SKILL.md",
            ])


if __name__ == "__main__":
    unittest.main()
