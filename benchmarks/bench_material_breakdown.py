"""Account for the serialized bytes in a checked word-to-word multiplication."""

import argparse
from io import BytesIO
from pathlib import Path

from bench_shorts import short_input, write_csv
from study_session import checked_session

from cases import build_circuit
from garble import garble
from labels import HASH_BYTES
from short_circuits import build_short_circuit
from shorts import short_mul
from switch_system import Constraint, Evaluator


def breakdown(circuit, material):
    system, wires, outputs = build_circuit(circuit)
    parts = {"markers": 0, "initial_labels": 0, "controls": 0, "joins": 0, "decoding": 0}
    stream = BytesIO(material)

    def read(part, length):
        data = stream.read(length)
        if len(data) != length:
            raise ValueError(f"Truncated {part}")
        parts[part] += length
        return data

    for name, wire in wires.items():
        marker = read("markers", 1)
        if name in circuit["evaluator_inputs"]:
            assert marker == b"\x02"
        elif marker == b"\x01":
            read("initial_labels", wire.k * HASH_BYTES)
        elif marker != b"\x00":
            raise ValueError(f"Unexpected marker for {name}")
    for gate in system.constraints:
        if gate[0] == Constraint.SWITCH:
            if read("controls", 1) not in (b"\x00", b"\x01"):
                raise ValueError("Invalid switch control")
        elif gate[0] == Constraint.JOIN:
            read("joins", gate[1].k * HASH_BYTES)
    for wire in outputs.values():
        read("decoding", (1 << wire.k) * HASH_BYTES)
    assert not stream.read(1) and sum(parts.values()) == len(material)
    return parts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rows, validation = [], []
    for k in range(2, 9):
        circuit, private = build_short_circuit("multiply", k)
        x, y = (1 << k) - 1, 3
        material, tables = garble(circuit, dict(private, y=y))
        parts = breakdown(circuit, material)
        product = x * y % (1 << k)
        request, reply = checked_session(
            circuit, material, tables, {"x": x}, {"result.out": product}
        )
        rows.append(
            dict(
                k=k,
                **parts,
                material_bytes=len(material),
                ot_request=request,
                ot_reply=reply,
                ot_bytes=request + reply,
                payload_bytes=len(material) + request + reply,
                packed_control_bytes=(parts["controls"] + 7) // 8,
                x=x,
                y=y,
                result=product,
            )
        )

        # Measure the inner operation using its builder, before either input adapter exists.
        ev = Evaluator()
        left = short_input("x", k, x, 0)
        right = short_input("y", k, y, 1)
        output = short_mul(ev, left, right, "product")
        ev.solve()
        position = (product + output.a.value) % (1 << k)
        assert all(w.value == int(i == position) for i, w in enumerate(output.H))
        observed = sum(gate[1].k for gate in ev.constraints if gate[0] == Constraint.JOIN)
        assert observed == 4 * k - 1
        assert parts["joins"] == (observed + 2 * (2 * k - 1)) * HASH_BYTES
        validation.append(
            {
                "k": k,
                "predicted": 4 * k - 1,
                "observed": observed,
                "word_to_word_joined_bits": parts["joins"] // HASH_BYTES,
            }
        )
    write_csv(args.out / "material.csv", rows)
    write_csv(args.out / "join-validation.csv", validation)


if __name__ == "__main__":
    main()
