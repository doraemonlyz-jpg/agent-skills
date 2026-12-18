---
name: taotao-review
description: 在 tt:cr、tt:impl 或明确的 Go 代码评审中审查 diff 或 PR、核实评审意见、复审修复及其引入的新问题。单独评审默认静态只读。发布就绪判断、通用文档、设计、非 Go 代码评审不触发。
metadata:
  version: 2.3.0
  short-description: Go 六维审查、评审意见核实与增量复审
---

# taotao-review — Go 六维代码审查

找出有触发条件和证据的缺陷，说明影响与修复建议。评审和收到修改建议都不授权改代码、改配置、提交、合并或发布评论。风格问题交给 gofmt 和 golangci-lint。

`$VENDOR` = `${TAOTAO_VENDOR:-~/.taotao/vendor}`。

## Step 1 — 范围与模式

**只读优先于模式。** 静态只读时只看已有材料、源码和差异，不执行脚本、扫描、测试或联网操作，不派发可执行任务，不写快照、日志或门禁。允许查看本地文件与无副作用的 Git 差异（`merge-base`、`diff`、`ls-files`、`show`）。设置 `GIT_OPTIONAL_LOCKS=0 GIT_NO_LAZY_FETCH=1`，查看差异加 `--no-ext-diff --no-textconv`。用户明令禁止命令时只看已提供材料。缺少材料时列出缺口，结论限于已读范围。

1. 只问某条评审意见是否成立时，直接按下节核实。调用方提供了范围、模式、Design 和差异时沿用，遵守用户限定。
2. 指定提交或 PR 只看对应版本的差异、源码和证据，不能混入本地工作区。指定文件或目录时只补读必要的调用上下文。
3. 本地分支范围取主干分叉点至 HEAD、暂存、未暂存和未跟踪四组并集，未跟踪文件读正文。审增删改行、重命名及必要上下文，新文件整文件审。跳过生成代码、vendor、`*.pb.go`，涉及契约时核对源文件和生成物一致性。
4. 无明确对象时询问范围。复审有旧意见时即使差异为空也要逐条核实。

| 模式 | 做法 | 上限 |
|---|---|---|
| fast | 工具扫描 + 六维基线，只报 BLOCKER | — |
| key | 🔴 文件全审，其余只看 BLOCKER，调用方明确跳过的文件标明未审 | 每文件 WARN ≤ 5 |
| full | 全部文件全审 + 独立评审子 agent | 每文件 NIT ≤ 3 |
| recheck | 逐条核实上轮意见，按 R1–R6 审完整修复差异 | 旧意见不截断 |

## 核实评审意见与复审

接收用户、工具或独立评审意见时采用 `superpowers:receiving-code-review` 的核实方法。缺少依赖时直接按下列步骤做。

1. 先读完全部意见，逐条写明预期行为、触发条件和影响。遇到歧义或与已确认决策冲突时，指出需澄清的具体分歧，先核对不受影响的项。
2. 对照项目规则、Design、真实调用方、版本兼容性和测试验证。分开判断缺陷是否成立、建议方案能否解决。方案有副作用时说明反例和替代做法，保留仍成立的缺陷。新证据推翻原判断就更正。
3. 每条按原编号给出「已修复 / 仍存在 / 有据驳回 / 未核实」及依据（文件:行、反例、测试结果或缺少的证据）。意见成立且尚未修复时标「仍存在」，给出影响和最小修复建议。不能凭口头认可或文件移走判为已修复。未核实项保持原级别，不能静默关闭。
4. 只有另获修复授权后才由实现方处理，先澄清相互依赖的意见，优先处理阻塞项，逐项修改、验证并检查回归。评审方只核实和报告。

复审先核对每个旧问题的触发路径，再检查**上轮受审状态到当前状态**的完整差异，包括其他文件、新文件、删除、改名、测试和契约。检查修复是否引入新破坏，单列新增问题。未变化的无关代码只作上下文，偶然发现单列「范围外观察」。缺少可信基线时明示原因并回退 `full`，仍遵守原范围和只读限制。范围或证据不足时不报通过。

## Step 2 — 工具扫描

单独使用时默认静态只读。仅对本地范围且用户明确要求运行检查并允许写入时执行下方脚本。由 tt:cr 调用且已有本轮结果时直接读取，不重复执行。历史扫描不能充当本轮证据。

```bash
bash <taotao-flow 目录>/scripts/go-check.sh "$PROJECT_ROOT" <BASE>
```

它会依次跑 gofmt / build / vet / golangci-lint / gosec（高危单独判定）/ govulncheck / `go test -race`，结果写入 `.taotao/last-check.json`。lint 告警解读见 `samber:golang-lint`，gosec 与 govulncheck 结果解读见 `samber:golang-security`。

核实工具报告的触发路径，补查工具覆盖不到的风险。`skipped` / `error` 在报告中写明「未执行」，不能算通过。

## Step 2.5 — TDD 证据

有需求目录时，读已有的 `tdd-evidence.py check --json` 结果（tt:cr 已运行则直接用）。R6 可维护性维度的「测试缺失」以它为准：逐任务列出「TDD 已验证 / 不适用 / TDD 未验证 + 缺项」。不要因为全仓测试通过就认定任务已按 TDD 完成。

## Step 3 — 加载规范

1. 只读审查时直接查看项目 go.mod 与现有规范。允许执行检测时，运行 `python3 "$SKILLS_DIR/taotao-go-standards/detect.py" "$PROJECT_ROOT" --stage cr` 并读取已有的 samber 规范。
2. Read `references/go-checklist.md`（本 skill 内置的逐维检查点与默认级别）；
3. 项目有 `docs/rules/forbidden.md` / `code.md` 时一并读：命中 forbidden 直接定 BLOCKER，并引用条目。

## Step 4 — 六维自审

每个维度都要有结论，未检查的维度写明原因。

| 维度 | 关注 |
|---|---|
| R1 正确性 | 逻辑与需求一致（对照 Design）、边界值、nil、错误分支、状态机越权转换 |
| R2 健壮性 | 错误包装与返回、context 超时、重试与降级、资源释放 |
| R3 并发安全 | data race、goroutine 泄漏、锁、map 并发写、循环变量捕获（看 Go 版本） |
| R4 安全 | SQL/命令注入、鉴权越权、凭证、敏感日志、路径穿越、SSRF |
| R5 性能 | N+1、循环内 I/O、无界内存、缺索引 |
| R6 可维护性 | 分层越界、职责混杂、重复代码、测试缺失 |

## Step 5 — 独立评审（full 模式）

可执行的 full 模式下派一个**不继承当前会话上下文**的评审子 agent。只授权审查指定材料，不授权修改和发布。静态只读时跳过。

1. 按 `$VENDOR/superpowers/skills/requesting-code-review/SKILL.md` 的做法：取 BASE/HEAD SHA，用同目录 `code-reviewer.md` 模板组装派发内容；
2. 模板中 `[DESCRIPTION]` 填本次改动摘要，`[PLAN_OR_REQUIREMENTS]` 填 Design / Plan 路径，`[BASE_SHA]`/`[HEAD_SHA]` 填范围（有未提交改动时直接提供各类差异与未跟踪文件路径）；额外附上 `references/go-checklist.md` 和 Step 3 加载的 samber skill 路径，要求它按 R1–R6 输出并标注级别；
3. 它的 Critical/Important/Minor 分别映射为 BLOCKER/WARN/NIT；
4. 按「核实评审意见与复审」核实后再合并。同一位置同一问题去重，标注 `source: self / independent / tool`。定级有分歧时说明证据，风险未排除前保留较高级别。

没有子 agent 工具时跳过本步，报告注明"未做独立评审"。已有 GitHub PR 且装了官方 `code-review` 插件时，可以建议用户再跑一次 `/code-review` 做 PR 级多 agent 评审。

## Step 6 — 分级

| 级别 | 定义 | 例子 |
|---|---|---|
| **BLOCKER** | 上线大概率出故障、数据错误或安全事故 | SQL 拼接、data race、吞写库错误、无超时调下游、越权 |
| **WARN** | 特定条件下出问题，或明显降低可维护性 | 缺重试降级、错误丢上下文、N+1、缺关键单测 |
| **NIT** | 不影响正确性的改进 | 命名、注释、小重构 |

写清触发条件，区分已证实的缺陷和待核实风险。不得因缺少验证而降级旧问题或覆盖工具硬失败。

## Step 7 — 输出

```
## CR 报告（<模式>）
范围：N 个文件（BASE <sha>）· 评分 X.X / 10 · 结论：通过 / 有条件通过 / 不通过
工具（.taotao/last-check.json）：build ✓ · vet ✓ · golangci-lint ✗ · gosec ✓ · govulncheck 未执行（漏洞库不可达）· test -race ✓
独立评审：已做（发现 k 条，其中 j 条自审未发现）/ 未做

| 维度 | 状态 | B / W / N |
|---|---|---|

### BLOCKER
[BLOCKER][R3][self+independent] internal/order/svc.go:88 — 并发写 map `cache`，并发取消会 panic
→ 修复：
​```go
s.mu.Lock(); s.cache[id] = st; s.mu.Unlock()
​```
### WARN …
### NIT …
```

- 评分 `max(1, 10 - BLOCKER×3 - WARN×1 - NIT×0.3)`；
- 每条 BLOCKER/WARN 带 `文件:行` 和可执行修复（代码片段优先）；
- 接收意见或复审时分列「逐条处置与证据 / 新增问题 / 范围外观察」，同时注明未验证项。静态只读结论注明「仅静态审查，不能作为提交门禁」。
- 被 tt:cr 调用时，交回未关闭问题 `{level, file, line, dim, desc, source}`、逐条处置及本轮工具结果，由调用方按权限处理记录。
