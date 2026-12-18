"""Exercise vdinav with a fake Citrix window and no desktop interaction."""

from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/citrix-vdi-ops/scripts/vdinav.sh"
URL = "https://example.invalid/page?x=1&y=2"


class NavigationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        binaries = self.root / ".local/bin"
        binaries.mkdir(parents=True)
        self.env = {
            "HOME": str(self.root), "TMPDIR": str(self.root),
            "BIN_DIR": str(binaries), "PATH": f"{binaries}:/bin:/usr/bin",
            "WINDOW_ID": "1234",
        }
        self.actions = self.root / "actions"
        self.actions.touch()
        mocks = {
            "vdiact": 'echo "$*" >> "$HOME/actions"',
            "vdiwinid": 'echo "$WINDOW_ID"',
            "sleep": "exit 0",
            "screencapture": """
                output="${!#}"
                case "$output" in "$TMPDIR"/*/*.png) ;; *) exit 1 ;; esac
                printf 'mock png' > "$output"
                echo "$output" > "$HOME/capture"
            """,
        }
        for name, body in mocks.items():
            path = binaries / name
            path.write_text("#!/bin/bash\nset -eu\n" + body + "\n")
            path.chmod(0o700)

    def navigate(self, *args):
        return subprocess.run(
            ["/bin/bash", str(SCRIPT), *args], cwd=self.root, env=self.env,
            capture_output=True, text=True, timeout=5,
        )

    def test_navigation(self):
        for url, options, returns in [
            ("http://example.invalid/", [], 1),
            (URL, ["0", "--double-return"], 2),
        ]:
            with self.subTest(options=options):
                self.actions.write_text("")
                result = self.navigate(url, *options)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.actions.read_text().splitlines(), [
                    "key 53", "key 37 262144", f"type {url}",
                ] + ["key 36"] * returns)
                capture = Path((self.root / "capture").read_text().strip())
                self.assertGreater(capture.stat().st_size, 0)
                self.assertEqual(str(capture), result.stdout.strip())
                self.assertEqual(capture.parent.stat().st_mode & 0o077, 0)

    def test_invalid_inputs_do_not_send_keys(self):
        for args in [
            [], ["https://"], ["https://user@example.invalid/"], ["javascript:alert(1)"], ["file:///tmp/page"], [URL + "\nnext"],
            [URL + "\t"], [URL, "-1"], [URL, "bad"], [URL, "0", "--bogus"],
        ]:
            with self.subTest(args=args):
                self.assert_rejected(*args)

    def test_invalid_window_does_not_send_keys(self):
        for window in ["", "0", "abc"]:
            with self.subTest(window=window):
                self.env["WINDOW_ID"] = window
                self.assert_rejected(URL)

    def assert_rejected(self, *args):
        result = self.navigate(*args)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.actions.read_text(), "")


if __name__ == "__main__":
    unittest.main()
