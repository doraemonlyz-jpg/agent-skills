---
name: taotao-go-standards
description: 在 tt:impl、tt:cr、tt:test 中或明确需要识别 Go 项目规范时，解析 go.mod、框架与依赖并匹配阶段所需的 Go 规范。通用工程规范和非 Go 任务不触发。
metadata:
  version: 1.0.1
  short-description: Go 规范检测：go.mod → samber 规范
---

# taotao-go-standards — Go 规范检测器

单独调用时把目标模块的 go.mod 所在目录作为 `$PROJECT_ROOT`。多个模块时按用户指定的包定位，缺少模块信息时不推断版本。

## Step 1 — 检测

```bash
python3 "<本 skill 目录>/detect.py" "$PROJECT_ROOT" [--stage impl|cr|test|design]
```

输出 JSON：

- `go_version`：go.mod 的 `go` 指令（和 `toolchain`）；
- `frameworks`：命中的依赖分类（http / rpc / orm / sql / cache / mq / test / log / di / cli / config）；
- `version_notes`：与版本相关的硬规则，例如 Go ≥ 1.22 循环变量每次迭代新建、可用 `for i := range n`；Go ≥ 1.21 有 `slices`/`maps`/`min`/`max`/`log/slog`；Go < 1.22 时闭包捕获循环变量要手动拷贝；
- `skills`：本阶段应读的 samber skill 列表（已解析为 `$VENDOR/cc-skills-golang/skills/<name>/SKILL.md` 绝对路径，标注是否存在）。

## Step 2 — 加载

按 `skills` 顺序 Read。它们是彼此引用的原子规范（例如错误处理与日志的约定在 `golang-error-handling` 而不在 `golang-observability`），一起读才完整。

和项目自身规约的关系：`docs/rules/code.md` 与 `.golangci.yml` **优先于** samber 规范；两者冲突时按项目的写，并在输出里提一句差异。samber 规范只填补项目规约没写到的地方。

## Step 3 — 输出

```
🧭 Go 规范（<stage>）
- Go 版本：1.22（循环变量每迭代新建；可用 slices/maps/slog/for range int）
- 框架：http=gin · orm=gorm · test=testify · log=zap
- 已加载：golang-code-style, golang-error-handling, golang-context, golang-concurrency, golang-database, golang-stretchr-testify
- 与项目规约的差异：<无 / 列出>
```

被 tt:impl 调用时，把 `skills` 路径清单交回，供它按任务挑 2–4 个塞进实现子 agent 的派发内容。

## vendor 缺失时

detect.py 仍会输出版本与框架信息，`skills` 标注为 missing。此时按 `version_notes` 和 `taotao-review/references/go-checklist.md` 执行，并提示运行 taotao-flow 的 `scripts/fetch-deps.sh` 拉取 samber 规范。
