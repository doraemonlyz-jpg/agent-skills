"""Offline verification of installed resources and the standalone Python service example."""
import asyncio
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, patch


ROOT = Path(__file__).resolve().parents[1]
NAMES = {
    "ai-agent-design", "ai-agent-review", "ai-agent-security", "ai-eval",
    "ai-llm-engineering", "ai-ml-engineering", "ai-python-engineering", "ai-rag", "ai-research",
}


class EngineeringBundleTests(unittest.TestCase):
    def test_codex_only_install_contains_runnable_examples_and_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            subprocess.run([sys.executable, "-B", ROOT / "scripts/skillctl.py",
                            "--home", tmp, "install", *sorted(NAMES), "--target", "codex"],
                           cwd=tmp, check=True, capture_output=True)
            installed = base / ".codex/skills"
            self.assertEqual({d.name for d in installed.iterdir()}, NAMES)
            self.assertFalse((base / ".agents").exists())
            self.assertFalse((base / ".claude").exists())
            for name in NAMES:
                skill = installed / name
                with self.subTest(name=name):
                    ui = (skill / "agents/openai.yaml").read_text(encoding="utf-8")
                    self.assertIn(f'default_prompt: "${name} ', ui)
                    for file in skill.rglob("*.md"):
                        for link in re.findall(r"\]\(([^)\s]+)\)", file.read_text(encoding="utf-8")):
                            if link.startswith(("https://", "#")):
                                continue
                            target = (file.parent / link.split("#")[0]).resolve()
                            self.assertTrue(target.is_relative_to(skill.resolve()) and target.is_file(),
                                            (file, link))
            for name, fields in (("ai-eval", ("overall", "slices")),
                                 ("ai-rag", ("queries", "recall_at_k"))):
                skill = installed / name
                if name == "ai-eval":
                    args = [skill / "scripts/evaluate.py"]
                    for role in ("gold", "baseline", "candidate"):
                        args.extend(["--" + role, skill / f"examples/{role}.jsonl"])
                else:
                    args = [skill / "scripts/evaluate_retrieval.py",
                            skill / "examples/retrieval.jsonl", "--k", "2"]
                result = subprocess.run([sys.executable, "-I", "-B", *args], cwd=tmp,
                                        capture_output=True, check=True, text=True)
                self.assertTrue(set(fields).issubset(json.loads(result.stdout)))


@unittest.skipIf(sys.version_info < (3, 11), "The service example requires Python 3.11+")
class ServiceExampleTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        doc = ROOT / "skills/ai-python-engineering/references/classification.md"
        blocks = re.findall(r"\x60{3}python\n(.*?)\x60{3}", doc.read_text(encoding="utf-8"), re.S)
        self.assertEqual(len(blocks), 3)
        compile("\n".join(blocks), str(doc), "exec")
        # Only the authored, standard-library service example runs in this test.
        self.service = {}
        exec(compile(blocks[0], str(doc), "exec"), self.service)
        self.classify = self.service["classify"]

    async def test_only_known_labels_and_fresh_results_are_accepted(self):
        loop = asyncio.get_running_loop()
        backend = AsyncMock(return_value="pass")
        with self.assertRaises(TimeoutError):
            await self.classify("example", backend, loop.time() - 1)
        backend.assert_not_called()
        self.assertEqual(await self.classify("example", backend, loop.time() + 5), "pass")
        with self.assertRaises(self.service["InvalidLabel"]):
            await self.classify("example", AsyncMock(return_value="unknown"), loop.time() + 5)

    async def test_late_reply_without_a_yield_is_rejected(self):
        loop = asyncio.get_running_loop()
        now = loop.time()

        async def late(_):
            nonlocal now
            now += 3
            return "pass"

        with patch.object(loop, "time", side_effect=lambda: now):
            with self.assertRaises(TimeoutError):
                await self.classify("example", late, now + 2)

    async def test_cancel_releases_resources(self):
        started, released = asyncio.Event(), asyncio.Event()

        async def blocked(_):
            try:
                started.set()
                await asyncio.Event().wait()
            finally:
                released.set()

        task = asyncio.create_task(self.classify("example", blocked,
                                                 asyncio.get_running_loop().time() + 10))
        await asyncio.wait_for(started.wait(), 2)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(released.is_set())


if __name__ == "__main__":
    unittest.main()
