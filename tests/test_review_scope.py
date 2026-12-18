"""Exercise local review boundaries against real Git indexes and the push gate."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/taotao-flow/scripts"
SCOPE = SCRIPTS / "review-scope.py"
BASE = ".taotao/reviews/before.json"


class ReviewScopeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="flow test ")
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name).resolve()
        self.git("init", "-q", "-b", "feature/test")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.hooksPath", "/dev/null")
        (self.repo / ".gitignore").write_text(".taotao/\n.superpowers/\ncache/\n")
        self.go = self.repo / "old filename.go"
        self.go.write_text("package demo\n")
        self.git("add", ".")
        self.git("commit", "-qm", "initial")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def scope(self, *args, fail=False):
        result = subprocess.run([sys.executable, SCOPE, *args], cwd=self.repo,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, not fail, result.stderr)
        return result.stdout

    def reviewed(self):
        self.scope("snapshot", "--out", BASE)
        data = {"result": "pass", "branch": "feature/test", "commitReady": True,
                "reviewSnapshot": BASE, "headCommit": self.git("rev-parse", "HEAD")}
        (self.repo / ".taotao/cr-status.json").write_text(json.dumps(data))

    def gate(self, *args):
        return json.loads(subprocess.check_output(
            ["bash", SCRIPTS / "commit-gate.sh", str(self.repo), *args], cwd=self.repo))

    def test_equal_worktree_cannot_hide_new_staged_content(self):
        self.reviewed()
        self.go.write_text("package staged\n")
        self.git("add", ".")
        self.go.write_text("package demo\n")
        index = self.repo / ".git/index"
        saved = index.read_bytes()
        patch = self.scope("diff", "--base", BASE)
        self.assertIn("## index", patch)
        self.assertIn("+package staged", patch)
        self.assertNotIn("## worktree", patch)
        self.assertEqual(self.gate()["verdict"], "block_changed_after_cr")
        self.assertEqual(saved, index.read_bytes())

    def test_reviewed_content_can_be_committed_but_new_edits_block(self):
        self.go.write_text("package changed\n")
        self.reviewed()
        self.assertEqual(self.gate()["verdict"], "warn")  # No scanner evidence
        self.git("add", ".")
        self.git("commit", "-qm", "reviewed content")
        self.assertEqual(self.gate()["verdict"], "warn")
        (self.repo / "extra file.go").write_text("package extra\n")
        gate = self.gate()
        self.assertEqual(gate["verdict"], "block_changed_after_cr")
        self.assertEqual(gate["scope"]["changed_after_cr"], ["extra file.go"])

    def test_partial_commit_and_pushing_only_the_old_head_are_blocked(self):
        self.go.write_text("package demo\nvar total = calc()\n")
        (self.repo / "calc.go").write_text("package demo\nfunc calc() int {return 1}\n")
        self.reviewed()
        self.assertEqual(self.gate("--range", "HEAD")["verdict"], "block_changed_after_cr")
        self.git("commit", "-qm", "partial", "--", self.go.name)
        gate = self.gate("--range", "HEAD~1..HEAD")
        self.assertEqual(gate["verdict"], "block_changed_after_cr")
        self.assertIn("calc.go", gate["scope"]["changed_after_cr"])
        self.git("add", "calc.go")
        self.git("commit", "-qm", "complete")
        self.assertEqual(self.gate("--range", "HEAD~2..HEAD")["verdict"], "warn")
        self.assertEqual(self.gate("--range", "HEAD~1")["verdict"], "block_invalid_cr")

    def test_mixed_commit_index_and_worktree_changes(self):
        self.reviewed()
        self.go.unlink()
        self.git("commit", "-qam", "delete tracked file")
        (self.repo / "db.sql").write_text("SELECT 1;\n")
        self.git("add", "db.sql")
        (self.repo / "db.sql").write_text("SELECT 2;\n")
        (self.repo / "extra.go").write_text("package extra\n")
        patch = self.scope("diff", "--base", BASE)
        for text in ("## HEAD", "deleted file mode", "## index", "+SELECT 1;",
                     "## worktree", "+SELECT 2;", "+package extra"):
            self.assertIn(text, patch)

    def test_identical_stat_metadata_does_not_hide_worktree_edits(self):
        self.reviewed()
        # Reproduce a coarse filesystem clock deterministically, without sleeps.
        self.git("config", "core.trustctime", "false")
        self.git("config", "core.checkStat", "minimal")
        fixed = (1700000000, 1700000000)
        self.go.write_text("package staged1\n")
        os.utime(self.go, fixed)
        self.git("add", "--", self.go.name)
        self.go.write_text("package staged2\n")
        os.utime(self.go, fixed)
        index = self.repo / ".git/index"
        saved = index.read_bytes()
        patch = self.scope("diff", "--base", BASE)
        tree = subprocess.check_output(
            [sys.executable, "-B", "-c",
             "import runpy, sys; print(runpy.run_path(sys.argv[1])['code_tree']('.'))",
             SCRIPTS / "tdd-evidence.py"], cwd=self.repo, text=True).strip()
        with self.subTest("review"):
            self.assertIn("+package staged1", patch.split("## worktree")[0])
            self.assertIn("+package staged2", patch.split("## worktree")[1])
        with self.subTest("TDD"):
            self.assertEqual(self.git("show", tree + ":" + self.go.name), "package staged2")
        self.assertEqual(saved, index.read_bytes())

    def test_repo_local_tmpdir_does_not_capture_the_index_itself(self):
        self.reviewed()
        with mock.patch.dict(os.environ, {"TMPDIR": str(self.repo)}):
            result = self.scope("diff", "--base", BASE)
            tree = subprocess.check_output(
                [sys.executable, "-B", "-c",
                 "import runpy, sys; print(runpy.run_path(sys.argv[1])['code_tree']('.'))",
                 SCRIPTS / "tdd-evidence.py"], cwd=self.repo, text=True).strip()
        self.assertEqual(result, "")
        self.assertEqual(tree, self.git("rev-parse", "HEAD^{tree}"))

    def test_sparse_checkout_cannot_claim_a_complete_review(self):
        self.git("config", "core.sparseCheckout", "true")
        self.scope("snapshot", "--out", BASE, fail=True)
        self.assertFalse((self.repo / BASE).exists())
        result = subprocess.run(
            [sys.executable, "-B", "-c",
             "import runpy, sys; runpy.run_path(sys.argv[1])['code_tree']('.')",
             SCRIPTS / "tdd-evidence.py"], cwd=self.repo, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("稀疏检出", result.stderr)

    def test_foreign_invalid_and_missing_snapshots_fail_closed(self):
        self.reviewed()
        self.git("switch", "-qc", "feature/other")
        self.scope("diff", "--base", BASE, fail=True)
        self.git("switch", "-q", "feature/test")
        (self.repo / BASE).write_text("{}")
        self.assertEqual(self.gate()["verdict"], "block_invalid_cr")
        (self.repo / BASE).unlink()
        self.assertEqual(self.gate()["verdict"], "block_invalid_cr")

    def test_no_overwrite_or_symlink_redirect(self):
        self.reviewed()
        original = (self.repo / BASE).read_bytes()
        self.scope("snapshot", "--out", BASE, fail=True)
        self.assertEqual(original, (self.repo / BASE).read_bytes())
        link = self.repo / ".taotao/reviews/link.diff"
        link.symlink_to(self.go)
        self.scope("diff", "--base", BASE, "--out", str(link), fail=True)
        self.assertEqual(self.go.read_text(), "package demo\n")
        self.scope("snapshot", "--out", "outside.json", fail=True)
        self.assertFalse((self.repo / "outside.json").exists())

    def test_bookkeeping_and_ignored_files_do_not_reopen_review(self):
        self.reviewed()
        for name in ("docs/features/active/item/eval-log.json", ".superpowers/state.json",
                     "docs/features/active/item/progress.md", "cache/ignored.go"):
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("ignored\n")
        self.assertEqual(self.scope("diff", "--base", BASE), "")
        self.assertFalse(self.git("status", "--short", "--", ".taotao"))
