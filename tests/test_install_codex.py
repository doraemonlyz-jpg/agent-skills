"""Tests for the Codex installer using local sources only."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

if sys.version_info < (3, 11):
    raise unittest.SkipTest("The Codex profile requires Python 3.11+")

ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
    import codex_deps
    from codex_profile import inventory
    from skillctl import archive_revision, tree_hash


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
        return result

    def assert_private_install(self, reused=()):
        expected = {name for name, rule in inventory(ROOT).items() if rule["action"] == "keep"}
        self.assertEqual({p.parent.name for p in self.skills.glob("*/SKILL.md")},
                         expected.difference(reused))

    def test_clean_install_and_repeat(self):
        self.cli()
        self.assert_private_install()
        self.assertFalse((self.home / ".agents/skills").exists())
        self.assertFalse((self.home / ".claude").exists())
        self.assertFalse((self.home / ".taotao").exists())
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
        self.assert_private_install({shared.name})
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

    def test_only_exact_unmanaged_legacy_taotao_copies_are_migrated(self):
        commit = "92f781ae8701cc2d2a6f69a0194eaa0bbd1cb795"
        names = ("taotao-debug", "taotao-review", "taotao-flow")
        with patch.dict(os.environ, HOME=str(self.home), GIT_ALLOW_PROTOCOL="file",
                        GIT_NO_LAZY_FETCH="1"):
            check = subprocess.run(["git", "-C", ROOT, "cat-file", "-e", commit], capture_output=True)
            if check.returncode:
                self.skipTest("legacy Git snapshot unavailable in a shallow or exported checkout")
            for name in names:
                archive_revision(ROOT, commit, self.home / ".codex", f"skills/{name}")
        old = {name: tree_hash(self.skills / name) for name in names}
        local = self.skills / "taotao-review/notes.md"
        local.write_text("my edit")
        before = snapshot(self.home)
        self.cli(success=False)
        self.assertEqual(snapshot(self.home), before)
        local.unlink()
        self.cli()
        root = self.home / ".local/share/agent-skills"
        records = json.loads((root / "install-state.json").read_text())["installs"]["codex"]
        for name in names:
            backup, = (root / "backups").glob(f"*/codex/{name}")
            self.assertEqual(tree_hash(backup), old[name])
            self.assertEqual(records[name]["installed_hash"], tree_hash(ROOT / "skills" / name))
        before = snapshot(self.home)
        self.cli()
        self.assertEqual(snapshot(self.home), before)

    def git(self, directory, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(HOME=str(self.home), GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file")
        return subprocess.check_output(
            ["git", "-C", directory, "-c", "user.name=Fixture", "-c", "user.email=git@example.org",
             *args], env=env, text=True, timeout=20).strip()

    def dependency_fixture(self):
        self.repo = self.copy_sources().resolve()
        self.vendor = self.home / ".taotao/vendor"
        self.lock = self.repo / "skills/taotao-flow/deps.lock.json"
        self.data = json.loads(self.lock.read_text())
        self.source = self.repo / "local repositories"
        self.flags = ("--with-deps", "--deps-from", self.source)
        for pin in self.data["deps"]:
            donor = self.source / pin["name"]
            donor.mkdir(parents=True)
            self.git(donor, "init", "-q", "--template=")
            self.git(donor, "remote", "add", "origin", pin["repo"])
            (donor / "SKILL.md").write_text(pin["name"])
            (donor / "alias").symlink_to("SKILL.md")
            (donor / ".gitignore").write_text("ignored\n")
            self.git(donor, "add", ".")
            self.git(donor, "commit", "-qm", "locked")
            pin["commit"] = self.git(donor, "rev-parse", "HEAD")
        self.lock.write_text(json.dumps(self.data))

    def test_vendor_dry_run_install_repeat_and_upgrade(self):
        self.dependency_fixture()
        pin = self.data["deps"][0]
        donor = self.source / pin["name"]
        (donor / "SKILL.md").write_text("newer")
        self.git(donor, "commit", "-qam", "newer")
        (donor / "untracked").write_text("must never be copied")
        before = snapshot(self.source)
        self.cli("--deps-from", self.source, success=False, repo=self.repo)
        result = self.cli("--with-deps", "--dry-run", repo=self.repo)
        self.assertEqual(result.stdout.count("PLAN new vendor/"), 4)
        self.cli(*self.flags, "--dry-run", repo=self.repo)
        self.assertEqual(list(self.home.iterdir()), [])

        self.cli(*self.flags, repo=self.repo)
        self.assert_private_install()
        self.assertFalse((self.home / ".agents").exists())
        self.assertFalse((self.home / ".claude").exists())
        for item in self.data["deps"]:
            dest = self.vendor / item["name"]
            self.assertEqual(self.git(dest, "rev-parse", "HEAD"), item["commit"])
            self.assertEqual(self.git(dest, "remote", "get-url", "origin"), item["repo"])
            self.assertEqual((dest / "alias").read_text(), item["name"])
            self.assertFalse((dest / "untracked").exists())
        installed = snapshot(self.home)
        self.cli(*self.flags, repo=self.repo)
        self.assertEqual(snapshot(self.home), installed)

        pin["commit"] = self.git(donor, "rev-parse", "HEAD")
        self.lock.write_text(json.dumps(self.data))
        self.cli(*self.flags, repo=self.repo)
        self.assertEqual((self.vendor / pin["name"] / "SKILL.md").read_text(), "newer")
        backup, = self.vendor.glob(".backup-*")
        self.assertEqual((backup / pin["name"] / "SKILL.md").read_text(), pin["name"])
        self.assertEqual(snapshot(self.source), before)

    def test_vendor_conflicts_stop_before_any_install(self):
        self.dependency_fixture()
        pin = self.data["deps"][-1]
        dest = self.vendor / pin["name"]
        donor = self.source / pin["name"]

        def reject(detail):
            before = snapshot(self.home)
            result = self.cli(*self.flags, success=False, repo=self.repo)
            self.assertIn(detail, result.stderr)
            self.assertEqual(snapshot(self.home), before)

        self.vendor.parent.mkdir()
        self.vendor.symlink_to(self.source, target_is_directory=True)
        reject("vendor path")
        self.vendor.unlink()
        self.vendor.mkdir()
        dest.symlink_to(donor, target_is_directory=True)
        reject("unlinked Git repository")
        dest.unlink()
        dest.mkdir()
        reject("unlinked Git repository")
        shutil.copytree(donor, dest, symlinks=True, dirs_exist_ok=True)
        for name in ("untracked", "ignored", "SKILL.md"):
            (dest / name).write_text("my work")
            reject("local changes")
            (dest / name).unlink()
        self.git(dest, "restore", "SKILL.md")
        self.git(dest, "update-index", "--assume-unchanged", "SKILL.md")
        (dest / "SKILL.md").write_text("hidden edit")
        reject("index flags")
        self.git(dest, "update-index", "--no-assume-unchanged", "SKILL.md")
        self.git(dest, "restore", "SKILL.md")
        self.git(dest, "remote", "set-url", "origin", "https://example.org/other.git")
        reject("origin")

    def test_vendor_invalid_lock_or_unavailable_pin(self):
        self.dependency_fixture()
        pin = self.data["deps"][-1]
        for bad in ({"name": "../escape"}, {"name": self.data["deps"][0]["name"]},
                    {"repo": "file:///tmp/wrong"}, {"commit": "main"}, {"commit": "a" * 40}):
            with self.subTest(bad=bad):
                data = dict(self.data, deps=[*self.data["deps"][:-1], dict(pin, **bad)])
                self.lock.write_text(json.dumps(data))
                self.cli(*self.flags, success=False, repo=self.repo)
                self.assertEqual(list(self.home.iterdir()), [])

    def test_last_checkout_failure_never_publishes_earlier_repositories(self):
        self.dependency_fixture()
        pin = self.data["deps"][-1]
        donor = self.source / pin["name"]
        (donor / "outside").symlink_to(self.home)
        self.git(donor, "add", "outside")
        self.git(donor, "commit", "-qm", "bad link")
        pin["commit"] = self.git(donor, "rev-parse", "HEAD")
        self.lock.write_text(json.dumps(self.data))
        result = self.cli(*self.flags, success=False, repo=self.repo)
        self.assertIn("unsafe link", result.stderr)
        self.assertEqual(list(self.vendor.iterdir()), [])
        self.assertFalse(self.skills.exists())

    def test_vendor_swap_failure_restores_clean_old_checkout(self):
        self.dependency_fixture()
        pin = self.data["deps"][0]
        donor = self.source / pin["name"]
        dest = self.vendor / pin["name"]
        shutil.copytree(donor, dest, symlinks=True)
        (donor / "SKILL.md").write_text("updated")
        self.git(donor, "commit", "-qam", "update")
        pin["commit"] = self.git(donor, "rev-parse", "HEAD")
        self.lock.write_text(json.dumps(self.data))
        original = snapshot(dest)
        rename = os.rename

        def fail_last_swap(src, dst):
            if dst == self.vendor / self.data["deps"][-1]["name"]:
                raise OSError("simulated failed rename")
            return rename(src, dst)

        with patch("builtins.print"), patch("os.rename", side_effect=fail_last_swap):
            plan = codex_deps.plan_dependencies(self.repo, self.home, self.source)
            with self.assertRaisesRegex(OSError, "failed rename"):
                codex_deps.install_dependencies(plan)
        self.assertEqual(list(self.vendor.iterdir()), [dest])
        self.assertEqual(snapshot(dest), original)
        self.assertFalse(self.skills.exists())

    def copy_sources(self):
        repo = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for folder in ("skills", "bundled", "project-skills", "scripts"):
            shutil.copytree(ROOT / folder, repo / folder, symlinks=True)
        for filename in ("skills-manifest.json", "codex-profile.json"):
            shutil.copyfile(ROOT / filename, repo / filename)
        return repo


if __name__ == "__main__":
    unittest.main()
