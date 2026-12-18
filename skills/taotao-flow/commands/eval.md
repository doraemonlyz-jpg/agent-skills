# tt:eval — 本地效率评测报告

输入：`$ARGUMENTS` —— 需求名（只看一个）或为空（全部需求）。默认只读项目内记录，生成本地 HTML，不读取客户端会话。

回答"AI 在这个需求上到底帮了多少、卡在哪"：各阶段耗时、人工介入次数和类型、返工原因、CR 评分、Plan 完成度、归档自评。项目数据来自本仓库的 `eval-log.json`、`cr-status.json` 和 Plan，不上传。

## Step 1 — 生成

```bash
python3 "$FLOW_ROOT/scripts/eval-report.py" --root "$PROJECT_ROOT" [--feature <需求名>] [--with-tokens [codex|claude|both] | --no-tokens]
```

- 只有用户明确授权从本机会话统计 token 时才使用 `--with-tokens`。缺省来源为 Codex，按明确授权可选 `claude` 或 `both`。旧参数 `--no-tokens` 继续可用。不要自动调用额外的用量工具。
- Codex 从 `~/.codex/sessions` 识别项目目录，Claude Code 仅查 `~/.claude/projects` 下对应目录。只汇总该项目在需求起止时间内的增量，不导出会话内容。并行需求可能共享一个时间窗，结果是估计值，不能直接相加。

## Step 2 — 解读

把脚本打印的 Markdown 表展示给用户，然后用 3–5 句话指出最值得关注的点，例如：

- 哪个阶段耗时最长、介入最多（通常说明模板或输入不够好）；
- 返工原因的分布（prd_change 多 → 需求输入阶段要加强；cr_finding 多 → impl 阶段规范没生效）；
- CR 评分和 BLOCKER 来源（自审 / 独立评审 / 工具）；
- 自评的人工预估 vs AI 用时。

报告文件路径：`docs/eval/<日期>-report.html`。
