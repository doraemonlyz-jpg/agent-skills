---
name: project-engineering-standards-bootstrap
description: Create or refresh project engineering standards, AGENTS.md and coordinated security, testing and coding guidance. For a current architecture description (基于代码更新现状架构、维护 ARCHITECTURE.md), document only the verified implementation. Exclude future system design and proposal reviews.
metadata:
  version: 1.0.1
  short-description: Bootstrap project engineering standards
---

# Project Engineering Standards Bootstrap

## Select the requested result

### Current architecture only (现状架构)

Use this short path when the request concerns how the system works today.

1. Locate the canonical architecture document from repository instructions,
   links and existing paths. Respect a requested target. If creating one and
   the project has no convention, use root `ARCHITECTURE.md`. Avoid parallel
   root and `docs/` copies.
2. Verify the affected boundaries, ownership of data, dependency directions
   and external interfaces against entry points, schemas, configuration,
   tests or deployment definitions. Trace a representative request or event.
   Distinguish observed code behavior from unverified production assumptions.
3. Explain the responsibilities, key flow, sources of truth and constraints
   that a contributor must preserve. Cite relevant paths and name unknowns.
   Preserve accurate material and update only claims affected by the evidence.
4. Answer in chat for explanations and read-only requests. For a requested
   document update, edit only the agreed architecture document. Stop here.
   Leave implementation, future design, agent rules and skill installation
   outside this mode.

### Project-wide engineering standards

Create a complete, project-specific engineering governance package that coding Agents and human engineers can follow consistently.

First locate the repository's canonical documents. Reuse an existing
`ARCHITECTURE.md` or other authoritative path, including the links in
`AGENTS.md`. If several versions disagree, resolve ownership before editing.
For a new project, use `AGENTS.md` and the relevant files in `docs/` such as
`ARCHITECTURE.md`, `CODING_STANDARDS.md`, `SECURITY.md` and `TESTING.md`.

Generate only files appropriate to the project. Add extra documents only when justified, such as `OPERATIONS.md`, `DATA_GOVERNANCE.md`, or `API_STANDARDS.md`.

## Trigger Conditions

Use this skill when the user asks to:

- Create engineering standards for a new project
- Prepare a repository for coding Agents
- Add `AGENTS.md`
- Standardize coding, testing, security, or architecture documents
- Reuse common engineering practices across projects
- Audit or refresh an existing repository's engineering rules

## Core Principles

1. Inspect the repository before generating files.
2. Reuse existing project conventions when sound.
3. Do not overwrite existing governance documents without reviewing them.
4. Separate global practices from project-specific constraints.
5. Keep rules concrete, testable, and enforceable.
6. Avoid generic boilerplate that does not match the project.
7. Link every rule to the actual stack and risk profile.
8. Prefer the smallest complete document set.
9. Record unresolved assumptions explicitly.
10. Treat architecture and security documents as versioned specifications.

## Workflow

```text
Inspect repository
→ Identify project context
→ Check existing standards
→ Confirm material unknowns
→ Generate document set
→ Cross-check consistency
→ Present file tree and summary
→ Obtain approval before committing
```

## Stage 1: Inspect the Repository

Inspect:

- Language and framework
- Package manager and build system
- Repository structure
- Existing README and contributor guides
- Existing `AGENTS.md`, `CLAUDE.md`, `.cursor/rules`, or similar files
- CI workflows
- Linters and formatters
- Test commands
- Deployment files
- Database and migration tools
- External integrations
- Security-sensitive areas
- Existing architecture documents

Do not infer a tool or command merely because it is common for the language.

## Stage 2: Confirm Material Unknowns

Ask only questions that materially affect the generated standards:

- Is the architecture already approved?
- Is the system single-user, multi-user, internal, or public?
- Which files are authoritative?
- What deployment environment is used?
- What data is sensitive?
- Are write-capable Agent tools allowed?
- What checks are mandatory before merge?
- Are there language-specific constraints?

Group questions. Do not turn the process into a long questionnaire.

## Stage 3: Generate `AGENTS.md`

`AGENTS.md` is the repository entry point for all coding Agents.

It must include:

- Required reading order
- Applicable pre-coding approval gates agreed by the project or user
- Repository-specific hard rules
- Explore → Plan → Implement → Verify workflow
- Commands for formatting, linting, testing, and building
- Architecture-drift handling
- Security boundaries
- Completion-report requirements

Keep it concise. Detailed rules belong in linked documents.

## Stage 4: Maintain the canonical architecture document

Include:

- Document status and version
- System purpose
- Architecture summary
- Major components
- Data flow
- Trust boundaries
- External dependencies
- Deployment topology
- Deterministic versus Agent responsibilities
- Explicit non-goals
- Architecture decision summary

Do not invent architecture. Base it on approved decisions or mark the document as draft.

## Stage 5: Generate `docs/CODING_STANDARDS.md`

Include relevant rules for:

- Formatting and linting: the tools, config files, and commands that are the
  source of truth
- Readability and simplicity
- Naming
- Functions, packages, and modules
- Comments
- Error handling
- Context and timeouts
- Concurrency
- Performance
- Data precision
- Database access
- Time handling
- External integrations
- Agent and LLM boundaries
- Logging
- Configuration
- Dependencies
- Git practices

Comment rule:

> Comments should be sufficient but not excessive. Add comments for public contracts, complex logic, business rules, edge cases, security-sensitive behavior, and non-obvious decisions. Do not add line-by-line comments for obvious code.

Tailor examples and commands to the project's language.

## Stage 6: Generate `docs/SECURITY.md`

Include:

- Authentication and authorization
- Secret handling
- Credential encryption
- Network boundaries
- Input validation
- Logging redaction
- LLM data boundary
- Agent tool allowlist and denylist
- Audit events
- Backup protection
- Incident or revocation procedures

Do not include real secrets, account numbers, or production identifiers.

## Stage 7: Generate `docs/TESTING.md`

Include:

- Test layers
- Test-first policy: a failing test before the fix for every bug, and before
  the implementation for deterministic critical logic; name the exceptions
  (UI, throwaway spikes, external integrations learned by calling them)
- Required tests for critical logic
- Integration and contract testing
- Security and negative testing
- Race or concurrency testing where relevant
- Required commands
- Acceptance criteria
- Handling of missing tools
- CI expectations

Only list commands that exist or are explicitly proposed.

## Stage 8: Reference shared skills

Prefer references to already available skills. Install repository-local
copies only when requested. For Codex, use `.agents/skills/<name>/SKILL.md`
and preserve supporting resources. Avoid duplicating a globally managed copy.

Reference relevant available workflows:

- `technical-solution-workflow`
- `coding-standards`
- `delivery-plan-bootstrap` and `gated-delivery-workflow` when the project
  will be delivered milestone by milestone through coding Agents

Avoid duplicating full project specs inside Skill files. Skills enforce behavior; project documents define detailed rules.

## Stage 9: Consistency Check

Before completion, verify:

- `AGENTS.md` references existing files.
- Commands match the repository.
- Architecture and security rules do not conflict.
- Coding standards match the chosen language.
- Agent permissions match the approved product boundary.
- Testing covers critical deterministic logic.
- No secrets or user-specific private data are included.
- Draft and approved documents are clearly labeled.

## Existing Files

When a target file already exists:

1. Read it fully.
2. Identify useful existing rules.
3. Propose a merge or targeted update.
4. Preserve project-specific constraints.
5. Do not replace the file wholesale without approval.

## Output

Present:

1. Generated directory tree
2. Short purpose of each file
3. Assumptions and unresolved items
4. Files created or changed
5. Validation performed
6. A downloadable archive when useful

## Approval Gate

A request to save files authorizes local output. Commit, push or open a PR only when the user authorizes that action.

When publishing to GitHub:

- Create a focused branch.
- Commit only the governance files.
- Open a Draft PR by default.
- Do not mix unrelated repository changes.
