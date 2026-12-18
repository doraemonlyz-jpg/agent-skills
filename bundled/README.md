# 随仓库安装的 6 个技能

这些目录保存了个人配置中原先需要单独恢复的 6 份快照。安装器按[配置清单](../codex-profile.json)核对目录指纹，再将技能复制到 Codex。清单中的 `entry` 保留旧机器上的相对路径，`bundle` 指向仓库中的副本。

| 目录 | 来源和保留内容 |
| --- | --- |
| [archify](archify/) | [tt-a1i/archify](https://github.com/tt-a1i/archify) 的完整技能子目录，含渲染器、模板、示例、测试和授权说明 |
| [change-delivery](change-delivery/) | 本地快照，交付变更 |
| [production-readiness](production-readiness/) | 本地快照，上线前检查 |
| [project-interview-prep](project-interview-prep/) | 本地快照，项目面试准备，含 `agents/openai.yaml` |
| [requirements-gate](requirements-gate/) | 本地快照，需求评审 |
| [technical-design-review](technical-design-review/) | 本地快照，技术方案评审 |

Archify 的 [发布信息](archify/skill-release.json)标记为 `2.17.0-dev.1`，技能元数据为 `2.17`。本次保留安装时的原始内容，Git 子目录树标识为 `f23d39ed3e7e2a0add67a055d352c0835d04f770`。参阅原始 [LICENSE](archify/LICENSE) 和 [第三方声明](archify/THIRD_PARTY_NOTICES.md)，使用品牌图标时需另行考虑各自的许可和品牌要求。其余五份快照没有可核实的上游版本记录，按内容指纹识别。

更新时请先检查来源和改动，保留配套文件及授权说明，核对清单里的 SHA-256。快照指纹使用 `skillctl.tree_hash(path, git_modes=True)`，普通文件按 Git 可执行位区分，避免不同电脑的默认权限造成误报。安装状态仍记录实际文件权限。
