# Multiplication and private dot products

[Typst evaluation section](evaluation.typ) · [Measured vs. predicted join width](short-multiplication-join-width.svg) · [Byte breakdown](multiplication-material.svg) · [Offset reuse](offset-reuse.svg) · [Conversion placement](dot-material.svg)

## Findings

| Experiment | Result on this run | Interpretation |
| --- | --- | --- |
| Serialized word multiplication | At eight bits, join differences took 976 of 13,353 material bytes (7.31%). Wire markers and output decoding took 8,335 bytes (62.42%). Real input OT contributed another 618,528 bytes. | A join transmits a difference of 128 coordinates with one coordinate bit per wire bit. The 61 joined bits account exactly for the measured 976 bytes. The serializer also pays for the representation and interface. |
| Per-evaluation offset reuse | At eight bits the ordinary evaluator took 14.12 s and the caching evaluator took 2.70 s (medians). Median paired speedup was 5.22×. The separate memory replay peaked at 2.23 MiB of traced Python allocations. | Repeated scans requested the same 2,016 offsets 73,498 additional times (median repeat count). Reuse saves cryptographic work while retaining offsets until the end of a single evaluation. |
| Conversion placement | At eight bits and eight terms, eager conversion took 94,364 material bytes and delayed conversion took 61,948 bytes. Including OT, payload fell from 5,042,588 to 5,010,172 bytes. | Delaying conversion saved 32,416 bytes under either measurement boundary. The reduction is 34.35% relative to circuit material and 0.64% relative to total payload. Both schedules have identical byte counts for one term. |

## Measurement boundaries

- **Byte accounting.** The parser consumes each wire marker, initial active label, switch-control byte, join difference, and output digest from the actual byte stream. The sum must equal the serializer's return length. The OT counters count application message bytes in both directions. The circuit topology is shared in advance. Numbers exclude framing, process memory, and network headers. Switch control bit packing is a size projection only.
- **Offset ablation.** Each width from 2 through 8 has one discarded warm-up pair followed by six fresh, paired garblings. Each pair reuses identical material and chosen input labels for the two conditions. A seeded generator selects operands, the run order alternates, and garbling randomness remains fresh. The timer starts before the evaluator rebuilds the circuit and stops after output decoding. The chosen OT label is supplied locally. The ordinary evaluator and the cached evaluator use the same production hash and switch processing. Interquartile bars describe these six samples on one machine. The median paired speedup is computed before aggregation.
- **Memory.** A separate evaluation collects the distinct arguments to the offset function. The harness then starts Python allocation tracing and replays one insertion per distinct key into an empty cache. Live evaluator arguments predate tracing. Reported peak includes the cache, its computed values, and temporary Python allocations during insertion. It measures incremental cache construction for one eight-bit input pair (and one pair at each other width). It excludes interpreter RSS and native allocations.
- **Dot products.** At widths 4 and 8 the evaluator supplies the left vector through real ML-KEM-768-based OT, and the garbler supplies the right vector. A fresh pair of circuits is built at 1, 2, 4, and 8 terms. Both variants end with a short decoded through the same word-output path. The eager variant converts after every product and addition. The delayed builder intercepts only the production multiplier's final word-to-short call, accumulates those words, and converts once. Both use identical inputs, and every output must match the same clear computation modulo the word modulus. Fresh masks change bytes' contents, while widths, topology, and message lengths determine the byte counts. The byte experiments enable offset reuse to speed up verification. Their figures report lengths only.
- **Join validation.** The short-to-short count is measured directly on a multiplication whose inputs are already shorts. It matches Heath's prediction of 4k − 1 at every tested width. The separately serialized word-input circuit adds 2(2k − 1) joined bits for its two input conversions. [Heath, §5.1](https://eprint.iacr.org/2024/139.pdf#page=18)

## Reproduction

From the repository root, use the locked project environment, the project's native liboqs installation, and Gnuplot. Select a new output directory.

```sh
uv run --locked python benchmarks/run_multiplication_study.py --out benchmarks/results/my-study
```

To redraw the four SVGs from the recorded CSVs without rerunning any circuits, run `gnuplot ../../multiplication_study.gp` from this results directory. The figures have no titles or subtitles. Their captions and interpretation are in the Typst section. To include it under the report's Benchmarks heading, compile with the repository as the Typst root (for instance `typst compile --root . report/report.typ`) and insert:

```typst
#include "/benchmarks/results/multiplication-study/evaluation.typ"
```

[Material by width](material.csv) · [Standalone join validation](join-validation.csv) · [Raw paired trials](offset-pairs.csv) · [Timing and memory summaries](offset-summary.csv) · [Dot-product sessions](dot-material.csv) · [Environment and source hashes](metadata.json)
