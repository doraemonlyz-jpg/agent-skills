#!/usr/bin/env python3
"""Safely validate, install, update, and roll back repository-managed skills."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import uuid


MANIFEST_NAME = "skills-manifest.json"
STATE_SCHEMA_VERSION = 1
TARGET_DIRECTORIES = {
    "codex": Path(".codex/skills"),
    "claude": Path(".claude/skills"),
}
IGNORED_NAMES = {".DS_Store", "__pycache__"}
NAME_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
VERSION_PATTERN = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
DEPENDENCY_PATTERN = re.compile(
    r"^([a-z0-9]+(?:-[a-z0-9]+)*)(?:>=(\d+\.\d+\.\d+))?$"
)
CLAUDE_ONLY_TOOLS = (
    "AskUserQuestion",
    "Artifact",
    "TaskCreate",
    "TaskUpdate",
    "TaskList",
)


class SkillctlError(RuntimeError):
    """Expected operational or validation error."""


@dataclass(frozen=True)
class SkillSpec:
    name: str
    path: str
    version: str
    targets: tuple[str, ...]
    scope: str
    dependencies: tuple[str, ...]


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def snapshot_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]


def path_exists(path: Path) -> bool:
    return path.exists() or path.is_symlink()


def ensure_within_repo(repo: Path, relative_path: str) -> Path:
    pure_path = PurePosixPath(relative_path)
    if pure_path.is_absolute() or not pure_path.parts or any(
        part in {"", ".", ".."} for part in pure_path.parts
    ):
        raise SkillctlError(f"unsafe manifest path: {relative_path!r}")
    resolved_repo = repo.resolve()
    resolved_path = (resolved_repo / Path(*pure_path.parts)).resolve()
    try:
        resolved_path.relative_to(resolved_repo)
    except ValueError as error:
        raise SkillctlError(f"manifest path escapes repository: {relative_path!r}") from error
    return resolved_path


def parse_frontmatter(skill_file: Path, *, require_version: bool = True) -> tuple[str, str]:
    try:
        text = skill_file.read_text(encoding="utf-8")
    except OSError as error:
        raise SkillctlError(f"cannot read {skill_file}: {error}") from error
    lines = text.splitlines()
    if len(lines) < 3 or lines[0].strip() != "---":
        raise SkillctlError(f"missing YAML frontmatter in {skill_file}")
    try:
        closing = next(index for index in range(1, len(lines)) if lines[index].strip() == "---")
    except StopIteration as error:
        raise SkillctlError(f"unterminated YAML frontmatter in {skill_file}") from error
    header = lines[1:closing]
    name = ""
    version = ""
    in_metadata = False
    for line in header:
        if line.startswith("name:"):
            name = line.split(":", 1)[1].strip().strip("\"'")
            in_metadata = False
        elif line == "metadata:":
            in_metadata = True
        elif line and not line[0].isspace():
            in_metadata = False
        elif in_metadata and re.match(r"^\s+version\s*:", line):
            version = line.split(":", 1)[1].strip().strip("\"'")
    if not name:
        raise SkillctlError(f"missing frontmatter name in {skill_file}")
    if require_version and not version:
        raise SkillctlError(f"missing metadata.version in {skill_file}")
    return name, version


def parse_dependency(requirement: str) -> tuple[str, str | None]:
    match = DEPENDENCY_PATTERN.fullmatch(requirement)
    if not match:
        raise SkillctlError(f"invalid dependency requirement: {requirement!r}")
    return match.group(1), match.group(2)


def dependency_name(requirement: str) -> str:
    return parse_dependency(requirement)[0]


def semver_key(version: str) -> tuple[int, int, int, int, str]:
    without_build = version.split("+", 1)[0]
    core, separator, prerelease = without_build.partition("-")
    major, minor, patch = (int(value) for value in core.split("."))
    return major, minor, patch, 0 if separator else 1, prerelease


def load_manifest(repo: Path) -> list[SkillSpec]:
    manifest_path = repo / MANIFEST_NAME
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise SkillctlError(f"missing {manifest_path}") from error
    except (OSError, json.JSONDecodeError) as error:
        raise SkillctlError(f"invalid {manifest_path}: {error}") from error
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise SkillctlError("unsupported manifest schema_version")
    raw_skills = payload.get("skills")
    if not isinstance(raw_skills, list) or not raw_skills:
        raise SkillctlError("manifest skills must be a non-empty list")

    specs: list[SkillSpec] = []
    seen_names: set[str] = set()
    seen_paths: set[str] = set()
    for item in raw_skills:
        if not isinstance(item, dict):
            raise SkillctlError("each manifest skill must be an object")
        name = item.get("name")
        relative_path = item.get("path")
        version = item.get("version")
        targets = item.get("targets")
        scope = item.get("scope", "user")
        dependencies = item.get("dependencies", [])
        if not isinstance(name, str) or not NAME_PATTERN.fullmatch(name):
            raise SkillctlError(f"invalid skill name: {name!r}")
        if name in seen_names:
            raise SkillctlError(f"duplicate skill name: {name}")
        if not isinstance(relative_path, str):
            raise SkillctlError(f"invalid path for {name}")
        if relative_path in seen_paths:
            raise SkillctlError(f"duplicate manifest path: {relative_path}")
        if not isinstance(version, str) or not VERSION_PATTERN.fullmatch(version):
            raise SkillctlError(f"invalid version for {name}: {version!r}")
        if (
            not isinstance(targets, list)
            or not targets
            or any(not isinstance(t, str) or t not in TARGET_DIRECTORIES for t in targets)
            or len(set(targets)) != len(targets)
        ):
            raise SkillctlError(f"invalid targets for {name}")
        if scope not in ("user", "project"):
            raise SkillctlError(f"invalid scope for {name}: {scope!r}")
        if not isinstance(dependencies, list) or any(
            not isinstance(value, str) for value in dependencies
        ):
            raise SkillctlError(f"invalid dependencies for {name}")

        skill_dir = ensure_within_repo(repo, relative_path)
        if skill_dir != repo.resolve() / relative_path or skill_dir.name != name:
            raise SkillctlError(f"invalid or symlinked skill path for {name}: {relative_path}")
        # Reject external links even when they appear inside otherwise valid folders.
        for entry in skill_dir.rglob("*"):
            if entry.is_symlink():
                raise SkillctlError(f"unsupported symlink in skill source: {entry}")
        skill_file = skill_dir / "SKILL.md"
        if not skill_file.is_file():
            raise SkillctlError(f"missing SKILL.md for {name} at {relative_path}")
        header_name, header_version = parse_frontmatter(skill_file)
        if header_name != name:
            raise SkillctlError(
                f"name mismatch for {name}: frontmatter declares {header_name!r}"
            )
        if header_version != version:
            raise SkillctlError(
                f"version mismatch for {name}: manifest={version}, frontmatter={header_version}"
            )
        skill_text = skill_file.read_text(encoding="utf-8")
        frontmatter = skill_text.split("---", 2)[1]
        allowed_tools = next(
            (
                line.split(":", 1)[1]
                for line in frontmatter.splitlines()
                if line.startswith("allowed-tools:")
            ),
            "",
        )
        if "codex" in targets and any(tool in allowed_tools for tool in CLAUDE_ONLY_TOOLS):
            raise SkillctlError(
                f"{name} targets codex but references Claude-only tools"
            )
        if "claude" in targets and "${CODEX_HOME" in skill_text:
            raise SkillctlError(
                f"{name} targets claude but contains a CODEX_HOME-only command path"
            )

        specs.append(
            SkillSpec(
                name=name,
                path=relative_path,
                version=version,
                targets=tuple(targets),
                scope=scope,
                dependencies=tuple(dependencies),
            )
        )
        seen_names.add(name)
        seen_paths.add(relative_path)

    specs_by_name = {spec.name: spec for spec in specs}
    for spec in specs:
        for requirement in spec.dependencies:
            dependency, minimum_version = parse_dependency(requirement)
            if dependency not in specs_by_name:
                raise SkillctlError(
                    f"{spec.name} depends on unknown skill {dependency}"
                )
            required = specs_by_name[dependency]
            if not set(spec.targets).issubset(required.targets):
                raise SkillctlError(f"{spec.name} needs {dependency} on every supported target")
            if spec.scope == "user" and required.scope == "project":
                raise SkillctlError(f"{spec.name} cannot depend on project skill {dependency}")
            if minimum_version and semver_key(
                specs_by_name[dependency].version
            ) < semver_key(minimum_version):
                raise SkillctlError(
                    f"{spec.name} requires {requirement}, but manifest has "
                    f"{specs_by_name[dependency].version}"
                )
    return specs


def tree_hash(root: Path, *, git_modes: bool = False) -> str:
    """Hash a skill. For portable snapshots only, compare Git's executable bit."""
    if not path_exists(root):
        raise SkillctlError(f"cannot hash missing path: {root}")
    if root.is_symlink():
        root = root.resolve(strict=True)
    if not root.is_dir():
        raise SkillctlError(f"expected a skill directory: {root}")

    def fail_on_error(error: OSError) -> None:
        raise error

    digest = hashlib.sha256()
    for current, directories, files in os.walk(root, onerror=fail_on_error, followlinks=False):
        directories[:] = sorted(
            name for name in directories if name not in IGNORED_NAMES
        )
        current_path = Path(current)
        # os.walk lists symlinked directories as dirs but does not descend into them.
        links = [name for name in directories if (current_path / name).is_symlink()]
        for name in sorted(files + links):
            if name in IGNORED_NAMES or name.endswith(".pyc"):
                continue
            path = current_path / name
            relative = path.relative_to(root).as_posix()
            digest.update(relative.encode("utf-8"))
            digest.update(b"\0")
            mode = path.lstat().st_mode & 0o777
            if git_modes and not path.is_symlink():
                mode = 0o755 if mode & 0o100 else 0o644
            digest.update(f"{mode:o}".encode("ascii"))
            digest.update(b"\0")
            if path.is_symlink():
                digest.update(b"link\0")
                digest.update(os.readlink(path).encode("utf-8"))
            else:
                digest.update(path.read_bytes())
            digest.update(b"\0")
    return digest.hexdigest()


def remove_path(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)


def copy_snapshot(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.is_symlink():
        resolved = source.resolve(strict=True)
        if resolved.is_dir():
            shutil.copytree(resolved, destination, symlinks=True)
        else:
            shutil.copy2(resolved, destination)
    elif source.is_dir():
        shutil.copytree(source, destination, symlinks=True)
    else:
        shutil.copy2(source, destination)


def run_git(
    repo: Path, *args: str, timeout: int = 30, env: dict[str, str] | None = None
) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(repo), *args],
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise SkillctlError(f"git {' '.join(args)} failed: {error}") from error
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise SkillctlError(f"git {' '.join(args)} failed: {detail}")
    return result.stdout.strip()


def git_commit(repo: Path) -> str:
    try:
        return run_git(repo, "rev-parse", "HEAD")
    except SkillctlError:
        return "unversioned"


def safe_extract_tar(archive_path: Path, destination: Path) -> None:
    destination_root = destination.resolve()
    with tarfile.open(archive_path, "r:") as archive:
        for member in archive.getmembers():
            pure_name = PurePosixPath(member.name)
            if pure_name.is_absolute() or any(part == ".." for part in pure_name.parts):
                raise SkillctlError(f"unsafe archive path: {member.name}")
            target = destination / Path(*pure_name.parts)
            try:
                target.resolve().relative_to(destination_root)
            except ValueError as error:
                raise SkillctlError(f"archive path escapes destination: {member.name}") from error
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                source = archive.extractfile(member)
                if source is None:
                    raise SkillctlError(f"cannot extract archive member: {member.name}")
                with source, target.open("wb") as output:
                    shutil.copyfileobj(source, output)
                os.chmod(target, member.mode & 0o777)
            else:
                raise SkillctlError(f"unsupported archive member: {member.name}")


def archive_revision(repo: Path, revision: str, destination: Path, path: str | None = None) -> None:
    archive_file = destination.parent / f"archive-{uuid.uuid4().hex}.tar"
    command = ["git", "-C", str(repo), "-c", "tar.umask=0022", "archive", "--format=tar", revision]
    if path:
        command.extend(["--", path])
    try:
        with archive_file.open("wb") as output:
            result = subprocess.run(command, check=False, stdout=output, stderr=subprocess.PIPE, timeout=60)
        if result.returncode != 0:
            raise SkillctlError(
                f"cannot archive {revision}: {result.stderr.decode('utf-8', errors='replace').strip()}"
            )
        safe_extract_tar(archive_file, destination)
    finally:
        archive_file.unlink(missing_ok=True)


class SkillManager:
    def __init__(self, repo: Path, home: Path) -> None:
        self.repo = repo.expanduser().resolve()
        self.home = home.expanduser().resolve()
        self.state_root = self.home / ".local/share/agent-skills"
        self.state_path = self.state_root / "install-state.json"
        self.specs = load_manifest(self.repo)
        self.by_name = {spec.name: spec for spec in self.specs}

    def load_state(self) -> dict:
        if not self.state_path.exists():
            return {
                "schema_version": STATE_SCHEMA_VERSION,
                "repo": str(self.repo),
                "installs": {"codex": {}, "claude": {}},
                "history": [],
            }
        try:
            state = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise SkillctlError(f"invalid install state {self.state_path}: {error}") from error
        if not isinstance(state, dict) or state.get("schema_version") != STATE_SCHEMA_VERSION:
            raise SkillctlError("unsupported install state schema_version")
        installs = state.setdefault("installs", {})
        if not isinstance(installs, dict) or not isinstance(state.setdefault("history", []), list):
            raise SkillctlError(f"invalid install state: {self.state_path}")
        for target in TARGET_DIRECTORIES:
            records = installs.setdefault(target, {})
            if not isinstance(records, dict) or not all(isinstance(v, dict) for v in records.values()):
                raise SkillctlError(f"invalid install state for {target}")
        return state

    def save_state(self, state: dict) -> None:
        self.state_root.mkdir(parents=True, exist_ok=True)
        temporary = self.state_root / f".install-state-{uuid.uuid4().hex}.tmp"
        try:
            with os.fdopen(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
                json.dump(state, f, indent=2, sort_keys=True)
                f.write("\n")
            os.replace(temporary, self.state_path)
        finally:
            temporary.unlink(missing_ok=True)

    def targets(self, target: str) -> tuple[str, ...]:
        return tuple(TARGET_DIRECTORIES) if target == "all" else (target,)

    def destination(self, target: str, skill_name: str) -> Path:
        return self.home / TARGET_DIRECTORIES[target] / skill_name

    def select_specs(self, names: list[str], include_project: bool) -> list[SkillSpec]:
        if names:
            unknown = sorted(set(names) - self.by_name.keys())
            if unknown:
                raise SkillctlError(f"unknown skills: {', '.join(unknown)}")
            selected_names = set(names)
        else:
            selected_names = {
                spec.name
                for spec in self.specs
                if spec.scope == "user" or include_project
            }
        pending = list(selected_names)
        while pending:
            current = self.by_name[pending.pop()]
            for requirement in current.dependencies:
                dependency = dependency_name(requirement)
                if dependency not in selected_names:
                    selected_names.add(dependency)
                    pending.append(dependency)
        return [spec for spec in self.specs if spec.name in selected_names]

    def _existing_matches(self, destination: Path, source: Path, mode: str) -> bool:
        if not path_exists(destination):
            return False
        if mode == "dev":
            return destination.is_symlink() and destination.resolve() == source.resolve()
        if destination.is_symlink():
            return False
        return tree_hash(destination) == tree_hash(source)

    def _preflight_replace(
        self,
        destination: Path,
        source: Path,
        mode: str,
        record: dict | None,
        force: bool,
    ) -> str:
        # Resolve the parent only. The leaf can itself be a legitimate dev link.
        actual = destination.parent.resolve() / destination.name
        if actual == self.repo or self.repo in actual.parents or actual in self.repo.parents:
            raise SkillctlError(f"destination overlaps source repository: {actual}")
        if not path_exists(destination):
            return "new"
        try:
            if self._existing_matches(destination, source, mode):
                return "adopted"
            # A dev link tracks edits in its original checkout by design. Swapping
            # the link for a stable copy leaves those source files untouched.
            if (mode == "stable" and record and record.get("mode") == "dev"
                    and destination.is_symlink()
                    and str(destination.resolve(strict=True)) == record.get("source_path")):
                return "replace"
            actual_hash = tree_hash(destination)
        except (OSError, SkillctlError) as error:
            if not force:
                raise SkillctlError(
                    f"cannot safely inspect existing destination {destination}: {error}"
                ) from error
            actual_hash = "unreadable"
        if record is None and not force:
            raise SkillctlError(
                f"refusing to overwrite unmanaged destination {destination}; use --force"
            )
        if record is not None and actual_hash != record.get("installed_hash") and not force:
            raise SkillctlError(
                f"managed destination has local drift: {destination}; use --force"
            )
        return "replace"

    def _deploy(self, source: Path, destination: Path, mode: str) -> str | None:
        target_root = destination.parent
        target_root.mkdir(parents=True, exist_ok=True)
        stage = target_root / f".skillctl-stage-{destination.name}-{uuid.uuid4().hex}"
        old = target_root / f".skillctl-old-{destination.name}-{uuid.uuid4().hex}"
        backup_path: Path | None = None
        try:
            if mode == "stable":
                shutil.copytree(
                    source, stage, symlinks=True,
                    ignore=shutil.ignore_patterns(*IGNORED_NAMES, "*.pyc"),
                )
            else:
                stage.symlink_to(source.resolve(), target_is_directory=True)
            if path_exists(destination):
                backup_path = (
                    self.state_root
                    / "backups"
                    / snapshot_id()
                    / destination.parent.parent.name.lstrip(".")
                    / destination.name
                )
                copy_snapshot(destination, backup_path)
                os.replace(destination, old)
                try:
                    os.replace(stage, destination)
                except BaseException:
                    os.replace(old, destination)
                    raise
                remove_path(old)
            else:
                os.replace(stage, destination)
        finally:
            if path_exists(stage):
                remove_path(stage)
        return str(backup_path) if backup_path else None

    def install(
        self,
        names: list[str],
        target: str,
        mode: str,
        force: bool,
        include_project: bool,
        *,
        source_root: Path | None = None,
        version_override: str | None = None,
        commit_override: str | None = None,
    ) -> list[str]:
        # A tag archive contains the requested skill only. Do not replace its
        # dependencies with files from a different revision.
        selected = ([self.by_name[names[0]]] if version_override
                    else self.select_specs(names, include_project))
        state = self.load_state()
        state["repo"] = str(self.repo)
        deployments: list[tuple[SkillSpec, str, Path, Path, str]] = []
        messages: list[str] = []
        root = source_root or self.repo
        for spec in selected:
            source = root / spec.path
            if not source.is_dir():
                raise SkillctlError(f"missing source directory for {spec.name}: {source}")
            for current_target in self.targets(target):
                if current_target not in spec.targets:
                    if names and spec.name in names:
                        messages.append(f"SKIP {current_target}/{spec.name}: unsupported target")
                    continue
                if version_override:
                    self._check_installed_dependencies(spec, current_target)
                destination = self.destination(current_target, spec.name)
                record = state["installs"][current_target].get(spec.name)
                action = self._preflight_replace(destination, source, mode, record, force)
                deployments.append((spec, current_target, source, destination, action))

        commit = commit_override or git_commit(self.repo)
        for spec, current_target, source, destination, action in deployments:
            backup = None
            if action != "adopted":
                backup = self._deploy(source, destination, mode)
            installed_hash = tree_hash(destination)
            version = version_override or spec.version
            state["installs"][current_target][spec.name] = {
                "mode": mode,
                "version": version,
                "commit": commit,
                "installed_hash": installed_hash,
                "source_hash": tree_hash(source),
                "source_path": str((self.repo / spec.path).resolve()),
                "installed_at": utc_now(),
            }
            state["history"].append(
                {
                    "action": action,
                    "target": current_target,
                    "skill": spec.name,
                    "version": version,
                    "commit": commit,
                    "backup": backup,
                    "at": utc_now(),
                }
            )
            state["history"] = state["history"][-100:]
            self.save_state(state)
            messages.append(f"{action.upper()} {current_target}/{spec.name} {version}")
        return messages

    def status(self, target: str, remote: bool) -> int:
        unhealthy = False
        if (self.repo / ".git").exists():
            dirty = run_git(self.repo, "status", "--porcelain")
            if dirty:
                print("REPO_DIRTY tracked or untracked changes are present")
                unhealthy = True
        for spec in self.specs:
            source = self.repo / spec.path
            source_hash = tree_hash(source)
            for current_target in self.targets(target):
                destination = self.destination(current_target, spec.name)
                if current_target not in spec.targets:
                    if path_exists(destination):
                        print(f"UNSUPPORTED_INSTALLED {current_target}/{spec.name}")
                        unhealthy = True
                    continue
                if spec.scope == "project":
                    if path_exists(destination):
                        print(f"WRONG_SCOPE {current_target}/{spec.name}: expected project install")
                        unhealthy = True
                    continue
                if not path_exists(destination):
                    print(f"MISSING {current_target}/{spec.name}")
                    unhealthy = True
                    continue
                try:
                    installed_hash = tree_hash(destination)
                except (OSError, SkillctlError) as error:
                    print(f"ERROR {current_target}/{spec.name}: {error}")
                    unhealthy = True
                    continue
                if installed_hash == source_hash:
                    mode = "dev" if destination.is_symlink() else "stable"
                    print(f"OK {current_target}/{spec.name} {spec.version} {mode}")
                else:
                    print(f"DRIFT {current_target}/{spec.name}")
                    unhealthy = True
        if remote and not self.remote_status():
            unhealthy = True
        return 1 if unhealthy else 0

    def remote_status(self) -> bool:
        branch = run_git(self.repo, "branch", "--show-current")
        if not branch:
            raise SkillctlError("cannot check remote from detached HEAD")
        local_head = run_git(self.repo, "rev-parse", "HEAD")
        remote_output = run_git(
            self.repo, "ls-remote", "--heads", "origin", branch, timeout=15
        )
        if not remote_output:
            raise SkillctlError(f"origin has no branch {branch}")
        remote_head = remote_output.split()[0]
        state = "UP_TO_DATE" if local_head == remote_head else "REMOTE_DIFFERENT"
        print(f"{state} origin/{branch} local={local_head[:12]} remote={remote_head[:12]}")

        return local_head == remote_head

    def _check_update_sources(self, specs: list[SkillSpec], target: str) -> None:
        # Include ignored files. Neither a preview nor a Git archive sees them,
        # but a subsequent copy or a dev link would expose them to the agent.
        paths = [spec.path for spec in specs if spec.scope == "user"
                 and set(spec.targets).intersection(self.targets(target))]
        if not paths:
            return
        files = run_git(self.repo, "ls-files", "--others", "-z", "--", *paths)
        for filename in files.split("\0"):
            if not filename or filename.endswith(".pyc"):
                continue
            if not IGNORED_NAMES.intersection(PurePosixPath(filename).parts):
                raise SkillctlError(f"untracked file in skill source: {filename}")

    def update(self, apply: bool, target: str, mode: str, force: bool) -> int:
        dirty = run_git(self.repo, "status", "--porcelain", "--untracked-files=no")
        if dirty:
            raise SkillctlError("tracked working tree changes must be committed or stashed first")
        branch = run_git(self.repo, "branch", "--show-current")
        if not branch:
            raise SkillctlError("cannot update from detached HEAD")
        run_git(self.repo, "fetch", "origin", branch, timeout=60)
        head = run_git(self.repo, "rev-parse", "HEAD")
        remote_head = run_git(self.repo, "rev-parse", "FETCH_HEAD^{commit}")
        if head == remote_head:
            print(f"UP_TO_DATE {head[:12]}")
            if apply:
                self._check_update_sources(self.specs, target)
                for message in self.install([], target, mode, force, False):
                    print(message)
            return 0
        ancestor = subprocess.run(
            ["git", "-C", str(self.repo), "merge-base", "--is-ancestor", head, remote_head],
            check=False,
            capture_output=True,
            timeout=30,
        )
        if ancestor.returncode != 0:
            raise SkillctlError("local branch cannot be fast-forwarded to origin")
        commits = run_git(self.repo, "log", "--oneline", f"{head}..{remote_head}")
        print(f"BEHIND {head[:12]}..{remote_head[:12]}")
        if commits:
            print(commits)
        if not apply:
            print("Preview only; rerun with --apply to update and sync installations.")
            return 0

        with tempfile.TemporaryDirectory(prefix="skillctl-candidate-") as temporary:
            candidate = Path(temporary) / "repo"
            candidate.mkdir()
            archive_revision(self.repo, remote_head, candidate)
            incoming = load_manifest(candidate)
            self._check_update_sources(incoming, target)
            state = self.load_state()
            for spec in incoming:
                if spec.scope != "user":
                    continue
                for agent in self.targets(target):
                    if agent not in spec.targets:
                        continue
                    source = (candidate if mode == "stable" else self.repo) / spec.path
                    self._preflight_replace(
                        self.destination(agent, spec.name), source, mode,
                        state["installs"][agent].get(spec.name), force,
                    )
        # Let all Git hooks run, but signal the legacy release hook to avoid a
        # second sync outside the requested home and agent selection.
        run_git(self.repo, "merge", "--no-overwrite-ignore", "--ff-only", remote_head,
                env={**os.environ, "SKILLCTL_MANAGED_UPDATE": "1"})
        refreshed = SkillManager(self.repo, self.home)
        for message in refreshed.install([], target, mode, force, False):
            print(message)
        print(f"UPDATED {remote_head[:12]}")
        return 0

    def _check_installed_dependencies(self, spec: SkillSpec, target: str) -> None:
        for requirement in spec.dependencies:
            name, minimum = parse_dependency(requirement)
            path = self.destination(target, name) / "SKILL.md"
            if path.is_file():
                actual, version = parse_frontmatter(path)
                if (actual == name and VERSION_PATTERN.fullmatch(version)
                        and (not minimum or semver_key(version) >= semver_key(minimum))):
                    continue
            raise SkillctlError(f"rollback of {spec.name} requires {requirement} on {target}")

    def rollback(
        self,
        skill_name: str,
        version: str,
        target: str,
        mode: str,
        force: bool,
    ) -> list[str]:
        if mode != "stable":
            raise SkillctlError("rollback requires stable mode; a temporary dev link would break")
        if skill_name not in self.by_name:
            raise SkillctlError(f"unknown skill: {skill_name}")
        if not VERSION_PATTERN.fullmatch(version):
            raise SkillctlError(f"invalid rollback version: {version}")
        spec = self.by_name[skill_name]
        tag = f"{skill_name}/v{version}"
        commit = run_git(self.repo, "rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}")
        with tempfile.TemporaryDirectory(prefix="skillctl-rollback-") as temporary:
            snapshot = Path(temporary) / "repo"
            snapshot.mkdir()
            archive_revision(self.repo, commit, snapshot, spec.path)
            source = snapshot / spec.path
            header_name, header_version = parse_frontmatter(source / "SKILL.md")
            if header_name != skill_name or header_version != version:
                raise SkillctlError(
                    f"tag {tag} does not contain {skill_name} version {version}"
                )
            return self.install(
                [skill_name],
                target,
                mode,
                force,
                include_project=True,
                source_root=snapshot,
                version_override=version,
                commit_override=commit,
            )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Manage versioned skills for Codex and Claude Code."
    )
    default_repo = Path(__file__).resolve().parents[1]
    parser.add_argument("--repo", type=Path, default=default_repo)
    parser.add_argument("--home", type=Path, default=Path.home())
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("verify", help="Validate the manifest and every skill.")

    status_parser = subparsers.add_parser("status", help="Report install and remote drift.")
    status_parser.add_argument("--target", choices=["codex", "claude", "all"], default="all")
    status_parser.add_argument("--remote", action="store_true")

    install_parser = subparsers.add_parser("install", help="Install or synchronize skills.")
    install_parser.add_argument("skills", nargs="*")
    install_parser.add_argument("--target", choices=["codex", "claude", "all"], default="all")
    install_parser.add_argument("--mode", choices=["stable", "dev"], default="stable")
    install_parser.add_argument("--force", action="store_true")
    install_parser.add_argument("--include-project", action="store_true")

    update_parser = subparsers.add_parser("update", help="Preview or apply a fast-forward update.")
    update_parser.add_argument("--apply", action="store_true")
    update_parser.add_argument("--target", choices=["codex", "claude", "all"], default="all")
    update_parser.add_argument("--mode", choices=["stable", "dev"], default="stable")
    update_parser.add_argument("--force", action="store_true")

    rollback_parser = subparsers.add_parser("rollback", help="Install a skill from its release tag.")
    rollback_parser.add_argument("skill")
    rollback_parser.add_argument("version")
    rollback_parser.add_argument("--target", choices=["codex", "claude", "all"], default="all")
    rollback_parser.add_argument("--mode", choices=["stable"], default="stable")
    rollback_parser.add_argument("--force", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        manager = SkillManager(args.repo, args.home)
        if args.command == "verify":
            print(f"verified {len(manager.specs)} skills")
            return 0
        if args.command == "status":
            return manager.status(args.target, args.remote)
        if args.command == "install":
            messages = manager.install(
                args.skills,
                args.target,
                args.mode,
                args.force,
                args.include_project,
            )
            for message in messages:
                print(message)
            return 0
        if args.command == "update":
            return manager.update(args.apply, args.target, args.mode, args.force)
        if args.command == "rollback":
            for message in manager.rollback(
                args.skill, args.version, args.target, args.mode, args.force
            ):
                print(message)
            return 0
        raise SkillctlError(f"unsupported command: {args.command}")
    except (SkillctlError, OSError, UnicodeError, tarfile.TarError, subprocess.TimeoutExpired) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
