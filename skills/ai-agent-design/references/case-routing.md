# 工单分流设计示例

假设系统只向客服建议队列。客户称“发票抬头错了”，工单 C7 已绑定订单。策略规定发票问题归账务队列，证据不足时交由人工判断。

**选择固定流程。** 模型提取问题类别和原文片段，程序核对片段、查策略并映射队列。所有工单的步骤相同，无需让模型自由选工具。只有当复合工单需要根据新线索在多个来源间继续调查时，再用同批工单比较动态取证与固定流程的误分率、人工率和延迟。

## 输入和结果

运行时从已鉴权会话取得租户和工单范围。模型只能引用当前工单中分配的证据标识。以下是类型示意，接收数据时仍需运行时校验。

```ts
type Topic = "invoice" | "delivery"
type Extraction =
  | { kind: "found", topic: Topic, quote: string, source: string }
  | { kind: "unclear" }
type Policy =
  | { kind: "ok", queue: "billing" | "shipping", rule: string, version: string }
  | { kind: "missing" | "denied" | "timeout" }
type Lookup = (topic: Topic) => Promise<Policy>
type Outcome =
  | { kind: "suggest", queue: "billing" | "shipping", evidence: [string, string] }
  | { kind: "handoff", reason: "unclear" | "conflict" | "unavailable" }
```

程序核验原文片段与类别是否相符，例如“发票没问题，是物流延迟”不能仅凭“发票”二字提议账务队列。复合或含糊表述走人工分支。按策略 P3 第 2 版第 8 条，C7 的建议应同时引用工单原文和生效规则。

```json
{"kind":"suggest","queue":"billing","evidence":["C7#body","P3@v2#8"]}
```

## 如果需要动态取证

限定模型只能从当前工单关联的只读来源中选取下一条线索，或选择结束。程序解析引用并检查权限，模型不能指定任意订单号。例设总时限 4 秒、最多 3 次模型请求、4 次只读尝试（含策略查询和重试）。这些数值用于演示，实际值按服务目标确定。

若连续查询同一来源、版本未变且没有新证据，停止调查。若策略查询超时且剩余预算允许，可再查一次。仍无结果时返回 `handoff/unavailable`，禁止用默认队列填空。两种方案都不调用派单接口，回归检查应断言写入次数为零。
