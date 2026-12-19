#!/usr/bin/env python3
"""Compare two complete sets of offline risk decisions on a frozen gold set."""

import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import sys


def unique_fields(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError("duplicate JSON field")
    return row


def validate(row, is_gold, runs):
    if not isinstance(row, dict):
        raise ValueError("expected an object")
    for field in ("id", "slice") if is_gold else ("id",):
        value = row.get(field, "unspecified" if field == "slice" else None)
        if not isinstance(value, str) or not value or value.strip() != value:
            raise ValueError(f"invalid {field}")
    if is_gold:
        if row.keys() - {"id", "gold", "slice"} or row.get("gold") not in ("risk", "normal"):
            raise ValueError("invalid gold label or unexpected field")
        return row["id"]
    if row.keys() - {"id", "run", "decision", "cost", "latency_ms"}:
        raise ValueError("unexpected prediction field")
    run = row.get("run", 1)
    if type(run) is not int or not 1 <= run <= runs:
        raise ValueError("run outside expected integer range")
    if row.get("decision") == "abstain":
        row["decision"] = "review"
    if row.get("decision") not in ("risk", "normal", "review"):
        raise ValueError("invalid decision")
    for field in ("cost", "latency_ms"):
        value = row.get(field, 0)
        if type(value) not in (int, float) or value < 0 or not math.isfinite(value):
            raise ValueError(f"invalid {field}")
    return row["id"], run


def read_rows(path, role, runs, gold=None):
    rows = {}
    with path.open("rb") as source:
        for number, line in enumerate(source, 1):
            location = f"{role} line {number}"
            try:
                row = json.loads(line.decode("utf-8"), object_pairs_hook=unique_fields)
            except (ValueError, RecursionError):
                raise ValueError(f"{location}: invalid UTF-8 JSON or duplicate field") from None
            try:
                key = validate(row, gold is None, runs)
                if key in rows:
                    raise ValueError("duplicate sample or run")
                if gold is not None and row["id"] not in gold:
                    raise ValueError("unknown sample")
            except ValueError as error:
                raise ValueError(f"{location}: {error}") from None
            rows[key] = row
    if not rows:
        raise ValueError(f"{role}: empty dataset")
    # Unique keys, known IDs and bounded run indices make this a completeness check.
    if gold is not None and len(rows) != len(gold) * runs:
        raise ValueError(f"{role}: missing sample or run")
    return rows


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def metrics(ids, runs, gold, predictions):
    counts = Counter()
    first = any_hit = all_hit = unstable = 0
    for item in ids:
        expected = gold[item]["gold"]
        decisions = [predictions[item, run]["decision"] for run in range(1, runs + 1)]
        counts.update((expected, decision) for decision in decisions)
        first += decisions[0] == expected
        any_hit += expected in decisions
        all_hit += decisions.count(expected) == runs
        unstable += len(set(decisions)) > 1
    hits, misses, deferred = (counts["risk", d] for d in ("risk", "normal", "review"))
    fp, tn, normal_review = (counts["normal", d] for d in ("risk", "normal", "review"))
    positives, negatives = hits + misses + deferred, fp + tn + normal_review
    total = positives + negatives
    reviews = deferred + normal_review
    result = {
        "risk_hits": hits, "missed_risk": misses, "risk_reviews": deferred,
        "false_positives": fp, "true_negatives": tn, "normal_reviews": normal_review,
        "risk_recall": ratio(hits, positives), "miss_rate": ratio(misses, positives),
        "false_positive_rate": ratio(fp, negatives), "risk_precision": ratio(hits, hits + fp),
        "review_rate": reviews / total, "auto_coverage": (total - reviews) / total,
        "auto_accuracy": ratio(hits + tn, total - reviews),
        "first_correct": first, "any_correct": any_hit, "all_correct": all_hit,
        "unstable_samples": unstable if runs > 1 else None,
    }
    if "latency_ms" in next(iter(predictions.values())):
        values = sorted(predictions[i, r]["latency_ms"] for i in ids for r in range(1, runs + 1))
        result["p95_latency_ms"] = values[math.ceil(0.95 * total) - 1]
    if "cost" in next(iter(predictions.values())):
        result["total_cost"] = math.fsum(predictions[i, r]["cost"]
                                         for i in ids for r in range(1, runs + 1))
    return result


def compare(ids, runs, gold, baseline, candidate):
    transitions = Counter()
    for item in ids:
        for run in range(1, runs + 1):
            states = []
            for predictions in (baseline, candidate):
                decision = predictions[item, run]["decision"]
                if decision == "review":
                    states.append("review")
                elif decision == gold[item]["gold"]:
                    states.append("correct")
                else:
                    states.append("wrong")
            transitions[tuple(states)] += 1
    states = ("correct", "wrong", "review")
    return {
        "samples": len(ids), "trials": len(ids) * runs,
        "baseline": metrics(ids, runs, gold, baseline),
        "candidate": metrics(ids, runs, gold, candidate),
        "paired": {f"{a}_to_{b}": transitions[a, b] for a in states for b in states},
    }


def evaluate(args):
    gold = read_rows(args.gold, "gold", args.runs)
    baseline = read_rows(args.baseline, "baseline", args.runs, gold)
    candidate = read_rows(args.candidate, "candidate", args.runs, gold)
    for field in ("cost", "latency_ms"):
        present = sum(field in row for data in (baseline, candidate) for row in data.values())
        if present not in (0, len(baseline) + len(candidate)):
            raise ValueError(f"{field}: provide for all trials on both sides or omit entirely")
    groups = defaultdict(list)
    for item, row in gold.items():
        groups[row.get("slice", "unspecified")].append(item)
    return {
        "runs": args.runs,
        "overall": compare(gold.keys(), args.runs, gold, baseline, candidate),
        "slices": {name: compare(ids, args.runs, gold, baseline, candidate)
                   for name, ids in sorted(groups.items())},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for role in ("gold", "baseline", "candidate"):
        parser.add_argument(f"--{role}", type=Path, required=True, help=f"{role} UTF-8 JSONL")
    parser.add_argument("--runs", type=int, default=1, help="expected runs per sample (default 1)")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    try:
        report = evaluate(args)
    except ValueError as error:
        parser.error(str(error))
    except OSError:
        parser.error("cannot read input files")
    except OverflowError:
        parser.error("numeric value out of range")
    json.dump(report, sys.stdout, indent=2, allow_nan=False)
    print()


if __name__ == "__main__":
    main()
