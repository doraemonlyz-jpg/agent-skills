# tt:cr — Code Review

| 触发 | 模式 | 行为 |
|---|---|---|
| `tt:cr` | `fast`（默认） | 工具扫描 + 六维基线，只报 BLOCKER |
| `tt:cr --full` | `full` | 影响面 + 工具扫描 + 六维全审 + 独立评审子 agent，报 BLOCKER/WARN/NIT |
| `tt:cr --key` | `key` | 影响面分级后只全审 🔴 高风险文件，其余列为「已跳过」 |
| `tt:cr --recheck` | `recheck` | 逐条核对旧问题，审查上轮以来的全部修复差异及新增风险 |
| `tt:cr --pr` | `pr` | 只审指定 PR 的版本和差异，单独报告 |

**先判权限和对象，再执行步骤。** CR 不授权改代码、改配置、提交、推送或发布评论。用户禁止提交仍可在允许范围内评审。

- **只读或预览优先**。只查看已有材料、文件和差异，本地范围含暂存、未暂存和未跟踪文件。按 Step 4 静态核实并在对话中报告。允许查看本地文件与无副作用的 Git 差异（`merge-base`、`diff`、`ls-files`、`show`）。设置 `GIT_OPTIONAL_LOCKS=0 GIT_NO_LAZY_FETCH=1`，查看差异加 `--no-ext-diff --no-textconv`。用户明令禁止命令时只看已提供材料。不执行扫描、测试和写操作，不联网、不派发任务、不写日志、快照或门禁。复审缺少可信差异时明示回退 `full` 静态审查，材料不足就列出缺口。只读不能放行。
- **PR、指定提交或限定文件**只取该对象及必要上下文。PR 固定仓库、PR 号和 base/head SHA，只在获准时读取远端资料。复审须有同一对象的上轮意见和版本差异，否则明示回退该范围的 `full`。按 Step 4 单独报告，不混入范围外的本地改动、扫描或快照，不写本地门禁。
- **禁止联网**时只运行能确保离线的检查，尤其注意依赖下载和漏洞库查询。其余标为「未执行」，不发起远端扫描。
- 以下流程仅用于允许执行检查和写记录的本地分支。

## Step 0 — 开场

暂记开始时间。通用 B 默认读取 `[taotao-review]`。缺失时用 `taotao-review/references/go-checklist.md` 或按正确性、健壮性、并发安全、安全、性能和可维护性自检，注明「降级模式」。

## Step 1 — 范围

```bash
# 优先本地主干（tt:impl 可能先把文档提交到本地主干再开分支），其次远端
BASE=$(git merge-base HEAD master 2>/dev/null || git merge-base HEAD main 2>/dev/null || git merge-base HEAD origin/master 2>/dev/null || git merge-base HEAD origin/main)
if [ -n "$BASE" ]; then
git diff --name-status "$BASE"...HEAD
fi
git diff --cached --name-status
git diff --name-status
git ls-files --others --exclude-standard
```

- 初审取上述四组并集，分别核对已提交、暂存、未暂存差异及未跟踪文件正文。主干不可用时注明基线缺失，检查本地三组，不宣称分支无改动或通过。
- 保留 `.go`、`go.mod/go.sum`、`*.sql`、契约文件（`*.proto` / `*.thrift` / `openapi*.yaml`）、配置；`_test.go` 单独分组；生成代码（`Code generated … DO NOT EDIT.`）跳过。
- 只有初审且确认范围完整、无改动时可结束。复审先读取 Step 6 对应需求的上轮 `cr-status.json`，保留全部 `issues`（含 WARN、NIT）和 `reviewSnapshot`。即使 BLOCKER 为零或修复撤销了全部分支改动也继续。
- 🛑 输出 BASE 和候选文件清单等确认，用户已说「范围已确认/直接审」可跳过。有需求目录时确认后按通用 E 补记 `eval-log.py start --stage cr`。

### Step 1.1 — 固定本轮范围

在仓库根执行。脚本用临时索引生成本地 Git 对象，包含未忽略的未跟踪文件，不改真实暂存区、不提交。快照与可选差异文件仅放本工作区私有的 `.taotao/reviews/` 下，随机命名（`.json` / `.diff`），不覆盖旧文件，不提交或上传材料。`NEW` 为本轮快照相对路径，`OLD` 仅取上轮记录关联的快照，不能按目录时间猜测。

```bash
python3 "$FLOW_ROOT/scripts/review-scope.py" snapshot --out "$NEW"
# 仅复审且上轮基线可信时执行。默认读标准输出，需要文件时追加 --out "$PATCH"
python3 "$FLOW_ROOT/scripts/review-scope.py" diff --base "$OLD" --end "$NEW"
```

- **确认等待期间的变化**也要覆盖。生成本轮快照后重新核对 Step 1 的四组差异及 BASE、HEAD，以本轮状态为准。发现范围漂移就重新确认，未核实新增文件前不能沿用旧清单。
- **可信基线**要求同一仓库、工作区、分支、需求和评审范围，上轮 `base` 仍适用，`headCommit` 与快照 HEAD 相符且在当前历史中，问题清单完整，已完成上轮审查。上轮因发现问题而 `fail` 可以复审。
- 基线缺失、损坏、错配、命令失败或应有改动却差异为空时，说明原因并**回退 `full`**，按 Step 1 四组重新审查，仍逐条核对能归属本任务的旧意见。不能只凭上轮 HEAD 或文件列表推算增量。完整范围或本轮快照无法核实时不放行。
- **复审范围**为旧问题和上轮到本轮的完整差异。逐层核对 HEAD、暂存区、工作区（含未跟踪），相同改动只计一次，相互抵消的版本分别审查。覆盖其他文件、新增、删除、改名、测试、配置和契约。差异为空仍核实旧问题，旧问题为空仍审差异。未变化的原任务代码仅作必要上下文。

## Step 2 — 影响面（full / key）

`taotao-impact`：gopls 引用计数 + 风险分级 🔴/🟡/🟢；涉及鉴权、资金、加解密、外部输入解析时，它会叠加 `tob:differential-review` 的爆炸半径与未覆盖测试分析。不可用时用 `packages.yaml` 反向依赖人工判断；再不行 key 降级为 full。

## Step 3 — 本地扫描（可执行的本地分支流程）

```bash
bash "$FLOW_ROOT/scripts/go-check.sh" "$PROJECT_ROOT" "$BASE"
```

报告本轮命令、覆盖包和结果摘要，隐去敏感信息。核对 `.taotao/last-check.json` 确为本轮结果，工作区扫描不证明暂存版本已验证。判定如下。

- `build` / `vet` 为 `fail`、`gosec` 为 `fail_high`、`govulncheck` 为 `fail_high` → 记为 BLOCKER（`source: tool`）；
- `golangci-lint` / `gosec` 为 `fail`、`test` 为 `fail` → 按问题是否由本次改动引入定级（通常 WARN）；
- 工具 `skipped` / `error` → 报告里写明「未执行：<工具>，原因」，不能当作通过。提交门禁会对此给出警告。

这一步的结果由脚本写盘，提交门禁直接读取，不依赖报告里的文字。

## Step 3.5 — TDD 证据核验（有需求目录时必做）

```bash
python3 "$FLOW_ROOT/scripts/tdd-evidence.py" check --feature <需求名> --json
```

逐任务读结果，在报告中单列一节「TDD 证据」，每个任务一行：

- 「TDD 已验证」：写出红灯/绿灯（或 baseline/after）的记录序号与时间；
- 「不适用」：写出 Plan 中给的原因；
- 「TDD 未验证」：列出任务编号和具体缺项（测试命令 / 预期失败原因 / 改动前失败结果 / 改动后通过结果，或脚本给出的无效原因）。实现后补的测试照列，并注明执行时间，但不改变结论。

判定规则：

- **全仓测试通过、CI 通过、本地扫描通过都不能替代这些记录**，不要因为这些而把任务改判为已验证；
- 「TDD 未验证」默认作为 WARN（`dim: TDD`，`source: tool`），结论最多为「有条件通过」，需要用户确认；`workflow.config.yaml` 中 `cr.tdd_gate: block` 时作为 BLOCKER；
- 证据文件哈希链损坏 → 全部任务按未验证处理，并在报告中写明；
- 没有需求目录（零散改动）时跳过本步，报告写「无 Plan，未做 TDD 证据核验」。

## Step 4 — 审查

交给 taotao-review，传入实际模式、BASE、范围和差异、旧问题、影响面、Design/Plan 路径及本轮已有验证结果。按六维审查，避免重复扫描。可执行的 full 模式再派一个**不继承当前会话上下文**的独立评审子 agent，使用 `superpowers:requesting-code-review` 模板。

接收意见按 `superpowers:receiving-code-review` 先读完再核实。逐条对照项目规则、真实调用、触发条件和测试，分清缺陷和建议方案。分歧给出反例，含糊处列出具体问题。未授权不改代码。

复审分三栏报告，合并重复问题时保留原编号对应关系。

1. **逐条处置**：原编号、原级别、已修复 / 仍存在 / 有据驳回 / 未核实、代码位置与证据或缺口。追踪迁移后的调用路径。未核实保留原级别，不凭口头保证、空差异或行号消失关闭问题。
2. **新增问题**：按完整修复差异检查新破坏，含跨文件调用、错误分支、并发、契约兼容和回归测试。按正常规则定级。
3. **范围外观察**：与修复无关且上轮已存在的偶然发现单列，不扩大本轮修复范围。项目硬规则、工具硬失败和 TDD 门禁仍生效。

仅在可执行的本地分支流程中运行 inputSlot 的 `cr.md`（如契约破坏性变更检测）和下列可选扫描。静态或限定范围审查在此报告后结束。

**可选：公司远端扫描（dlinter）**。full 模式下，如果本机装了 `dlinter` skill（`~/.agents/skills/dlinter` 或 `~/.claude/skills/dlinter`），问用户一次是否同时跑一次增量扫描。遵守 dlinter 自己的规则：创建扫描任务前必须获得确认、只支持增量、失败就如实报告、不伪造结果。结果并入报告（`source: dlinter`）。tt:impl 的连续执行中不调用它，因为它每次都要人工确认。

## Step 5 — 判定与确认

- 只关闭有证据的「已修复」和「有据驳回」。将其余旧项与新增问题去重后重新计数。仍存在或未核实的 BLOCKER、新 BLOCKER、硬失败、范围不完整或关键证据不足均为 `fail`，不能靠用户确认放行。
- 无阻塞但有 WARN 时列出风险，用户确认后才可 `conditional_pass`。fast 也遵守 Step 3.5。实质反馈按通用 D 只暂记类型，不保存对话。无须确认且无阻塞时才可 `pass`。
- 成功和失败都执行 Step 6。失败时列出修复建议或缺失材料，提示 `tt:cr --recheck`，不标记 CR 完成。

## Step 6 — 落盘 cr-status.json

落盘前（含等待确认后）再次核对分支、BASE、HEAD 和本轮范围。

```bash
python3 "$FLOW_ROOT/scripts/review-scope.py" diff --base "$NEW"
```

只有命令成功、输出为空且版本一致时，才将本轮快照关联到结果。发生漂移时重新确定范围、核实差异并重跑验证，不能沿用旧结论。无法完成核验时写 `fail`、`commitReady: false`，省略不可信的快照字段，下次按 `full` 处理。

结果完整后一次替换 `docs/features/active/<需求名>/cr-status.json`，无需求目录时用 `.taotao/cr-status.json`。保留上轮快照。未忽略 `.taotao/` 时提醒避免误提交，不擅改项目 `.gitignore`。

```json
{
  "timestamp": "YYYY-MM-DD HH:mm",
  "branch": "<git branch --show-current>",
  "mode": "recheck",
  "base": "<sha>",
  "headCommit": "<本轮快照 HEAD>",
  "dirty": false,
  "files": ["internal/order/service/cancel.go"],
  "reviewSnapshot": ".taotao/reviews/<本轮随机名>.json",
  "deltaFiles": ["internal/order/service/cancel.go"],
  "dispositions": [ { "id": "B1", "level": "BLOCKER", "desc": "吞掉写库错误", "status": "已修复", "evidence": "cancel.go:42 返回写库错误，TestCancelWriteError 本轮通过" } ],
  "blockerCount": 0, "warnCount": 1, "nitCount": 0,
  "score": 9.0,
  "result": "conditional_pass",
  "commitReady": true,
  "tools": { "gofmt": "pass", "build": "pass", "vet": "pass", "golangci-lint": "pass", "gosec": "pass", "govulncheck": "skipped", "test": "pass" },
  "tdd": { "gate": "warn", "verified": ["1", "2"], "not_applicable": [], "unverified": [ { "task": "3", "missing": ["改动前失败结果无效：测试在改动前就通过了，不是红灯"] } ] },
  "issues": [ { "id": "W2", "level": "WARN", "file": "Plan-order.md", "line": 42, "dim": "TDD", "desc": "Task 3 缺有效红灯", "source": "tool" } ]
}
```

- 兼容旧字段。`mode` 记录实际模式，回退填 `full` 并在报告中注明原因。`files` 为已审文件清单，`deltaFiles` 仅列本轮差异路径。`headCommit` 用快照 HEAD 的完整 SHA。
- `issues` 保留未关闭问题和稳定编号，旧条目无编号时按原顺序补号。`dispositions` 逐条保留上轮问题摘要、判定和证据，不记录对话或敏感值，已关闭项不重复计数。
- `score = max(1, 10 - BLOCKER×3 - WARN×1 - NIT×0.3)`。fast 模式 `warnCount = -1` 表示未统计，不能用负数加分。
- `result`：`pass` / `conditional_pass`（有 WARN 且用户已确认）/ `fail`，**一律小写**。
- `branch` 必填：提交门禁只认当前分支的结论，缺少 branch 的旧文件会被当作无效。
- `tools` 原样复制本轮 `.taotao/last-check.json` 的 `results`。没有本轮结果时标明未执行，不沿用旧数据。
- `tdd` 来自 Step 3.5 的 `tdd-evidence.py check --json`；无需求目录时写 `null`。
- `fail` 一律 `commitReady: false`。结论写入失败时明确报告，不能宣称已过门禁。

## Step 7 — 结论与记录

```
✅ 通过 [模式] — 评分 X · TDD 证据 a/b 已验证
⚠️ 有条件通过 — N 个 WARN 已知晓 · TDD 未验证：Task 3（缺改动前失败结果）
```

key 模式追加「N 个非高风险文件已跳过，需要完整审查执行 tt:cr --full」。复审说明上轮覆盖范围和本轮增量，不把局部核实描述为整分支全审。
仅在有需求目录且通过或确认有条件通过后，按通用 D 补记反馈类型，执行 `eval-log.py confirm --stage cr --extra '{"bugs_found": B+W, "score": X}'` 并在 progress.md 记 CR ✅。

## 提交门禁与分支收尾

用户说「提交 / push / 合代码 / 上线 / 提 PR」时，Read `$FLOW_ROOT/hooks/before_commit.md` 并执行，通过后再做 git 操作。Claude Code 下 PreToolUse hook 会在 `git push` 前强制跑同一套检查。
