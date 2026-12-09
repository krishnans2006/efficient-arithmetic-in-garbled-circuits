# Short arithmetic benchmarks

The [multiplication study](results/multiplication-study/README.md) includes report-ready figures on serialized bytes, offset cache time and memory, and conversion placement in private dot products.

The [garbled short-arithmetic results](results/garbled-shorts-d70f64a/README.md) cover private word inputs, real OT, and decoded outputs for addition, subtraction, public scaling, and multiplication.

## Plaintext baseline

The [baseline data](results/plaintext-60f6f49/summary.csv) measures the switch systems at revision `60f6f49` on arm64 macOS with Python 3.15.0. Each of the 72 operation/width pairs has 30 measured trials and one discarded warm-up. The [multiplication chart](results/plaintext-60f6f49/multiplication.svg) compares starting with shorts against starting and ending with binary inputs and outputs.

| Workload | Width | Gates | Joined bits | Median build (ms) | Median solve (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Short multiplication | 4 | 154 | 15 | 0.174 | 1.040 |
| Short multiplication | 8 | 2,098 | 31 | 2.082 | 26.633 |
| Binary multiplication round trip | 4 | 424 | 47 | 0.576 | 3.396 |
| Binary multiplication round trip | 8 | 4,248 | 103 | 4.674 | 58.962 |

At width 8 the round trip spends 29 joined bits on each binary-to-short conversion, 31 on multiplication, and 14 on short-to-binary conversion. The operation counts matched `2k − 1` joined bits for addition, subtraction and public scaling, and `4k − 1` for multiplication at every measured width. One-hot vectors grow from 16 slots at width 4 to 256 at width 8. The solver visits switches and affine gates as well as joins, so joined bits alone do not predict its runtime.

## Repeat the measurements

From the repository root, choose a fresh output directory.

```sh
uv run python benchmarks/bench_shorts.py --out benchmarks/results/my-run
```

Defaults are `--max-width 8 --trials 30 --seed 20261201`. The runner rejects an existing output directory. To regenerate the figure, run `gnuplot ../../multiplication.gp` inside a results directory two levels below `benchmarks/`.

## What each measurement includes

- Each trial creates a fresh evaluator. Standalone operations start with valid materialized input wires. Fixture construction is outside both timers. Public scaling uses factor 3.
- Build time covers the operation's constraints and its normal mask sampling. Solve time covers one call to `Evaluator.solve()` through convergence, including its returned assignment-status map. The binary round trip builds and solves two encodings, a short multiplication, and a binary decoding together.
- Operands and fixture masks are seeded and shared across workloads for each width and trial. CSV fields `a`, `b`, `fixture_alpha`, and `fixture_beta` record those draws even when a workload uses only a subset. Internal mask generation still uses the implementation's randomness. Trial order is shuffled with the seed.
- Every result is checked outside the timers using Python modular arithmetic. For short outputs the check examines every masked one-hot slot. Counts cover gates and wires registered with the evaluator during the workload. Joined bits sum the widths of the JOIN gates.
- [Raw samples](results/plaintext-60f6f49/samples.csv) store individual wall-clock timings in nanoseconds. [Summary](results/plaintext-60f6f49/summary.csv) reports medians and inclusive quartiles in milliseconds. [Metadata](results/plaintext-60f6f49/metadata.json) records runtime, revision, seed, and hashes of the runner and source files. Timing spread reflects repeated trials on one machine.

The garbled run includes word-to-short and short-to-word conversion, real input OT, and output decoding. Direct timing ratios against the standalone plaintext operations would mix different workload boundaries.
