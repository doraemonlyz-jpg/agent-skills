# interview-me

## 2.0.1 — 2026-12-18

- Treat slash-containing requirements and API routes as prose unless the user supplies a file path.
- Keep read-only interviews and verification in memory. Require explicit permission to persist state or a cache. Never create Git commits during verification.
- Compare against the last verified clean commit and include local changes. Rebuild incomplete or stale caches and use the spec baseline for rename evidence.

## 2.0.0 — 2026-12-18

- Support Codex and Claude Code through one entry point. The client now controls tool permissions. Claude Code users may see new permission prompts.
- Allow chat questions, local HTML previews and disclosed self-review when client tools are unavailable. Require approval before publishing.
- Report incomplete verification when independent inventory is unavailable. Defer legacy state migration until after the report. The upstream revision remains in `.upstream`.

## 1.0.0 — 2026-12-18

- Track the vendored interview workflow with a local metadata version. The upstream revision remains in `.upstream`.
