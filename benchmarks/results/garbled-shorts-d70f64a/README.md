# Garbled short arithmetic with private word inputs

This baseline used SHAKE256 for switch hashes.

Each trial builds a new circuit and compares its decoded output against Python arithmetic modulo `2**k`. Addition, subtraction, and multiplication take one evaluator-owned word and one garbler-owned word. Scaling takes one evaluator-owned word and a public factor of three. Conversion from words to masked shorts and back to a single output word is included. The public circuit contains the wire widths, constraint definitions, input ownership, and output name. Mask values and mask products are supplied separately to the garbler.

## Results

The run completed 320 verified sessions across 32 operation/width pairs. At eight bits the median session took 3.28 s for public scaling, 5.23 s for addition, 5.28 s for subtraction, and 8.50 s for multiplication. Eight-bit multiplication had an interquartile range of 8.46–8.70 s.

For eight-bit multiplication, evaluation and decoding took a median 8.05 s and input OT took 0.20 s. OT accounted for 618,528 of the 631,881 payload bytes (97.9%). At four bits, median multiplication time was 160 ms and total payload was 39,809 bytes. These observations apply to the measured word-to-word sessions, including both conversions.

## Figures and measurements

- [End-to-end latency](latency.svg) shows median session time and the middle 50% of trials across input widths.
- [Multiplication costs](multiplication-costs.svg) separates phase timings and payload sizes.
- [Raw samples](samples.csv) contain the operands, checked result, individual timings in nanoseconds, and byte counts. [Summary statistics](summary.csv) give medians and inclusive quartiles in milliseconds. [Run metadata](metadata.json) records the runtime, dependency versions, base revision, random seed, and hashes of the working source files.

## Measurement boundaries

- **Build** covers constructing the switch system, sampling its private masks, and exporting the circuit and garbler assignments. **Garble** includes rebuilding the system from that representation, assigning zero labels, constructing the candidate OT messages, and producing gate material and output hashes.
- **Input OT** measures elapsed time inside the evaluator's real `ot_receive` call, including waits for the garbler, using ML-KEM-768. One complete 1-out-of-`2**k` transfer supplies the evaluator's word. **Evaluate** covers the rest of the evaluator call, including circuit reconstruction, label propagation, and output decoding.
- **Session** measures elapsed time from circuit construction through completion of both roles. It includes pipe setup, transfer of the garbled material, dispatch, and cleanup. It excludes warm-up and result checking. Phase medians need not add up to the session median.
- Both roles run in one Python process, with a garbler worker thread and a local duplex pipe. Payload counts sum the sizes handed to `send_bytes` for the garbled material, OT requests, and OT replies. Transport framing, the shared circuit description, and network latency are excluded. The measurements characterize this Python implementation on one machine.
- One warm-up per operation and width precedes the measured sessions. The seeded operand pairs are shared across binary operations and the trial order is shuffled. Garbling secrets and OT keys are fresh for every session.

## Reproduce

From the repository root, run the focused correctness tests and choose a fresh output directory for the benchmark. The default run uses widths 1–8, 10 measured trials per operation and width, and operand seed 20261202.

```sh
uv run --locked pytest -q tests/test_garbled_shorts.py
uv run --locked python benchmarks/bench_garbled_shorts.py --out benchmarks/results/my-garbled-run
(cd benchmarks/results/my-garbled-run && gnuplot ../../garbled_shorts.gp)
```
