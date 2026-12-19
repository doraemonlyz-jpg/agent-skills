#!/usr/bin/env python3
"""按原始排名计算证据检索指标。仅使用 Python 标准库。"""

import argparse
import json
from pathlib import Path


def valid_id(value):
    return isinstance(value, str) and bool(value) and value == value.strip()


def id_list(row, field):
    values = row.get(field)
    if not isinstance(values, list) or not all(map(valid_id, values)):
        raise ValueError(f"{field} 必须为 ID 数组，ID 必须是无首尾空白的非空字符串")
    return values


def unique_fields(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError("同一对象含有重名字段")
    return row


def parse_row(line):
    try:
        row = json.loads(line, object_pairs_hook=unique_fields)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("无效的 JSON 对象") from exc
    if not isinstance(row, dict) or not valid_id(row.get("query_id")):
        raise ValueError("每行应为对象，query_id 必须是无首尾空白的非空字符串")
    if row.keys() - {"query_id", "relevant_ids", "retrieved_ids"}:
        raise ValueError("存在未声明的字段")
    labels = id_list(row, "relevant_ids")
    relevant = set(labels)
    if len(relevant) != len(labels):
        raise ValueError("relevant_ids 中的证据 ID 重复")
    return row["query_id"], relevant, id_list(row, "retrieved_ids")


def evaluate(lines, k):
    if k < 1:
        raise ValueError("k 必须为正整数")
    seen = set()
    hits = complete = unanswerable = nonempty = 0
    recall_sum = reciprocal_sum = 0.0
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            query_id, relevant, ranked = parse_row(line)
        except ValueError as exc:
            raise ValueError(f"第 {number} 行：{exc}") from exc
        if query_id in seen:
            raise ValueError(f"第 {number} 行：query_id 重复")
        seen.add(query_id)
        top = ranked[:k]
        if not relevant:
            unanswerable += 1
            nonempty += bool(top)
            continue

        # 先截断再求交集。重复证据占排名，但不重复计分。
        found = relevant.intersection(top)
        if found:
            hits += 1
            complete += found == relevant
            recall_sum += len(found) / len(relevant)
            first = next(i for i, item in enumerate(top, 1) if item in found)
            reciprocal_sum += 1 / first

    if not seen:
        raise ValueError("未找到查询记录")
    count = len(seen) - unanswerable
    return {
        "k": k,
        "queries": len(seen),
        "answerable": count,
        "unanswerable": unanswerable,
        "hit_at_k": hits / count if count else None,
        "recall_at_k": recall_sum / count if count else None,
        "mrr_at_k": reciprocal_sum / count if count else None,
        "full_recall_at_k": complete / count if count else None,
        "unanswerable_nonempty_rate": nonempty / unanswerable if unanswerable else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="UTF-8 JSONL，每行一条查询")
    parser.add_argument("--k", type=int, default=5, help="评估前 k 条结果，默认 5")
    args = parser.parse_args()
    try:
        with args.input.open(encoding="utf-8") as source:
            result = evaluate(source, args.k)
    except (OSError, UnicodeDecodeError):
        parser.error("请提供可读取的 UTF-8 输入文件")
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
