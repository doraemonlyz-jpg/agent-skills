#!/usr/bin/env python3
"""Capture and compare local review boundaries without touching Git's real index."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path.cwd().resolve()
STORE = ROOT / ".taotao/reviews"
# Workflow bookkeeping must not invalidate its own review.
# Use wildcard components. Git treats literal excluded directories as explicitly
# requested ignored paths and can reject the second snapshot after tt:init.
EXCLUDES = [":(exclude,glob)[.]taotao/**", ":(exclude,glob)[.]superpowers/**"] + [
    f":(exclude,glob)[d]ocs/features/**/{name}" for name in
    ("cr-status.json", "progress.md", "eval-log.json", "tdd-evidence.jsonl")
]
LAYERS = ("HEAD", "index", "worktree")


def git(*args, index=None):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1")
    if index is not None:
        env["GIT_INDEX_FILE"] = str(index)
    return subprocess.run(["git", "-c", "core.splitIndex=false", *args], env=env,
                          check=True, stdout=subprocess.PIPE).stdout


def value(*args, **kwargs):
    return os.fsdecode(git(*args, **kwargs)).rstrip("\n")


def identity():
    top = Path(value("rev-parse", "--show-toplevel")).resolve()
    if top != ROOT:
        raise ValueError("run from the repository root")
    return {"version": 1, "root": str(ROOT), "branch": value("branch", "--show-current")}


def capture():
    state = identity()
    if value("config", "--bool", "--default", "false", "--get", "core.sparseCheckout") != "false":
        raise ValueError("cannot verify a full worktree in a sparse checkout")
    state["HEAD"] = value("rev-parse", "--verify", "HEAD")
    real_index = Path(value("rev-parse", "--git-path", "index"))
    # TMPDIR can point inside the worktree. Keep both indexes out of git add.
    gitdir = value("rev-parse", "--absolute-git-dir")
    with tempfile.TemporaryDirectory(dir=gitdir) as tmp:
        idx = Path(tmp) / "index"
        if not real_index.is_file():
            raise ValueError("missing Git index")
        shutil.copyfile(real_index, idx)
        # Write unattached tree objects, never a commit or ref. An unresolved
        # index must fail here, before adding worktree files can mask conflicts.
        state["index"] = value("write-tree", index=idx)
        # The copy has a new mtime. Reusing its stat cache can hide a same-size
        # edit in the timestamp tick of git add. Start with just the staged tree.
        idx = Path(tmp) / "worktree-index"
        git("read-tree", state["index"], index=idx)
        git("add", "-A", "--", ".", *EXCLUDES, index=idx)
        state["worktree"] = value("write-tree", index=idx)
    if state["HEAD"] != value("rev-parse", "HEAD") or state["branch"] != value("branch", "--show-current"):
        raise ValueError("HEAD changed during capture")
    return state


def private_path(filename, suffix):
    path = Path(filename).absolute()
    if path.parent != STORE or path.suffix != suffix or path.resolve() != path or path.is_symlink():
        raise ValueError(f"expected a local .taotao/reviews/*{suffix} file without links")
    return path


def save(filename, data, suffix):
    path = private_path(filename, suffix)
    STORE.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Also protect a standalone review outside an initialized taotao project.
    ignore = STORE / ".gitignore"
    if not ignore.exists():
        with ignore.open("x") as f:
            f.write("*\n")
    if git("ls-files", "-z", "--", ".taotao/reviews") or ignore.is_symlink() or ignore.read_bytes() != b"*\n":
        raise ValueError("review directory must be private and untracked")
    with path.open("xb") as f:
        f.write(data)


def load(filename):
    record = json.loads(private_path(filename, ".json").read_text(encoding="utf-8"))
    if not isinstance(record, dict) or any(record.get(k) != v for k, v in identity().items()):
        raise ValueError("snapshot belongs to a different branch, worktree or format")
    for layer in LAYERS:
        oid = record.get(layer)
        kind = "commit" if layer == "HEAD" else "tree"
        if (not isinstance(oid, str) or not re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?", oid)
                or value("cat-file", "-t", oid) != kind):
            raise ValueError(f"invalid or expired snapshot: {layer}")
    git("merge-base", "--is-ancestor", record["HEAD"], "HEAD")
    return record


def compare(old, new, *options):
    return git("diff", "--no-ext-diff", "--no-textconv", "--no-renames",
               *options, old, new, "--", ".", *EXCLUDES)


def package(before, after):
    git("merge-base", "--is-ancestor", before["HEAD"], after["HEAD"])
    parts = []
    for layer in LAYERS:
        patch = compare(before[layer], after[layer], "-U3")
        if patch:
            parts.extend([f"## {layer}\n".encode(), patch])
    return b"".join(parts)


def changed(before, after, pushing):
    """Staging/committing the reviewed worktree verbatim needs no second review."""
    def paths(a, b):
        return set(compare(a, b, "--name-only", "-z").split(b"\0")) - {b""}

    files = paths(before["worktree"], after["worktree"])
    for layer in ("HEAD", "index"):
        # Compare whole-layer states. A partial commit may exclude an
        # untracked dependency even if every committed hunk was reviewed.
        if (layer == "HEAD" and pushing) or paths(before[layer], after[layer]):
            files |= paths(before["worktree"], after[layer])
    return sorted(os.fsdecode(p) for p in files)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="mode", required=True)
    actions.add_parser("snapshot").add_argument("--out", required=True)
    diff = actions.add_parser("diff")
    diff.add_argument("--base", required=True)
    diff.add_argument("--end")
    diff.add_argument("--out")
    gate = actions.add_parser("changed")
    gate.add_argument("--base", required=True)
    gate.add_argument("--head", required=True)
    gate.add_argument("--pushing", action="store_true")
    args = parser.parse_args()
    if args.mode == "snapshot":
        save(args.out, (json.dumps(capture()) + "\n").encode(), ".json")
        return
    before = load(args.base)
    if args.mode == "changed":
        if not re.fullmatch(r"[a-f0-9]{7,64}", args.head) or not before["HEAD"].startswith(args.head):
            raise ValueError("snapshot does not match the reviewed commit")
        print(json.dumps(changed(before, capture(), args.pushing)))
        return
    patch = package(before, load(args.end) if args.end else capture())
    if args.out:
        save(args.out, patch, ".diff")
    else:
        sys.stdout.buffer.write(patch)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError, RuntimeError) as error:
        sys.exit(f"Cannot verify review scope: {error}")
