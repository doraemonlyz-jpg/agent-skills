# Changelog — context-handoff

版本号只在 `SKILL.md` 的 `metadata.version` 里，git tag 形如
`context-handoff/vX.Y.Z`。1.0.0 与 1.1.0 的记录见对应 tag 与提交信息。

---

## 1.3.0 — 2026-12-20

按目标裁剪交接稿，区分本地、远端及未提交状态。检查目标环境，分别确认创建、送达和启动，超时先查重。

## 1.2.0 — 2026-12-18

- 按交接意图生成可继续工作的摘要，默认在对话中交付。移除按日期、轮数和上下文比例强制中断的规则。

## 1.1.1 — 2026-09-19 — 禁令改正面表述

来源 `mattpocock/skills` @3cca18b 的 `writing-for-agents`：禁止式引导会把被禁行
为拉进上下文、反而更可得；能正面说的就正面说，并点名替代动作。

- Stage 0「Do not negotiate with the threshold」→「Hand off at the threshold,
  especially when almost done」。论据一字未改，但落点从"别做什么"换成"此刻该做
  什么"，并指向代价最高的那个状态。
- Stage 2「Do not paste the old conversation」→「Give the new session
  `HANDOFF.md` and nothing else」。替代动作原本是隐含的，现在写出来了。

`<HARD-RULE>` 的禁令保留：它是硬闸门，且紧跟的一句已经给出正面目标，符合
writing-for-agents 对 hard guardrail 的例外条件。

**Stage 1 一字未动。** SKILL.md 的 Status 一节写明"Matt 的 16 行版只在一个场景
上打平，更多场景跑完前不要瘦身"，本次遵守该约束——包括没有去动 Stage 1 里的
「Must NOT include」清单：那是一份可核对的排除清单，不是行为引导。

尚未重跑 handoff 质量对照（n=3）。改动只涉及 Stage 0 与 Stage 2 的措辞，
不触及 Stage 1 的七个必含项。

SKILL.md 161 → 163 行。
