# tt:fix — 系统化排查修复

输入：`$ARGUMENTS`（必填）—— 报错现象、复现路径、日志/trace、或性能劣化表现。为空就先问，不要猜。

## Step 0 — 开场

通用 B 默认加载 `taotao-debug`，按 `superpowers:systematic-debugging` 的根因调查、模式分析、假设验证、实施四阶段推进，Go 专项诊断参考 `samber:golang-troubleshooting`。

用户要求只读或预览时，只分析已有错误、日志和源码，Step 1 输出报告即结束，不写计时、快照或其他文件，不执行测试、采样和服务操作。有对应需求目录且允许写记录时才运行 `eval-log.py start --stage fix`。

## Step 1 — 定位调用链

多个故障按 `taotao-debug` 的分组规则先查共同依赖。仅独立问题可按 `superpowers:dispatching-parallel-agents` 并行只读诊断。共享状态、疑似同源、范围或证据冲突、无法隔离派发时由主 agent 串行排查。

查询优先级（有结果就停）：

1. gopls MCP：`go_search` 找入口，`go_symbol_references` 反查调用方；或知识索引 `api.yaml` → `packages.yaml`；
2. 指定目录 grep（禁止全仓盲扫）；
3. 逐层读源码确认。

主 agent 汇总并复核每条因果链和 `file:line` 证据，区分已证实根因和待验证假设。🛑 只修用户已确认的根因，由主 agent 逐项串行执行 Step 2–3。

## Step 2 — 修复（TDD）

1. 先写一个复现问题的失败测试（`taotao-tdd` 的 RED），确认失败原因就是报告的现象；实在无法自动化的写清手工复现步骤；
2. 最小改动修到 GREEN：只改根因涉及的代码，外部调用补齐超时与错误处理，清理本次产生的孤儿代码；
3. 连续 3 次修复失败 → 停下来，按 systematic-debugging 的要求质疑架构假设，和用户讨论，不要继续试。

## Step 3 — 验证

`gofmt -l`、`go vet ./<相关包>/...`、`go test ./<相关包>/... -race -count=1`；性能问题附修复前后对比（benchmark 或 pprof）。按 `superpowers:verification-before-completion`，结论必须附命令输出。

## Step 4 — 收尾

```
✅ 已修复：<根因一句话>
改动：<文件列表>
验证：<测试名 / 命令与结果>
```

多处修复后再验证受影响包的组合行为，列出仍未证实或未获授权的事项。修复改变了接口行为或需求理解的，提醒走 `tt:sync` 同步文档。值得记录的坑提醒 `tt:exp`。已记录开始时间且允许写记录时运行 `eval-log.py confirm --stage fix`。
