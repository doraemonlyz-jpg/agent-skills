---
name: coding-standards
description: Apply project coding conventions, focused edits and test evidence during implementation or refactoring. For verification-only requests (只验收、按验收条件测试), check the change or user flow against acceptance criteria without editing the repository. Exclude standalone design and code reviews.
metadata:
  version: 1.1.1
  short-description: Minimal, surgical, project-style code, verified
---

# Coding Standards Skill

## Select the requested result

### Verification only (只验收)

When asked to test a change, branch, URL or user flow against agreed criteria,
stay in this mode. A request to test and fix includes implementation separately.

1. Collect the stated acceptance criteria and retain their IDs. If no criteria
   are given, derive checkable expectations from the brief or agreed behavior
   and label assumptions. Clarify only gaps that affect the verdict.
2. Inspect the relevant change and available test commands. Run the most
   focused authorized checks, including a relevant boundary or failure case.
   For a browser flow, verify the user-visible outcome in an available browser
   when permitted. Unit tests alone cannot establish that outcome.
3. Keep the repository unchanged, including fixtures and snapshots. Use an
   isolated copy or temporary output for generated files. Avoid external writes
   and destructive checks unless separately authorized. If a required check
   cannot be run safely, explain the missing evidence.
4. Report **通过 / 失败 / 未验证** for each condition with the command or action,
   observed result and, for a failure, expected behavior and reproduction.
   Skipped or blocked checks stay unverified. Stop here without fixes, commits
   or release decisions.

### Implementation or refactoring

Write the least code that correctly does what was asked, in the project's own
style, change nothing the task does not need, and prove it works.

## Required Inputs

Before coding, consult the relevant existing sources:

1. Repository `AGENTS.md`
2. Project architecture
3. Project coding standards, formatter, and linter configuration
4. Security requirements
5. Testing requirements

Project rules override this skill where they are more specific.

## Preconditions

Check the requested behavior, scope and acceptance criteria. Honor the
project's approval gates and any agreed technical solution. Existing approval
covers unchanged scope. For a clear, authorized routine change, proceed
without introducing another design review.

Resolve factual questions from the repository first. If a remaining choice
changes behavior, architecture, security or acceptance, clarify it before
implementing that part. State minor assumptions and keep changes local.

## Simplicity First

Before writing new code, go down this ladder and stop at the first rung that
works:

1. Does it need to exist at all? If nobody asked for it, do not build it.
2. Does the codebase already do it? Reuse it.
3. Does the standard library do it?
4. Does the platform or framework already provide it?
5. Does a dependency the project already has do it? A new dependency needs a
   reason in the report.
6. Only then, write the minimum code that does it.

Minimalism never removes validation, error handling, security checks,
accessibility, or the tests the Test-First Rule requires.

Write the minimum code that solves the stated problem. Nothing speculative:

- No features, options, parameters, flags, or configuration nobody asked for.
- No abstraction with a single use — an interface with one implementation, a
  factory for one type, a wrapper that only forwards — unless the approved
  architecture or a rule below requires it (external systems stay behind
  interfaces).
- No handling for states the code's own invariants rule out. Validate at
  boundaries instead.

Minimal means the least scope, not the fewest characters. Choose clarity over
brevity: no clever one-liners, nested ternaries, or dense expressions; an
explicit `if`/`else` or `switch` beats a compact trick.

Self-check before finishing: would a senior engineer reviewing the diff call it
overcomplicated? Could it be much smaller with the same behavior? If so, cut.

## Surgical Changes

- Every changed line traces to the task.
- Match the surrounding code's style and patterns, even where you would write
  it differently.
- Do not refactor, rename, or reformat working code outside the task. Mention
  it in the report instead.
- Clean up only your own mess: remove imports, variables, functions, and files
  that your change made unused. Report pre-existing dead code; do not delete it.
- Preserve public interfaces, data shapes, error types, and user-visible
  behavior unless the task changes them.
- When the task needs a refactor, do it as a separate step before the behavior
  change, with tests green before and after. If the behavior it touches has no
  tests, first add tests against the unchanged code.

## Style and Formatting

- The project's formatter and linter configuration is the source of truth. Run
  them on changed files. Do not hand-format against them, and do not disable a
  lint rule to pass unless the project allows it — then say why at that line.
- Without project configuration, use the language's standard tooling and
  conventions (for example gofmt/goimports, ruff, prettier) and follow the
  surrounding file.
- Formatting-only changes to code the task does not touch go in their own
  commit, never mixed into a behavior change.
- Names follow the language's conventions and the project's domain vocabulary.
  One concept, one name.
- Add comments only where they explain public contracts, complex logic,
  business rules, edge cases, security constraints, or non-obvious decisions.
  No line-by-line comments for obvious code.

## Engineering Rules

- Handle every error that can occur: return it or wrap it with context. Never
  swallow it.
- Set explicit timeouts and cancellation for external operations (in Go, a
  `context`).
- Keep concurrency bounded.
- Use exact decimal types for money and any value that needs exact
  arithmetic, never binary floating point.
- Keep external systems behind interfaces.
- Validate external input and external responses.
- Use structured schemas for LLM output the code consumes.
- Never expose secrets or sensitive data.
- Preserve the approved architecture.

## Test-First Rule

Write the test before the code where it pays most. Elsewhere, tests come with
the implementation.

**Test first (required):**

- **Bug fix.** First write a test that reproduces the reported bug and fails
  because of it. Then fix.
- **Deterministic logic.** Calculations (money, quantities, precision),
  parsing and validation, state transitions, permission and ownership checks,
  idempotency and retry rules, scheduling rules. Turn the acceptance criterion
  into a failing test, then implement.

**Tests with or after the implementation:**

- UI and visual layout: automated checks where practical, plus visual or
  browser verification.
- Throwaway spikes: no tests; a spike's code is not kept.
- External integrations whose behavior is learned by calling them: contract
  tests after the first real call; real evidence is still required.
- Configuration, glue, and scaffolding without logic: the command that proves
  it works.
- Pure refactoring: establish behavior coverage first. Record the same checks
  and their results before and after the change. Keep the tests unchanged
  during the refactor. Report any evidence gap explicitly.

**Rules:**

1. Run the new test and see it fail for the expected reason before writing
   the implementation. A test that already passes, or fails for another reason
   such as a compile error or a missing import, is not a failing test.
2. Make the smallest change that passes it, then refactor with tests green.
3. Never weaken, skip, or delete a failing test to get green. If the test is
   wrong, say so and change it in the open.
4. Record the evidence: test name, the one-line failure before, and the pass
   after. If an in-scope change was not done test-first, say why.

## Workflow

```text
Read project rules
→ Inspect existing code
→ State assumptions and the checks that prove success
→ Write the failing test (bug fix or deterministic logic) and see it fail
→ Implement the minimum change
→ Format and lint changed files
→ Run static checks
→ Run tests
→ Review the diff: every line traces to the task; nothing speculative
→ Review security and logging
→ Report results
```

## Review Checklist

### Simplicity and Scope

- Does every changed line trace to the task?
- Is anything speculative: unrequested options, single-use abstractions,
  handling for impossible states?
- Could the change be much smaller with the same behavior?
- Was existing code, the standard library, or an installed dependency used
  before writing new code? Is every new dependency justified?
- Is anything compact at the cost of clarity?
- Were unrelated code, names, and formatting left alone?
- Was only code orphaned by this change removed?

### Readability

- Is the code easy to understand?
- Are names precise and consistent with the project's vocabulary?
- Is the control flow simple?
- Does the code match the surrounding style and the project formatter?

### Comments

- Do comments explain why?
- Are public declarations documented?
- Are obvious comments removed?

### Robustness

- Are errors handled and wrapped with context?
- Are timeouts defined?
- Are retries limited to recoverable failures?
- Are edge cases tested?

### Performance

- Is concurrency bounded?
- Are N+1 queries avoided?
- Are batch operations used where appropriate?
- Is optimization supported by evidence?

### Security

- Are secrets excluded from logs and prompts?
- Is ownership enforced?
- Are external inputs validated?
- Are agent tools limited to the project's allowlist, where it has one?

### Testing

- Did each bug fix start with a test that reproduced the bug?
- Was deterministic logic written test-first, with the failing run recorded?
- Were any failing tests weakened, skipped, or deleted?
- Are core paths tested?
- Are failure paths tested?
- Are exact-arithmetic values (money, quantities) tested precisely?
- Does concurrent code pass the language's race checks (for example `go test -race`)?

## Architecture Drift

If implementation requires changing:

- Service boundaries
- Data model ownership
- Security boundaries
- External interfaces
- Read/write capability
- Agent permissions
- Deployment topology

stop implementation, update the technical solution, and request explicit approval before continuing.

## Completion Report

Always report:

- Files changed
- Assumptions made
- Important design choices, and any new dependency with its reason
- Tests and checks run
- Test-first evidence (failing before, passing after), or why it did not apply
- Results
- Issues noticed outside the task and left unchanged
- Known limitations
- Any deviation from the approved plan
