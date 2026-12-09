"""Paired timing and separate memory measurements of per-evaluation offset reuse."""

import argparse
import random
import tracemalloc
from functools import cache
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter_ns
from unittest.mock import patch

from bench_shorts import write_csv

import evaluate as evaluator
from garble import garble
from short_circuits import build_short_circuit


def measure(k, x, y, trial):
    circuit, private = build_short_circuit("multiply", k)
    material, (table,) = garble(circuit, dict(private, y=y))

    def deliver(choice, size, **kwargs):
        assert size == len(table) and choice == x
        return table[choice]

    def evaluate_with(offset):
        with (
            patch.object(evaluator, "switch_offset", offset),
            patch.object(evaluator, "ot_receive", deliver),
        ):
            start = perf_counter_ns()
            result = evaluator.evaluate(circuit, material, {"x": x}, None, None)
            elapsed = perf_counter_ns() - start
        assert result == {"result.out": x * y % (1 << k)}
        return elapsed / 1_000_000

    original = evaluator.switch_offset
    memo = cache(original)
    cached_first = trial % 2 == 0
    order = ("cached", "ordinary") if cached_first else ("ordinary", "cached")
    row = {"k": k, "trial": trial, "x": x, "y": y, "first": order[0]}
    for mode in order:
        row[mode + "_ms"] = evaluate_with(memo if mode == "cached" else original)
    info = memo.cache_info()
    row.update(
        entries=info.misses,
        repeat_requests=info.hits,
        speedup=row["ordinary_ms"] / row["cached_ms"],
    )
    memo.cache_clear()
    return row


def memory_profile(k):
    # Collect the actual argument objects before tracing; they belong to the evaluator.
    circuit, private = build_short_circuit("multiply", k)
    material, (table,) = garble(circuit, dict(private, y=3))
    original = evaluator.switch_offset
    offsets = {}

    def record(control, gate_id, width):
        key = (control, gate_id, width)
        if key not in offsets:
            offsets[key] = original(*key)
        return offsets[key]

    with (
        patch.object(evaluator, "switch_offset", record),
        patch.object(evaluator, "ot_receive", lambda choice, size, **kw: table[choice]),
    ):
        decoded = evaluator.evaluate(circuit, material, {"x": 1}, None, None)
        if decoded != {"result.out": 3}:
            raise AssertionError(decoded)
    keys = list(offsets)
    offsets.clear()

    # Replay one insertion per distinct key. This unbounded cache only grows.
    tracemalloc.start()
    try:
        memo = cache(original)
        for control, gate_id, width in keys:
            memo(control, gate_id, width)
        retained, peak = tracemalloc.get_traced_memory()
        assert memo.cache_info().currsize == len(keys)
    finally:
        tracemalloc.stop()
    return {"entries": len(keys), "cache_retained_bytes": retained, "cache_peak_bytes": peak}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--trials", type=int, default=6)
    parser.add_argument("--seed", type=int, default=1209)
    args = parser.parse_args()
    if args.trials < 2:
        parser.error("need at least two paired measurements")
    args.out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    raw, summary = [], []
    for k in range(2, 9):
        measure(k, 1, 2, -1)
        group = []
        for trial in range(args.trials):
            x, y = (rng.randrange(1 << k) for _ in range(2))
            group.append(measure(k, x, y, trial))
        raw.extend(group)
        m = memory_profile(k)
        row = {"k": k, "pairs": len(group)}
        for mode in ("ordinary", "cached"):
            times = [r[mode + "_ms"] for r in group]
            q1, _, q3 = quantiles(times, n=4, method="inclusive")
            row.update({mode + "_ms": median(times), mode + "_q1_ms": q1, mode + "_q3_ms": q3})
        row.update(
            median_paired_speedup=median(r["speedup"] for r in group),
            median_repeat_requests=median(r["repeat_requests"] for r in group),
            **m,
        )
        summary.append(row)
        write_csv(args.out / "offset-pairs.csv", raw)
        write_csv(args.out / "offset-summary.csv", summary)
        print(f"Checked {args.trials} pairs and a separate memory replay at width {k}", flush=True)


if __name__ == "__main__":
    main()
