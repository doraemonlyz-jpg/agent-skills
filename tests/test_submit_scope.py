"""The submission preflight must not take ownership of existing work."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCOPE = Path(__file__).resolve().parents[1] / "skills/taotao-flow/scripts/submit-scope.py"


class SubmitScope(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.env = dict(PATH=os.environ["PATH"], HOME=tmp.name, GIT_CONFIG_NOSYSTEM="1")
        self.command("git", "init", "-q")
        (self.repo / "other.txt").write_text("their change")
        self.command("git", "add", "--", "other.txt")
        (self.repo / "notes").write_text("private")
        self.name = "src/新 file [1].go"
        (self.repo / "src").mkdir()
        (self.repo / self.name).write_text("new code")

    def command(self, *args, code=0):
        result = subprocess.run(args, cwd=self.repo, env=self.env, capture_output=True)
        self.assertEqual(result.returncode, code, result.stderr)
        return result.stdout

    def preview(self, *names, code=0):
        index = self.repo / ".git/index"
        before = index.read_bytes()
        report = self.command(sys.executable, "-I", "-B", SCOPE, "--", *names, code=code)
        self.assertEqual(index.read_bytes(), before)
        return json.loads(report)

    def test_no_selection_does_not_assume_all(self):
        out = self.preview()
        self.assertEqual(out["selected"], {})
        self.assertEqual(out["outside"], {"notes": "??", "other.txt": "A ", self.name: "??"})
        self.assertNotIn("private", str(out))

    def test_literal_path_with_other_staged_and_untracked_files(self):
        out = self.preview(self.name)
        self.assertEqual(out["selected"], {self.name: "??"})
        self.assertEqual(out["outside"], {"notes": "??", "other.txt": "A "})
        self.assertEqual(out["blockers"], [])
        self.assertEqual((self.repo / "notes").read_text(), "private")

    def test_mixed_hunks_need_review(self):
        (self.repo / "other.txt").write_text("second edit")
        self.assertTrue(self.preview("other.txt", code=1)["blockers"])
        self.assertEqual(self.preview(self.name)["outside"]["other.txt"], "AM")

    def test_paths_are_exact_and_repo_relative(self):
        for arg in ("src", "src/*", "../notes", ".", "missing", ":(glob)**"):
            with self.subTest(arg=arg):
                self.assertTrue(self.preview(arg, code=1)["blockers"])

    def test_dry_run_only_excludes_unrelated_index(self):
        self.command("git", "--literal-pathspecs", "add", "--", self.name)
        before = self.command("git", "ls-files", "--stage")
        names = self.command("git", "--literal-pathspecs", "commit", "--dry-run",
                             "--porcelain", "-z", "--only", "--", self.name)
        staged = [os.fsdecode(row[3:]) for row in names.split(b"\0") if row[:1] == b"A"]
        self.assertEqual(staged, [self.name])
        self.assertEqual(self.command("git", "ls-files", "--stage"), before)

    def test_local_commit_leaves_unrelated_index_and_worktree_alone(self):
        other = self.command("git", "ls-files", "--stage", "--", "other.txt")
        (self.repo / "other.txt").write_text("further edits")
        self.assertEqual(self.preview(self.name)["blockers"], [])
        self.command("git", "--literal-pathspecs", "add", "--", self.name)
        self.command("git", "-c", "user.name=Fixture", "-c", "user.email=test@example.org",
                     "--literal-pathspecs", "commit", "--only", "-m", "target", "--", self.name)
        self.assertEqual(self.command("git", "ls-tree", "-r", "--name-only", "-z", "HEAD"),
                         os.fsencode(self.name) + bytes(1))
        self.assertEqual(self.command("git", "ls-files", "--stage", "--", "other.txt"), other)
        self.assertEqual((self.repo / "other.txt").read_text(), "further edits")
        self.assertEqual((self.repo / "notes").read_text(), "private")

    def test_literal_pathspec_and_newline(self):
        name = ":(glob)*\n"
        (self.repo / name).write_text("literal")
        self.assertEqual(self.preview(name)["selected"], {name: "??"})


if __name__ == "__main__":
    unittest.main()
