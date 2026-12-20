# Changelog — taotao-flow

版本号只在 `SKILL.md` 的 `metadata.version` 里。

---

## 2.6.0 — 2026-12-20 — 按范围提交

- 新增可选的 `tt:submit` 命令，默认只读。检查混合改动与无关暂存，按授权分别处理本地提交、推送和 PR。推送沿用项目门禁，复用已有 PR 及其评审状态。

## 2.5.1 — 2026-12-18 — 工作区快照准确性

- 评审和 TDD 取证从暂存树重建临时索引，保存在 Git 元数据目录，防止把临时索引本身计入变更。避免文件大小和时间戳相同时漏掉工作区新内容。稀疏检出时停止取证，避免将未检出的文件误判为删除。

## 2.5.0 — 2026-12-18 — 评审范围与依赖恢复

- 按任务、修复轮次和整次实施分别核对提交、暂存区、工作区及新增文件，保留原索引。支持不提交代码完成评审。
- 复审核实旧问题和修复产生的完整增量，保留证据和处置结果。门禁核对与本轮评审关联的快照。
- 对独立故障并行取证，统一归纳后再修复。更新 Superpowers 至 v7.1.0，由现有命令按需引用。

## 2.4.0 — 2026-12-18 — 限定命令入口，保护评审和会话记录

明确只读和写入边界。评审范围覆盖暂存、工作区和未跟踪文件。文档获准保存后才记阶段日志，默认不保存问答正文。tt:eval 默认不读取会话，按需开启后限定项目并统计时间窗内的事件增量。

## 2.3.0 — 2026-12-18 — Codex 初始化保留 Git 推送门禁

- 在 Codex 中执行 `tt:init` 默认传入 `--codex`。规则块只写入 `AGENTS.md`，不创建或改动 `CLAUDE.md` 和 `.claude/settings.json`。
- 默认保留 Git pre-push 门禁，已有第三方钩子不会被覆盖。可以同时传入 `--no-hooks` 跳过所有钩子的安装和更新。脚本原有双端默认行为保持不变。
- 新增四项隔离回归测试，覆盖参数组合、门禁安装、重复初始化和已有配置保护。

## 2.2.0 — 2026-11-10 — 逐任务测试证据

- 新增 `scripts/tdd-evidence.py`：实际运行 `go test` 后按任务记录证据到 `tdd-evidence.jsonl`（追加写、哈希链）。
  - bugfix / behavior：`red`（改动前失败，失败原因须匹配 `--expect`；环境故障、改动前已通过、无关断言或 panic、未用 `-run` 限定一律判无效）→ `green`（重跑同一命令通过，且代码确有变化）。
  - refactor：`baseline` → `after`（改动前后同一组行为测试都通过）。
  - 实现后补的入口 / 集成 / 并发测试用 `verify` 记录，标明实现后执行与时间，不算红灯。
  - `check` 按 Plan 中每个任务的 `**TDD:**` 类型逐任务核验，输出「TDD 已验证 / 不适用 / TDD 未验证 + 缺项」。
- tt:plan：每个任务声明 `**TDD:**` 类型；Plan 模板的 TDD 步骤改为调用脚本。
- tt:impl：派发给实现子 agent 时要求记录证据，任务评审时先核对证据。
- tt:cr：新增 Step 3.5 逐任务核验，报告单列「TDD 证据」；全仓测试通过不能替代；默认作为 WARN，`cr.tdd_gate: block` 时作为 BLOCKER；cr-status.json 增加 `tdd` 字段。
- 协议文档 `commands/_tdd-evidence.md`；自测增加 24 项（三个验收任务、编译型红灯、各类无效红灯、证据被篡改）。

## 2.1.0 — 2026-11-10 — 提交门禁 6 个 P0 与本地扫描链路

依据独立评测报告修复：
- commit-gate：首次推送扫描已提交内容；扫描未暂存的已跟踪改动；只认当前分支（branch 字段）且 headCommit 可达的 CR 结论；结论文件损坏、result 非法、commitReady=false、脚本异常一律拦截（失败即拦截）；新增 Bearer token、DSN 内网 IP 识别。
- pre-bash hook：按 shell 词法识别 git push/commit/merge 与 gh pr create/merge（含 bash -c、绝对路径、git -c/-C）；命令前缀 TAOTAO_GATE=off 生效并写审计日志；警告改为 permissionDecision=ask；功能分支 merge 主干放行。
- 新增 git 原生 pre-push hook（tt:init 安装），Codex / IDE / 终端推送同样受门禁。
- go-check.sh：gosec 高危、govulncheck 命中判硬失败，结果写 .taotao/last-check.json 由门禁读取；tt:cr / tt:impl 中改为必须执行的脚本步骤。
- 重复 tt:init 不再追加 hook。

## 2.0.0 — 2026-11-09 — 开源工具链替换 soda 内部依赖

- 第三方 skill（superpowers、samber/cc-skills-golang、Humanizer-zh、Trail of Bits）按 deps.lock.json 锁定版本拉取到 ~/.taotao/vendor。
- tt:impl 改用 superpowers subagent-driven-development；Plan 模板改为 writing-plans 格式。
- 新增 tt:mock、tt:eval、Claude Code hooks、项目类型注册表、inputSlot 跨阶段切片。

## 1.0.0 — 2026-11-09 — 首版

借鉴来源（吸收设计，未复制原文）：SkillsHub soda-ai-workflow 的命令驱动、钩子门禁、配置化、分层上下文与产物契约。
