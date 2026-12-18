---
name: taotao-clarify
description: 在 tt:ard 中澄清需求，或单独澄清 Go 后端需求的调用方、幂等、一致性、灰度和验收条件。一次问一个关键问题，给出方案取舍。需求已清晰时跳过。撰写完整规格或质询已有方案不自动启用。
metadata:
  version: 2.0.1
  short-description: 需求澄清（brainstorming 适配层）
---

# taotao-clarify — 需求澄清（brainstorming 适配层）

回答"做什么、为什么"，不回答"怎么实现"。

## 内核：superpowers brainstorming

Read `${TAOTAO_VENDOR:-~/.taotao/vendor}/superpowers/skills/brainstorming/SKILL.md`，采用它的这些部分：

- 「What Do You Actually Know?」——先判断需求是否已经足够清楚，清楚就直说，不为走流程硬问；
- 「Look Before You Ask」——先读代码、PRD、已有文档，能自己查到的不问用户；
- 提问方法：一次一个问题、能给选项就给选项、先宽后窄、显式验证假设、早问成功标准；
- 「Lay out the approaches」——2–3 个方案，先给推荐和理由，诚实说明取舍，坚持 YAGNI。

**以下几处以 taotao-flow 为准，忽略 brainstorming 原文的对应要求**（它是为独立使用设计的，而这里只是 tt:ard 的一个环节）：

- 不写 `docs/superpowers/specs/` 设计文档，不提交 git；
- 不调用 writing-plans 或任何后续 skill，不进入实现；
- 不启动 visual companion / 浏览器；
- 结论按下方格式交回，由 tt:ard 写进 ARD 的「决策记录」。

vendor 缺失时，按上面列出的方法直接执行即可。

## Go 后端常需追问的点

挑相关的问，不要逐条念：

| 主题 | 例子 |
|---|---|
| 调用方 | 谁调？同步还是异步？QPS 多少？ |
| 一致性 | 失败回滚到什么程度？能接受最终一致吗？ |
| 并发 | 同一资源被并发操作时谁赢？ |
| 幂等 | 调用方会重试吗？用什么做幂等键？ |
| 数据 | 要新表/新字段吗？历史数据怎么处理？ |
| 依赖 | 下游挂了怎么办？ |
| 灰度 | 要开关或白名单吗？ |

被 tt:ard 调用时，从它给的「就绪清单缺失项」和 taotao-prd 的「原文未覆盖 / 存疑」清单开始问。

## 结论格式

```
✅ 澄清完成
- 要做：<1–2 句>
- 选定方案：<方案> —— <理由>
- 关键决策：<决策：原因>（逐条）
- 仍待定：<问题>（逐条，没有写"无"）
```

单独使用时交付决策和待定项即可。用户明确执行 `tt:ard` 后再进入流程，不另存访谈记录。
