# tt:impl — 子 agent 逐任务实现

输入：`$ARGUMENTS` —— 需求名或 Plan 路径（为空读最近的 Plan）；`--from <N>` 从 Task N 起；`--inline` 强制内联执行。

执行引擎是 `superpowers:subagent-driven-development`（SDD）：每个任务派一个全新上下文的实现子 agent，做完由评审子 agent 检查「是否符合规格 + 代码质量」，全部完成后做一次整分支终审。taotao-flow 负责它的输入（Plan、规格、Go 规范）、停止条件和收尾。

> **优先级**：`docs/rules/` > Design > Plan > 任何 skill 的建议。冲突以 rules 为准并记录。

## Step 0 — 开工前门禁

1. Read `$FLOW_ROOT/hooks/before_code.md` 并执行，硬阻断就停。
2. 通用 A（stage = impl）。

## Step 1 — 组装输入

1. **项目规约**：Read `docs/rules/code.md`、`tech-selection.md`、`forbidden.md`。缺失 → 软警告并在报告里标注；任一文件「（填写）」占位 ≥ 3 处 → ⚠️ 提示规约未生效，用户回复「继续」才往下走。
2. **Go 规范**：通用 B，默认 `[taotao-go-standards]`——它运行 `detect.py` 得到本项目 impl 阶段该读的 samber skill 路径清单 `$GO_SKILLS`（如 code-style、error-handling、context、concurrency，再加 grpc/database/testify 等按依赖命中的）。
3. **切片**：只读预览 inputSlot 的 `impl.md`，列出需要生成的内容。执行留到任务确认之后。
4. **规格与计划**：Plan = `Plan-$FEATURE.md`；Spec = 同目录 `Design-$FEATURE.md`（ARD 作为补充规格）。

## Step 2 — 🛑 任务清单确认（唯一一次）

```
即将执行 N 个任务（模式：subagent / inline）：
Task 1: …   Task 2: …（依赖 Task 1）
已完成跳过 M 个（Plan 中已全部勾选 / --from）
工作区：<分支 / worktree>
确认后连续执行，只在停止条件出现时暂停。
```

确认后，按通用 E 的计时规则补记开始时间和介入类型。工作区：在 master/main 上不开工。没有功能分支时按 `superpowers:using-git-worktrees` 新建 worktree 或分支（问用户选哪种）。

## Step 3 — 选择执行方式

核对选中的工作区包含起始提交及已确认的计划。若工作区基线分叉，先确认基线。**在通用 C 及首次改动之前**按下文记录本次实施起点，然后在已确认的功能分支或 worktree 中执行通用 C（含契约生成和一致性核对）。

- `commands.impl.mode` 为 `subagent`（默认）且当前环境有派发子 agent 的工具 → Read `superpowers:subagent-driven-development` 并执行；
- 用户传 `--inline`、配置为 `inline`、或没有子 agent 工具（部分 Codex 环境）→ Read `superpowers:executing-plans` 并执行；
- vendor 缺失 → 按下方「内置兜底」逐任务执行。

## Step 4 — 执行时 taotao-flow 的覆盖规则

沿用 SDD / executing-plans 的任务拆分和独立评审。按绝对路径调用 `$VENDOR/superpowers/skills/subagent-driven-development/scripts/` 下的 `sdd-workspace` 和 `task-brief`。**所有模式均用下列流程替代上游只看提交的 review-package**，包括上游提示词里的复审和终审。

### 评审材料

在项目根目录执行。每次用全新的编号，把路径记入执行留痕。以下命令按阶段分别运行，示例中的 `$ID` 为本轮唯一标识。

```bash
SCOPE="$FLOW_ROOT/scripts/review-scope.py"
R=.taotao/reviews
python3 "$SCOPE" snapshot --out "$R/$ID-before.json"
# 完成当前任务或本轮修复后
python3 "$SCOPE" snapshot --out "$R/$ID-after.json"
python3 "$SCOPE" diff --base "$R/$ID-before.json" --end "$R/$ID-after.json" --out "$R/$ID.diff"
```

1. 整次实施和每个任务各留起点。每次任务完成，把对应差异、任务规格和测试证据交给评审者。差异按 HEAD、暂存区、工作区（含未跟踪文件）分别列出。相同改动只计一次，彼此抵消的版本分别审。已有改动未变化的部分不归入本任务，重叠编辑需核对归属。
2. 每轮修复以上次实际审过的终点为起点，逐条核对旧问题及修复新增的破坏。终审从本次实施起点到最终状态，包含通用 C。断点继续时沿用原起点，不能用恢复时的当前状态替代。此前已提交的分支改动仍由 `tt:cr` 按明确范围核查。
3. 评审结束运行 `python3 "$SCOPE" diff --base "$R/$ID-after.json"`，有输出则重新评审增量。快照缺失、冲突、命令失败或应有改动却差异为空，标记未验证，按可确认的完整范围重审。无法确定范围时暂停，禁止凭空差异放行或为生成材料擅自提交。评审材料仅留本机，勿上传。

### 执行限制

**停止条件**：SDD 原有的四种（不可逆操作、安全敏感操作、需要先问的外部副作用、计划坏到无路可走），再加两种：
- 任务方案命中 `forbidden.md` → 🚫 停下，输出「禁止条目 / 当前方案 / 建议」，等指示；
- 需要 `tech-selection.md` 之外的新依赖 → 停下问，确认后才 `go get`。

其余歧义按 SDD 的「Rulings, not stalls」自行裁决，写入 ledger，同时追加到 Plan 末尾「执行留痕」。

**给实现子 agent 的派发内容**额外加入（文件路径交付，不粘贴全文）：
- `docs/rules/code.md`、`forbidden.md` 的路径——"写代码前先读，冲突以它们为准"；
- `$GO_SKILLS` 中与本任务相关的 2–4 个 samber skill 路径（并发任务给 concurrency，DB 任务给 database……）；
- Go 红线：`if err != nil` 全覆盖并 `%w` 包装；外部调用带 context 超时；goroutine 有退出条件；不顺手重构无关代码；本次产生的孤儿代码清掉；
- 验证要求：任务的验证命令 + `gofmt -l` 无输出 + `go vet <包>` 通过 + `go test <包> -race`。

**测试证据（每个任务必做）**：派发内容里写明本任务的 `**TDD:**` 类型和 `$FLOW_ROOT/commands/_tdd-evidence.md` 路径，要求实现子 agent 用 `$FLOW_ROOT/scripts/tdd-evidence.py` 记录：

- `bugfix` / `behavior`：先写测试、**不改实现**，跑 `red`（`--cmd` 用 `-run` 限定目标测试，`--expect` 写具体失败信息）；脚本判定红灯无效时，先修测试或环境，不能跳过；实现后跑 `green`；
- `refactor`：改动前 `baseline`，改动后 `after`；
- 入口、集成、并发测试如果只能在实现后写，用 `verify --label 入口|集成|并发` 记录——它会注明实现后执行，不算红灯；
- 子 agent 的完成报告里附上每条证据记录的序号与结论（脚本输出的 `✓ Task N red #k`）。

脚本退出码非 0 不等于停下：红灯无效时修正测试后重跑即可；只有确认测试本身写不出有效红灯（例如行为已存在），才在执行留痕里记一条 Ruling 并改用 verify，tt:cr 会把该任务标为「TDD 未验证」。

**给评审子 agent 的 Global Constraints**：从 Plan 的 Global Constraints 原样复制，并附上 `$SKILLS_DIR/taotao-review/references/go-checklist.md` 路径作为 Go 质量检查依据。

**提交**：仅当用户已授权提交时，子 agent 才能在功能分支/worktree 上逐任务提交（Claude Code 的提交门禁 hook 对功能分支 commit 只检查敏感信息）。推送和合并要等 tt:cr。

**评审时核对证据**：任务评审（spec + quality）时先跑 `tdd-evidence.py check --feature $FEATURE`，该任务为「TDD 未验证」就把缺项作为评审意见退回实现子 agent 补齐；确实无法补（测试只能在实现后写）的，保留 verify 记录并在执行留痕写明原因。

**进度**：每个任务评审通过后，仅把 Plan 中实际执行的步骤勾为 `- [x]`，未获授权的提交单独注明已跳过，并更新 progress.md 的「当前卡点」。

**收尾**：SDD 终审通过后，**不要**执行它最后的 `finishing-a-development-branch`——分支收尾放在 tt:cr 通过之后（见 `hooks/before_commit.md`）。

## Step 5 — 代码后置扫描与验证

禁止联网时仅运行能确保离线的检查。无法保证离线的依赖下载、漏洞库查询或整套扫描标为未执行，不以历史结果代替，不宣称全部通过。用户限制优先于下述步骤。

1. **必须运行**扫描脚本（不能只读文档代替）：`bash "$FLOW_ROOT/scripts/go-check.sh" "$PROJECT_ROOT"`，结果自动写入 `.taotao/last-check.json`，提交门禁会读取。然后按 `$FLOW_ROOT/hooks/after_code.md` 处理结果：硬失败（build/vet、gosec 高危、govulncheck 命中）修复后重跑，直到通过；工具被跳过的，在收尾报告里写明。
   在 progress.md「当前卡点」下记一行：`- [x] go-check.sh <日期> <结果摘要>`，便于事后核对这一步确实执行过。
2. 收尾前再次核对终审快照。扫描后如有修复或其他代码改动，回 Step 4 按上次审过的终点复审本轮差异，重新验证并检查漂移。未解决的问题或覆盖缺口如实报告，禁止跳过复审直接收尾。
3. 按 `superpowers:verification-before-completion`：报告里每一个"通过"都要附上刚刚跑过的命令和输出摘要。

## Step 6 — 收尾

1. progress.md：Code ✅。
2. `eval-log.py confirm --stage impl --skills <…> --extra '{"tasks": N, "rulings": R, "fix_rounds": F}'`。
3. 输出：

```
✅ 实施完成「<需求名>」（subagent / inline）
任务：N 个完成 · 评审修复 F 轮 · 裁决 R 条（见 Plan 执行留痕）
TDD 证据：已验证 a · 不适用 b · 未验证 c（tdd-evidence.py check 输出附后）
改动：新增 a 个文件 / 修改 b 个文件 · 提交 c 个
规约：加载状态 … / forbidden 0 触发 / 新依赖 … / code.md 偏离 …
验证：gofmt ✓ vet ✓ build ✓ lint ✓ test -race ✓（附命令）
下一步：tt:cr
```

## 内置兜底（vendor 缺失时）

逐任务：Plan 中标记进行中 → 合规预检（FORBIDDEN / 新依赖）→ 改文件前先 Read → 按 `_tdd-evidence.md` 记录 red/baseline → 实现 → 记录 green/after → 跑任务验证命令 → 按 Step 4 核对快照差异、规格与质量，标明是否独立评审 → 勾选完成 → 输出 `✓ Task N → 改动: …`。同一时刻只做一个任务；有前置未完成不跳；阻塞就停下说明。
