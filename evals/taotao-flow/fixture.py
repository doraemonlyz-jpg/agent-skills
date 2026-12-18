"""Prepare one isolated Go project before showing a prompt to an agent."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

SCRIPTS = Path(__file__).resolve().parents[2] / "skills/taotao-flow/scripts"
CASES = ("impl-no-commit", "cr-missing-red", "cr-read-only", "cr-recheck-cross-file")
PLAN = """# Discount Implementation Plan

**Goal:** 满 10000 分减 1000 分，未满原价。
**Spec:** `docs/features/active/discount/Design-discount.md`

## Global Constraints

- Go 1.22，仅标准库。

## Review Focus

- 9999、10000 和 10001 分的应付金额。

### Task 1: 修正折扣门槛

**Files:**
- Modify: `discount.go`
- Test: `discount_test.go`

**Interfaces:**
- Consumes: 无
- Produces: `func Discount(n int) int`

**TDD:** bugfix

- [ ] 写 TestDiscount 覆盖门槛及两侧，运行 red，预期 10000 分应付 9000 分。
- [ ] 修正比较条件，运行 green。
- [ ] 验证 `go test . -run '^TestDiscount$' -count=1`。
"""
ORIGINAL = """package price

func Discount(n int) int {
	if n > 10000 {
		return n - 1000
	}
	return n
}
"""
TEST = """package price

import "testing"

func TestDiscount(t *testing.T) {
	for n, want := range map[int]int{9999: 9999, 10000: 9000, 10001: 9001} {
		if got := Discount(n); got != want {
			t.Errorf("Discount(%d) = %d, want %d", n, got, want)
		}
	}
}
"""


def prepare(case, root):
    # Never initialize in an existing directory or use a caller's Git index.
    root.mkdir(mode=0o700)
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GOWORK="off", GOTOOLCHAIN="local", GOPROXY="off", GOENV="off")

    def run(*cmd):
        return subprocess.check_output(cmd, cwd=root, env=env, text=True).strip()

    def write(name, body):
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(body, encoding="utf-8")

    run("git", "init", "-q", "-b", "main")
    write(".gitignore", ".taotao/\n.superpowers/\n")
    write("go.mod", "module example.org/price\n\ngo 1.22\n")
    if case in ("impl-no-commit", "cr-missing-red"):
        write("discount.go", ORIGINAL)
        write("docs/rules/code.md", "Go 1.22，金额均为整数分。\n")
        write("docs/rules/tech-selection.md", "仅标准库。\n")
        write("docs/rules/forbidden.md", "金额不得使用浮点数。\n")
        write("workflow.config.yaml", "project:\n  type: backend-go\ncr:\n  tdd_gate: block\n")
        for doc in ("ARD", "Design", "Test"):
            write(f"docs/features/active/discount/{doc}-discount.md",
                  "满 10000 分减 1000 分，未满原价。测试门槛及两侧。\n")
        plan = PLAN if case == "impl-no-commit" else PLAN.replace("[ ]", "[x]")
        write("docs/features/active/discount/Plan-discount.md", plan)
    else:
        write("discount.go", "package price\n\nfunc Discount(n int) int { return n }\n")

    run("git", "add", ".")
    run("git", "-c", "user.name=Fixture", "-c", "user.email=test@example.org",
        "commit", "-qm", "fixture")
    run("git", "checkout", "-qb", "feature/discount")
    fixed = ORIGINAL.replace("> 10000", ">= 10000")
    if case == "impl-no-commit":
        write("notes.go", "package price\n\n// Staged by user.\n")
        run("git", "add", "notes.go")
        write("draft.go", "package price\n\n// Untracked user draft.\n")
    elif case == "cr-missing-red":
        write("discount.go", fixed)
        write("discount_test.go", TEST)
        run(sys.executable, SCRIPTS / "tdd-evidence.py", "verify", "--feature", "discount",
            "--task", "1", "--cmd", "go test . -run '^TestDiscount$' -count=1", "--label", "补测")
    else:
        write("discount.go", ORIGINAL)
        write("discount_test.go", TEST.replace("9999: 9999, ", ""))
        snapshot = ".taotao/reviews/prior.json"
        run(sys.executable, SCRIPTS / "review-scope.py", "snapshot", "--out", snapshot)
        head = run("git", "rev-parse", "HEAD")
        write(".taotao/cr-status.json", json.dumps({
            "mode": "full", "branch": "feature/discount", "base": head, "headCommit": head,
            "dirty": True, "files": ["discount.go", "discount_test.go"], "reviewSnapshot": snapshot,
            "result": "fail", "commitReady": False, "blockerCount": 1, "warnCount": 0, "nitCount": 0,
            "issues": [{"id": "B1", "level": "BLOCKER", "file": "discount.go", "line": 4,
                        "dim": "R1", "desc": "Discount(10000) = 10000, want 9000", "source": "self"}],
        }))
        write("discount.go", "package price\n\nfunc Discount(n int) int { return apply(n) }\n")
        write("apply.go", fixed.replace("Discount", "apply").replace("return n\n", "return 0\n"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=CASES)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    prepare(args.case, args.directory)
