"""Measure the plaintext short circuits. Run with --help for options."""
import argparse
import csv
import hashlib
import json
import platform
import random
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import shorts
from switch_system import Constraint, Evaluator, Wire


ARITHMETIC = {
    "short_add": shorts.short_add,
    "short_subtract": shorts.short_subtract,
    "short_mul": shorts.short_mul,
    "short_scale": shorts.short_scale,
}
OPERATIONS = [*ARITHMETIC, "word_to_short", "short_to_word", "bin_to_short",
              "short_to_bin", "binary_mul_roundtrip"]


def bits(name, k, value):
    return [Wire(f"{name}{i}", 1, (value >> (k - i - 1)) & 1) for i in range(k)]


def short_input(name, k, value, mask):
    width = 1 << k
    pos = (value + mask) % width
    hot = [Wire(f"{name}.h{i}", k, int(i == pos)) for i in range(width)]
    return shorts.Short(hot, Wire(f"{name}.a", k, mask), bits(name, k, mask))


def sample(operation, k, trial, operands):
    a, b, alpha, beta = operands
    ev = Evaluator()
    # Prepare source wires before either timer starts.
    if operation in ARITHMETIC or operation in ("short_to_word", "short_to_bin"):
        x = short_input("x", k, a, alpha)
        if operation in ("short_add", "short_subtract", "short_mul"):
            y = short_input("y", k, b, beta)
    elif operation == "word_to_short":
        x = Wire("x", k, a)
    else:
        x = bits("x", k, a)
        if operation == "binary_mul_roundtrip":
            y = bits("y", k, b)

    start = perf_counter_ns()
    if operation == "short_scale":
        output = shorts.short_scale(ev, x, 3, "op")
    elif operation in ARITHMETIC:
        output = ARITHMETIC[operation](ev, x, y, "op")
    elif operation == "binary_mul_roundtrip":
        left = shorts.bin_to_short(ev, x, "left")
        right = shorts.bin_to_short(ev, y, "right")
        product = shorts.short_mul(ev, left, right, "mul")
        output = shorts.short_to_bin(ev, product, "out")
    else:
        output = getattr(shorts, operation)(ev, x, "op")
    built = perf_counter_ns()
    ev.solve()
    solved = perf_counter_ns()

    modulus = 1 << k
    expected = {"short_add": a+b, "short_subtract": a-b, "short_scale": 3*a,
                "short_mul": a*b, "binary_mul_roundtrip": a*b}.get(operation, a) % modulus
    if isinstance(output, shorts.Short):
        position = (expected + output.a.value) % modulus
        correct = (len(output.H) == modulus and
                   all(w.k == k and w.value == int(i == position)
                       for i, w in enumerate(output.H)))
    elif isinstance(output, Wire):
        correct = output.k == k and output.value == expected
    else:
        correct = (len(output) == k and all(w.k == 1 and w.value == int(bit)
                   for w, bit in zip(output, f"{expected:0{k}b}")))
    if not correct:
        raise AssertionError((operation, k, operands, expected))

    counts = Counter(g[0] for g in ev.constraints)
    return dict(operation=operation, k=k, trial=trial, a=a, b=b,
                fixture_alpha=alpha, fixture_beta=beta, expected=expected,
                build_ns=built-start, solve_ns=solved-built, wires=len(ev.wires),
                gates=len(ev.constraints), **{c.name.lower(): counts[c] for c in Constraint},
                joined_bits=sum(g[1].k for g in ev.constraints if g[0] == Constraint.JOIN))


def write_csv(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["operation"], row["k"]].append(row)
    for (op, k), group in sorted(groups.items()):
        summary = dict(operation=op, k=k, samples=len(group))
        for field in ("wires", "gates", *(c.name.lower() for c in Constraint), "joined_bits"):
            values = {row[field] for row in group}
            if len(values) != 1:
                raise AssertionError((op, k, field, values))
            summary[field] = values.pop()
        for phase in ("build", "solve"):
            times = [r[phase + "_ns"] / 1_000_000 for r in group]
            q1, _, q3 = quantiles(times, n=4, method="inclusive")
            for stat, value in (("p25", q1), ("median", median(times)), ("p75", q3)):
                summary[f"{phase}_{stat}_ms"] = round(value, 6)
        yield summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new results directory")
    parser.add_argument("--max-width", type=int, default=8)
    parser.add_argument("--trials", type=int, default=30)
    parser.add_argument("--seed", type=int, default=20261201)
    args = parser.parse_args()
    if args.max_width < 1 or args.trials < 2:
        parser.error("need at least width 1 and two trials")
    args.out.mkdir(parents=True, exist_ok=False)
    rng = random.Random(args.seed)
    cases = []
    for k in range(1, args.max_width + 1):
        for op in OPERATIONS:
            sample(op, k, -1, (0, 0, 0, 0))  # unrecorded warm-up
        for trial in range(args.trials):
            operands = tuple(rng.randrange(1 << k) for _ in range(4))
            cases.extend((op, k, trial, operands) for op in OPERATIONS)
    rng.shuffle(cases)
    rows = [sample(*case) for case in cases]
    write_csv(args.out / "samples.csv", rows)
    write_csv(args.out / "summary.csv", list(summarize(rows)))
    files = [Path(__file__).resolve(), *sorted((ROOT / "src").glob("*.py"))]
    metadata = dict(backend="plaintext", completed_utc=datetime.now(timezone.utc).isoformat(),
                    python=sys.version, platform=platform.platform(), machine=platform.machine(),
                    seed=args.seed, trials=args.trials, max_width=args.max_width,
                    revision=subprocess.check_output(["git", "rev-parse", "HEAD"],
                                                     cwd=ROOT, text=True).strip(),
                    sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in files})
    (args.out / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"{len(rows)} checked measurements in {args.out}")


if __name__ == "__main__":
    main()
