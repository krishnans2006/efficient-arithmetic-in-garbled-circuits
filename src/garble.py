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

    # Encode the input labels before writing the gate material
    for wire in wires.values():
        zero_label = zero_labels[wire]
        value = wire.value
        if value is None:
            # TODO: Use OT
            # For now, send the labels for both 0 and 1
            one_label = add_scaled(zero_label, delta, 1, wire.k)
            material.append(0)
            material.extend(pack_label(zero_label, wire.k))
            material.extend(pack_label(one_label, wire.k))
        else:
            active_label = add_scaled(zero_label, delta, value, wire.k)
            material.append(1)
            material.extend(pack_label(active_label, wire.k))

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

    return bytes(material)
