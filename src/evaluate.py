from io import BytesIO

from cases import build_circuit
from helpers import set_inputs
from labels import (
    HASH_BYTES,
    ZERO_LABEL,
    Label,
    add_scaled,
    affine_sum,
    output_hash,
    read_label,
    reduce_label,
    switch_offset,
    unpack_label
)
from ot import ot_receive

from switch_system import Constraint, Wire


def _propagate_labels(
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
                        target_label = affine_sum(coefficients, active_labels, output.k)
                    elif len(missing_inputs) == 1 and output in active_labels:
                        target = missing_inputs[0]
                        known_sum = affine_sum(coefficients, active_labels, output.k)
                        remainder = add_scaled(active_labels[output], known_sum, -1, output.k)
                        inverse = pow(coefficients[target], -1, 1 << output.k)
                        target_label = add_scaled(ZERO_LABEL, remainder, inverse, output.k)
                    else:
                        continue
                case Constraint.MOD | Constraint.DIV:
                    source, target = arguments
                    if source not in active_labels:
                        continue
                    # Keep low bits in MOD, drop low bits in DIV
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


def evaluate(circuit, garbled: bytes, inputs: dict[str, int | None], send, recv) -> dict[str, int | None]:
    system, wires, outputs = build_circuit(circuit)
    evaluator_inputs = set(circuit["evaluator_inputs"])
    for name in inputs:
        if name not in evaluator_inputs:
            raise ValueError(f"{name!r} is not a declared evaluator input")
    set_inputs(wires, inputs)
    stream = BytesIO(garbled)

    active_labels = {}

    for name, wire in wires.items():
        marker = stream.read(1)

        if name in evaluator_inputs:
            if marker != b"\x02":
                raise ValueError(f"Expected OT for {name}")

            packed = ot_receive(wire.value, 1 << wire.k, send=send, recv=recv)
            if packed is None or len(packed) != HASH_BYTES * wire.k:
                raise ValueError(f"OT failed to deliver a valid label for {name}")

            active_labels[wire] = unpack_label(packed, wire.k)

        elif marker == b"\x01":
            active_labels[wire] = read_label(stream, wire.k)

        elif marker != b"\x00":
            raise ValueError(f"Invalid input marker for {name}")
    # Read the gate material in circuit order, using the gate position as its ID
    switch_control_bits: dict[int, int] = {}
    join_differences: dict[int, Label] = {}
    for gate_id, (kind, *arguments) in enumerate(system.constraints):
        if kind == Constraint.SWITCH:
            switch_control_bits[gate_id] = int.from_bytes(stream.read(1), "big")
        elif kind == Constraint.JOIN:
            source, _ = arguments
            join_differences[gate_id] = read_label(stream, source.k)

    # Propagate the labels until no more can be derived
    # No need for a topological sort here since we can just check what to run next
    _propagate_labels(system.constraints, active_labels, switch_control_bits, join_differences)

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
