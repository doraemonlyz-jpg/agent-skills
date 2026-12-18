"""Install the real interview workflow and check its cross-client instructions."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "interview-me"
HEADER, BODY = (SKILL / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[1:]
VERIFY = (SKILL / "VERIFY.md").read_text(encoding="utf-8")


class InterviewTests(unittest.TestCase):
    def test_installs_both_clients_with_resources_and_no_tool_preapproval(self):
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts/skillctl.py"), "--home", home,
                 "install", "interview-me", "--target", "all"],
                text=True, capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            for client in (".codex", ".claude"):
                installed = Path(home) / client / "skills" / SKILL.name
                with self.subTest(client=client):
                    self.assertTrue(installed.is_dir(), result.stdout)
                    for name in ("SKILL.md", "VERIFY.md", "STYLE_PRESETS.md", ".upstream"):
                        self.assertEqual((installed / name).read_bytes(), (SKILL / name).read_bytes())
        self.assertNotIn("allowed-tools:", HEADER)

    def test_verify_precedes_file_and_issue_dispatch_on_both_clients(self):
        entry = BODY.split("## Codebase Relevance Check")[0]
        for invocation in ("$interview-me", "/interview-me"):
            self.assertIn(invocation, entry)
        self.assertLess(entry.index("--verify --full <spec-path>"), entry.index("gh issue view"))
        self.assertLess(entry.index("VERIFY.md"), entry.index("looks like a file path"))

    def test_interview_works_without_claude_tools(self):
        self.assertIn("One question at a time", BODY)
        self.assertIn("AskUserQuestion", BODY)
        self.assertIn("in chat", BODY)
        self.assertNotIn("Always use AskUserQuestion", BODY + VERIFY)
        self.assertIn("self-review", BODY)
        self.assertIn("Markdown checklist", BODY)
        self.assertIn("TaskCreate", BODY)

    def test_blind_inventory_is_independent_or_marked_incomplete(self):
        step = VERIFY.split("## Step 5 ")[1].split("## Step 6 ")[0]
        self.assertIn("fresh context", step)
        self.assertIn("incomplete", step)
        self.assertIn("cache", step)
        self.assertIn("Steps 0 through 10 are **strictly read-only**", VERIFY)
        migration = VERIFY.split("### Legacy migration")[1].split("## Step 2")[0]
        self.assertIn("Step 12", migration)

    def test_local_preview_and_external_publication_are_distinct(self):
        preview = BODY.split("## Phase 4:")[1].split("## Phase 5:")[0]
        self.assertIn("<!DOCTYPE html>", preview)
        self.assertIn("previewUrl", preview)
        self.assertIn("null", preview)
        self.assertNotIn("xdg-open", preview)
        self.assertIn("explicit approval", BODY)
        self.assertIn("Phase 4", VERIFY.split("### Optional publication")[1])


if __name__ == "__main__":
    unittest.main()
