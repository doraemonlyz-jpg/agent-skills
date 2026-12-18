"""Check the self-contained Codex interview and target-specific installs."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CodexSkillsTests(unittest.TestCase):
    def test_named_skills_install_for_codex(self):
        with tempfile.TemporaryDirectory() as home:
            names = ["first-principles-analysis", "grill-me", "interview-me"]
            result = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts/skillctl.py"), "--home", home,
                 "install", *names, "--target", "codex"],
                text=True, capture_output=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            root = Path(home) / ".codex/skills"
            self.assertEqual({s.name for s in root.iterdir()}, set(names))
            self.assertFalse((Path(home) / ".claude").exists())
            for name in names:
                self.assertEqual((root / name / "SKILL.md").read_bytes(),
                                 (ROOT / "skills" / name / "SKILL.md").read_bytes())
            for name in ("grill-me", "interview-me"):
                self.assertIn("MIT License", (root / name / "LICENSE").read_text())
                self.assertTrue((root / name / ".upstream").is_file())

    def test_grill_me_requires_no_external_dispatch(self):
        text = (ROOT / "skills/grill-me/SKILL.md").read_text()
        self.assertNotIn("Call the Skill tool", text)
        self.assertNotIn("AskUserQuestion", text)
        self.assertIn("recommended answer", text)
        self.assertIn("Wait for", text)
        self.assertIn("confirmation", text)

    def test_codex_install_omits_claude_only_and_project_skills(self):
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts/skillctl.py"), "--home", home,
                 "install", "--target", "codex"],
                text=True, capture_output=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            dest = Path(home) / ".codex/skills"
            self.assertTrue((dest / "interview-me/SKILL.md").is_file())
            self.assertFalse((dest / "citrix-vdi-ops").exists())
            self.assertFalse((dest / "mystockagent-delivery-workflow").exists())
            self.assertFalse((Path(home) / ".claude").exists())

    def test_release_filters_codex_without_changing_shared_or_other_targets(self):
        import importlib.util
        from unittest.mock import patch
        spec = importlib.util.spec_from_file_location("release", ROOT / "setup/release.py")
        release = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(release)
        with tempfile.TemporaryDirectory() as home:
            sandbox = Path(home)
            codex, other = sandbox / "codex", sandbox / "smartwork"
            codex.mkdir()
            other.mkdir()
            sample = [ROOT / "skills" / n for n in ("citrix-vdi-ops", "grill-me", "taotao-flow")]
            env = {"AGENTS_SKILLS_DIR": str(sandbox / "shared"),
                   "SKILL_TARGETS": f"codex={codex}:smartwork={other}"}
            with patch.dict("os.environ", env):
                release.sync(sample, dry_run=False, manifest=ROOT / "skills-manifest.json")
                self.assertFalse((codex / "citrix-vdi-ops").exists())
                self.assertTrue((codex / "grill-me/SKILL.md").exists())
                self.assertTrue((codex / "taotao-flow/SKILL.md").exists())
                self.assertTrue((other / "citrix-vdi-ops/SKILL.md").exists())
                marker = codex / "citrix-vdi-ops/SKILL.md"
                marker.parent.mkdir()
                marker.write_text("---\nname: citrix-vdi-ops\n---\nlocal")
                release.sync(sample, dry_run=False, manifest=ROOT / "skills-manifest.json")
                self.assertTrue(marker.read_text().endswith("local"))


if __name__ == "__main__":
    unittest.main()
