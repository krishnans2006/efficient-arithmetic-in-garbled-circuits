from graphlib import TopologicalSorter

from cases import build_circuit
from helpers import set_inputs
from labels import (
    ZERO_LABEL,
    Label,
    add_scaled,
    affine_sum,
    output_hash,
    pack_label,
    random_delta,
    random_label,
    reduce_label,
    switch_offset,
)
from switch_system import Constraint, Wire


def _build_zero_labels(wires, constraints, delta: Label) -> dict[Wire, Label]:
    order = TopologicalSorter({wire: () for wire in wires.values()})
    producers = {}
    for gate_id, (kind, *arguments) in enumerate(constraints):
        if kind == Constraint.JOIN:
            continue

        output = arguments[-1]
        if output in producers:
            raise ValueError(f"Multiple defining gates for {output.name}")

        producers[output] = gate_id
        dependencies = arguments[0] if kind == Constraint.AFFINE else arguments[:-1]
        order.add(output, *dependencies)

    labels = {}
    for wire in order.static_order():
        if wire not in producers:
            if wire.value is None:
                labels[wire] = random_label(wire.k)
            else:
                labels[wire] = add_scaled(ZERO_LABEL, delta, -wire.value, wire.k)
            continue

        gate_id = producers[wire]
        kind, *arguments = constraints[gate_id]
        match kind:
            case Constraint.SWITCH:
                source, control, _ = arguments
                offset = switch_offset(labels[control], gate_id, wire.k)
                labels[wire] = add_scaled(labels[source], offset, 1, wire.k)
            case Constraint.AFFINE:
                coefficients, constant, _ = arguments
                # Treat the constant as a public input with an all-zero active label
                total = affine_sum(coefficients, labels, wire.k)
                labels[wire] = add_scaled(total, delta, -constant, wire.k)
            case Constraint.MOD | Constraint.DIV:
                source, _ = arguments
                shift = source.k - wire.k if kind == Constraint.DIV else 0
                labels[wire] = reduce_label(labels[source], wire.k, shift)
            case _:
                raise ValueError(f"Unexpected defining gate: {kind}")

    return labels


def garble(circuit, inputs: dict[str, int | None]) -> bytes:
    system, wires, outputs = build_circuit(circuit)
    max_width = max(wire.k for wire in wires.values())

    delta = random_delta(max_width)

    zero_labels = _build_zero_labels(wires, system.constraints, delta)
    set_inputs(wires, inputs)

    material = bytearray()

    evaluator_inputs = set(circuit["evaluator_inputs"])
    if evaluator_inputs.difference(wires):
        raise ValueError("Unknown evaluator input wire")
    if evaluator_inputs.intersection(inputs):
        raise ValueError("Garbler supplied an evaluator input")

    ot_tables = []

    for name, wire in wires.items():
        zero = zero_labels[wire]

        if name in evaluator_inputs:
            if wire.value is not None:
                raise ValueError(f"Evaluator input {name} has a public value")

            material.append(2)
            messages = [
                pack_label(add_scaled(zero, delta, x, wire.k), wire.k)
                for x in range(1 << wire.k)
            ] # prepare OT messages
            ot_tables.append(messages)

        elif wire.value is not None:
            material.append(1)  # one active label follows
            active = add_scaled(zero, delta, wire.value, wire.k)
            material.extend(pack_label(active, wire.k))

        else:
            material.append(0)  # no initial label for this wire
            
    # One control bit per switch and one label difference per join
    for kind, *arguments in system.constraints:
        if kind == Constraint.SWITCH:
            _, control, _ = arguments
            control_bit = zero_labels[control][-1]
            material.append(control_bit)
        elif kind == Constraint.JOIN:
            source, target = arguments
            difference = add_scaled(zero_labels[target], zero_labels[source], -1, source.k)
            material.extend(pack_label(difference, source.k))

    # The decoding table contains one hash per possible output value
    for output_id, wire in enumerate(outputs.values()):
        for value in range(1 << wire.k):
            active_label = add_scaled(zero_labels[wire], delta, value, wire.k)
            material.extend(output_hash(active_label, wire.k, output_id))

    return bytes(material), ot_tables
