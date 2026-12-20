# Agent Skills Collection

Reusable engineering skills and explicitly separated project-specific skills.

[中文使用手册 · 42 个技能的用途、触发方式和示例](docs/codex-skills-guide.zh-CN.md)

## 换机一键安装 42 个 Codex 技能

准备好 Git 和 Python 3.11 或更高版本。已有最新仓库时，在仓库根目录只运行最后一行。

```bash
git clone https://github.com/doraemonlyz-jpg/agent-skills.git
cd agent-skills
python3 scripts/install_codex.py --with-deps
```

该命令联网获取 [4 个固定版本的研发依赖](skills/taotao-flow/deps.lock.json)，保存到 `~/.taotao/vendor/` 供现有技能按需读取，不额外增加全局入口。只装 42 个技能时去掉 `--with-deps`，克隆后可以离线运行。新机器会在 `~/.codex/skills/` 安装 11 个通用技能、5 个产品工程技能、9 个 AI 工程技能、11 个 `taotao-*` 技能和 [6 个完整快照](bundled/README.md)。安装状态记录在 `~/.local/share/agent-skills/`。安装器不写入 `~/.agents/`、`~/.claude/` 或 `config.toml`，不安装其余 14 个旧入口。

- **预览**　加 `--dry-run` 只看计划。用 `--home <dir>` 指定测试用的用户主目录。
- **升级**　在仓库根目录运行 `SKILLCTL_MANAGED_UPDATE=1 git pull --ff-only` 跳过旧版自动同步，再运行 `python3 scripts/install_codex.py --with-deps`。仅复用清单中原本位于 `~/.agents/skills/` 的 5 项相同副本。发现其他同名副本、链接冲突或本地修改时会在安装前停止。详见[升级与冲突处理](docs/codex-skills-guide.zh-CN.md#安装范围与核对)。
- **运行依赖**　Archify 需要 Node.js 18 或更高版本，浏览器检查另需 Chrome。Go、扫描工具、MCP 和项目 Git 钩子按需单独配置。已有 4 份本地 Git 仓库时，可用 `--with-deps --deps-from /path/to/vendor` 离线恢复。

## Product Engineering

[产品工程上手指南与试点示例](docs/product-engineering.zh-CN.md) · [5 个入口的触发方式](docs/codex-skills-guide.zh-CN.md#产品工程) · [产品工程行为测评](evals/pm/README.md)

只有一个想法时，用 `$pm-discovery` 开始访谈。有了材料，按需选用证据整理、优先级判断、流程设计和业务指标评估。可用 Python 标准库离线比较两组汇总数据的人工耗时、成本和分级风险。

## AI Engineering

[AI 工程上手指南与离线示例](docs/ai-engineering.zh-CN.md) · [8 个开发与评测入口](docs/codex-skills-guide.zh-CN.md#ai-工程)

在 Codex 对话里用 `$ai-agent-design` 设计智能体，或用 `$ai-agent-review` 审查已有调用链。评测脚本可用 Python 标准库离线比较分类结果和检索证据。没有新增线上服务、后台任务或 API 密钥要求。

## 论文预研与汇报设计

[使用示例](docs/codex-skills-guide.zh-CN.md#论文预研与汇报设计) · [跨场景回归用例](evals/workflows/README.md)

- `$ai-research` 检索和精读论文，核查开源条件、工程可行性及对照实验设计。可选脚本支持 arXiv 查询及离线 Atom 解析。
- `$presentation-report-styles` 设计汇报叙事、风格和逐页讲稿，支持只改版式时对比两份 PPTX。实际制图与渲染使用当前环境的演示工具。
- `$taotao-humanize` 润色已有中英文材料。`$context-handoff` 交接时区分本地、云端和未提交变更。`$taotao-flow tt:submit --preview` 只预览 Git 交付范围。

## Codex personal profile

The [Codex review](docs/codex-skill-review.md) explains the responsibilities and
migration choices for the original 41 personal entries. The current profile adds nine AI engineering skills, five product engineering skills and one presentation workflow, for 42 active entries and 14 retired entries. The optional
[codex-profile.json](codex-profile.json) records source paths, fingerprints
and replacements. To check this profile
with Python 3.11 or newer, run `python3 scripts/codex_profile.py`. To print
its machine-specific Codex exclusions, add `--show-exclusions`. Both commands
are read-only. The profile does not change shared skills, other clients or
the standard install defaults.

## Reusable Skills

- `project-engineering-standards-bootstrap`: generates project-specific `AGENTS.md`, architecture, coding, security, and testing standards.
- `technical-solution-workflow`: handles open engineering decisions and required design reviews. The design workflow keeps its approval gate. Routine fixes with settled behavior follow the project’s normal process.
- `coding-standards`: enforces coding quality, security, testing, and verification during implementation.
- `delivery-plan-bootstrap`: breaks software work into tasks in chat or turns an approved solution into phases, milestones, work packages, and the `.agents/delivery-workflow.json` adapter; records milestone authorization and replans after `ARCH_REVIEW`. Leaves repositories with their own delivery conventions in their format.
- `gated-delivery-workflow`: executes repository-approved work packages through adapter-defined gates, verification, and handoff.
- `context-handoff`: prepares a handoff on request and checks the current state against the available evidence. A date change or context compression alone does not stop work.
- `citrix-vdi-ops` (Claude only): drives a Citrix virtual desktop (window `开发桌面系统`) from macOS — window capture, Vision OCR transcription, key/click injection with focus guards, address-bar navigation recipes, login-state probes, and event-only background watchers.
- `word-report-styles` formats Word documents in either of two layouts and confirms the choice when the request leaves it open.
- `first-principles-analysis`: strips system names to state the business as a decision problem, finds the few structural problems behind the symptoms, and derives the technical approach as separations, records and loops — with every claim evidence-graded and earlier proposals set aside until the end.

Reusable skills live under `skills/`. The manifest lists target support and dependencies.

## taotao-flow toolchain (Go backend)

A command-driven pipeline for Go services — `tt:ard → tt:design → tt:plan → tt:test → tt:impl → tt:cr → push → tt:archive → tt:eval` —
with confirm-before-write stages, hard/soft gates, a commit gate enforced by Claude Code hooks and a git pre-push hook,
and local lint/security scanning (golangci-lint, gosec, govulncheck). Its design follows the internal soda-ai-workflow;
the internal dependencies are replaced by pinned open-source skills (superpowers, samber/cc-skills-golang, Humanizer-zh,
Trail of Bits), fetched into `~/.taotao/vendor` rather than vendored here.

- `taotao-flow`: the orchestrator (commands, gates, templates, scripts, `deps.lock.json`). See `skills/taotao-flow/README.md`.
- `taotao-prd`, `taotao-clarify`, `taotao-go-standards`, `taotao-review`, `taotao-tdd`, `taotao-debug`, `taotao-impact`,
  `taotao-mock`, `taotao-humanize`, `taotao-contract`: stage adapters it loads.

The Codex installer above includes all 11 `taotao-*` skills. Use `--with-deps` for the pinned sources. The separate
multi-client installer `setup/install-taotao.sh` links them, writes Claude and
shared directories, fetches pinned dependencies and generates commands for
Claude Code and Codex. These skills are excluded from `skills-manifest.json`.
Choose either this pipeline or the delivery chain below per feature. Both can use `coding-standards`.

## Vendored Skills

Each vendored skill records its source repository and commit in `.upstream`.
Each local adaptation has its own version, changelog and upstream license.

- [grill-me](skills/grill-me/SKILL.md) combines Matt Pocock's
  [grill-me and grilling](https://github.com/mattpocock/skills/tree/61703f8f71d668e40369940cc95e0d758d02e67b/skills/productivity)
  into a single, read-only interview. Try `$grill-me Challenge my design for offline sync`.
- [interview-me](skills/interview-me/SKILL.md) adapts
  [Sorbh/interview-me](https://github.com/Sorbh/interview-me) for Codex and Claude Code.
  Use `$interview-me` for a detailed specification or
  `$interview-me --verify spec-sync.md` to compare a spec with the code.
  Version 2 removes tool pre-approval. Clients may prompt for permission.

## Project-specific Skills

- `mystockagent-delivery-workflow`: applies the gated delivery workflow to the MyStockAgent V3.2 stages, evidence, security, and financial rules.

Project-specific skills live under `project-skills/`. They depend on files and
contracts owned by their named project and are not standalone generic skills.

## Recommended Usage

Use the skills in this order for a new project:

```text
project-engineering-standards-bootstrap
→ (interview-me) → technical-solution-workflow
→ delivery-plan-bootstrap
→ gated-delivery-workflow + coding-standards
```

After each milestone, authorize the next one with `delivery-plan-bootstrap`.
On `ARCH_REVIEW`, revise the solution with `technical-solution-workflow`, then
replan with `delivery-plan-bootstrap`. Use `context-handoff` when you want a new session to take over.

For MyStockAgent, install
`project-skills/mystockagent-delivery-workflow` into the project's
`.agents/skills/` directory. It composes `gated-delivery-workflow` with the
project-owned adapter and V3.2 documents.

## Skill Lifecycle

Use `scripts/skillctl.py` for manifest-based installs into Codex and Claude Code.
It reads the working tree and uses only the Python standard library. Choose one
manager per destination. The separate `setup/release.py` sync can overwrite
managed copies without consulting their install state.

Check manifest coverage, metadata and version entries in user skill changelogs.

```bash
python3 scripts/skillctl.py verify
python3 tests/test_inventory.py
```

For just the 25 Codex user skills in the manifest, use
`python3 scripts/skillctl.py install --target codex` and check them with
`python3 scripts/skillctl.py status --target codex`. Skip this step if you
used `install_codex.py` for all 42. In Codex, `$taotao-flow tt:init` uses the `--codex` option
to keep the Git pre-push check and skip Claude files.

Inspect local installations and optionally compare the Git remote.

```bash
python3 scripts/skillctl.py status
python3 scripts/skillctl.py status --remote
```

Install compatible user-scoped skills into both agents. Stable copies are the
default. Use the second command for development symlinks.

```bash
python3 scripts/skillctl.py install --target all
python3 scripts/skillctl.py install --target all --mode dev
```

Updates are preview-only unless explicitly applied. The apply path requires a
clean tracked working tree and checks selected skill directories for local-only
files, including ignored files. It skips Python caches and .DS_Store, validates
the candidate revision, and permits only a fast-forward merge. A managed update skips the release hook's duplicate sync.
Pass `--mode dev` to keep development links during an update.

```bash
python3 scripts/skillctl.py update
python3 scripts/skillctl.py update --apply --target all
```

Restore a stable copy of one tagged skill. The checkout and installed
dependencies stay unchanged. A later update can replace the restored version.

```bash
python3 scripts/skillctl.py rollback context-handoff 1.1.0 --target all
```

The manager refuses to overwrite unmanaged or locally modified destinations
unless `--force` is supplied. Replacement snapshots and install state live in
`~/.local/share/agent-skills/`. Project-scoped skills are excluded from default
user installs. See `docs/technical-solution-skill-lifecycle-v1.md` for the
compatibility matrix, failure behavior, release process, and rollback design.

## Evals

`evals/` holds the behavioural test suite for `technical-solution-workflow`:
30 cases across triggering accuracy, gate compliance, and adversarial
gate-bypass attempts, plus the pre-refactor baseline for A/B comparison.
See `evals/README.md`.

## Setup

`setup/` 里是两个 Agent 的 statusline 配置，用来显示上下文用量、判断何时该开新会话。
`setup/install.sh` 一键装 Claude Code 与 Codex 两侧，详见 `setup/README.md`。

## Release

`setup/release.py` 从最后一次提交的 `skills/` 读取全部技能，包含 `taotao-*`，排除 `project-skills/`。
发布前先核对清单、技能版本和对应的更新记录，再运行各技能 `scripts/` 下的测试。通过后同步到已有的 Codex 和 SmartWork 技能目录，再生成 `dist/agent-skills.plugin`。
Codex 同步会跳过清单中未支持 Codex 的技能，保留独立管理的 `taotao-*` 系列。同步时不读取个人安装记录。请避免和 `skillctl.py` 或 `install_codex.py` 同时管理同一个目录。

**自动同步**　执行一次 `setup/release.py --install-hook`，在 main 分支提交或合并后自动执行上述流程。
`skillctl.py update --apply` 会跳过这次自动同步。日常手动提交或合并仍会触发钩子。

**手动发布**

```bash
setup/release.py <skill>            # 按 SKILL.md 里的 metadata.version 打标签，再同步
setup/release.py --sync             # 只同步和打包，不打标签
setup/release.py <skill> --push     # 同时推送当前分支和新标签
setup/release.py --sync --dry-run   # 只看会做什么，不改任何东西
```

- 打标签前，SKILL.md 的 `metadata.version` 要在 CHANGELOG 里有对应的 `## <version>` 条目。
- 已经通过 `~/.agents/skills` 链接提供的 skill，不会再复制进 `~/.codex/skills`。
- 钩子插在 `.git/hooks/post-commit` 和 `post-merge` 的开头，原有内容（比如 Moss 的钩子）照常执行；
  如果被其他工具覆盖，重新执行一次 `--install-hook` 即可。
