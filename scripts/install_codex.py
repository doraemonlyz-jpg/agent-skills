#!/usr/bin/env python3
"""Install the complete personal Codex profile from this checkout, offline."""

import argparse
from pathlib import Path
import sys

if sys.version_info < (3, 11):
    sys.exit("Use Python 3.11 or newer to install the Codex profile.")

sys.dont_write_bytecode = True

from codex_profile import ROOT, configured, inventory
from skillctl import (SkillManager, SkillSpec, SkillctlError, ensure_within_repo,
                      parse_frontmatter, path_exists, tree_hash)


def profile_sources(manager):
    """Extend this installer only. Keep the release manifest and other targets separate."""
    entries = inventory(manager.repo)
    active = {k: v for k, v in entries.items() if v["action"] == "keep"}
    if len(active) != 27:
        raise SkillctlError(f"expected 27 active skills, found {len(active)}. Check the checkout.")
    for name, rule in sorted(active.items()):
        if name in manager.by_name:
            continue
        if "bundle" in rule:
            relative = rule["bundle"]
        elif rule["source"] == "toolchain":
            relative = f"skills/{name}"
        else:
            raise SkillctlError(f"no repository source for {name}")
        source = ensure_within_repo(manager.repo, relative)
        if source != manager.repo / relative or any(p.is_symlink() for p in source.rglob("*")):
            raise SkillctlError(f"unexpected link in {relative}")
        found, version = parse_frontmatter(source / "SKILL.md", require_version="bundle" not in rule)
        if found != name or tree_hash(source, git_modes="bundle" in rule) != rule["sha256"]:
            raise SkillctlError(f"invalid skill name or snapshot fingerprint: {relative}")
        version = version or "snapshot-" + rule["sha256"][:12]
        spec = SkillSpec(name, relative, version, ("codex",), "user", ())
        manager.specs.append(spec)
        manager.by_name[name] = spec
    return active


def preflight(manager, active):
    """Check every source and destination before the first write."""
    home = manager.home
    for path in (home / ".codex/skills", manager.state_root, manager.state_root / "backups",
                 manager.state_path):
        if path.resolve() != path:
            raise SkillctlError(f"refusing a redirected install path: {path}")
    config = home / ".codex/config.toml"
    overrides = configured(config.read_text(encoding="utf-8") if config.exists() else "", home)
    records = manager.load_state()["installs"]["codex"]
    pending = []
    for name, rule in sorted(active.items()):
        dest = manager.destination("codex", name)
        shared = home / ".agents/skills" / name
        source = manager.repo / manager.by_name[name].path
        if path_exists(shared):
            if (path_exists(dest) or home / rule["entry"] != shared / "SKILL.md"
                    or tree_hash(shared, git_modes=True) != rule["sha256"]):
                raise SkillctlError(f"conflicting shared skill: {shared}")
            dest = shared
        if not overrides.get((dest / "SKILL.md").resolve(), True):
            raise SkillctlError(f"{name} is disabled in {config}")
        if dest == shared:
            print(f"REUSE shared/{name}")
            continue
        if dest.is_symlink():
            raise SkillctlError(f"refusing to replace a linked skill: {dest}")
        record = records.get(name)
        action = manager._preflight_replace(dest, source, "stable", record, False)
        if action == "adopted" and record and record.get("installed_hash") == tree_hash(dest):
            print(f"OK codex/{name}")
            continue
        print(f"PLAN {action} codex/{name}")
        pending.append(name)
    return pending


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home(),
                        help="home directory containing .codex (default: current user)")
    parser.add_argument("--dry-run", action="store_true", help="check and print the plan only")
    args = parser.parse_args()
    try:
        manager = SkillManager(ROOT, args.home)
        active = profile_sources(manager)
        pending = preflight(manager, active)
        if args.dry_run:
            print(f"Dry run: {len(active)} checked, {len(pending)} pending. No files changed.")
            return 0
        if pending:
            manager.install(pending, "codex", "stable", force=False, include_project=False)
        for name, rule in active.items():
            dest = manager.destination("codex", name)
            if not path_exists(dest):
                dest = (manager.home / rule["entry"]).parent
            if tree_hash(dest, git_modes="bundle" in rule) != rule["sha256"]:
                raise SkillctlError(f"post-install check failed for {name}")
        print(f"Codex: {len(active)} verified, {len(pending)} installed, updated or adopted.")
        return 0
    except (OSError, SkillctlError, ValueError) as error:
        # The lower-level skillctl command has a force option. This installer never does.
        detail = str(error).removesuffix("; use --force")
        print(f"Install failed: {detail}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
