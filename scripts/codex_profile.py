#!/usr/bin/env python3
"""Audit Codex personal skills and render only the optional exclusions (Python 3.11+)."""

import argparse
import json
from pathlib import Path
import re
import sys
import tomllib

from skillctl import load_manifest, path_exists, tree_hash


ROOT = Path(__file__).resolve().parents[1]
BEGIN = "# BEGIN agent-skills Codex profile"
END = "# END agent-skills Codex profile"


def inventory(repo):
    entries = {item.name: {"entry": f".codex/skills/{item.name}/SKILL.md",
                           "action": "keep", "source": "repository",
                           "sha256": tree_hash(repo / item.path)}
               for item in load_manifest(repo)
               if item.scope == "user" and "codex" in item.targets}
    for path in (repo / "skills").glob("taotao-*/SKILL.md"):
        name = path.parent.name
        if name in entries:
            raise ValueError(f"two managers for {name}")
        entries[name] = {"entry": f".codex/skills/{name}/SKILL.md",
                         "action": "keep", "source": "toolchain",
                         "sha256": tree_hash(path.parent)}
    data = json.loads((repo / "codex-profile.json").read_text())
    if data.get("version") != 1:
        raise ValueError("unsupported profile")
    for name, rule in data["external"].items():
        entry = Path(rule["entry"])
        if (name in entries or not re.fullmatch(r"[a-z0-9-]+", name)
                or entry.parts[:2] not in ((".agents", "skills"), (".codex", "skills"))
                or ".." in entry.parts or entry.parts[-2:] != (name, "SKILL.md")
                or rule["action"] not in {"keep", "merge", "off"}
                or ("bundle" in rule and (rule["action"] != "keep"
                                          or rule["bundle"] != f"bundled/{name}"))
                or not re.fullmatch(r"[a-f0-9]{64}", rule["sha256"])):
            raise ValueError(f"invalid entry for {name}")
        entries[name] = rule
    for name, rule in entries.items():
        if rule["action"] == "merge" and entries.get(rule.get("use"), {}).get("action") != "keep":
            raise ValueError(f"missing active replacement for {name}")
    return entries


def entry_for(home, rule):
    """Prefer a private install. A matching legacy shared entry can stay in place."""
    original = home / rule["entry"]
    if "bundle" in rule:
        private = home / ".codex/skills" / original.parent.name / "SKILL.md"
        if path_exists(private.parent):
            return private
    return original


def path_for(home, rule):
    return entry_for(home, rule).resolve()


def exclusions(home, entries):
    """Use resolved paths so a package manager symlink matches the Codex loader."""
    lines = [BEGIN]
    for name, rule in sorted(entries.items()):
        if rule["action"] == "keep":
            continue
        file = path_for(home, rule)
        if not file.is_file():
            continue
        lines.extend([f"# {name}", "[[skills.config]]",
                      "path = " + json.dumps(str(file), ensure_ascii=False), "enabled = false", ""])
    return "\n".join(lines + [END, ""])


def configured(text, home=None):
    paths = {}
    for record in tomllib.loads(text).get("skills", {}).get("config", []):
        if "path" in record:
            key = Path(record["path"])
            if key.parts[:1] == ("~",):
                key = (home or Path.home()).joinpath(*key.parts[1:])
            key = key.resolve()
            if key in paths:
                raise ValueError(f"duplicate override for {key.name} in {key.parent.name}")
            paths[key] = record["enabled"]
    return paths


def audit(home, entries, config):
    overrides = configured(config, home)
    known = set()
    for name, rule in sorted(entries.items()):
        path = path_for(home, rule)
        known.add(entry_for(home, rule))
        expected = rule["action"] == "keep"
        if not path.is_file():
            if expected:
                yield f"MISSING {name}"
            continue
        if tree_hash(path.parent, git_modes="bundle" in rule) != rule["sha256"]:
            yield f"CHANGED {name}"
        if overrides.get(path, True) != expected:
            yield f"ENABLE {name}" if expected else f"DISABLE {name}"
    for directory in [home / ".agents/skills", home / ".codex/skills"]:
        for pattern in ("*/SKILL.md", "*/*/SKILL.md"):
            for path in sorted(directory.glob(pattern)):
                if not path.relative_to(directory).parts[0].startswith(".") and path not in known:
                    yield f"UNMANAGED {path.relative_to(home)}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home())
    parser.add_argument("--show-exclusions", action="store_true",
                        help="print a TOML fragment only, without changing any config")
    args = parser.parse_args()
    entries = inventory(ROOT)
    if args.show_exclusions:
        print(exclusions(args.home, entries), end="")
        return 0
    config = args.home / ".codex/config.toml"
    problems = list(audit(args.home, entries, config.read_text() if config.is_file() else ""))
    counts = {key: sum(e["action"] == key for e in entries.values())
              for key in ("keep", "merge", "off")}
    print(f"Profile {len(entries)}  keep {counts['keep']}  merge {counts['merge']}  off {counts['off']}")
    for problem in problems:
        print(problem)
    print(f"Discrepancies {len(problems)}")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
