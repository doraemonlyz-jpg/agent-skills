from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "skillctl.py"
SPEC = importlib.util.spec_from_file_location("skillctl_under_test", SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("unable to load skillctl.py")
SKILLCTL = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = SKILLCTL
SPEC.loader.exec_module(SKILLCTL)


class SkillctlTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.base = Path(self.tempdir.name)
        self.repo = self.base / "repo"
        self.home = self.base / "home"
        self.repo.mkdir()
        self.home.mkdir()
        self.skills = [
            {
                "name": "shared-skill",
                "path": "skills/shared-skill",
                "version": "1.0.0",
                "targets": ["codex", "claude"],
                "scope": "user",
                "dependencies": [],
            },
            {
                "name": "claude-only",
                "path": "skills/claude-only",
                "version": "1.0.0",
                "targets": ["claude"],
                "scope": "user",
                "dependencies": [],
            },
            {
                "name": "project-skill",
                "path": "project-skills/project-skill",
                "version": "1.0.0",
                "targets": ["codex"],
                "scope": "project",
                "dependencies": ["shared-skill>=1.0.0"],
            },
        ]
        for skill in self.skills:
            self.write_skill(skill["name"], skill["version"], skill["path"])
        self.write_manifest()

    def run_cli(
        self,
        *args: str,
        repo: Path | None = None,
        home: Path | None = None,
    ) -> subprocess.CompletedProcess[str]:
        environment = os.environ.copy()
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--repo",
                str(repo or self.repo),
                "--home",
                str(home or self.home),
                *args,
            ],
            check=False,
            capture_output=True,
            text=True,
            env=environment,
        )

    def write_manifest(self, repo: Path | None = None) -> None:
        destination = (repo or self.repo) / "skills-manifest.json"
        destination.write_text(
            json.dumps({"schema_version": 1, "skills": self.skills}, indent=2) + "\n",
            encoding="utf-8",
        )

    def write_skill(
        self,
        name: str,
        version: str,
        relative_path: str,
        *,
        body: str = "Follow the test workflow.",
        repo: Path | None = None,
    ) -> None:
        folder = (repo or self.repo) / relative_path
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "SKILL.md").write_text(
            "\n".join(
                [
                    "---",
                    f"name: {name}",
                    f"description: Test skill {name}.",
                    "metadata:",
                    f"  version: {version}",
                    "---",
                    "",
                    f"# {name}",
                    "",
                    body,
                    "",
                ]
            ),
            encoding="utf-8",
        )

    def git(self, repo: Path, *args: str) -> str:
        result = subprocess.run(
            ["git", "-C", str(repo), *args],
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout.strip()

    def initialize_git(self, repo: Path) -> None:
        self.git(repo, "init", "-b", "main")
        self.git(repo, "config", "user.email", "skillctl-tests@example.invalid")
        self.git(repo, "config", "user.name", "skillctl tests")
        self.git(repo, "add", ".")
        self.git(repo, "commit", "-m", "initial")

    def test_verify_accepts_valid_manifest(self) -> None:
        result = self.run_cli("verify")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("verified 3 skills", result.stdout)

    def test_verify_rejects_path_traversal(self) -> None:
        self.skills[0]["path"] = "../outside"
        self.write_manifest()

        result = self.run_cli("verify")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("path", result.stderr.lower())

    def test_verify_rejects_manifest_and_frontmatter_version_mismatch(self) -> None:
        self.skills[0]["version"] = "2.0.0"
        self.write_manifest()

        result = self.run_cli("verify")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("version mismatch", result.stderr.lower())

    def test_verify_rejects_unsatisfied_dependency_version(self) -> None:
        self.skills[2]["dependencies"] = ["shared-skill>=2.0.0"]
        self.write_manifest()

        result = self.run_cli("verify")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("requires shared-skill>=2.0.0", result.stderr.lower())

    def test_verify_rejects_claude_only_tools_for_codex_target(self) -> None:
        skill_file = self.repo / "skills/shared-skill/SKILL.md"
        skill_file.write_text(
            skill_file.read_text(encoding="utf-8").replace(
                "metadata:\n", "allowed-tools: AskUserQuestion, Artifact\nmetadata:\n"
            ),
            encoding="utf-8",
        )

        result = self.run_cli("verify")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("codex", result.stderr.lower())

    def test_stable_install_respects_targets_and_scope(self) -> None:
        result = self.run_cli("install", "--target", "all")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.home / ".codex/skills/shared-skill/SKILL.md").is_file())
        self.assertTrue((self.home / ".claude/skills/shared-skill/SKILL.md").is_file())
        self.assertTrue((self.home / ".claude/skills/claude-only/SKILL.md").is_file())
        self.assertFalse((self.home / ".codex/skills/claude-only").exists())
        self.assertFalse((self.home / ".codex/skills/project-skill").exists())
        state = json.loads(
            (self.home / ".local/share/agent-skills/install-state.json").read_text()
        )
        self.assertEqual(state["installs"]["codex"]["shared-skill"]["mode"], "stable")

    def test_install_refuses_to_overwrite_unmanaged_divergent_skill(self) -> None:
        destination = self.home / ".codex/skills/shared-skill"
        destination.mkdir(parents=True)
        (destination / "SKILL.md").write_text("user changes\n", encoding="utf-8")

        result = self.run_cli("install", "shared-skill", "--target", "codex")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unmanaged", result.stderr.lower())
        self.assertEqual((destination / "SKILL.md").read_text(), "user changes\n")

    def test_identical_existing_copy_is_adopted_without_force(self) -> None:
        source = self.repo / "skills/shared-skill"
        destination = self.home / ".codex/skills/shared-skill"
        destination.parent.mkdir(parents=True)
        shutil.copytree(source, destination)

        result = self.run_cli("install", "shared-skill", "--target", "codex")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("adopted", result.stdout.lower())
        state = json.loads(
            (self.home / ".local/share/agent-skills/install-state.json").read_text()
        )
        self.assertIn("shared-skill", state["installs"]["codex"])

    def test_failed_swap_preserves_old_destination_for_manual_recovery(self) -> None:
        manager = SKILLCTL.SkillManager(self.repo, self.home)
        source = self.repo / "skills/shared-skill"
        destination = self.home / ".codex/skills/shared-skill"
        destination.parent.mkdir(parents=True)
        shutil.copytree(source, destination)
        original = destination / "local-change.txt"
        original.write_text("preserve me\n", encoding="utf-8")
        real_replace = SKILLCTL.os.replace

        def fail_final_swap_and_restore(source_path: Path, target_path: Path) -> None:
            source_name = Path(source_path).name
            if source_name.startswith(".skillctl-stage-") or source_name.startswith(
                ".skillctl-old-"
            ):
                raise OSError("simulated rename failure")
            real_replace(source_path, target_path)

        with mock.patch.object(
            SKILLCTL.os, "replace", side_effect=fail_final_swap_and_restore
        ):
            with self.assertRaises(OSError):
                manager._deploy(source, destination, "stable")

        recovery_paths = list(destination.parent.glob(".skillctl-old-shared-skill-*"))
        self.assertEqual(len(recovery_paths), 1)
        self.assertEqual(
            (recovery_paths[0] / "local-change.txt").read_text(encoding="utf-8"),
            "preserve me\n",
        )

    def test_dev_install_creates_source_symlink(self) -> None:
        result = self.run_cli(
            "install", "shared-skill", "--target", "claude", "--mode", "dev"
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        destination = self.home / ".claude/skills/shared-skill"
        self.assertTrue(destination.is_symlink())
        self.assertEqual(destination.resolve(), (self.repo / "skills/shared-skill").resolve())

    def test_status_reports_installed_drift(self) -> None:
        install = self.run_cli("install", "shared-skill", "--target", "codex")
        self.assertEqual(install.returncode, 0, install.stderr)
        installed = self.home / ".codex/skills/shared-skill/SKILL.md"
        installed.write_text(installed.read_text() + "local drift\n", encoding="utf-8")

        result = self.run_cli("status", "--target", "codex")

        self.assertEqual(result.returncode, 1)
        self.assertIn("DRIFT", result.stdout)

    def test_status_reports_executable_mode_drift(self) -> None:
        source_script = self.repo / "skills/shared-skill/scripts/run.sh"
        source_script.parent.mkdir()
        source_script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        source_script.chmod(0o755)
        install = self.run_cli("install", "shared-skill", "--target", "codex")
        self.assertEqual(install.returncode, 0, install.stderr)
        installed_script = self.home / ".codex/skills/shared-skill/scripts/run.sh"
        installed_script.chmod(0o644)

        result = self.run_cli("status", "--target", "codex")

        self.assertEqual(result.returncode, 1)
        self.assertIn("DRIFT codex/shared-skill", result.stdout)

    def test_status_reports_dirty_repository(self) -> None:
        self.initialize_git(self.repo)
        skill_file = self.repo / "skills/shared-skill/SKILL.md"
        skill_file.write_text(
            skill_file.read_text(encoding="utf-8") + "working tree change\n",
            encoding="utf-8",
        )

        result = self.run_cli("status", "--target", "codex")

        self.assertEqual(result.returncode, 1)
        self.assertIn("REPO_DIRTY", result.stdout)

    def test_rollback_installs_requested_skill_tag(self) -> None:
        self.initialize_git(self.repo)
        self.git(self.repo, "tag", "shared-skill/v1.0.0")
        self.skills[0]["version"] = "2.0.0"
        self.write_manifest()
        self.write_skill("shared-skill", "2.0.0", "skills/shared-skill", body="version two")
        self.git(self.repo, "add", ".")
        self.git(self.repo, "commit", "-m", "shared skill v2")
        install = self.run_cli("install", "shared-skill", "--target", "codex")
        self.assertEqual(install.returncode, 0, install.stderr)

        result = self.run_cli(
            "rollback", "shared-skill", "1.0.0", "--target", "codex"
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        installed = (self.home / ".codex/skills/shared-skill/SKILL.md").read_text()
        self.assertIn("version: 1.0.0", installed)
        self.assertNotIn("version two", installed)

    def test_update_previews_then_fast_forwards_and_installs(self) -> None:
        seed = self.repo
        self.initialize_git(seed)
        remote = self.base / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        self.git(seed, "remote", "add", "origin", str(remote))
        self.git(seed, "push", "-u", "origin", "main")
        checkout = self.base / "checkout"
        subprocess.run(
            ["git", "clone", "--branch", "main", str(remote), str(checkout)],
            check=True,
            capture_output=True,
        )
        old_head = self.git(checkout, "rev-parse", "HEAD")
        self.skills[0]["version"] = "1.1.0"
        self.write_manifest(repo=seed)
        self.write_skill(
            "shared-skill", "1.1.0", "skills/shared-skill", body="updated", repo=seed
        )
        self.git(seed, "add", ".")
        self.git(seed, "commit", "-m", "update shared skill")
        self.git(seed, "push", "origin", "main")
        remote_head = self.git(seed, "rev-parse", "HEAD")

        preview = self.run_cli("update", repo=checkout)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn("BEHIND", preview.stdout)
        self.assertEqual(self.git(checkout, "rev-parse", "HEAD"), old_head)

        # Running the release hook during a managed update must not change
        # installations outside the selected home or target.
        other = self.base / "other-codex"
        other.mkdir()
        shutil.copytree(checkout / "skills/shared-skill", other / "shared-skill")
        note = other / "shared-skill/notes.txt"
        note.write_text("private notes")
        hook = checkout / ".git/hooks/post-merge"
        (checkout / "setup").mkdir()
        shutil.copy2(ROOT / "setup/release.py", checkout / "setup/release.py")
        hook.write_text('#!/bin/sh\npython3 setup/release.py --sync --quiet\n')
        hook.chmod(0o755)
        with mock.patch.dict(os.environ, {"SKILL_TARGETS": f"codex={other}"}):
            update = self.run_cli("update", "--apply", "--target", "claude", repo=checkout)
        self.assertEqual(update.returncode, 0, update.stderr)
        self.assertEqual(self.git(checkout, "rev-parse", "HEAD"), remote_head)
        updated = self.home / ".claude/skills/shared-skill/SKILL.md"
        self.assertIn("updated", updated.read_text())
        self.assertFalse((self.home / ".codex").exists())
        self.assertEqual(note.read_text(), "private notes")

    def test_update_refuses_local_only_files_in_a_managed_source(self) -> None:
        (self.repo / ".gitignore").write_text("*.local\n")
        self.initialize_git(self.repo)
        checkout = self.base / "checkout"
        self.git(self.repo, "clone", "-q", str(self.repo), str(checkout))
        personal = checkout / "skills/shared-skill/notes.local"
        personal.write_text("only on this machine")
        for ahead in (False, True):
            with self.subTest(ahead=ahead):
                if ahead:
                    self.git(self.repo, "commit", "--allow-empty", "-m", "remote change")
                result = self.run_cli("update", "--apply", "--target", "codex", repo=checkout)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("notes.local", result.stderr)
                self.assertFalse((self.home / ".codex/skills/shared-skill").exists())
                self.assertEqual(personal.read_text(), "only on this machine")

    def test_convert_managed_dev_link_to_stable_after_source_change(self) -> None:
        linked = self.run_cli("install", "shared-skill", "--target", "codex", "--mode", "dev")
        self.assertEqual(linked.returncode, 0, linked.stderr)
        source = self.repo / "skills/shared-skill"
        (source / "new.md").write_text("new")
        (source / ".DS_Store").write_text("ignore")
        stable = self.run_cli("install", "shared-skill", "--target", "codex")
        self.assertEqual(stable.returncode, 0, stable.stderr)
        dest = self.home / ".codex/skills/shared-skill"
        self.assertFalse(dest.is_symlink())
        self.assertFalse((dest / ".DS_Store").exists())
        self.assertEqual((dest / "new.md").read_text(), "new")
        self.assertTrue((source / ".DS_Store").is_file())

    def test_update_conflict_blocks_merge_before_changing_checkout(self) -> None:
        self.initialize_git(self.repo)
        checkout = self.base / "checkout"
        self.git(self.repo, "clone", "-q", str(self.repo), str(checkout))
        old = self.git(checkout, "rev-parse", "HEAD")
        target = self.home / ".codex/skills/shared-skill"
        target.mkdir(parents=True)
        (target / "notes.txt").write_text("private")
        self.write_skill("shared-skill", "1.0.0", "skills/shared-skill", body="updated")
        self.git(self.repo, "commit", "-am", "change source")
        result = self.run_cli("update", "--apply", repo=checkout)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("unmanaged", result.stderr)
        self.assertEqual(self.git(checkout, "rev-parse", "HEAD"), old)
        self.assertEqual((target / "notes.txt").read_text(), "private")

    def test_rollback_rejects_dev_without_breaking_existing_install(self) -> None:
        self.initialize_git(self.repo)
        self.git(self.repo, "tag", "shared-skill/v1.0.0")
        self.assertEqual(self.run_cli("install", "shared-skill").returncode, 0)
        result = self.run_cli("rollback", "shared-skill", "1.0.0", "--mode", "dev")
        self.assertEqual(result.returncode, 2, result.stderr)
        dest = self.home / ".codex/skills/shared-skill"
        self.assertTrue((dest / "SKILL.md").is_file())
        self.assertFalse(dest.is_symlink())

    def test_rollback_dependent_keeps_installed_dependency(self) -> None:
        self.initialize_git(self.repo)
        self.git(self.repo, "tag", "project-skill/v1.0.0")
        before = self.run_cli("rollback", "project-skill", "1.0.0", "--target", "codex")
        self.assertIn("requires", before.stderr)
        self.assertEqual(before.returncode, 2)
        self.assertEqual(self.run_cli("install", "shared-skill").returncode, 0)
        note = self.home / ".codex/skills/shared-skill/notes.txt"
        note.write_text("local")
        result = self.run_cli("rollback", "project-skill", "1.0.0", "--target", "codex")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.home / ".codex/skills/project-skill/SKILL.md").is_file())
        self.assertEqual(note.read_text(), "local")
        self.assertNotIn("codex/shared-skill", result.stdout)

    def test_rollback_requires_a_real_tag_not_a_similarly_named_branch(self) -> None:
        self.initialize_git(self.repo)
        self.git(self.repo, "branch", "shared-skill/v1.0.0")
        result = self.run_cli("rollback", "shared-skill", "1.0.0")
        self.assertEqual(result.returncode, 2)
        self.assertFalse((self.home / ".codex").exists())

    def test_install_refuses_source_alias_even_with_force(self) -> None:
        (self.home / ".codex").mkdir()
        source = self.repo / "skills/shared-skill"
        (self.home / ".codex/skills").symlink_to(source.parent, target_is_directory=True)
        result = self.run_cli("install", "--mode", "dev", "--force", "--target", "codex")
        self.assertEqual(result.returncode, 2)
        self.assertIn("overlap", result.stderr)
        self.assertFalse(source.is_symlink())
        self.assertTrue((source / "SKILL.md").is_file())

    def test_rejects_symlink_to_external_skill_contents(self) -> None:
        external = self.base / "unrelated"
        external.mkdir()
        (self.repo / "skills/shared-skill/assets").symlink_to(external, target_is_directory=True)
        result = self.run_cli("verify")
        self.assertEqual(result.returncode, 2)
        self.assertIn("symlink", result.stderr)

    def test_directory_symlink_in_installation_is_local_drift(self) -> None:
        self.assertEqual(self.run_cli("install", "shared-skill").returncode, 0)
        link = self.home / ".codex/skills/shared-skill/notes"
        link.symlink_to(self.repo, target_is_directory=True)
        result = self.run_cli("status", "--target", "codex")
        self.assertEqual(result.returncode, 1)
        self.assertIn("DRIFT codex/shared-skill", result.stdout)

    def test_save_each_successful_install_before_next_swap(self) -> None:
        manager = SKILLCTL.SkillManager(self.repo, self.home)
        deploy = manager._deploy

        def simulate_disk_full(source, destination, mode):
            if destination.parent.parent.name == ".claude":
                raise OSError("disk full")
            return deploy(source, destination, mode)

        with mock.patch.object(manager, "_deploy", side_effect=simulate_disk_full):
            with self.assertRaisesRegex(OSError, "disk full"):
                manager.install(["shared-skill"], "all", "stable", False, False)
        state = manager.load_state()
        self.assertIn("shared-skill", state["installs"]["codex"])
        self.assertNotIn("shared-skill", state["installs"]["claude"])

    def test_remote_status_detects_only_remote_drift(self) -> None:
        self.initialize_git(self.repo)
        self.git(self.repo, "remote", "add", "origin", str(self.repo))
        self.assertEqual(self.run_cli("install").returncode, 0)
        self.assertEqual(self.run_cli("status", "--remote").returncode, 0)
        checkout = self.base / "checkout"
        self.git(self.repo, "clone", "-q", str(self.repo), str(checkout))
        self.git(self.repo, "commit", "--allow-empty", "-m", "remote change")
        result = self.run_cli("status", "--remote", repo=checkout)
        self.assertIn("REMOTE_DIFFERENT", result.stdout)
        self.assertEqual(result.returncode, 1)

    def test_bad_manifest_input_has_a_clear_error(self) -> None:
        for value in ([], {"schema_version": 1, "skills": [dict(self.skills[0], targets=[{}])]}):
            with self.subTest(value=value):
                (self.repo / "skills-manifest.json").write_text(json.dumps(value))
                result = self.run_cli("verify")
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("Traceback", result.stderr)

    def test_incompatible_dependency_is_not_silently_skipped(self) -> None:
        self.skills[0]["dependencies"] = ["claude-only"]
        self.write_manifest()
        result = self.run_cli("verify")
        self.assertEqual(result.returncode, 2)
        self.assertIn("claude-only", result.stderr)


if __name__ == "__main__":
    unittest.main()
