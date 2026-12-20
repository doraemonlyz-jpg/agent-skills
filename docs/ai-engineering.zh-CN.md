# AI Engineering 使用指南

这 9 个技能分别解决预研、设计、实现、诊断和评测中的具体问题。它们随[个人 Codex 配置](../README.md)一起安装，可以单独点名。安装后不启动服务，不连接模型，不修改项目钩子。

## 用一个文本分类任务起步

假设系统收到一段文本，需要给出风险标签和可定位的证据。多数请求有完整上下文，少数需要补读前一段。业务服务根据授权范围处理分类结论。先在 Codex 中发送以下请求。

```text
$ai-agent-design 为长文本分类设计首版。模型只在内网运行，可以只读查询当前作品的相邻段落。
请比较单次结构化判断、固定补证流程和由模型选择工具三种方案。
给出最小接口、证据定位、调用上限、失败处理和能证明方案是否值得采用的实验。先不写代码。
```

再把产生的设计交给评测人员或另一个对话。保留目标、输入约束和决策格式，暂时隐藏任何候选版本的结果，避免看过分数才调整通过标准。

```text
$ai-eval 根据这份设计制定首轮离线评测。以现有流程为基线，比较只读本段与按需补读。
覆盖内容缺失、上下文矛盾、跨作品引用、工具超时和相同内容重复运行。
列出必须采集的标注、运行记录与判断依据。没有实测数据就只给方案。
```

若项目已经有运行记录，直接从下表选择入口。涉及多项工作时，把前一步的可核对结果交给下一步，避免每次从头讨论方案。

| 遇到的问题 | 入口 | 最有用的材料 | 期望得到 |
| --- | --- | --- | --- |
| 要不要让模型自主选工具 | [ai-agent-design](../skills/ai-agent-design/SKILL.md) | 决策目标、工具、执行权限、预算 | [状态、工具与退出条件示例](../skills/ai-agent-design/references/case-routing.md) |
| 工具超时，最后却报成功 | [ai-agent-review](../skills/ai-agent-review/SKILL.md) | 同一请求的模型输出、工具回执和最终响应 | [首个偏差及复现方法](../skills/ai-agent-review/references/routing-trace.md) |
| 工具可能越权访问或重复执行 | [ai-agent-security](../skills/ai-agent-security/SKILL.md) | 会话身份、权限、缓存键、审批和下游记录 | [无副作用的验收场景](../skills/ai-agent-security/references/acceptance.md) |
| 修改模型或提示词后，效果有无退化 | [ai-eval](../skills/ai-eval/SKILL.md) | 同一批标注和两版决策 | 漏判、误报、转审、配对变化及稳定性 |
| 租用 GPU 是否够用，何时可以重试 | [ai-llm-engineering](../skills/ai-llm-engineering/SKILL.md) | 实际长度分布、压测、并发、有效吞吐与费用 | [容量测算和预算检查](../skills/ai-llm-engineering/references/budget.md) |
| Python 服务如何离线测推理异常 | [ai-python-engineering](../skills/ai-python-engineering/SKILL.md) | 路由、依赖版本和异常约定 | [FastAPI 接口与 pytest 示例](../skills/ai-python-engineering/references/classification.md) |
| 离线得分好，换数据就变差 | [ai-ml-engineering](../skills/ai-ml-engineering/SKILL.md) | 样本切分、特征、实验配置、训练日志 | 泄漏分析、可复现实验与 [PyTorch 训练检查](../skills/ai-ml-engineering/references/pytorch.md) |
| 引用不对，怀疑检索没找全证据 | [ai-rag](../skills/ai-rag/SKILL.md) | 查询时点、授权范围、预期证据与排名 | 检索遗漏、重排损失和生成错误的区分 |

## 从论文到对照实验

用 [ai-research](../skills/ai-research/SKILL.md) 查论文或核对已有材料。下面这类问题应先查清研究条件，得出值得试验的候选，再决定是否进入工程评测。

```text
$ai-research 比较两条候选技术路线，核对论文版本、代码和权重许可、测试集与指标。
给出离线部署仍需测量的项目和一次最小对照实验。没有公开数据的地方留待核实。
```

查到标题和摘要只完成了初筛。精读时核对原文表格、对照方法与限制。把可比样本、指标定义、停止条件交给评测人员，区分论文结果与实际复现结果。

## 在本地跑两个例子

下面的命令在仓库根目录执行。Python 3.11 及以上即可，无需 API 密钥、模型或第三方库。输入是合成的离线记录。若换用项目数据，在授权环境使用脱敏文件，把原始样本、运行日志和评测输出留在项目私有目录。

### 比较两版分类结果

```bash
python3 skills/ai-eval/scripts/evaluate.py \
  --gold skills/ai-eval/examples/gold.jsonl \
  --baseline skills/ai-eval/examples/baseline.jsonl \
  --candidate skills/ai-eval/examples/candidate.jsonl
```

| 6 条合成样本 | 基线 | 候选版 |
| --- | ---: | ---: |
| 风险命中 | 2/3 | 2/3 |
| 直接漏判 | 1/3 | 1/3 |
| 正常样本误报 | 1/3 | 0/3 |
| 转人工 | 1/6 | 2/6 |

看 `slices` 可发现普通组修复了一次漏判，边界组却新增一次。原来被误报的样本改为转人工。只看总体召回率会错过新增错误，只看误报率会忽略人工负担。样本只用于检查计算，不能据此推断真实效果。

按[字段和分母说明](../skills/ai-eval/references/classification.md)替换文件。多轮比较加 `--runs N`。未完成推理且未进入人工队列的请求应单独统计为执行失败，不能将它们标成已转审。开放式生成、工具执行和外部副作用需要任务专用的判分规则。

### 测量检索是否找全证据

```bash
python3 skills/ai-rag/scripts/evaluate_retrieval.py skills/ai-rag/examples/retrieval.jsonl --k 2
```

4 个查询中，3 个可回答。前两条候选中有 2 个查询命中至少一条证据，只有 1 个找全。按查询平均的证据召回率为 50%。另 1 个无答案查询返回了候选，仍要核实最终模型有没有据此给出不当结论。查看[输入示例](../skills/ai-rag/examples/retrieval.jsonl)。

两个脚本都将 JSON 汇总写到标准输出。退出码 0 表示计算完成，2 表示输入或参数有误。升级前先核对评测范围、基线与目标阈值。

## 与已有工程流程配合

- **尚未确定试点**时，可以先用 [产品工程指南](product-engineering.zh-CN.md) 核对真实案例、投入和授权范围。用 `$pm-metrics` 定义线上业务指标，用 `$ai-eval` 验证模型和智能体在样本上的表现。
- **已有设计需要跨系统评审**时使用 `$technical-design-review`。把工具选择、状态污染和错误归因等专门问题留给 `$ai-agent-review`。
- **开发涉及 Go 服务**时沿用现有 `tt:*` 流程。Python 适配器与服务测试可独立处理。业务效果评测和软件测试分别保留证据。
- **准备发布**时将基线对比、关键失败用例、授权检查、容量和回滚条件交给 `$production-readiness`。任何评审结论都不自动执行上线。
- **使用框架示例**时先看本项目的版本锁定。FastAPI、PyTorch、模型服务和硬件环境由实际项目提供。当前套件不自动安装这些依赖。

## 设计参考

参考 [ECC 的固定版本](https://github.com/affaan-m/ECC/tree/5c9d7b2f71b99dfc99c86f7a1cca25ac32156ff9) 中关于工具设计、架构审查、权限、评测、推理成本和机器学习工程的思路，以及 [OWASP 的智能体安全建议](https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html)。本仓库独立编写中文工作流、示例和脚本，运行时不依赖 ECC 插件。

[返回完整使用手册](codex-skills-guide.zh-CN.md#ai-工程)
