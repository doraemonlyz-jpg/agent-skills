"""Codex routing, local review scope and synthetic session accounting."""
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

SKILLS = Path(__file__).resolve().parents[1] / "skills"
FLOW = SKILLS / "taotao-flow"
REPORT = FLOW / "scripts/eval-report.py"
SPEC = importlib.util.spec_from_file_location("eval_report", REPORT)
report = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(report)


class GoSkillReview(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.project = self.home / "demo"
        self.project.mkdir()
        self.env = patch.dict(os.environ, HOME=str(self.home))
        self.env.start()
        self.addCleanup(self.env.stop)
        self.start = datetime(2026, 1, 1, 1, tzinfo=timezone.utc)
        self.end = self.start.replace(hour=2)

    def test_command_routing(self):
        flow = (FLOW / "SKILL.md").read_text().splitlines()[2]
        for command in (FLOW / "commands").glob("[!_]*.md"):
            self.assertIn("tt:" + command.stem, flow)
        self.assertNotIn("出个 ARD", flow)
        for document in SKILLS.glob("taotao-*/SKILL.md"):
            version = re.search(r"(?m)^  version: (\S+)", document.read_text())[1]
            self.assertIn("## " + version + " ", document.with_name("CHANGELOG.md").read_text())
        self.assertIn("默认静态只读", (SKILLS / "taotao-review/SKILL.md").read_text())
        self.assertNotIn("--q ", (FLOW / "commands/_stage-common.md").read_text())

    def test_review_scope(self):
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=self.project, text=True).strip()

        git("init", "-q")
        git("-c", "user.name=test", "-c", "user.email=test@example.org",
            "commit", "--allow-empty", "-qm", "base")
        base = git("rev-parse", "HEAD")
        for name in ("committed", "unstaged"):
            (self.project / (name + ".go")).write_text("package example\n")
        git("add", ".")
        git("-c", "user.name=test", "-c", "user.email=test@example.org", "commit", "-qm", "code")
        (self.project / "unstaged.go").write_text("package changed\n")
        (self.project / "staged.go").write_text("package example\n")
        git("add", "staged.go")
        (self.project / "untracked.go").write_text("package example\n")
        for path in [FLOW / "commands/cr.md", SKILLS / "taotao-impact/SKILL.md"]:
            for line, name in (('git diff --name-status "$BASE"...HEAD', "committed.go"),
                               ("git diff --cached --name-status", "staged.go"),
                               ("git diff --name-status", "unstaged.go"),
                               ("git ls-files --others --exclude-standard", "untracked.go")):
                self.assertIn(line, path.read_text().splitlines())
                self.assertIn(name, git(*line.replace('"$BASE"', base).split()[1:]))

    def test_deferred_log_and_opt_in(self):
        script = FLOW / "scripts/eval-log.py"
        feature = "read-only"
        argv = [sys.executable, str(script), "start", "--feature", feature, "--stage", "ard"]
        when = "2026-01-01 01:00:00"
        subprocess.check_output(argv + ["--started-at", when], cwd=self.project)
        log = self.project / "docs/features/active" / feature / "eval-log.json"
        data = json.loads(log.read_text())
        self.assertEqual(data["stages"]["ard"]["started_at"], when)
        data["stages"]["ard"]["confirmed_at"] = "2026-01-01 02:00:00"
        log.write_text(json.dumps(data))
        for flags, expected in (([], None), (["--no-tokens"], None),
                                (["--with-tokens"], "codex"), (["--with-tokens", "claude"], "claude")):
            with patch.object(report, "codex_tokens") as codex, patch.object(report, "claude_tokens") as claude, \
                    patch.object(report, "render_html"), patch.object(report, "fmt_tok"), \
                    patch("builtins.print"), patch.object(sys, "argv", [str(REPORT), "--root", str(self.project)] + flags):
                report.main()
                self.assertEqual(codex.called, expected == "codex")
                self.assertEqual(claude.called, expected == "claude")

    def test_codex_counts_window_deltas_only(self):
        sessions = self.home / ".codex/sessions"
        sessions.mkdir(parents=True)
        for name, root in (("match", self.project / "sub"), ("sibling", self.home / "demo-old")):
            records = [{"type": "session_meta", "payload": {"cwd": str(root)}}]
            for minute, count in [("00:59", 100), ("01:05", 115), ("01:06", 115),
                                  ("01:20", 130), ("01:25", 7), ("02:01", 99)]:
                records.append({"timestamp": f"2026-01-01T{minute}:00Z",
                                "payload": {"type": "token_count", "info": {
                                    "total_token_usage": {"input_tokens": count}}}})
            (sessions / (name + ".jsonl")).write_text("\n".join(map(json.dumps, records)))
        result = report.codex_tokens(str(self.project), self.start, self.end)
        self.assertEqual((result["input"], result["sessions"]), (37, 1))

    def test_claude_excludes_same_prefix_and_deduplicates(self):
        encoded = re.sub(r"[^A-Za-z0-9]", "-", str(self.project))
        for suffix in ("", "-old"):
            folder = self.home / ".claude/projects" / (encoded + suffix)
            folder.mkdir(parents=True)
            row = {"timestamp": self.start.isoformat(), "cwd": str(self.project),
                   "message": {"id": "test" + suffix, "usage": {"output_tokens": 40}}}
            (folder / "conversation.jsonl").write_text((json.dumps(row) + "\n") * 2)
        result = report.claude_tokens(str(self.project), self.start, self.end)
        self.assertEqual((result["output"], result["sessions"]), (40, 1))


if __name__ == "__main__":
    unittest.main()
