"""Measure two conversion schedules for the same garbled modular dot product."""

import argparse
import random
from pathlib import Path
from unittest.mock import patch

from bench_shorts import write_csv
from study_session import checked_session

import shorts
from garble import garble
from short_circuits import export_circuit
from switch_system import Constraint, SwitchSystem, Wire


def product_word(system, x, y, prefix):
    # Use the production multiplier up to its final word_to_short call. Intercept
    # only that boundary while building the circuit, never during evaluation.
    def take_word(owner, word, name):
        if owner is not system or name != f"{prefix}.xyshort":
            raise AssertionError(f"Unexpected conversion inside short_mul: {name}")
        return word

    with patch.object(shorts, "word_to_short", side_effect=take_word) as conversion:
        result = shorts.short_mul(system, x, y, prefix)
    conversion.assert_called_once()
    return result


def measure(k, xs, ys, delayed):
    system = SwitchSystem()
    left = [Wire(f"x{i}", k) for i in range(len(xs))]
    right = [Wire(f"y{i}", k) for i in range(len(ys))]
    multiply = product_word if delayed else shorts.short_mul
    products = []
    for i, (x, y) in enumerate(zip(left, right, strict=True)):
        a = shorts.word_to_short(system, x, f"left{i}")
        b = shorts.word_to_short(system, y, f"right{i}")
        products.append(multiply(system, a, b, f"product{i}"))

    total = products[0]
    if delayed:
        if len(products) > 1:
            total = Wire("sum", k)
            system.add_constraint(
                Constraint.AFFINE, coefficients=dict.fromkeys(products, 1), constant=0, output=total
            )
        total = shorts.word_to_short(system, total, "final")
    else:
        for i, product in enumerate(products[1:], 1):
            total = shorts.short_add(system, total, product, f"sum{i}")

    output = shorts.short_to_word(system, total, "result")
    circuit, private = export_circuit(system, [wire.name for wire in left], output)
    private.update({w.name: y for w, y in zip(right, ys, strict=True)})
    material, tables = garble(circuit, private)
    inputs = {wire.name: x for wire, x in zip(left, xs, strict=True)}
    expected = sum(x * y for x, y in zip(xs, ys, strict=True)) % (1 << k)
    request, reply = checked_session(circuit, material, tables, inputs, {output.name: expected})
    joined = sum(g[1].k for g in system.constraints if g[0] == Constraint.JOIN)
    terms = len(xs)
    input_joins = 2 * terms * (2 * k - 1)
    product_joins = 2 * terms * k
    conversions = 1 if delayed else 2 * terms - 1
    assert joined == input_joins + product_joins + conversions * (2 * k - 1)
    return {
        "width": k,
        "terms": terms,
        "conversion": "final" if delayed else "each",
        "joined_bits": joined,
        "material_bytes": len(material),
        "ot_request": request,
        "ot_reply": reply,
        "ot_bytes": request + reply,
        "payload_bytes": len(material) + request + reply,
        "xs": " ".join(map(str, xs)),
        "ys": " ".join(map(str, ys)),
        "decoded": expected,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="output CSV")
    parser.add_argument("--seed", type=int, default=20261203)
    args = parser.parse_args()
    rng = random.Random(args.seed)
    rows = []
    args.out.parent.mkdir(parents=True, exist_ok=True)
    for k in (4, 8):
        for terms in (1, 2, 4, 8):
            xs = [rng.randrange(1 << k) for _ in range(terms)]
            ys = [rng.randrange(1 << k) for _ in range(terms)]
            eager, delayed = (measure(k, xs, ys, mode) for mode in (False, True))
            assert eager["ot_bytes"] == delayed["ot_bytes"]
            if terms == 1:
                assert eager["material_bytes"] == delayed["material_bytes"]
            rows.extend((eager, delayed))
            write_csv(args.out, rows)
            print(f"Checked both schedules at width {k}, terms {terms}", flush=True)


if __name__ == "__main__":
    main()
