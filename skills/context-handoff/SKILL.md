---
name: context-handoff
description: Prepare or carry out a requested transfer to a new session or teammate (交接、换对话、整理续聊提示词). Explain context limits when asked. Long conversations, date changes and compaction alone do not initiate a transfer.
metadata:
  version: 1.3.0
  short-description: 交接进度、证据与环境，核实新会话是否已接手
---

# Hand off work that can actually resume

Match the user's requested outcome. A summary or continuation prompt stays in chat. A new session requires a request to create or transfer. Sending to a person, publishing files, or expanding access needs its own authority. For a context-limit question alone, describe only the indicators this client exposes. The measurements in `codex-compaction-verification.md` are historical, not a threshold.

## Prepare a compact brief

Write in the recipient's language. Include only what affects the next decision, normally well under 150 lines.

- **Goal and boundaries.** State the next deliverable, settled choices and reasons, what must remain unchanged, and what actions are already authorized. A plan, a permission, an attempt and an observed result are different.
- **As of.** Even in a short technical brief, date volatile facts. Use the available date, time and zone without guessing precision. Anchor relative dates to the original message when known. Check consequential state against accessible evidence. For code, distinguish checkout, branch, revision, uncommitted files, remote and PR state. For documents identify the authoritative revision and sections still in review. Mark stale claims with their source and time. Tell the recipient which volatile facts to recheck before acting.
- **Evidence and next action.** Link the minimum useful artifacts instead of copying chat, file trees or code. Note tests run, limitations, open decisions and blockers. Give the first concrete step, then remaining work in order. Name a relevant available capability when it would help and say what it contributes. Never require a guessed skill or plugin.
- **Environment.** Identify where the work resides and what the recipient needs to read, write or run. A local path, unstaged edit or locally installed tool need not exist in the cloud. Prefer an accessible revision, attachment or permitted patch. Do not upload private data, commit local work or change permissions to make a handoff convenient. Omit credentials and private context. If a secret was exposed, flag rotation without reproducing it.

When the user requests a file, respect the destination and keep private notes out of version control. Check ignore rules before saving private notes in a repository. Do not change ignore rules silently.

## Transfer and verify

1. For an authorized transfer, choose the project and execution environment for the next step. Check available capabilities before creation when possible. If the target is unknown, ask the receiving session to verify the actual host, resource visibility and access needed first, without probe writes. Continue useful work that does not require unavailable access.
2. Prefer a fresh conversation when the aim is a smaller context. Transfer only this brief, with an explicit start instruction if work should begin. If the create call times out, check for a matching new session and first message before retrying. Do not create duplicates or close the source.
3. Report the destination and the strongest evidence observed. A link proves creation, the first message proves delivery, a running status or relevant response shows a start. None proves access to local files or completion. Mark anything unconfirmed. If creation or delivery fails, give a ready-to-use prompt and explain the specific gap.

For a prompt-only request, stop after the brief. Do not send it, start another task or wait for a recipient.
