from graphlib import TopologicalSorter
from io import BytesIO

from cases import build_circuit
from labels import (
    HASH_BYTES,
    ZERO_LABEL,
    Label,
    add_scaled,
    output_hash,
    pack_label,
    random_delta,
    random_label,
    reduce_label,
    switch_offset,
    unpack_label,
)
from switch_system import Constraint, Wire


def set_inputs(wires: dict[str, Wire], inputs: dict[str, int | None]):
    for name, value in inputs.items():
        wire = wires[name]
        if value is not None:
            wire.set(value)


def _read_label(stream: BytesIO, k: int) -> Label:
    return unpack_label(stream.read(HASH_BYTES * k), k)


def _affine_sum(coefficients, labels: dict[Wire, Label], k: int) -> Label:
    total = ZERO_LABEL
    for wire, coefficient in coefficients.items():
        if wire in labels:
            total = add_scaled(total, labels[wire], coefficient, k)
    return total


def _zero_labels(wires, constraints, delta: Label) -> dict[Wire, Label]:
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
                # Treat the constant as a public input with an all-zero active label.
                total = _affine_sum(coefficients, labels, wire.k)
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

    zero_labels = _zero_labels(wires, system.constraints, delta)
    set_inputs(wires, inputs)

    material = bytearray()

    # Encode the input labels before writing the gate material.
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


def _propagate(
    constraints,
    active_labels: dict[Wire, Label],
    switch_control_bits: dict[int, int],
    join_differences: dict[int, Label],
):
    # A gate can run as soon as the active labels it needs are known
    while True:
        added_label = False

        for gate_id, (kind, *arguments) in enumerate(constraints):
            match kind:
                case Constraint.JOIN | Constraint.SWITCH:
                    if kind == Constraint.SWITCH:
                        left, control, right = arguments
                        control_label = active_labels.get(control)
                        if control_label is None:
                            continue
                        control_value = control_label[-1] ^ switch_control_bits[gate_id]
                        if control_value != 0:
                            continue
                        difference = switch_offset(control_label, gate_id, left.k)
                    else:
                        left, right = arguments
                        difference = join_differences[gate_id]

                    # Add the label difference going forward, subtract it going backward
                    if left in active_labels:
                        target = right
                        target_label = add_scaled(active_labels[left], difference, 1, right.k)
                    elif right in active_labels:
                        target = left
                        target_label = add_scaled(active_labels[right], difference, -1, left.k)
                    else:
                        continue
                case Constraint.AFFINE:
                    # The affine constant is already accounted for in the zero label
                    coefficients, _, output = arguments
                    missing_inputs = [wire for wire in coefficients if wire not in active_labels]
                    if not missing_inputs:
                        target = output
                        target_label = _affine_sum(coefficients, active_labels, output.k)
                    elif len(missing_inputs) == 1 and output in active_labels:
                        target = missing_inputs[0]
                        known_sum = _affine_sum(coefficients, active_labels, output.k)
                        remainder = add_scaled(active_labels[output], known_sum, -1, output.k)
                        inverse = pow(coefficients[target], -1, 1 << output.k)
                        target_label = add_scaled(ZERO_LABEL, remainder, inverse, output.k)
                    else:
                        continue
                case Constraint.MOD | Constraint.DIV:
                    source, target = arguments
                    if source not in active_labels:
                        continue
                    # MOD keeps the low bits. DIV drops the low bits before narrowing.
                    shift = source.k - target.k if kind == Constraint.DIV else 0
                    target_label = reduce_label(active_labels[source], target.k, shift)
                case _:
                    raise ValueError(f"Unknown constraint type: {kind}")

            if target not in active_labels:
                active_labels[target] = target_label
                added_label = True
            elif active_labels[target] != target_label:
                raise ValueError(f"Conflicting labels for {target.name}")

        if not added_label:
            return


def evaluate(circuit, garbled: bytes, inputs: dict[str, int | None]) -> dict[str, int | None]:
    system, wires, outputs = build_circuit(circuit)
    set_inputs(wires, inputs)
    stream = BytesIO(garbled)

    # Read the selected input labels and the pairs provided in place of OT
    active_labels: dict[Wire, Label] = {}
    for wire in wires.values():
        has_selected_label = stream.read(1) == b"\x01"
        if has_selected_label:
            active_labels[wire] = _read_label(stream, wire.k)
            continue

        zero_label = _read_label(stream, wire.k)
        one_label = _read_label(stream, wire.k)
        if wire.value is not None:
            delta = add_scaled(one_label, zero_label, -1, wire.k)
            active_labels[wire] = add_scaled(zero_label, delta, wire.value, wire.k)

    # Read the gate material in circuit order, using the gate position as its ID
    switch_control_bits: dict[int, int] = {}
    join_differences: dict[int, Label] = {}
    for gate_id, (kind, *arguments) in enumerate(system.constraints):
        if kind == Constraint.SWITCH:
            switch_control_bits[gate_id] = int.from_bytes(stream.read(1), "big")
        elif kind == Constraint.JOIN:
            source, _ = arguments
            join_differences[gate_id] = _read_label(stream, source.k)

    # Propagate the labels until no more can be derived
    # No need for a topological sort here since we can just check what to run next
    _propagate(system.constraints, active_labels, switch_control_bits, join_differences)

    # Match each output label's hash against its table of possible values
    decoded = {}
    for output_id, (name, wire) in enumerate(outputs.items()):
        active_label = active_labels.get(wire)
        active_hash = None
        if active_label is not None:
            active_hash = output_hash(active_label, wire.k, output_id)

        decoded_value = None
        for value in range(1 << wire.k):
            if stream.read(HASH_BYTES) == active_hash:
                decoded_value = value
        decoded[name] = decoded_value

    return decoded
