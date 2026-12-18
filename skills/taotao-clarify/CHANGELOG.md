# Changelog — taotao-clarify

版本号只在 `SKILL.md` 的 `metadata.version` 里。

---

## 2.0.1 — 2026-12-18 — 限定需求澄清范围

单独使用时只澄清 Go 后端需求，不启动完整研发流程。

## 2.0.0 — 2026-11-09 — 第三方适配层

改为调用锁定版本的第三方 skill（见 skills/taotao-flow/THIRD_PARTY.md），保留 Go 专属规则与 vendor 缺失时的兜底内容。
