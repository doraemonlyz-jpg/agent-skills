# Changelog — taotao-debug

版本号只在 `SKILL.md` 的 `metadata.version` 里。

---

## 2.0.1 — 2026-12-18 — 限定 Go 排查范围

明确只读诊断边界，避免泛化排查触发服务操作。

## 2.0.0 — 2026-11-09 — 第三方适配层

改为调用锁定版本的第三方 skill（见 skills/taotao-flow/THIRD_PARTY.md），保留 Go 专属规则与 vendor 缺失时的兜底内容。
