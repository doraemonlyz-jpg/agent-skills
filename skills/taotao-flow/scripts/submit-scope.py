"""Preview exact repo-relative files. Never stage, run a gate or authorize writes."""

import argparse
import json
import os
import subprocess
import sys


def git(*args):
    return subprocess.check_output(
        ["git", "--no-optional-locks", "-c", "core.fsmonitor=false", *args]
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", help="literal changed file from the repository root")
    args = parser.parse_args()
    requested = set(args.paths)
    selected, outside, blockers = {}, {}, []
    try:
        if git("rev-parse", "--show-prefix") != b"\n":
            parser.error("run from the repository root")
        data = git("status", "--porcelain=v1", "-z", "--no-renames",
                   "--untracked-files=all", "--ignore-submodules=none")
    except (OSError, subprocess.CalledProcessError):
        parser.error("cannot read Git status")

    # With rename detection disabled, both ends of a move need explicit review.
    for row in data.split(b"\0"):
        if not row:
            continue
        if row[2:3] != b" " or not row[3:]:
            parser.error("unexpected Git status record")
        path = os.fsdecode(row[3:])
        status = row[:2].decode("ascii")
        bucket = selected if path in requested else outside
        if path in bucket:
            blockers.append({"path": path, "reason": "multiple states for the same path"})
            bucket[path] += "/" + status
        else:
            bucket[path] = status
        if "U" in status or status in {"AA", "DD"}:
            blockers.append({"path": path, "reason": "unmerged"})
        elif path in requested and status != "??" and " " not in status:
            blockers.append({"path": path, "reason": "index and worktree both changed"})
        elif path in requested and os.path.isdir(path) and not os.path.islink(path):
            blockers.append({"path": path, "reason": "directory or submodule"})

    for path in sorted(requested.difference(selected)):
        blockers.append({"path": path, "reason": "no exact changed file"})
    print(json.dumps(dict(selected=selected, outside=outside, blockers=blockers), sort_keys=True))
    return int(bool(blockers))


if __name__ == "__main__":
    sys.exit(main())
