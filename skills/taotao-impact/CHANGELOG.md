# Changelog — taotao-impact

版本号只在 `SKILL.md` 的 `metadata.version` 里。

---

## 2.0.1 — 2026-12-18 — 补齐本地改动范围

默认覆盖已提交、已暂存、未暂存和未跟踪改动，支持只读回退。

## 2.0.0 — 2026-11-09 — 第三方适配层

改为调用锁定版本的第三方 skill（见 skills/taotao-flow/THIRD_PARTY.md），保留 Go 专属规则与 vendor 缺失时的兜底内容。
