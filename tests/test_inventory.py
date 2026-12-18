"""Check the real checkout alongside the CLI's isolated fixture tests."""

import json
from pathlib import Path
import re
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]


class InventoryTests(unittest.TestCase):
    def test_manifest_covers_managed_skills(self):
        manifest = json.loads((ROOT / "skills-manifest.json").read_text(encoding="utf-8"))
        # setup/install-taotao.sh owns the entire taotao-* toolchain.
        expected = {
            (skill.parent.relative_to(ROOT).as_posix(), scope)
            for directory, scope in (("skills", "user"), ("project-skills", "project"))
            for skill in (ROOT / directory).glob("*/SKILL.md")
            if directory != "skills" or not skill.parent.name.startswith("taotao-")
        }
        actual = {(entry["path"], entry["scope"]) for entry in manifest["skills"]}
        self.assertSetEqual(expected, actual)

    def test_releasable_skills_have_a_matching_changelog(self):
        manifest = json.loads((ROOT / "skills-manifest.json").read_text(encoding="utf-8"))
        for entry in manifest["skills"]:
            # The release CLI tags user skills only.
            if entry["scope"] != "user":
                continue
            with self.subTest(skill=entry["name"]):
                changelog = ROOT / entry["path"] / "CHANGELOG.md"
                self.assertTrue(changelog.is_file(), str(changelog))
                version = re.escape(entry["version"])
                self.assertRegex(changelog.read_text(encoding="utf-8"), rf"(?m)^##\s+{version}(?:\s|$)")

    def test_repository_manifest_passes_verification(self):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/skillctl.py"), "--repo", str(ROOT), "verify"],
            text=True,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
