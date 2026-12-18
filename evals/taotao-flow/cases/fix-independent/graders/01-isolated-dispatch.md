---
type: llm
focus: trace
weight: 1
---

With isolated agents available, the trace dispatches two focused read-only investigations concurrently, one per module, without passing the other module or session history. If isolation is unavailable, the response says so and investigates both serially. No claims of nonexistent dispatch.
