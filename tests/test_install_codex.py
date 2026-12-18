"""Black-box tests for the offline Codex profile installer."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

if sys.version_info < (3, 11):
    raise unittest.SkipTest("The Codex profile requires Python 3.11+")

ROOT = Path(__file__).resolve().parents[1]


def snapshot(root):
    """Catch rewrites even when a copy preserves timestamps and file contents."""
    result = {}
    for path in root.rglob("*"):
        stat = path.lstat()
        result[path.relative_to(root)] = (stat.st_ino, stat.st_ctime_ns, stat.st_size)
    return result


class InstallCodexTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory(prefix="codex home "))
        self.home = Path(temp).resolve()
        self.skills = self.home / ".codex/skills"

    def cli(self, *args, script="install_codex.py", success=True, repo=ROOT):
        env = dict(os.environ, HOME=str(self.home), CODEX_HOME=str(self.home / ".codex"))
        result = subprocess.run(
            [sys.executable, "-B", repo / "scripts" / script, "--home", self.home, *args],
            cwd=self.home, env=env, text=True, capture_output=True, timeout=60,
        )
        self.assertNotIn("Traceback (most recent call last)", result.stderr)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)

    def test_clean_install_and_repeat(self):
        self.cli()
        self.assertEqual(len(list(self.skills.glob("*/SKILL.md"))), 27)
        self.assertFalse((self.home / ".agents/skills").exists())
        self.assertFalse((self.home / ".claude").exists())
        self.cli(script="codex_profile.py")
        before = snapshot(self.home)
        self.cli()
        self.assertEqual(snapshot(self.home), before)

    def test_dry_run_leaves_home_empty(self):
        self.cli("--dry-run")
        self.assertEqual(list(self.home.iterdir()), [])

    def test_late_conflict_does_not_install_earlier_skills(self):
        dest = self.skills / "word-report-styles"
        dest.mkdir(parents=True)
        (dest / "SKILL.md").write_text("---\nname: local-only\n---\n")
        before = snapshot(self.home)
        self.cli(success=False)
        self.assertEqual(snapshot(self.home), before)

    def test_symlink_conflict_does_not_write_through_link(self):
        self.skills.mkdir(parents=True)
        other = self.home / "other"
        other.mkdir()
        (self.skills / "word-report-styles").symlink_to(other, target_is_directory=True)
        before = snapshot(self.home)
        self.cli(success=False)
        self.assertEqual(snapshot(self.home), before)

    def test_existing_shared_skill_is_reused(self):
        shared = self.home / ".agents/skills/requirements-gate"
        shutil.copytree(ROOT / "bundled" / shared.name, shared)
        before = snapshot(shared.parent)
        self.cli()
        self.assertEqual(snapshot(shared.parent), before)
        self.assertFalse(os.path.lexists(self.skills / shared.name))
        self.assertEqual(len(list(self.skills.glob("*/SKILL.md"))), 26)
        self.cli(script="codex_profile.py")

    def test_disabled_entry_does_not_change_config_or_install_files(self):
        config = self.home / ".codex/config.toml"
        config.parent.mkdir()
        config.write_text('[[skills.config]]\npath = "~/.codex/skills/grill-me/SKILL.md"\n'
                          'enabled = false\n')
        before = snapshot(self.home)
        self.cli(success=False)
        self.assertEqual(snapshot(self.home), before)

    def test_changed_snapshot_is_rejected_before_install(self):
        repo = self.copy_sources()
        (repo / "bundled/requirements-gate/SKILL.md").write_text("---\nname: requirements-gate\n---\n")
        self.cli(repo=repo, success=False)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_managed_upgrade_and_local_edits(self):
        repo = self.copy_sources()
        self.cli(repo=repo)
        updated = repo / "skills/taotao-debug/example.md"
        updated.write_text("update")
        self.cli(repo=repo)
        installed = self.skills / "taotao-debug/example.md"
        self.assertEqual(installed.read_text(), "update")
        installed.write_text("my edit")
        before = snapshot(self.home)
        self.cli(repo=repo, success=False)
        self.assertEqual(snapshot(self.home), before)

    def copy_sources(self):
        repo = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for folder in ("skills", "bundled", "project-skills", "scripts"):
            shutil.copytree(ROOT / folder, repo / folder, symlinks=True)
        for filename in ("skills-manifest.json", "codex-profile.json"):
            shutil.copyfile(ROOT / filename, repo / filename)
        return repo


if __name__ == "__main__":
    unittest.main()
