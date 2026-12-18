---
name: project-interview-prep
description: Turn a codebase, project folder, or the user's own recollection into interview-ready notes. Make sure to use this skill whenever the user wants to summarize a project for interviews, produce STAR stories, explain architecture and technology choices, identify pitfalls/tradeoffs, create resume bullets, prep answers to "tell me about a project you built," or generate interview notes — whether or not they have the code on hand. Do NOT use it for ordinary coding, debugging, code review, or "explain this function" requests that aren't aimed at interview preparation.
---

# Project Interview Prep

## Goal

Produce interview-ready notes that help the user explain a project out loud under questioning. Prefer concrete, defensible facts over generic architecture language, and clearly label anything that is assumed, missing, or unverifiable. The user should be able to say every sentence to an interviewer without getting caught out on a follow-up.

## First: pick the evidence mode

Before doing anything else, determine which situation you're in. This decides the whole workflow.

- **Mode A — Code available.** A repo, project folder, or files are accessible. Read them and ground every claim in code. This is the strongest mode.
- **Mode B — No code, recollection only.** The user is describing a project from memory (code lost, proprietary, or just not uploaded). You cannot verify anything, so your job shifts to *interviewing the user*, organizing their answers, and flagging which claims they'll need to defend. Never fabricate code details to fill gaps.
- **Mode C — Mixed.** Partial code plus recollection. Ground what you can; treat the rest as Mode B and label it.

State which mode you're in at the top of your reasoning, then follow the matching path below.

## Workflow — Mode A (code available)

1. Read local context first.
   - Inspect `README`, `docs`, package manifests, IDL files, entrypoints, generated-code headers, and top-level directories.
   - Use `rg --files`, `rg`, `sed`, `nl`, and targeted reads.
   - If the repo is large, start from startup/entrypoints and dispatch layers, then follow one or two representative read/write paths.

2. Classify the project precisely.
   - Say whether it is a service, SDK, generated client, library, config repo, frontend app, data pipeline, job, or mixed repo.
   - Do not overclaim ownership or production behavior when the code only shows stubs, schemas, generated files, or partial modules.

3. Extract the interview core.
   - What problem does it solve? Who are the callers/users?
   - What are the core interfaces or workflows?
   - What data structures, protocols, storage layers, queues, caches, models, or external systems matter?
   - What is generated/framework code versus business logic?

4. Produce the interview sections (see Markdown Shape).

5. Add the practice-ready variants (30-second, 2-minute, follow-ups, resume bullets, do-not-overclaim).

## Workflow — Mode B (no code, recollection only)

You can't read evidence, so you generate it by interviewing. Don't dump all questions at once — ask in small batches, then draft.

1. Establish the skeleton with a few targeted questions:
   - What did the project do, and what problem did it solve for whom?
   - What were you personally responsible for vs. the team?
   - What was the tech stack and why those choices (or were they inherited)?
   - What was hard about it? What broke, or what would you redo?
   - Any numbers you actually remember (scale, latency, users, cost, time saved)? If unsure, say so — we will not invent them.

2. Draft the notes from their answers, then explicitly mark:
   - **Defensible** — things the user clearly knows and can elaborate on.
   - **Needs the user to confirm** — claims that sound good but the user was hazy on; flag these as "be ready to back this up or drop it."

3. Apply the same evidence discipline as Mode A: no invented metrics, and engineering-outcome framing when numbers are absent (see Evidence Rules).

If the user gives thin answers, prompt once more on the weak spots rather than padding with generic filler.

## Evidence Rules

- In Mode A, cite or reference concrete files/functions/types in the notes when helpful.
- Never invent QPS, latency, cost savings, ranking quality, user impact, or production outcomes — in any mode.
- Separate "verified from this repo" from "stated by the user / needs production confirmation."
- For generated code, emphasize contract, integration surface, compatibility, and usage patterns rather than pretending the generated file contains business logic.

### When there are no metrics (this is common — handle it well)

Most real projects don't come with clean numbers, and **STAR's Result does not require a metric.** When you have no defensible number, write the Result as a concrete engineering outcome instead. Good substitutes:

- Unified N previously separate interfaces / call paths into one.
- Eliminated a class of duplicate glue code or boilerplate.
- Made the system compatible across versions / clients / environments.
- Reduced the steps or hand-offs needed to ship a change.
- Clarified an operational boundary (who owns what, what fails where).
- Unblocked a downstream team or workflow.

Phrase these as facts the user can defend, e.g. "consolidated three service-specific clients into one generated SDK, removing the per-service glue each team had been maintaining." Only attach a number when the user is sure of it.

## Output: artifact vs. repo file

Decide where the notes go, and don't do both unless asked:

- **Default → a standalone Markdown artifact** the user can read, copy, and rehearse from. This is right for almost all interview prep, especially Mode B.
- **Write into the repo** (default path `docs/interview_star_project.md`, or an obvious existing docs location) **only when** the user is working inside a repo and asks for the notes to live with the code. If unsure, produce the artifact and offer to drop a copy into the repo.

## Scale to the project

The full ten-section shape fits a substantial project. For a small or short-lived project, collapse or drop sections rather than padding — a tidy 4–5 section set the user can actually memorize beats ten thin ones. Always keep: the one-sentence answer, the STAR story, and the do-not-overclaim list.

## Recommended Markdown Shape

Use this structure unless the user requests something else, scaling per above:

```markdown
# <Project> Interview Notes

## 0. Project One-Liner
## 1. What This Project Does
## 2. One-Sentence Interview Answer        ("I built/maintained X, using Y, to solve Z.")
## 3. Architecture And Technical Choices   (why the design fits the problem, not just what tools)
## 4. STAR Story                           (Situation, Task, Action, Result — Result per the no-metrics rule)
## 5. Pitfalls, Tradeoffs, And Redo        (concrete risks, gotchas, compatibility, testing gaps, what changes next)
## 6. Interview Follow-Ups                 (likely questions + concise answers)
## 7. 30-Second Version
## 8. 2-Minute Version
## 9. Resume Bullets
## 10. Do Not Overclaim                    (claims to soften, drop, or confirm before saying out loud)
```

## Style

- Write in Chinese by default for this user's project interview notes and generated Markdown documents, unless the user explicitly asks for English or another language.
- If the user writes the request in Chinese, all generated notes, section headings, STAR stories, resume bullets, and practice scripts should be Chinese while preserving exact code identifiers in their original spelling.
- Keep it concrete and reusable for speaking practice — these are lines the user will say aloud.
- Use exact code terms for key functions, types, RPC methods, routes, topics, or tables.
- Layer each answer: short answer first, then architecture rationale, then caveats.
