# taotao-flow

涛涛的 Go 后端 AI 研发工具链，Claude Code 和 Codex 通用。本目录是编排 skill，配套的 10 个 `taotao-*` 子 skill 在同级目录。

**taotao-flow**：把一次需求从 PRD 推到上线的流水线。设计吸收自 SkillsHub 的 `soda-ai-workflow`，它依赖的 11 个公司内部 skill 全部换成了开源方案（superpowers、samber/cc-skills-golang、gopls MCP、Humanizer-zh、Trail of Bits 等），按锁定版本拉取。

```
PRD ─▶ tt:ard ─▶ tt:design ─▶ tt:plan ─▶ tt:test ─▶ tt:impl ─▶ tt:cr ─▶ 推送 ─▶ tt:archive ─▶ tt:eval
(Notion/   澄清+影响域  契约+设计    superpowers   TDD 用例   子agent逐任务  六维+独立   提交门禁   知识刷新    效率报告
 文件/URL)  after_ard   after_design  格式计划               +每任务评审    评审+工具   (hook强制)  经验沉淀
```

## 安装

**仅使用 Codex** 时，在仓库根目录执行 `python3 scripts/install_codex.py --with-deps`，装齐清单中的 Codex 技能并恢复 4 个锁定依赖。详见[换机与更新说明](../../docs/codex-skills-guide.zh-CN.md#安装范围与核对)。以下是多客户端安装方式，两种方式选其一。

### 多客户端安装

```bash
git clone https://github.com/doraemonlyz-jpg/agent-skills.git ~/Projects/agent-skills && cd ~/Projects/agent-skills
setup/install-taotao.sh              # taotao-* 软链接 + 拉取第三方到 ~/.taotao/vendor + 生成 /tt:* 命令
setup/install-taotao.sh --setup-mcp  # 可选：注册 gopls MCP 与 Notion MCP
```

然后在 Claude Code 里执行一次：

```
/plugin install gopls-lsp@claude-plugins-official
/plugin install code-review@claude-plugins-official     # 可选
```

| 参数 | 作用 |
|---|---|
| `--setup-mcp` | 为 Claude Code / Codex 注册 `gopls mcp` 与 Notion MCP |
| `--codex-legacy` | 额外链接到 `~/.codex/skills`（老版本 Codex） |
| `--no-fetch` | 不联网拉第三方；内网可 `TAOTAO_GIT_MIRROR=<镜像前缀>` 或 `skills/taotao-flow/scripts/fetch-deps.sh --from <已下载目录>` |
| `--uninstall` | 卸载链接和命令文件 |

本机工具：`gopls`（必需）、`golangci-lint`、`gosec`、`govulncheck`、`mockery`、`prism`、`ccusage`（可选，缺了会降级）。`setup/install-taotao.sh` 最后会列出缺哪些和安装命令。

## 用法

```
tt:init                      # 每个项目一次，生成项目骨架、配置、规则块并安装 Git 推送门禁
tt:map                       # 知识索引
tt:ard <Notion 链接 | 文件路径 | URL | 需求描述>
tt:design → tt:plan → tt:test → tt:impl → tt:cr
tt:submit --preview          # 本地预览，不提交、不推送
tt:submit 仅本地提交 src/foo.go 的本次修复，不推送
tt:archive <需求名> → tt:eval
```

[tt:submit](commands/submit.md) 是可选步骤。需要推送或提 PR 时明确指定动作和目标，按原有提交门禁执行。

流程只由显式命令启动。讲解、引用示例和通用方案讨论不启动流程。只读审查不生成门禁结果。两边都可以直接输入 `tt:ard`。Claude Code 也支持 `/tt:ard`。已安装兼容提示词的 Codex 环境可用 `/prompts:tt-ard`。

在 Codex 里输入 `tt:init`，默认调用 `scripts/init-project.sh "$PROJECT_ROOT" --codex`。规则块只写入 `AGENTS.md`，保留已有的 Claude 配置，也不会新建 `CLAUDE.md` 或 `.claude/settings.json`。直接运行脚本且不带 `--codex` 时，仍按双端模式初始化。

两种模式默认都在 Git 仓库安装原生 pre-push 门禁，遇到已有的第三方钩子会保留并提示手动接入。显式传入 `--no-hooks` 可跳过所有钩子的安装和更新，包括 Git pre-push。该选项可与 `--codex` 同用。

| 命令 | 说明 |
|---|---|
| `tt:init [--no-hooks]` | 检测项目类型（HTTP / RPC），创建项目骨架，按宿主配置规则与钩子，支持重复初始化 |
| `tt:map [--update]` | `go list` 生成包依赖、hubs、路由候选；gopls MCP 校正 |
| `tt:ard` | PRD 输入 → 就绪清单 → 影响域 → 澄清（brainstorming）→ 出稿确认 → 落盘 |
| `tt:design` | 技术设计；契约切片产出 OpenAPI/proto diff；接口四要素硬门禁 |
| `tt:plan` | superpowers writing-plans 格式（`### Task N`、Interfaces、Global Constraints、Review Focus） |
| `tt:test` | 测试方案，用例对应到测试函数名 |
| `tt:impl [--from N] [--inline]` | superpowers SDD：每任务一个新子 agent 实现 + 评审 + 终审；无子 agent 时内联 |
| `tt:cr [--full\|--key\|--recheck\|--pr]` | vet/lint/gosec/govulncheck + samber 规范六维审 + 独立评审子 agent |
| `tt:submit [--preview]` | 默认只读预览。按明确授权限定文件范围，分别处理提交、推送和创建或更新 PR |
| `tt:fix` | systematic-debugging：根因确认后才修，先写复现测试 |
| `tt:mock` | 手写 fake / mockery / gomock / httptest / Prism |
| `tt:sync` | 需求变更：契约→代码→文档联动，记录返工原因 |
| `tt:archive` | 归档、知识增量刷新、tech.yaml 对账、经验沉淀、归档自评 |
| `tt:exp` | 单独沉淀一条经验（有来源、可复用、可操作三条全过才写） |
| `tt:eval` | 本地 HTML 效率报告，默认不读取会话。仅明确授权时用 `--with-tokens` 统计 Codex 用量，可选择 `claude` 或 `both` |

## soda 依赖 → 开源替代

| soda 依赖 | 替代 | taotao 适配层 |
|---|---|---|
| code-map | `go list` 索引 + gopls MCP + 官方 gopls-lsp 插件 | tt:map / taotao-impact |
| brainstorming | superpowers `brainstorming` | taotao-clarify |
| code-reviewer | Go 检查表 + superpowers `requesting-code-review` 独立评审 + samber 规范 + 工具扫描（+ 官方 `code-review` 插件） | taotao-review |
| test-driven-development | superpowers `test-driven-development` + samber `golang-testing` | taotao-tdd |
| Humanizer-zh | op7418/Humanizer-zh | taotao-humanize |
| vue-standards-detector | Go 版检测器：go.mod → samber 规范按阶段加载 | taotao-go-standards |
| cooper | Notion MCP / 本地文件 / URL / 粘贴 | taotao-prd |
| bug-analyse | superpowers `systematic-debugging` + samber `golang-troubleshooting` | taotao-debug |
| mock-api | mockery / gomock / httptest / Prism | taotao-mock |
| eval-logger | `eval-log.py` + 可选会话用量统计 | tt:eval |
| code-impact-analysis | gopls `go_symbol_references` + Trail of Bits `differential-review` | taotao-impact |
| dlinter | 本地：golangci-lint + gosec（高危硬失败）+ govulncheck（命中硬失败），结果写 `.taotao/last-check.json` 由门禁读取；公司规则仍可在 `tt:cr --full` 里可选调用 dlinter | go-check.sh / taotao-review |
| great-ui-plus（跨阶段切片） | 后端版：契约优先 | taotao-contract |

superpowers **不全局暴露**：它的 `using-superpowers` / `brainstorming` 会自动接管所有开发任务，和 tt 流程抢主导权，所以只由适配层按路径读取，并在各适配层中写明覆盖了它的哪些步骤（保存位置、交接、分支收尾时机）。上面的多客户端安装器还可全局暴露 samber 的 Go 规范。仅用 Codex 安装器时，这 4 份第三方资料均由当前技能按需读取。

## 任务评审与复审

- `tt:impl` 在实施、每项任务和每轮修复开始前保留独立基线。即使不允许提交，也能按文件核对 HEAD、暂存区、工作区和未跟踪文件。评审时不改变真实暂存区。
- `tt:cr --recheck` 逐项判断原意见是否成立、是否已修复，并检查本轮修复引入的新问题。缺少可信基线时回到完整审查。指定 PR 或只读评审不会写本地快照和放行记录。
- `scripts/review-scope.py` 在 `.taotao/reviews/` 留下工作区专用的快照记录和可选差异。Git 会将未忽略的本地改动存为未提交对象。差异可能含内部源码，不对外传输。对象被回收、分支切换或工作区移动后，重新建立基线。
- `tt:fix` 对确认独立的多个故障可并行取证。共享依赖、可能同源或相互影响时串行排查。修改和验证仍由主会话统一安排。

## 目录结构

```
skills/taotao-flow/        编排：SKILL.md · commands/ · hooks/ · claude-hooks/ · git-hooks/ · templates/ · scripts/
  deps.lock.json           第三方 skill 锁定清单（仓库 + commit）、插件、MCP、工具
  scripts/fetch-deps.sh    按锁定版本拉取（支持镜像与离线目录）；bump-deps.sh 升级锁定版本
  tests/test_workflow.sh   自测（覆盖双端与 Codex 初始化、门禁各绕过/漏判场景）
skills/taotao-prd/  taotao-clarify/  taotao-go-standards/  taotao-review/  taotao-tdd/
skills/taotao-debug/  taotao-impact/  taotao-mock/  taotao-humanize/  taotao-contract/
setup/install-taotao.sh    安装 / 卸载（只处理 taotao-*）
evals/taotao-flow/cases/   行为评测用例
```

## 配置与扩展

项目根的 `workflow.config.yaml`：每个阶段的 `input`（挂 skill，可写 `samber:golang-grpc` 这类第三方引用或你自己的 skill）、`output`（换模板）、`impl.mode`（subagent / inline）、`inputSlot`（跨阶段切片）。新增项目类型改 `project-types.yaml`，团队专属检查放项目 `docs/hooks/<同名>.md` 覆盖内置钩子。

## 维护

```bash
skills/taotao-flow/scripts/bump-deps.sh     # 看上游有什么变化，更新锁定版本
skills/taotao-flow/scripts/fetch-deps.sh    # 拉到新版本
skills/taotao-flow/tests/test_workflow.sh   # 自测（需要 go、git、python3）
```

第三方许可证见 [THIRD_PARTY.md](THIRD_PARTY.md)。

## 与本仓库其他 skill 的关系

`technical-solution-workflow → delivery-plan-bootstrap → gated-delivery-workflow` 是另一条通用流水线；taotao-flow 是面向 Go 后端、命令驱动的版本。同一个需求只走其中一条。`coding-standards` 可以挂到 tt:impl / tt:cr 的 `input` 里叠加使用，配置示例见 `templates/workflow.config.yaml`。
