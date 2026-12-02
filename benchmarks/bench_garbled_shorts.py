"""Benchmark end-to-end, word-input short arithmetic using the real OT backend."""

import argparse
import hashlib
import json
import platform
import random
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from importlib.metadata import version
from multiprocessing import Pipe
from operator import add, mul, sub
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter_ns
from unittest.mock import patch

from bench_shorts import ROOT, write_csv

import evaluate as evaluator
from garble import garble
from ot import KEM, ot_receive, ot_send
from short_circuits import build_short_circuit

OPERATIONS = {"add": add, "subtract": sub, "scale": mul, "multiply": mul}
PHASES = ("build", "garble", "ot", "evaluate", "session")


def sample(pool, operation, k, trial, x, y):
    ot_ns = 0
    request_bytes = 0
    reply_bytes = 0

    def timed_receive(*args, **kwargs):
        nonlocal ot_ns
        start = perf_counter_ns()
        label = ot_receive(*args, **kwargs)
        ot_ns += perf_counter_ns() - start
        return label

    start = perf_counter_ns()
    circuit, private = build_short_circuit(operation, k)
    if operation != "scale":
        private["y"] = y
    built = perf_counter_ns()
    material, tables = garble(circuit, private)
    garbled = perf_counter_ns()

    sender, receiver = Pipe()
    with sender, receiver:

        def send_reply(data):
            nonlocal reply_bytes
            sender.send_bytes(data)
            reply_bytes += len(data)

        def send_request(data):
            nonlocal request_bytes
            receiver.send_bytes(data)
            request_bytes += len(data)

        def serve():
            with sender:
                sender.send_bytes(material)
                for table in tables:
                    ot_send(table, send=send_reply, recv=sender.recv_bytes)

        job = pool.submit(serve)
        try:
            received = receiver.recv_bytes()
            # Time the real OT call inside evaluate; the wrapper delegates every call.
            with patch.object(evaluator, "ot_receive", timed_receive):
                before_eval = perf_counter_ns()
                decoded = evaluator.evaluate(
                    circuit, received, {"x": x}, send=send_request, recv=receiver.recv_bytes
                )
                after_eval = perf_counter_ns()
        finally:
            receiver.close()
            job.result()
    end = perf_counter_ns()
    rhs = 3 if operation == "scale" else y
    expected = OPERATIONS[operation](x, rhs) % (1 << k)
    if decoded != {"result.out": expected}:
        raise AssertionError((operation, k, x, rhs, expected, decoded))
    return dict(
        operation=operation,
        k=k,
        trial=trial,
        x=x,
        rhs=rhs,
        expected=expected,
        build_ns=built - start,
        garble_ns=garbled - built,
        ot_ns=ot_ns,
        evaluate_ns=after_eval - before_eval - ot_ns,
        session_ns=end - start,
        material_bytes=len(material),
        ot_request_bytes=request_bytes,
        ot_reply_bytes=reply_bytes,
        payload_bytes=len(material) + request_bytes + reply_bytes,
    )


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["operation"], row["k"]].append(row)
    for (op, k), group in sorted(groups.items()):
        summary = dict(operation=op, k=k, samples=len(group))
        for phase in PHASES:
            values = [r[phase + "_ns"] / 1e6 for r in group]
            q1, _, q3 = quantiles(values, n=4, method="inclusive")
            for stat, number in (("p25", q1), ("median", median(values)), ("p75", q3)):
                summary[f"{phase}_{stat}_ms"] = round(number, 6)
        for field in ("material_bytes", "ot_request_bytes", "ot_reply_bytes", "payload_bytes"):
            values = {r[field] for r in group}
            if len(values) != 1:
                raise AssertionError(f"Variable {field} for {op} at width {k}")
            summary[field] = values.pop()
        yield summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--max-width", type=int, default=8)
    parser.add_argument("--trials", type=int, default=10)
    parser.add_argument("--seed", type=int, default=20261202)
    args = parser.parse_args()
    if args.max_width < 1 or args.trials < 2:
        parser.error("need positive width and at least two trials")
    args.out.mkdir(parents=True, exist_ok=False)
    rng = random.Random(args.seed)
    cases = []
    rows = []
    with ThreadPoolExecutor(max_workers=1) as pool:
        for k in range(1, args.max_width + 1):
            for op in OPERATIONS:
                sample(pool, op, k, -1, 0, 0)
            for trial in range(args.trials):
                x, y = (rng.randrange(1 << k) for _ in range(2))
                cases.extend((op, k, trial, x, y) for op in OPERATIONS)
        rng.shuffle(cases)
        for case in cases:
            rows.append(sample(pool, *case))
    write_csv(args.out / "samples.csv", rows)
    write_csv(args.out / "summary.csv", list(summarize(rows)))
    import oqs

    sources = [
        Path(__file__).resolve(),
        ROOT / "benchmarks/bench_shorts.py",
        ROOT / "uv.lock",
        *sorted((ROOT / "src").glob("*.py")),
    ]
    metadata = dict(
        completed_utc=datetime.now(timezone.utc).isoformat(),
        python=sys.version,
        platform=platform.platform(),
        machine=platform.machine(),
        kem=KEM,
        liboqs=oqs.oqs_version(),
        modularot=version("modularot"),
        revision=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        sha256={
            str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources
        },
        seed=args.seed,
        trials=args.trials,
        max_width=args.max_width,
        warmups_per_group=1,
        measured=len(rows),
    )
    (args.out / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"{len(rows)} checked measurements in {args.out}")


if __name__ == "__main__":
    main()
