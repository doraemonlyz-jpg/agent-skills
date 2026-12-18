# Skill Lifecycle Technical Solution V1

## Goals and scope

The repository is the single source of truth for reusable and project-specific
skills. A deterministic local CLI validates that source, reports drift, installs
compatible user-scoped skills into Codex and Claude Code, previews remote updates,
applies only fast-forward updates, and restores tagged skill versions.

The first version is intentionally local and single-user. It does not publish
GitHub releases, create tags, schedule background jobs, silently update skills,
or remove installations that are no longer compatible.

## Confirmed decisions

- `skills-manifest.json` lists the skills managed by `skillctl.py` and their supported targets.
- Each entry must match the skill's `metadata.version`.
- Stable copies are the default. Development symlinks require `--mode dev`.
- Updates are preview-only unless `--apply` is supplied.
- Remote updates require a clean tracked working tree and a fast-forward merge.
  Applying changes also checks selected sources for untracked and ignored files,
  except Python caches and .DS_Store.
- Unmanaged divergent copies and locally modified installs are protected unless you pass `--force`.
- Each replaced destination is copied to the local state directory before swap.
- Rollback reads `<skill>/v<version>` Git tags without changing the
  repository checkout.
- Target compatibility is explicit. Unsupported existing installs are reported,
  not automatically deleted.

## Architecture

```text
Git origin/main and per-skill tags
              |
              v
      local agent-skills repo
       |        |         |
       |        |         +-- skills-manifest.json
       |        +------------ SKILL.md metadata.version
       +--------------------- scripts/skillctl.py
                              |
                 validate + hash + preflight
                         /             \
                        v               v
             ~/.codex/skills     ~/.claude/skills
                        \               /
                         v             v
              ~/.local/share/agent-skills/
                install-state.json + backups
```

`skillctl.py` uses only the Python standard library. The target home and source
repository are injectable with `--home` and `--repo`, which keeps tests isolated
from live installations.

## Manifest contract

Each entry declares:

- `name`: canonical skill and folder name.
- `path`: repository-relative source path; traversal is rejected.
- `version`: SemVer matching `metadata.version` in `SKILL.md`.
- `targets`: `codex`, `claude`, or both.
- `scope`: `user` or `project`; project skills are excluded from default installs.
- `dependencies`: named skill requirements, validated against the inventory.

The table covers the manifest. `setup/install-taotao.sh` manages `skills/taotao-*`
separately because the toolchain needs pinned dependencies and generated commands.

| Skill | Codex | Claude | Scope |
|---|---:|---:|---|
| citrix-vdi-ops | no | yes | user |
| coding-standards | yes | yes | user |
| context-handoff | yes | yes | user |
| delivery-plan-bootstrap | yes | no | user |
| first-principles-analysis | yes | yes | user |
| gated-delivery-workflow | yes | no | user |
| grill-me | yes | yes | user |
| interview-me | yes | yes | user |
| project-engineering-standards-bootstrap | yes | yes | user |
| technical-solution-workflow | yes | yes | user |
| word-report-styles | yes | yes | user |
| mystockagent-delivery-workflow | yes | no | project |

Both `delivery-plan-bootstrap` and `mystockagent-delivery-workflow` depend on
`gated-delivery-workflow>=1.0.0`. The planner uses its templates and adapter contract.
Claude-only tools declared in `allowed-tools` are rejected for Codex targets.
Claude targets are rejected when command paths require `CODEX_HOME`.

## Commands and behavior

- `verify`: validate manifest structure, safe paths, names, versions,
  dependencies, files, and target-specific tool declarations.
- `status`: compare source and installed tree hashes. `--remote` also compares
  local HEAD with the Git remote without mutating the checkout.
- `install`: preflight every selected destination, then adopt identical copies or
  deploy stable copies/development links. Unknown divergent files are protected.
- `update`: fetch and show incoming commits. `--apply` validates an archive of the
  candidate revision before fast-forwarding and synchronizing user skills.
- `rollback` restores a stable copy of the named skill from its version tag.
  Installed dependencies stay in place. The restored tree may show drift
  against the current checkout until the next install or update.

Exit code `0` means success, `1` means status found drift or an unhealthy
installation, and `2` means validation or operation failure.

## Failure, security, and recovery

- Repository-relative paths and tar members are checked against traversal.
- External commands use argument arrays rather than shell expansion.
- Git and remote checks have bounded timeouts.
- Install state is atomically replaced and written with user-only permissions.
- A replacement is staged beside its destination. The old destination is renamed
  out of the way and restored if the final swap fails.
- Backups are retained under the state directory for manual recovery. Versioned
  rollback uses Git tags and does not depend on those mutable local backups.
- Multi-skill deployment is preflighted as a batch. A filesystem failure can
  still leave some destinations updated. Check `status` before retrying.

## Release workflow

Use one manager per destination. `skillctl.py` installs compatible working-tree
skills into Codex and Claude Code. `setup/release.py` reads all committed
`skills/` directories, including `taotao-*`, syncs existing Codex and SmartWork
targets and builds the plugin. For Codex, it skips managed skills that exclude
Codex in the committed manifest. Unmanaged taotao skills are still included.
It checks manifest coverage and versions on the
committed snapshot before syncing. It does not consult individual install records.
A managed update skips the release hook's sync. Ordinary commits and merges
on main still trigger that hook if installed.

For a managed skill behavior change, follow these steps.

1. Add or update behavioral tests before changing instructions.
2. Update the skill and bump both `metadata.version` and its manifest version.
3. Run `python3 scripts/skillctl.py verify` and `python3 -m unittest discover -s tests`.
4. Commit the release, then create `<skill>/v<version>` at that commit.
5. Push the commit and tag only after review.
6. Preview client impact with `skillctl.py update`; apply explicitly.

Patch versions cover compatible fixes, minor versions add compatible behavior,
and major versions cover changed triggers, permissions, workflow contracts, or
other behavior that may require adoption work.

## Testing and acceptance

`tests/test_inventory.py` checks the actual checkout for missing or misclassified
manifest entries and runs the CLI verifier. The isolated suite covers valid and
invalid manifests, traversal rejection, version disagreement, target checks,
stable and development
installation, adoption, unmanaged-change protection, drift reporting, tagged
rollback, and preview/apply update against an isolated local Git remote.

Future extensions may add scheduled read-only update notifications, project-path
installation for project-scoped skills, release-note generation, and broader
behavioral eval suites. They are not part of V1.
