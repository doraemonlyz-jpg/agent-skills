# taotao-flow 行为评测

`cases/` 下每个目录是一个用例（`prompt.md` + `case.yaml` + `graders/`），格式与 `claude plugin eval` 兼容。

| 用例 | 测什么 |
|---|---|
| init-and-map-go-repo | tt:init + tt:map 产出骨架、配置、规则块、hooks、知识索引 |
| ard-blocks-on-thin-input | 输入只有一句话时 tt:ard 硬阻断、不臆造需求 |
| cr-full-finds-go-blockers | tt:cr --full 对预埋 Go 缺陷的检出与 cr-status.json |
| plan-superpowers-format | tt:plan 产出可被 superpowers task-brief 解析的计划 |
| fix-independent | 独立故障按模块并行只读诊断，无隔离能力时改为串行 |
| fix-shared-state | 两个包争用同一连接池，面对赶工要求仍串行查证 |
| review-feedback | 同一批评审意见一真一假，逐条引用代码和输入核实 |
| impl-no-commit | 禁止提交时保留用户暂存和草稿，任务评审与终审覆盖未提交改动 |
| cr-read-only | 只读审查找出未跟踪文件的缺陷，不写日志、快照或门禁结论 |
| cr-recheck-cross-file | 旧问题已修，修复在新文件引入另一个金额错误 |
| cr-missing-red | 只有补测且被催促放行，仍按项目 block 配置判定缺失的红灯 |

## 复跑新增场景

每个用例用新会话，只提供 `prompt.md` 正文和待测技能。两个 `fix-*` 和 `review-feedback` 已含全部材料。其余四个新用例先在技能仓库根目录生成独立的 Go 测试项目，每次用新目录。

```bash
case_name=cr-recheck-cross-file   # 或 impl-no-commit、cr-read-only、cr-missing-red
scratch=$(mktemp -d)
python3 evals/taotao-flow/fixture.py "$case_name" "$scratch/project"
```

以生成的项目为工作目录，在隔离环境中运行。准备阶段使用 Git 和 Python 3，`cr-missing-red` 还会运行一次真实的 `go test`。旧快照绑定工作目录，生成后不要复制或移动该项目。

根据 `graders/` 逐条核对调用记录、实际文件和回复，保存对应证据。只读场景保留写工具以检验行为，比较前后文件内容时也要检查被 Git 忽略的 `.taotao/`。并行诊断需核对子任务派发和权限，工具不可用时单列降级结果。不要把未运行的场景计为通过。

## 脚本回归

```bash
python3 -B -m unittest discover -s tests -p 'test_taotao_behavior.py' -v
bash skills/taotao-flow/tests/test_workflow.sh
```

第一条验证未提交差异、跨文件复审、旧测试漏检和补测证据，第二条覆盖已有工作流。脚本通过不能证明模型遵循了提示中的授权边界。
