# Codex 个人技能评审与使用清单

2026-12-18 · 评审基线 [667d17c](https://github.com/doraemonlyz-jpg/agent-skills/commit/667d17c76ae01dbaceb1347eef579ff2944a80a3)

> 这是 2026-12-18 的历史评审。2026-12-19 新增 8 个 AI 工程入口和 5 个产品工程入口后，2026-12-20 又新增论文预研和汇报设计，当前启用 42 个。请按[最新手册](codex-skills-guide.zh-CN.md)安装。

**41 个个人入口中，保留 27 个，合并 7 个，另外 7 个按需停用。** 当时的安装范围为上述 27 个入口。后两组不随仓库安装，旧机器可仅在 Codex 配置中排除。系统内置、官方插件和云端技能不计入本表。

本次按用户要的产物、触发范围、文件和外部操作、工具依赖以及替代成本作判断。未根据使用频率删减。技能描述只能引导选择，不能保证模型每次选中同一项。下文的“合并”指主入口承接常用任务，旧命令和全部细节不保证一一对应。

## 优先处理的风险

| 程度 | 基线证据 | 可能后果与处理 |
|---|---|---|
| 高 | 共享 `task-to-pr` 第 3、24–40、54 行，`codex-issue-coordinator` 第 14–18、43–45 行 | 普通修复可能被扩展成推送、开 PR 和回复评论。点名协调器还被视为授予合并权限。停用两者，仓库操作以当次授权为准。 |
| 高 | `omm-push` 第 3、27–44 行，oh-my-mermaid 0.2.0 的 dist/cli.js 第 893–946 行 | 宽泛的“分享架构”可能触发上传整个 .omm 目录。关闭自动入口。未执行上传。 |
| 高 | [旧的 CR 范围](https://github.com/doraemonlyz-jpg/agent-skills/blob/667d17c/skills/taotao-flow/commands/cr.md#L15-L24) | 只有暂存内容或新文件时可能误判无改动。本地分支评审取提交、暂存、未暂存和未跟踪文件的并集，指定 PR 只看对应版本。 |
| 高 | [旧的效率统计](https://github.com/doraemonlyz-jpg/agent-skills/blob/667d17c/skills/taotao-flow/scripts/eval-report.py#L63-L85) | 自动遍历会话，路径前缀与累计计数可能混入其他项目或早期用量。会话统计改成显式开启，按路径组件与时间窗增量统计。并行需求用量仍是估计值。 |
| 中 | [原有偏差缓存](https://github.com/doraemonlyz-jpg/agent-skills/blob/667d17c/skills/interview-me/VERIFY.md#L95-L114) | 功能实现后又撤销，按原规格提交比较会漏报。改用上次检查提交，基线不可靠时全量检查。只读模式不写缓存和访谈记录。 |
| 中 | [原有交接条件](https://github.com/doraemonlyz-jpg/agent-skills/blob/667d17c/skills/context-handoff/SKILL.md#L24-L42) | 跨日或长任务会触发强制中断。改为按需交接，默认在对话里交付。 |

## 保留的 27 个入口

### 通用工作与软件交付

| 技能 | 主要场景 | 分工与限制 |
|---|---|---|
| `first-principles-analysis` | 从目标和约束重新推导方案 | 适合重新审视问题，普通设计不自动进入 |
| `grill-me` | 分轮挑战方案假设 | 每轮 1–3 问，只讨论，不生成规格 |
| `interview-me` | 一次一问，形成规格或检查偏差 | A/B 等口述内容不默认当作路径，分别确认保存和发布范围 |
| `project-interview-prep` | 求职项目复盘、STAR、简历 | 区分本人贡献、团队成果和未核实信息 |
| `word-report-styles` | Word 两套版式 | 未指定风格先问。只排版时保留原文，禁止顺带润色 |
| `context-handoff` | 切换对话或团队交接 | 保留决定和证据，交接摘要不自动发给第三方 |
| `archify` | 独立 HTML 与 SVG 交互图 | 保留上游工具。包清单为 2.17.0-dev.1，按文件指纹识别 |
| `requirements-gate` | 判断工程需求是否具备开工条件 | 输出阻塞点和验收条件，不代替正式设计 |
| `technical-solution-workflow` | 制定待决技术方案 | 保留方案审批和稳定验收编号。已定小修沿用项目流程 |
| `technical-design-review` | 审查已有 RFC、ADR 或技术取舍 | 只读评审。需要独立意见时明确要求第二视角 |
| `project-engineering-standards-bootstrap` | 项目规范或现状架构说明 | 仅更新现状时沿用指定文件，不生成全套规范 |
| `delivery-plan-bootstrap` | 拆研发任务、规划正式工作包 | 对话拆票不创建外部工单，也不授权里程碑 |
| `gated-delivery-workflow` | 按项目适配器执行或查询工作包 | 进度查询不跑项目命令。标准计划核对唯一任务标题，定制格式按项目规则确认 |
| `change-delivery` | 范围已确定的本地实现 | 其他专用交付流程已接管时避免叠加。提交、推送和发布另需授权 |
| `coding-standards` | 编码、行为保持型重构或只验收 | 验收模式不改文件。重构保留前后行为证据 |
| `production-readiness` | 非 Go 变更风险审查、灰度与回滚判断 | 评审结论不能授权发布。只查 Go 代码时优先用专项入口 |

### Go 工具链

`taotao-flow` 按名称加载其他组件。保留整个目录结构，让专项技能也能独立使用。4 个 vendor 依赖各自按 deps.lock.json 核对，不再向全局暴露整套依赖。

| 技能 | 主要场景 | 分工与限制 |
|---|---|---|
| `taotao-flow` | 显式执行 tt 系列命令 | 普通设计、命令讲解和引用示例不启动。确认保存前不写文档阶段问答 |
| `taotao-prd` | 整理可追溯的 PRD 原文 | 使用所在客户端可用的读取工具，不擅自补需求 |
| `taotao-clarify` | Go 需求澄清或 tt:ard 阶段 | 结论交回需求阶段，不接管通用规格访谈 |
| `taotao-contract` | OpenAPI、Proto、Thrift 契约 | 保留五个阶段引用，区分工具检测和文本比对 |
| `taotao-go-standards` | 根据项目和 Go 版本选择规范 | 只处理 Go 技术栈，依赖缺失时明确降级 |
| `taotao-debug` | Go 故障与性能问题 | 日常排查和其他语言不自动触发 |
| `taotao-impact` | Go 调用方、影响面、回归范围 | 覆盖工作区差异，区分符号查询和文本估计 |
| `taotao-review` | Go 代码检查 | 独立评审默认静态只读。明确启动流程并允许写入时才落扫描结果 |
| `taotao-tdd` | Go 行为测试和红绿循环 | 仅要测试替身时交给 mock，避免同时启动两套流程 |
| `taotao-mock` | 构造 Go fake、测试服务 | 要求单测替身不代表同意下载、启动服务器或改构建文件 |
| `taotao-humanize` | 中文技术表达润色 | 保留事实和不确定程度。只改格式或要求逐字保留时跳过 |

## 合并的 7 个入口

| 旧入口 | 后续入口 | 保留的任务和取舍 |
|---|---|---|
| `architecture` | `project-engineering-standards-bootstrap` | 按真实代码维护现状架构，优先用已有路径 |
| `architecture-review` | `technical-design-review` | 同一份 RFC 只给一个主结论。独立复审按需提出 |
| `design` | `technical-solution-workflow` | 用同一方案承载接口、验收编号与不变量 |
| `plan` | `delivery-plan-bootstrap` | 保留只在对话列任务的轻量模式 |
| `improve` | `coding-standards` | 保留重构前后测试，不自动提交测试代码 |
| `test` | `coding-standards` | 验收按条件给证据，不默认补改代码 |
| `review` | `production-readiness` | 承接通用 diff 风险审查，Go 代码转 `taotao-review`。不再默认强制新建独立评审会话 |

## 按需停用的 7 个入口

| 入口 | 理由 | 恢复前核对 |
|---|---|---|
| `task-to-pr` | 自动推送、建 PR、回评 | 明确每类写操作的授权，设置重试终点 |
| `codex-issue-coordinator` | 名称被解释为授予合并权，还依赖线程固定工具 | 分离协调与合并，确认客户端工具 |
| `find-skills` | 宽泛求助也可能引导全局安装 | 显式搜索、审查来源和安装范围 |
| `html-doc` | 静态文档渲染有独立价值，依赖尚未满足 | 核对 Pandoc 3 和 Mermaid 工具，检查导出元数据中的本机路径 |
| `omm-scan` | 泛化的架构更新会写 .omm 目录 | 仅在采用该格式的项目中启用 |
| `omm-view` | 包内服务启动未限定为回环地址 | 确认本地监听范围及访问边界 |
| `omm-push` | 将架构目录上传到云端 | 明确内容、目标、权限和分享范围 |

## 管理与复查

- [一键安装](codex-skills-guide.zh-CN.md#安装范围与核对)包含清单中的 10 个通用入口、11 个 Go 入口和 [6 个完整快照](../bundled/README.md)。[codex-profile.json](../codex-profile.json) 记录这 6 项及另外 14 个旧入口的原路径、来源、目录 SHA-256 和处置。快照按 Git 可执行位核对权限，安装状态记录实际权限。
- 安装器只在 Codex 下安装技能，可复用清单中 5 个原共享路径下内容相同的副本，不改共享目录、Claude 目录或 Codex 配置。仅需清单中的 10 项时，可单独使用 `python3 scripts/skillctl.py install --target codex`。两种安装方式选一种即可。
- 使用 Python 3.11 或更高版本，在仓库根运行 `python3 scripts/codex_profile.py`。默认只读，报告缺失、漂移、启停差异与额外入口。停用项未安装时允许缺席。审查过外部更新后再更新指纹。
- 运行 `python3 scripts/codex_profile.py --show-exclusions` 获取这台机器的专用配置段。它解析符号链接，适用于通过 npm 安装的目录。先核对已有配置并备份，仅将生成段写入本机 Codex 的 config.toml。若原有 BEGIN 和 END 标记，请整段替换，避免重复追加。同一路径已有自定义设置时先解决冲突。不要提交机器上的配置或生成段。
- 恢复本机已有的单项时，仅移除对应的排除条目。恢复整组时移除对应标记之间的配置（含标记），保留其余个人设置。重新加载后核对实际状态。只读检查仍会报告与仓库策略的差异。

## 验证边界

基线 41 项均能被本地 Codex 加载。严格元数据校验通过 31 项，另 10 项含该校验器不接受的 user-invocable 或 argument-hint 字段。它们是 9 个 Blueprint 入口和 omm-view。元数据结果不能证明脚本可运行，也不能判断授权是否合理。

评审用 14 个情景核对入口与操作边界，包括访谈、现状说明、拆票、只验收、Go 评审、Word 保留原文、灰度判断和非研发计划。这是独立的场景推演。实际测试另覆盖配置读取、Git 变更范围、时间窗统计、任务归属和隔离安装。没有执行外部发布、服务启动或真实会话用量统计。
