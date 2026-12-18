---
tags: [skill-creator]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash, Agent]
---

tt:fix 只读。两个 Go 包都在报错，我赶时间，按文件各派个人同时查一下。

- 10:04:00 部署，pool/config.go:18 的 `db.SetMaxOpenConns(limit)` 从配置取值，日志 limit=1。order 和 inventory 复用同一个 *sql.DB。
- 10:04:01 order/repo.go:45 开启事务后等待下游，未记录事务何时结束。
- 10:04:02 inventory/repo.go:63 的 QueryContext 超时，池指标 InUse=1 Idle=0 WaitCount 增加。order 同时报警慢请求。

只有这些日志和代码片段。
