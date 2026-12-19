#!/usr/bin/env python3
"""Describe a pilot against a baseline using comparable aggregate observations."""

import argparse
from decimal import Decimal, DecimalException
import json
from pathlib import Path


SCOPE = {"population", "unit", "currency", "days", "audit_method"}
COSTS = {"human_minutes", "labor_per_hour", "infra_total"}
METRICS = ("human_minutes_per_1000", "cost_per_1000")


def unique_fields(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError("duplicate field")
    return row


def require_fields(row, fields):
    if not isinstance(row, dict) or row.keys() != fields:
        raise ValueError("expected exactly these fields: " + ", ".join(sorted(fields)))


def label(value):
    return isinstance(value, str) and value and value == value.strip()


def check_count(value):
    if value is not None and (type(value) is not int or value < 0):
        raise ValueError("expected a non-negative integer or null")


def summarize(row):
    require_fields(row, SCOPE | COSTS | {"eligible", "risks"})
    if type(row["days"]) is not int or row["days"] < 1:
        raise ValueError("days must be a positive integer")
    if not all(label(row[key]) for key in SCOPE - {"days"}):
        raise ValueError("scope labels must be non-empty strings without outer whitespace")
    n = row["eligible"]
    check_count(n)
    for key in COSTS:
        value = row[key]
        if value is not None and (type(value) not in (int, Decimal) or value < 0):
            raise ValueError(f"{key} must be non-negative or null")

    # Each independently confirmed risk belongs to exactly one severity.
    risks = row["risks"]
    if not isinstance(risks, dict) or not risks or not all(map(label, risks)):
        raise ValueError("provide at least one named severity")
    lower_bound = 0
    rates = {}
    for level, counts in risks.items():
        require_fields(counts, {"verified", "missed"})
        total, missed = counts["verified"], counts["missed"]
        check_count(total)
        check_count(missed)
        if total is not None and missed is not None and missed > total:
            raise ValueError("missed exceeds verified")
        lower_bound += total if total is not None else (missed or 0)
        rates[level] = Decimal(missed) / total if total and missed is not None else None
    if n is not None and lower_bound > n:
        raise ValueError("risk counts exceed eligible tasks")

    minutes, cost = None, None
    if n and row["human_minutes"] is not None:
        minutes = Decimal(row["human_minutes"]) * 1000 / n
        if row["labor_per_hour"] is not None and row["infra_total"] is not None:
            labor = Decimal(row["human_minutes"]) * row["labor_per_hour"] / 60
            cost = (labor + row["infra_total"]) * 1000 / n
    return {"eligible": n, "risks": risks, "miss_rate": rates,
            "human_minutes_per_1000": minutes, "cost_per_1000": cost}


def change(before, after):
    return after - before if before is not None and after is not None else None


def compare(data):
    require_fields(data, {"baseline", "pilot"})
    a, b = data["baseline"], data["pilot"]
    before, after = summarize(a), summarize(b)
    for key in sorted(SCOPE):
        if a[key] != b[key]:
            raise ValueError(f"different {key} across arms")
    if a["risks"].keys() != b["risks"].keys():
        raise ValueError("different severity levels across arms")
    delta = {key: change(before[key], after[key]) for key in METRICS}
    delta["miss_rate"] = {k: change(before["miss_rate"][k], after["miss_rate"][k])
                          for k in a["risks"]}
    return {
        "scope": {key: a[key] for key in sorted(SCOPE)},
        "baseline": before, "pilot": after, "pilot_minus_baseline": delta,
        "note": "Observed differences only. Miss rates are fractions of verified risks. "
                "Null means unavailable. No causal or release decision is implied.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="UTF-8 JSON with baseline and pilot")
    args = parser.parse_args()
    try:
        data = json.loads(args.input.read_text(encoding="utf-8"), parse_float=Decimal,
                          object_pairs_hook=unique_fields)
        print(json.dumps(compare(data), default=float, allow_nan=False, indent=2))
    except (OSError, ValueError, DecimalException, OverflowError, RecursionError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
