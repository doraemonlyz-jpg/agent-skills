"""Plan and install the pinned taotao references without exposing global skills."""

from contextlib import ExitStack
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import tempfile

from skillctl import NAME_PATTERN, SkillctlError, path_exists, run_git


@dataclass(frozen=True)
class Dependency:
    dest: Path
    repo: str
    commit: str
    current: str | None
    source: Path | None


def _pins(root):
    path = root / "skills/taotao-flow/deps.lock.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or data.get("vendor_dir") != "~/.taotao/vendor"
            or not isinstance(data.get("deps"), list) or len(data["deps"]) != 4):
        raise SkillctlError(f"expected 4 locked vendor repositories in {path}")
    seen = set()
    for item in data["deps"]:
        if not isinstance(item, dict) or not all(isinstance(item.get(k), str)
                                                for k in ("name", "repo", "commit")):
            raise SkillctlError(f"invalid dependency in {path}")
        name, repo, commit = item["name"], item["repo"], item["commit"]
        if (name in seen or not NAME_PATTERN.fullmatch(name)
                or not re.fullmatch(r"https://github\.com/[\w-]+/[\w.-]+\.git", repo, re.ASCII)
                or not re.fullmatch(r"[0-9a-f]{40}", commit)):
            raise SkillctlError(f"invalid or duplicate dependency in {path}: {name!r}")
        seen.add(name)
        yield name, repo, commit


def _git(path, *args, online=False):
    # Ignore inherited Git directory overrides, hooks and implicit network fetches.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1",
               GIT_NO_REPLACE_OBJECTS="1", GIT_ALLOW_PROTOCOL="https" if online else "file")
    try:
        return run_git(path, "-c", f"core.hooksPath={os.devnull}", "-c", "core.fsmonitor=false",
                       *args, timeout=180, env=env)
    except SkillctlError as error:
        raise SkillctlError(f"{path.name}: {error}") from error


def _check_repo(path, repo):
    metadata = path / ".git"
    if path.is_symlink() or metadata.is_symlink() or not metadata.is_dir():
        raise SkillctlError(f"expected an unlinked Git repository: {path}")
    if (_git(path, "rev-parse", "--show-toplevel") != str(path)
            or _git(path, "config", "--local", "--get-all", "remote.origin.url") != repo):
        raise SkillctlError(f"unexpected Git worktree or origin for {path}, expected {repo}")


def _current(path, repo):
    if not path_exists(path):
        return None
    _check_repo(path, repo)
    if _git(path, "status", "--porcelain", "--ignored", "--untracked-files=all"):
        raise SkillctlError(f"local changes in {path}, including untracked or ignored files")
    # Assume-unchanged and skip-worktree entries can hide local edits from status.
    entries = _git(path, "ls-files", "-v", "-z").split("\0")
    if any(entry and (entry[0].islower() or entry[0] == "S") for entry in entries):
        raise SkillctlError(f"Git index flags can hide local changes in {path}")
    # Some locked trees include relative links to sibling files (e.g. pip3 -> pip).
    for link in path.rglob("*"):
        if not link.is_symlink():
            continue
        try:
            target = link.resolve(strict=True)
        except (OSError, RuntimeError) as error:
            raise SkillctlError(f"broken link in vendor repository: {link}") from error
        if (link.is_relative_to(path / ".git") or link.readlink().is_absolute()
                or not target.is_relative_to(path)):
            raise SkillctlError(f"unsafe link in vendor repository: {link}")
    return _git(path, "rev-parse", "--verify", "HEAD^{commit}")


def plan_dependencies(root, home, source):
    vendor = home / ".taotao/vendor"
    for directory in (vendor.parent, vendor):
        if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
            raise SkillctlError(f"refusing a linked or invalid vendor path: {directory}")
    if source is not None:
        source = source.expanduser()
        if source.is_symlink():
            raise SkillctlError(f"refusing a linked dependency source: {source}")
        source = source.resolve()
    plan = []
    for name, repo, commit in _pins(root):
        dest = vendor / name
        current = _current(dest, repo)
        local = source / name if source is not None else None
        action = "OK" if current == commit else "PLAN upgrade" if current else "PLAN new"
        if current != commit and local is not None:
            _check_repo(local, repo)
            if _git(local, "cat-file", "-t", commit) != "commit":
                raise SkillctlError(f"{local} does not contain commit {commit}")
        print(f"{action} vendor/{name} {commit}")
        plan.append(Dependency(dest, repo, commit, current, local))
    return plan


def _prepare(dep, path):
    path.mkdir()
    _git(path, "init", "--quiet", "--template=")
    _git(path, "remote", "add", "origin", dep.repo)
    # Fetch objects only, never copy the donor's worktree, Git config or hooks.
    _git(path, "fetch", "--no-tags", "--depth=1", "--", str(dep.source or "origin"),
         dep.commit, online=dep.source is None)
    _git(path, "checkout", "--quiet", "--detach", dep.commit)
    if _current(path, dep.repo) != dep.commit:
        raise SkillctlError(f"expected {dep.commit} for {dep.dest.name}")


def install_dependencies(plan):
    pending = [dep for dep in plan if dep.current != dep.commit]
    if pending:
        vendor = pending[0].dest.parent
        vendor.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".stage-", dir=vendor) as temp:
            stage = Path(temp)
            for dep in pending:
                _prepare(dep, stage / dep.dest.name)
            # Recheck after slow fetches. Undo all swaps if any rename fails.
            with ExitStack() as undo:
                backup = None
                for dep in pending:
                    dest = dep.dest
                    if _current(dest, dep.repo) != dep.current:
                        raise SkillctlError(f"vendor repository changed during installation: {dest}")
                    if dep.current is not None:
                        if backup is None:
                            backup = Path(tempfile.mkdtemp(prefix=".backup-", dir=vendor))
                            undo.callback(backup.rmdir)
                        old = dest.rename(backup / dest.name)
                        undo.callback(old.rename, dest)
                    new = stage / dest.name
                    new.rename(dest)
                    undo.callback(dest.rename, new)
                undo.pop_all()
            if backup is not None:
                print(f"Previous vendor repositories saved in {backup}")
    print(f"Taotao vendor: {len(plan)} verified, {len(pending)} installed or updated.")
