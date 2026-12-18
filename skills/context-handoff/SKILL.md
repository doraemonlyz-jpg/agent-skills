---
name: context-handoff
description: Prepare an accurate handoff when the user wants to move work to another session or teammate (交接、换对话、整理续聊提示词). Answer context-limit questions directly. A long session or compaction alone never triggers a handoff.
metadata:
  version: 1.2.0
  short-description: Carry verified decisions, evidence and next steps into a new session
---

# Context Handoff

## When to hand off

Prepare the requested transfer. For questions about context limits, explain
what this client actually exposes. Never infer that a date change, task count,
usage percentage or compaction requires ending the session. Continue active
work unless the user wants to pause or an actual blocker prevents progress.

A summary can miss details. Check consequential state against available
evidence such as the current revision, working tree, artifacts or test results.
Use prior measurements in `codex-compaction-verification.md` only as historical
observations from one setup. Never assume a fixed threshold or lost history.

## Prepare the handoff

Default to a self-contained message in the conversation. Save a file only
when requested or required by the project's handoff convention. Use the
agreed location, avoid overwriting existing work and keep private notes out
of version control. Check that a private file is ignored before writing it
inside a repository. Do not change ignore rules or publish the handoff on
your own.

### Must include

1. **Goal and done list.** State what the user wants and list completed items
   with the relevant artifact or revision, verification result and limits.
2. **Do-not-touch list.** Files and modules that are finished, approved, or
   deliberately left alone. Without this the next session edits settled work.
3. **Settled decisions, with the reason.** The reason matters more than the
   decision — without it the next session relitigates or silently reverses it.
4. **Open next steps**, in order, with the first one concrete enough to start.
5. **Blockers**, including anything waiting on the user.
6. **Needed resources.** Include only references the recipient can access.
   Mention a specific tool or workflow when the next action depends on it.
7. **Credentials seen in this session**, described but never reproduced. If a
   secret was pasted into the conversation, say so, say it must be rotated, and
   do not copy any part of it into the file.

### Must NOT include

- Code the next session can read for itself
- File contents or directory listings
- Narrative of how the work went
- Anything you did not verify — mark uncertain items as uncertain

Keep it under 150 lines. A handoff long enough to bloat the next session
defeats its own purpose.

### Verify and transfer

Check that the next reader can continue without repeating completed work.
Distinguish proposed, authorized, attempted and verified actions. Remove
sensitive details unnecessary for the intended recipient.

If the user requested a new session and the client supports it, transfer only
the approved context and confirm where it went. Otherwise return a ready-to-use
handoff and state any transfer limitation. A request for a summary alone
does not authorize opening another session, sending messages or ending work.
