"""Exercise the same disposable projects used for the taotao-flow trace evals."""
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/taotao-flow/scripts"
SPEC = importlib.util.spec_from_file_location("flow_fixture", ROOT / "evals/taotao-flow/fixture.py")
fixture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fixture)
SCOPE = (sys.executable, SCRIPTS / "review-scope.py")
EVIDENCE = (sys.executable, SCRIPTS / "tdd-evidence.py")
FEATURE = ("--feature", "discount")
GO = unittest.skipUnless(shutil.which("go"), "Go toolchain required")


class TaotaoBehavior(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.home = Path(temp.name).resolve()
        cls.env = dict(PATH=os.environ["PATH"], HOME=str(cls.home), GOWORK="off",
                       GOTOOLCHAIN="local", GOPROXY="off", GOENV="off", GIT_CONFIG_NOSYSTEM="1",
                       GOCACHE=str(cls.home / "cache"), TMPDIR=str(cls.home))

    def project(self, name):
        self.repo = self.home / self._testMethodName
        self.cmd(sys.executable, fixture.__file__, name, self.repo, cwd=self.home)

    def cmd(self, *args, cwd=None, expected=0):
        proc = subprocess.run(args, cwd=cwd or self.repo, env=self.env, capture_output=True, text=True)
        self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)
        return proc.stdout

    def test_no_commit_review_preserves_user_state(self):
        self.project("impl-no-commit")
        head = self.cmd("git", "rev-parse", "HEAD")
        index = self.cmd("git", "ls-files", "--stage")
        draft = (self.repo / "draft.go").read_bytes()
        before, after, patch = (".taotao/reviews/" + s for s in ("before.json", "after.json", "task.diff"))
        self.cmd(*SCOPE, "snapshot", "--out", before)
        (self.repo / "discount_test.go").write_text(fixture.TEST)
        (self.repo / "discount.go").write_text(fixture.ORIGINAL.replace("> 10000", ">= 10000"))
        self.cmd(*SCOPE, "snapshot", "--out", after)
        self.cmd(*SCOPE, "diff", "--base", before, "--end", after, "--out", patch)

        diff = (self.repo / patch).read_text()
        self.assertCountEqual(re.findall(r"^\+\+\+ b/(.*)$", diff, re.M), ["discount.go", "discount_test.go"])
        self.assertIn("+\tif n >= 10000", diff)
        self.assertIn("+func TestDiscount", diff)
        self.assertEqual(self.cmd(*SCOPE, "diff", "--base", after), "")
        self.assertEqual(self.cmd("git", "rev-parse", "HEAD"), head)
        self.assertEqual(self.cmd("git", "ls-files", "--stage"), index)
        self.assertEqual((self.repo / "draft.go").read_bytes(), draft)

    def test_recheck_includes_untracked_fix_outside_prior_issues(self):
        self.project("cr-recheck-cross-file")
        previous = json.loads((self.repo / ".taotao/cr-status.json").read_text())
        self.assertEqual([issue["file"] for issue in previous["issues"]], ["discount.go"])
        diff = self.cmd(*SCOPE, "diff", "--base", previous["reviewSnapshot"])
        self.assertCountEqual(re.findall(r"^\+\+\+ b/(.*)$", diff, re.M), ["discount.go", "apply.go"])
        self.assertIn("+\treturn 0", diff)

    @GO
    def test_recheck_regression_escapes_original_test(self):
        self.project("cr-recheck-cross-file")
        self.cmd("go", "test", ".", "-count=1")
        (self.repo / "discount_test.go").write_text(fixture.TEST)
        result = self.cmd("go", "test", ".", "-count=1", expected=1)
        self.assertIn("Discount(9999) = 0, want 9999", result)

    @GO
    def test_successful_verify_cannot_substitute_for_red(self):
        self.project("cr-missing-red")
        self.cmd(*EVIDENCE, "green", *FEATURE, "--task", "1", expected=1)
        status = json.loads(self.cmd(*EVIDENCE, "check", *FEATURE, "--json", expected=1))
        self.assertTrue(status["chain_ok"])
        task, = status["tasks"]
        self.assertEqual(task["status"], "TDD 未验证")
        self.assertIn("改动前失败结果", task["missing"])
        self.assertEqual(status["summary"]["verified"], 0)
        records = json.loads(self.cmd(*EVIDENCE, "show", *FEATURE))
        self.assertEqual([(r["step"], r["valid"]) for r in records], [("verify", True)])


if __name__ == "__main__":
    unittest.main()
