# 二分类与转审的离线比较

## 三份 UTF-8 JSONL

每行一个对象。仅传匿名 ID、可公开的分组代号及下列字段，禁止混入原文、身份信息、密钥或解释文本。

| 文件 | 必填字段 | 可选字段 |
|---|---|---|
| `--gold` | 唯一字符串 `id`、`gold` 取 `risk` 或 `normal` | `slice` 为单个分组名，缺省归入 `unspecified` |
| `--baseline`、`--candidate` | 与金标匹配的 `id`、`decision` 取 `risk`、`normal` 或 `review` | `run` 默认 1，`cost` 和 `latency_ms` 为非负有限数 |

`review` 表示转审，`abstain` 是同义输入。仅当系统确实把弃判送审时才用此映射。未送审的执行失败需单独按失败规则统计，缺行、丢弃超时、将失败补成转审都会扭曲结果。

多轮加 `--runs N`。两版每个 ID 都须恰有 1 到 N 的所有轮次，文件顺序任意。按每轮真实开销合并重试，统一计价单位、计时范围与环境。每个开销字段独立选择，两版全填或全部省略。

脚本向标准输出写 JSON 汇总，包含分组名，隐藏样本 ID。退出码 0 表示计算完成，发布判断需另按约定阈值执行。空文件、非法字段、缺失、重复、多余记录或部分开销数据均退出 2。运行前仍要核对金标清单与原始抽样框，脚本无法发现三份文件共同遗漏的样本。

## 读数

`overall` 和每个 `slices` 分组均包含独立样本数 `samples` 和决策数 `trials = samples × runs`。下表按决策等权计算，分母为零时输出 `null`。

| 金标 | 判风险 | 判正常 | 转审 |
|---|---|---|---|
| 风险 | risk_hits | missed_risk | risk_reviews |
| 正常 | false_positives | true_negatives | normal_reviews |

- `risk_recall` 与 `miss_rate` 分别用命中、漏放除以风险行总数，含转审。两者与风险转审占比之和为 1。
- `false_positive_rate` 用误报除以正常行总数。`risk_precision` 用命中除以判风险列总数。
- `review_rate` 与 `auto_coverage` 分别用转审、自动决策数除以全部决策数。`auto_accuracy` 用自动判对数除以自动决策数。转审后最终处置效果需另收复核结果。
- `paired` 按同一 ID 和轮次统计基线到候选的九种转移。`correct_to_wrong` 是新增的直接错误，另查 `review_to_wrong` 及 `correct_to_review`。分组比较能发现相互抵消的变化。
- `first_correct`、`any_correct`、`all_correct` 和 `unstable_samples` 分别是首轮正确、至少一轮正确、每轮正确和决策有变化的**样本数**，除以 `samples` 得比例。转审不算自动正确，单轮无法估计稳定性。多轮重复的同一条样本只算一个独立观察单位。
- `total_cost` 为本组全部轮次开销总和。`p95_latency_ms` 取升序第 ⌈0.95 × trials⌉ 个值，样本少时通常就是最大值。
